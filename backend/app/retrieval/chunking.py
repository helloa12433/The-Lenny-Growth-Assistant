from typing import List

def chunk_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 200) -> List[str]:
    """
    Splits text into chunks using a pure-Python sliding window approach.
    This maintains conversational context without requiring heavy dependencies like LangChain.
    """
    if not text:
        return []
        
    chunks = []
    start = 0
    text_length = len(text)
    
    while start < text_length:
        end = start + chunk_size
        
        # If we are not at the end of the text, try to find a nice breaking point (space or newline)
        # to avoid cutting words in half, though for simplicity a strict slice is often acceptable
        # for vector embeddings.
        
        chunk = text[start:end]
        chunks.append(chunk.strip())
        
        if end >= text_length:
            break
            
        start += (chunk_size - chunk_overlap)
        
    return chunks
