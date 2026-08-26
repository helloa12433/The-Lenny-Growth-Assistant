import os
import sys
import argparse
from pathlib import Path

# Add backend directory to sys.path so we can import 'app' module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.database import SessionLocal, engine
from app.models.retrieval import Base, Document, Chunk
from app.retrieval.chunking import chunk_text
from app.retrieval.embeddings import get_embedder

def parse_frontmatter(content: str):
    meta = {}
    if content.startswith('---'):
        parts = content.split('---', 2)
        if len(parts) >= 3:
            frontmatter_str = parts[1]
            for line in frontmatter_str.splitlines():
                if ':' in line:
                    k, v = line.split(':', 1)
                    k = k.strip().lower()
                    v = v.strip().strip("'\"")
                    meta[k] = v
    return meta

def derive_metadata(filepath: str, content: str):
    meta = parse_frontmatter(content)
    filename = os.path.basename(filepath)
    parent_dir = os.path.basename(os.path.dirname(filepath))
    
    guest = meta.get('guest')
    if guest:
        title = guest.strip()
    elif parent_dir and parent_dir not in ('transcripts', 'episodes'):
        title = parent_dir.replace('-', ' ').title()
    else:
        title = os.path.splitext(filename)[0].replace('-', ' ').title()
        
    url = meta.get('youtube_url')
    source_type = "podcast" if "podcast" in filepath.lower() or "episodes" in filepath.lower() else "newsletter"
    
    return title, url, source_type

def process_file(filepath: str, embedder, index: int, total: int) -> bool:
    """Processes a transcript file. Returns True if a new document was ingested, False if skipped."""
    filename = os.path.basename(filepath)
    parent_dir = os.path.basename(os.path.dirname(filepath))
    display_path = f"{parent_dir}/{filename}" if parent_dir else filename

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"[{index}/{total}] Error reading {filepath}: {e}")
        return False

    title, url, source_type = derive_metadata(filepath, content)
    
    db = SessionLocal()
    try:
        existing_doc = db.query(Document).filter(Document.title == title).first()
        if existing_doc:
            chunk_count = db.query(Chunk).filter(Chunk.document_id == existing_doc.id).count()
            if chunk_count > 0:
                print(f"[{index}/{total}] [SKIP] Document '{title}' already exists with {chunk_count} chunks.", flush=True)
                return False
            else:
                print(f"[{index}/{total}] Document '{title}' exists with 0 chunks (incomplete). Cleaning up to re-ingest.", flush=True)
                db.delete(existing_doc)
                db.commit()

        print(f"[{index}/{total}] [INGEST] Processing {title} ({display_path})...", flush=True)

        doc = Document(
            title=title,
            source_type=source_type,
            url=url,
            content=content
        )
        db.add(doc)
        db.commit() # Commit to get doc.id

        chunks = chunk_text(content, chunk_size=1000, chunk_overlap=200)
        print(f"  Created {len(chunks)} chunks.")
        
        results = []
        for i, chunk_text_content in enumerate(chunks):
            embedding = embedder.embed_text(chunk_text_content)
            results.append((i, chunk_text_content, embedding))
        
        results.sort(key=lambda x: x[0])
        
        for i, chunk_text_content, embedding in results:
            chunk_record = Chunk(
                document_id=doc.id,
                chunk_index=i,
                text=chunk_text_content,
                embedding=embedding
            )
            db.add(chunk_record)
            
        db.commit()
        print(f"  Saved {len(chunks)} embedded chunks to database.")
        return True
    except Exception as e:
        print(f"[{index}/{total}] Error processing {title}: {e}")
        db.rollback()
        return False
    finally:
        db.close()

def main():
    parser = argparse.ArgumentParser(description="Ingest transcripts into pgvector database.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of new files to ingest.")
    args = parser.parse_args()

    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root_dir = os.path.dirname(backend_dir)
    
    candidate_files = []
    
    # 1. Official repo transcripts (episodes/*/transcript.md)
    possible_official_dirs = [
        "/lennys-podcast-transcripts/episodes",
        os.path.join(root_dir, 'lennys-podcast-transcripts', 'episodes'),
        os.path.join(backend_dir, 'lennys-podcast-transcripts', 'episodes'),
    ]
    for d in possible_official_dirs:
        if os.path.exists(d):
            for entry in os.scandir(d):
                if entry.is_dir():
                    t_file = os.path.join(entry.path, 'transcript.md')
                    if os.path.exists(t_file):
                        candidate_files.append(t_file)
            if candidate_files:
                break
                    
    # 2. Local fallback directory data/transcripts
    local_transcript_dir = os.path.join(root_dir, 'data', 'transcripts')
    if os.path.exists(local_transcript_dir):
        for filename in os.listdir(local_transcript_dir):
            if filename.endswith(".txt") or filename.endswith(".md"):
                filepath = os.path.join(local_transcript_dir, filename)
                if filepath not in candidate_files:
                    candidate_files.append(filepath)

    if not candidate_files:
        print(f"No transcript files found. Checked {official_repo_dir} and {local_transcript_dir}.")
        sys.exit(0)

    db = SessionLocal()
    embedder = get_embedder()

    # Enable pgvector extension
    try:
        db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        db.commit()
    except Exception as e:
        print(f"Warning: Could not create pgvector extension: {e}")
        db.rollback()

    # Ensure tables exist
    Base.metadata.create_all(bind=engine)
    db.close()

    total_files = len(candidate_files)
    print(f"Discovered {total_files} candidate transcript files.")
    
    ingested_count = 0
    skipped_count = 0
    
    for i, filepath in enumerate(candidate_files, 1):
        if args.limit is not None and ingested_count >= args.limit:
            print(f"Reached ingestion limit of {args.limit} new documents. Stopping.")
            break
            
        was_ingested = process_file(filepath, embedder, i, total_files)
        if was_ingested:
            ingested_count += 1
        else:
            skipped_count += 1

    db_stats = SessionLocal()
    doc_count = db_stats.query(Document).count()
    chunk_count = db_stats.query(Chunk).count()
    db_stats.close()

    print(f"\n--- Ingestion Summary ---")
    print(f"Total Discovered Files: {total_files}")
    print(f"Skipped (Already Ingested): {skipped_count}")
    print(f"Newly Ingested: {ingested_count}")
    print(f"Current DB Documents: {doc_count}")
    print(f"Current DB Chunks: {chunk_count}")

if __name__ == "__main__":
    main()

