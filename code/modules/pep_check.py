import os
import requests
import json
from dotenv import load_dotenv
from typing import Dict, Any, List

# -------------------------
# CONFIG
# -------------------------
load_dotenv()
API_KEY = os.getenv("OPENSANCTIONS_API_KEY")

BASE_URL = "https://api.opensanctions.org"
DATASET = "default"   # 'default' includes sanctions and PEPs

# -------------------------
# HELPER FUNCTIONS
# -------------------------

def normalize_person_list(raw: str):
    """Split comma-separated names."""
    if not raw:
        return []
    # Handle cases where raw is already a list (defensive coding)
    if isinstance(raw, list):
        return raw
    parts = [p.strip() for p in raw.split(",")]
    return [" ".join(p.split()) for p in parts if p.strip()]

def normalize_single_name(raw: str):
    """Normalize a single name."""
    if not raw:
        return None
    cleaned = " ".join(raw.strip().split())
    return cleaned if cleaned else None

def search_opensanctions(name: str, schema: str):
    """
    API Call to OpenSanctions.
    """
    if not API_KEY:
        return {"error": "Missing OPENSANCTIONS_API_KEY"}

    headers = {
        "Accept": "application/json",
        "Authorization": f"Apikey {API_KEY}",
    }
    # fuzzy=true helps find 'Jon' vs 'John', but sends more false positives
    params = {
        "q": name,
        "schema": schema,
        "limit": 3,       # Get top 3 results to compare
        "fuzzy": "true" 
    }

    try:
        r = requests.get(
            f"{BASE_URL}/search/{DATASET}",
            params=params,
            headers=headers,
            timeout=10
        )
        r.raise_for_status()
        return r.json()
    except Exception as exc:
        print(f"   [!] PEP API Error for {name}: {exc}")
        return {"error": str(exc)}

# -------------------------
# NEW: DETAILED EXTRACTION
# -------------------------

def detailed_summary(name: str, schema: str, raw: dict):
    """
    Extracts DETAILED match info so we can see why it matched.
    """
    if "error" in raw:
        return {"input_name": name, "found": False, "error": raw["error"]}

    results = raw.get("results") or []
    
    # Filter: Only keep results with a score > 0.6 (60%) 
    # Adjust this threshold if you want to see looser matches
    valid_hits = [r for r in results if r.get("score", 0) > 0.6]

    if not valid_hits:
        return {
            "input_name": name, 
            "found": False, 
            "total_hits": 0,
            "details": []
        }

    # Format the hits for human readability
    formatted_hits = []
    print(f"\n   🔎 PEP/SANCTION DETAILS FOR '{name}':")
    
    for hit in valid_hits:
        props = hit.get("properties", {})
        
        # Extract key data points
        match_name = hit.get("caption")
        score = hit.get("score", 0.0)
        countries = props.get("country", [])
        topics = props.get("topics", []) # e.g., ["role.pep", "role.rca"]
        notes = props.get("notes", [])
        
        # PRINT TO TERMINAL (This solves your 'Black Box' issue)
        print(f"      -> Match: '{match_name}' | Score: {score:.2f}")
        print(f"         Countries: {countries}")
        print(f"         Topics: {topics}")
        
        formatted_hits.append({
            "match_name": match_name,
            "score": score,
            "countries": countries,
            "topics": topics,
            "schema": hit.get("schema")
        })

    return {
        "input_name": name,
        "found": True,
        "total_hits": len(formatted_hits),
        "results": formatted_hits # Return the full list to the Agent
    }

# -------------------------
# CORE LOGIC
# -------------------------

def run_pep_check(canonical: Dict[str, Any]) -> Dict[str, Any]:
    """
    Main entry point.
    """
    company_name = canonical.get("company_name") or canonical.get("name", "Unknown")
    print(f"   > Checking PEP status for entity: {company_name}")

    out = {
        "company": None,
        "directors": [],
        "shareholders": [],
    }

    # 1. Check Company
    cname = normalize_single_name(company_name)
    if cname:
        raw = search_opensanctions(cname, "Company")
        out["company"] = detailed_summary(cname, "Company", raw)
    
    # 2. Check Directors
    directors = canonical.get("directors", [])
    
    # Handle list of dicts (standard) or list of strings (legacy)
    director_names = []
    for d in directors:
        if isinstance(d, dict):
            director_names.append(d.get("name", ""))
        elif isinstance(d, str):
            director_names.append(d)

    for d_raw in director_names:
        # Split "Name1, Name2" strings if they exist
        people = normalize_person_list(d_raw)
        for person in people:
            if not person: continue
            raw = search_opensanctions(person, "Person")
            res = detailed_summary(person, "Person", raw)
            out["directors"].append(res)

    # 3. Check Shareholders
    shareholders = canonical.get("shareholders", [])
    
    shareholder_names = []
    for s in shareholders:
        if isinstance(s, dict):
            shareholder_names.append(s.get("name", ""))
        elif isinstance(s, str):
            shareholder_names.append(s)

    for s_raw in shareholder_names:
        person = normalize_single_name(s_raw)
        if not person: continue
        raw = search_opensanctions(person, "Person")
        res = detailed_summary(person, "Person", raw)
        out["shareholders"].append(res)

    return out

# Expose the function name that nodes.py expects
run = run_pep_check

# -------------------------
# TESTING BLOCK
# -------------------------
if __name__ == "__main__":
    # Test data
    fake_canonical = {
        "company_name": "Gazprom", 
        "directors": [{"name": "Vladimir Putin"}, {"name": "John Doe"}],
        "shareholders": []
    }
    print(run_pep_check(fake_canonical))