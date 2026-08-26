from typing import List, Dict, Any
from sqlalchemy.orm import Session
from app.models.retrieval import Chunk
from app.retrieval.embeddings import get_embedder
from app.core.config import settings
import re
import math

class RetrievalService:
    def __init__(self, db: Session):
        self.db = db
        self.embedder = get_embedder()
        self.threshold = settings.RETRIEVAL_THRESHOLD

    def retrieve(self, query: str, top_k: int = 3) -> Dict[str, Any]:
        """
        Retrieves relevant transcript chunks from PostgreSQL using a hybrid approach
        (vector similarity + lightweight keyword relevance boost).
        """
        try:
            query_embedding = self.embedder.embed_text(query)
            if not query_embedding:
                return {"status": "insufficient_evidence", "context": []}
        except Exception as e:
            return {"status": "error", "message": str(e), "context": []}

        # 1. Fetch vector candidates (top 35) for both original and expanded query
        q_lower = query.lower()
        expanded_query = query
        is_early_adopter_q = any(k in q_lower for k in [
            'early adopter', 'early adopters', 'find early', 'first user', 'first customer',
            'early customer', 'initial user', 'initial customer', 'getting early', 'find early adopters'
        ])

        is_prioritize_q = any(k in q_lower for k in ['prioritize', 'prioritization', 'roadmap', 'what to build', 'prioritizing'])

        if is_early_adopter_q:
            expanded_query = f"{query} first users first 100 users first customers founder led sales initial customers cold outreach"
        elif is_prioritize_q:
            expanded_query = f"{query} prioritization framework feature roadmap decide what to build hard to build"

        embeddings_to_search = [query_embedding]
        if expanded_query != query:
            try:
                exp_emb = self.embedder.embed_text(expanded_query)
                if exp_emb:
                    embeddings_to_search.append(exp_emb)
            except Exception:
                pass

        candidate_dict = {}
        for q_emb in embeddings_to_search:
            distance_col = Chunk.embedding.cosine_distance(q_emb).label('distance')
            vector_candidates = self.db.query(Chunk, distance_col)\
                                       .order_by(distance_col)\
                                       .limit(35)\
                                       .all()
            for chunk, dist in vector_candidates:
                d = float(dist)
                if chunk.id not in candidate_dict or d < candidate_dict[chunk.id][1]:
                    candidate_dict[chunk.id] = (chunk, d)

        if not candidate_dict:
            return {"status": "insufficient_evidence", "context": []}

        # 2. Extract key terms for full-text keyword candidate fetching
        query_words = [w for w in re.findall(r'\w+', q_lower) if len(w) > 3]

        domain_keywords = []
        if is_early_adopter_q:
            domain_keywords = [
                'first 100', 'first 20', 'first 10', 'founder led', 'cold email',
                'prospects', 'first users', 'first customers', 'early adopter'
            ]
        elif is_prioritize_q:
            domain_keywords = [
                'prioritize', 'prioritization', 'prioritizing', 'what to build',
                'hard to build', 'shipping velocity'
            ]

        all_search_terms = list(set(query_words + domain_keywords))

        for term in all_search_terms:
            if len(term) > 3:
                kw_chunks = self.db.query(Chunk).filter(Chunk.text.ilike(f'%{term}%')).limit(10).all()
                for chunk in kw_chunks:
                    if chunk.id not in candidate_dict:
                        c_emb = chunk.embedding
                        if c_emb is not None:
                            dot = sum(a * b for a, b in zip(query_embedding, c_emb))
                            n1 = math.sqrt(sum(a * a for a in query_embedding))
                            n2 = math.sqrt(sum(b * b for b in c_emb))
                            dist = 1.0 - (dot / (n1 * n2)) if (n1 > 0 and n2 > 0) else 1.0
                        else:
                            dist = 0.50
                        candidate_dict[chunk.id] = (chunk, float(dist))

        # 3. Apply lightweight hybrid scoring
        is_after_q = any(k in q_lower for k in ['after', 'next', 'then', 'once'])

        scored = []
        for chunk_id, (chunk, dist) in candidate_dict.items():
            text_lower = chunk.text.lower()
            boost = 0.0
            penalty = 0.0

            if is_early_adopter_q:
                if any(p in text_lower for p in ["first 100 users", "first 100", "first 20 customers", "first 20", "first 10 customers", "first 10"]):
                    boost += 0.15
                if any(p in text_lower for p in ["founder led sales", "founder-led sales", "cold email", "cold emailed", "prospects", "potential prospects"]):
                    boost += 0.12
                if any(p in text_lower for p in ["first users", "first customers", "first leads", "early customers", "initial users"]):
                    boost += 0.08

                if "early adopter" in text_lower or "early adopters" in text_lower:
                    if any(neg in text_lower for neg in ["everybody at", "our team", "we have engineers", "employees", "internal"]):
                        penalty += 0.10
                    else:
                        boost += 0.05

            if is_prioritize_q:
                if any(p in text_lower for p in ["prioritize", "prioritization", "prioritizing", "what to build", "hard to build", "shipping velocity", "feature set", "choose to build"]):
                    boost += 0.18
                if any(neg in text_lower for neg in ["founder led sales", "first 100 users", "first 20 customers", "cold email", "maker time", "pr", "pull request", "code base"]):
                    penalty += 0.20

            if is_after_q:
                if any(aft in text_lower for aft in [
                    'coming back', 'episodic', 'organic growth', 'usage', 'pull', 
                    'learning as fast', 'pulse', 'collect the research', 'sales for revenue', 
                    'earn the right', 'watch them struggle', 'describe their usage'
                ]):
                    boost += 0.18

            for kw in query_words:
                if kw in text_lower:
                    boost += 0.015

            boost = min(boost, 0.30)
            adjusted_score = dist - boost + penalty
            scored.append((adjusted_score, dist, boost, chunk))

        scored.sort(key=lambda x: x[0])

        if not scored:
            return {"status": "insufficient_evidence", "context": []}

        best_adj = scored[0][0]
        best_dist = scored[0][1]

        if best_adj > self.threshold and best_dist > self.threshold:
            return {"status": "insufficient_evidence", "context": []}

        context = []
        for adj, dist, b, chunk in scored:
            if dist <= self.threshold or (b > 0 and dist <= (self.threshold + 0.10)):
                context.append({
                    "text": chunk.text,
                    "title": chunk.document.title if chunk.document else "Unknown",
                    "source_type": chunk.document.source_type if chunk.document else "Unknown",
                    "url": chunk.document.url if chunk.document else None,
                    "chunk_index": chunk.chunk_index,
                    "relevance_distance": dist
                })
                if len(context) == top_k:
                    break

        if not context:
            return {"status": "insufficient_evidence", "context": []}

        return {
            "status": "success",
            "context": context
        }


