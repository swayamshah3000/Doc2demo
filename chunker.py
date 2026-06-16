# using namespace std
from typing import List, Dict

def split_text_into_chunks(text: str, chunk_size: int = 1000, overlap: int = 200) -> List[Dict]:
    """
    Splits a long string into smaller text blocks with a specific overlap,
    and structures them with metadata.
    """
    chunks = []
    id_counter = 1
    
    # Start iterating through the text string
    start_idx = 0
    while start_idx < len(text):
        # Calculate where this chunk should end
        end_idx = start_idx + chunk_size
        
        # Grab the text segment
        chunk_text = text[start_idx:end_idx]
        
        # Package it neatly into a dictionary structure
        chunks.append({
            "chunk_id": f"chunk-{id_counter:03d}",
            "text": chunk_text,
            "character_count": len(chunk_text)
        })
        
        id_counter += 1
        
        # Move the starting point forward, but step back by the overlap amount!
        start_idx += (chunk_size - overlap)
        
        # Break out if the remaining text is smaller than the overlap
        if start_idx >= len(text) - overlap:
            break
            
    return chunks

if __name__ == "__main__":
    # Test text
    sample = (
        "Argo CD is a declarative GitOps tool. "
        "It automates application deployment to Kubernetes clusters. "
        "It monitors running applications and compares them against Git configurations."
    )
    
    # Test with very small sizes so we can see the splits easily
    resulting_chunks = split_text_into_chunks(sample, chunk_size=60, overlap=15)
    
    print(f"Total Chunks Generated: {len(resulting_chunks)}\n")
    for chunk in resulting_chunks:
        print(f"[{chunk['chunk_id']}] Length: {chunk['character_count']}")
        print(f"Text: \"{chunk['text']}\"")
        print("-" * 40)