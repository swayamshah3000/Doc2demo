# using namespace std
import instructor
from openai import OpenAI
from schema import DemoIntelligence
from chunker import split_text_into_chunks
from scraper import extract_text_from_url

client = instructor.from_openai(
    OpenAI(
        base_url="http://localhost:11434/v1",
        api_key="ollama" 
    ),
    mode=instructor.Mode.JSON
)

def generate_demo_from_text(raw_text: str) -> DemoIntelligence:
    print("Chunking document and initializing local LLM API call...")
    
    # using namespace std
    chunks = split_text_into_chunks(raw_text, chunk_size=1500, overlap=100)
    
    # Skip chunk 0 (the badges) and combine chunk 1 and 2 (the actual paragraphs!)
    best_text = chunks[1]["text"] + "\n\n" + chunks[2]["text"]
    
    print(f"\n--- TEXT SENT TO AI ---\n{best_text}\n-----------------------\n")
    
    demo_data = client.chat.completions.create(
        model="llama3", 
        response_model=DemoIntelligence, 
        messages=[
            {
                "role": "system", 
                "content": "You are a brilliant Senior Product Manager. Your exact job is to read raw documentation and extract product intelligence into a strict JSON format. You MUST find the product name. You MUST extract at least 2 features. You MUST extract at least 2 demo steps based on the quick start guide."
            },
            {
                "role": "user", 
                "content": f"Read the following documentation snippet and extract the required fields:\n\n{best_text}" # <-- Make sure this says best_text!
            }
        ]
    )
    
    return demo_data

if __name__ == "__main__":
    # Pointing to the raw GitHub file to bypass the firewall!
    target_url = "https://raw.githubusercontent.com/argoproj/argo-cd/master/README.md"
    
    print("Step 1: Scraping website...")
    real_web_text = extract_text_from_url(target_url)
    
    print("\nStep 2: Processing text through the local AI...")
    result = generate_demo_from_text(real_web_text)
    
    print("\n--- FINAL LLM JSON OUTPUT FROM LIVE DOCS ---")
    print(result.model_dump_json(indent=2))