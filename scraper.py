import os
import urllib.request
import requests
import trafilatura
from urllib.parse import urlparse

from docs_resolver import resolve_to_raw_source

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def extract_text_from_url(source: str) -> str:
    """
    Accepts either a URL (website docs) or a local file path
    (.txt / .md) and returns clean text. Despite the name (kept for
    backwards compatibility with existing imports), this now handles
    both Phase 1 input types: Website URL and Local text/markdown file.
    """
    print(f"Processing source: {source}...")

    parsed = urlparse(source)
    is_url = parsed.scheme in ("http", "https")

    # 0. Local file: anything that isn't a URL is treated as a local path.
    if not is_url:
        if os.path.isfile(source):
            try:
                with open(source, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception as e:
                return f"Error: Could not read local file. Details: {e}"
        return (
            f"Error: '{source}' is not a valid http(s) URL and no such "
            f"local file exists. Check the path and try again."
        )

    # 1. Raw markdown files / raw.githubusercontent.com: read directly.
    if "raw.githubusercontent.com" in source or source.endswith(".md"):
        try:
            with urllib.request.urlopen(source) as response:
                return response.read().decode("utf-8")
        except Exception as e:
            return f"Error: Could not fetch raw file. Details: {e}"

    # 2. Known doc sites (ReadTheDocs/MkDocs etc.) with a registered GitHub
    #    source: bypass the doc site's WAF entirely and pull the raw .md.
    raw_source = resolve_to_raw_source(source)
    if raw_source:
        print(f"  -> Resolved to GitHub source: {raw_source}")
        try:
            resp = requests.get(raw_source, timeout=15)
            resp.raise_for_status()
            return resp.text
        except Exception as e:
            return f"Error: Could not fetch resolved GitHub source. Details: {e}"

    # 3. Generic fallback: fetch with real browser headers, then hand the
    #    HTML to trafilatura for extraction.
    try:
        resp = requests.get(source, headers=BROWSER_HEADERS, timeout=15)
        resp.raise_for_status()
        downloaded_html = resp.text
    except Exception as e:
        return f"Error: Could not fetch the website content. Details: {e}"

    clean_text = trafilatura.extract(downloaded_html)
    if clean_text is None:
        return "Error: Could not extract clean text from the page. The page may not contain readable HTML content."
    return clean_text