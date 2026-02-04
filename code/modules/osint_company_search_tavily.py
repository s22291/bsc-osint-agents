import os
import json
from dotenv import load_dotenv
from tavily import TavilyClient
from typing import List

# -------------------------
# CONFIG
# -------------------------
load_dotenv()

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

# Initialize Client once
if TAVILY_API_KEY:
    tavily_client = TavilyClient(api_key=TAVILY_API_KEY)
else:
    print("   [!] WARNING: TAVILY_API_KEY missing in .env")
    tavily_client = None

# -------------------------
# HELPER FUNCTIONS
# -------------------------

def execute_search(query):
    """
    Safe wrapper for Tavily API call
    """
    if not tavily_client:
        return []
    
    try:
        response = tavily_client.search(
            query=query,
            search_depth="basic",
            max_results=5 # Reduced slightly to save API credits during testing
        )
        return response.get("results", [])
    except Exception as e:
        print(f"   [!] Tavily search failed for '{query}': {e}")
        return []

# -------------------------
# CORE LOGIC
# -------------------------

def search_general(company_name: str) -> List[str]:
    """
    Searches for general company info to determine business activity.
    Returns a list of text snippets (Strings).
    """
    if not company_name:
        return []

    print(f"   > Running Tavily Search for: {company_name}")

    # Define the two angles of attack
    queries = [
        f'"{company_name}"',
        f'"{company_name}" about OR services OR business OR activity'
    ]

    combined_snippets = []
    seen_urls = set()

    for q in queries:
        results = execute_search(q)
        
        for item in results:
            url = item.get("url", "")
            
            # Avoid duplicate results from the two queries
            if url in seen_urls:
                continue
            seen_urls.add(url)
            
            # Format the data nicely for the next AI agent
            # We combine Title + Snippet so the AI understands context
            title = item.get("title", "No Title")
            content = item.get("content", "")
            
            # Create a rich string
            full_text = f"Title: {title}\nSource: {url}\nSnippet: {content}"
            combined_snippets.append(full_text)

    print(f"   > Found {len(combined_snippets)} unique results.")
    return combined_snippets

