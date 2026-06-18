# using namespace std
import sys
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

    chunks = split_text_into_chunks(raw_text, chunk_size=1500, overlap=100)
    print(f"Document split into {len(chunks)} chunks.")

    full_text = "\n\n".join(chunk["text"] for chunk in chunks)

    print(f"\n--- TEXT SENT TO AI ({len(full_text)} chars) ---\n{full_text[:500]}...\n-----------------------\n")

    demo_data = client.chat.completions.create(
        model="llama3",
        response_model=DemoIntelligence,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a brilliant Senior Product Manager. Your exact job is to read raw "
                    "documentation and extract product intelligence into a strict JSON format. "
                    "You MUST find the product name. You MUST extract at least 2 features, each "
                    "with a name, description, business_value, and technical_value (the underlying "
                    "mechanism). You MUST extract at least 2 demo_steps based on the quick start / "
                    "getting started instructions, each with a step number, a short title, the "
                    "action to take, the expected_result of that action, and a narration line a "
                    "sales engineer could say out loud during a live demo."
                )
            },
            {
                "role": "user",
                "content": f"Read the following documentation and extract the required fields:\n\n{full_text}"
            }
        ]
    )

    return demo_data


def run(source: str, output_path: str = "output.json") -> DemoIntelligence:
    """Run the full pipeline for any source (URL or local file) and save the result."""
    print(f"Step 1: Reading source: {source}")
    raw_text = extract_text_from_url(source)

    if raw_text.startswith("Error:"):
        print(raw_text)
        sys.exit(1)

    print("\nStep 2: Processing text through the local AI...")
    try:
        result = generate_demo_from_text(raw_text)
    except Exception as e:
        print(f"\nError: Could not reach the LLM. Is Ollama running with the llama3 model pulled?\nDetails: {e}")
        sys.exit(1)

    output_json = result.model_dump_json(indent=2)
    print("\n--- FINAL LLM JSON OUTPUT ---")
    print(output_json)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(output_json)
    print(f"\nSaved to {output_path}")

    return result


if __name__ == "__main__":
    # Accept the source as a command-line argument:
    #   python orchestrator.py https://argo-cd.readthedocs.io/en/stable/getting_started/
    #   python orchestrator.py ./notes/my_product_doc.md
    # Falls back to an interactive prompt if no argument is given.
    if len(sys.argv) > 1:
        target_source = sys.argv[1]
    else:
        target_source = input("Enter a documentation URL or local .txt/.md file path: ").strip()

    run(target_source)