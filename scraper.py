# using namespace std
import trafilatura
import urllib.request

def extract_text_from_url(url: str) -> str:
    print(f"Fetching content from: {url}...")
    
    # 1. THE NEW FIX: If the URL is a raw Markdown file, just read it directly!
    if "raw.githubusercontent.com" in url or url.endswith(".md"):
        try:
            with urllib.request.urlopen(url) as response:
                # Read the raw bytes and decode them into a readable Python string
                raw_text = response.read().decode('utf-8')
                return raw_text
        except Exception as e:
            return f"Error: Could not fetch raw file. Details: {e}"
            
    # 2. THE ORIGINAL LOGIC: For normal HTML websites, use Trafilatura
    downloaded_html = trafilatura.fetch_url(url)
    
    if downloaded_html is None:
        return "Error: Could not fetch the website content. Check the URL."
        
    clean_text = trafilatura.extract(downloaded_html)
    
    if clean_text is None:
        return "Error: Could not extract clean text from the page. The page may not contain readable HTML content."
        
    return clean_text

if __name__ == "__main__":
    # Test our new raw GitHub logic
    test_url = "https://raw.githubusercontent.com/argoproj/argo-cd/master/README.md"
    result = extract_text_from_url(test_url)
    print("\n--- SCRAPED CLEAN TEXT PREVIEW ---")
    print(result[:500])