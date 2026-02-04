import os
import requests
import time
from dotenv import load_dotenv
from typing import List, Dict, Any, Set

# -------------------------
# CONFIG
# -------------------------
load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GOOGLE_CX = os.getenv("GOOGLE_CX")

# Keywords that signal high risk
NEGATIVE_KEYWORDS = '(scam OR fraud OR "money laundering" OR lawsuit OR ponzi OR "rug pull" OR "financial crime" OR arrested OR "tax evasion")'

# -------------------------
# HELPER FUNCTIONS
# -------------------------

def extract_search_targets(profile: Dict[str, Any]) -> List[str]:
    """
    Extracts unique names (Company + People) from the canonical profile.
    """
    targets = set()
    
    # 1. Company Name
    c_name = profile.get("name") or profile.get("company_name")
    if c_name:
        targets.add(c_name)
        
    # 2. Directors
    directors = profile.get("directors", [])
    for d in directors:
        if isinstance(d, dict):
            name = d.get("name")
            if name: targets.add(name)
        elif isinstance(d, str):
            targets.add(d)

    # 3. Shareholders
    shareholders = profile.get("shareholders", [])
    for s in shareholders:
        if isinstance(s, dict):
            name = s.get("name")
            if name: targets.add(name)
        elif isinstance(s, str):
            targets.add(s)
            
    # Clean up empty strings and deduplicate
    cleaned_targets = [t.strip() for t in targets if t and t.strip()]
    return list(cleaned_targets)

def search_google_api(query_term: str) -> List[Dict]:
    """
    Performs the actual API call for a specific name.
    """
    if not GOOGLE_API_KEY or not GOOGLE_CX:
        print("     [!] Missing GOOGLE_API_KEY or GOOGLE_CX in .env")
        return []

    # Construct specific query: "Name" AND (bad things)
    query = f'"{query_term}" {NEGATIVE_KEYWORDS}'
    
    params = {
        "q": query,
        "key": GOOGLE_API_KEY,
        "cx": GOOGLE_CX,
        "num": 5  # Limit to top 5 results per person to save API credits
    }

    try:
        res = requests.get("https://www.googleapis.com/customsearch/v1", params=params)
        
        # Handle Quota limits gracefully
        if res.status_code == 429:
            print("     [!] Google API Quota Exceeded.")
            return []
            
        res.raise_for_status()
        data = res.json()
        
        # Parse Results
        hits = []
        items = data.get("items", [])
        if items:
            print(f"     [>] Hit: Found {len(items)} results for '{query_term}'")
            for item in items:
                hits.append({
                    "target_name": query_term,
                    "title": item.get("title", ""),
                    "link": item.get("link", ""),
                    "snippet": item.get("snippet", "")
                })
        else:
            # print(f"     [.] Clean: No results for '{query_term}'") 
            pass
            
        return hits

    except Exception as e:
        print(f"     [!] Search failed for '{query_term}': {e}")
        return []

# -------------------------
# CORE LOGIC
# -------------------------

def run(profile: Dict[str, Any]) -> Dict[str, Any]:
    """
    Main Entry Point called by nodes.py
    Input: Full Canonical Profile (Dict)
    Output: Dictionary of adverse media hits
    """
    print(f"   > [Adversarial] extracting targets...")
    
    targets = extract_search_targets(profile)
    print(f"   > [Adversarial] Will search {len(targets)} entities: {targets}")
    
    all_hits = []
    
    # Loop through Company, Directors, UBOs
    for target in targets:
        # Rate limit to be nice to Google API (optional but recommended)
        # time.sleep(0.5) 
        
        hits = search_google_api(target)
        all_hits.extend(hits)
        
    total_found = len(all_hits)
    if total_found > 0:
        print(f"   > [Adversarial] ⚠️ FOUND {total_found} ADVERSE RECORDS")
    else:
        print(f"   > [Adversarial] Clean. No negative news found.")

    # Return structure expected by Manager/Writer
    return {
        "google_hits": all_hits,
        "total_hits": total_found,
        "searched_entities": targets
    }