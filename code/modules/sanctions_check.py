import os
import pandas as pd
from rapidfuzz import fuzz
import unicodedata
from typing import List, Dict, Any

# -------------------------
# GLOBAL CACHE (Speed Optimization)
# -------------------------
# We store the lists here so we don't reload CSVs every time the agent runs
_OFAC_LIST = []
_EU_LIST = []

# -------------------------
# HELPERS (Normalization)
# -------------------------

def normalize_text(s: str) -> str:
    if not isinstance(s, str):
        return ""
    s = s.lower()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    for ch in [",", "'", "\"", "-", ".", "(", ")"]:
        s = s.replace(ch, " ")
    s = " ".join(s.split())
    return s

def score_match(a: str, b: str) -> int:
    a = normalize_text(a)
    b = normalize_text(b)
    s1 = fuzz.token_sort_ratio(a, b)
    s2 = fuzz.token_set_ratio(a, b)
    return max(s1, s2)

# -------------------------
# DATA LOADING
# -------------------------

def get_paths():
    """Finds the data directory relative to this script"""
    # Current script is in /modules/sanctions_check.py
    # We want /data/sanctions/
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, "data", "sanctions")

def load_lists_if_needed():
    global _OFAC_LIST, _EU_LIST
    
    if _OFAC_LIST and _EU_LIST:
        return # Already loaded
    
    data_dir = get_paths()
    print(f"   > Loading Sanctions Lists from: {data_dir}")

    # Load OFAC
    ofac_path = os.path.join(data_dir, "ofac_sanctions.csv")
    if os.path.exists(ofac_path):
        df = pd.read_csv(ofac_path, header=None, dtype=str, quotechar='"', skipinitialspace=True)
        df = df.fillna("")
        _OFAC_LIST = df[1].tolist() # Column 1 is Name
    else:
        print("     [!] OFAC CSV not found.")

    # Load EU
    eu_path = os.path.join(data_dir, "eu_sanctions.csv")
    if os.path.exists(eu_path):
        df = pd.read_csv(eu_path, sep=";", dtype=str)
        df = df.fillna("")
        _EU_LIST = df["NameAlias_WholeName"].tolist()
    else:
        print("     [!] EU CSV not found.")

# -------------------------
# DATA EXTRACTION
# -------------------------

def extract_people(canonical: Dict[str, Any]) -> List[str]:
    people = []
    
    # 1. Company Name
    c_name = canonical.get("company_name") or canonical.get("name") # Check both keys
    if isinstance(c_name, str) and c_name.strip():
        people.append(c_name)

    # 2. Directors
    directors = canonical.get("directors", [])
    if directors:
        for d in directors:
            # Handle dictionary: {"name": "John"}
            if isinstance(d, dict):
                name = d.get("name")
            # Handle plain string: "John"
            elif isinstance(d, str):
                name = d
            else:
                name = None
            
            # CRITICAL CHECK: Ignore None/Null
            if name and isinstance(name, str) and name.lower() not in ["null", "none", "unknown"]:
                # Split comma-separated names just in case
                chunks = [x.strip() for x in name.split(",") if x.strip()]
                people.extend(chunks)

    # 3. Shareholders
    shareholders = canonical.get("shareholders", [])
    if shareholders:
        for s in shareholders:
            if isinstance(s, dict):
                name = s.get("name")
            elif isinstance(s, str):
                name = s
            else:
                name = None
                
            if name and isinstance(name, str) and name.lower() not in ["null", "none", "unknown"]:
                chunks = [x.strip() for x in name.split(",") if x.strip()]
                people.extend(chunks)

    # 4. Remove duplicates and empty strings
    return list(set([p for p in people if p]))

# -------------------------
# CORE LOGIC (Wrapped)
# -------------------------

def match_against_sanctions(people, sanctions_list, threshold=85):
    matches = []
    for p in people:
        for s in sanctions_list:
            score = score_match(p, s)
            if score >= threshold:
                matches.append({"input": p, "sanctioned_name": s, "score": score})
    return matches

def run_sanctions_check(canonical: Dict[str, Any]) -> Dict[str, Any]:
    """
    Main Entry Point.
    Returns: {"ofac_matches": [], "eu_matches": []}
    """
    # 1. Ensure lists are loaded
    load_lists_if_needed()
    
    # 2. Get names to check
    people = extract_people(canonical)
    print(f"   > Checking {len(people)} names against sanctions lists...")
    
    # 3. Run Checks
    results = {
        "ofac_matches": match_against_sanctions(people, _OFAC_LIST),
        "eu_matches": match_against_sanctions(people, _EU_LIST)
    }
    
    hit_count = len(results["ofac_matches"]) + len(results["eu_matches"])
    if hit_count > 0:
        print(f"     [!] FOUND {hit_count} SANCTIONS HITS")
    
    return results

# -------------------------
# TESTING BLOCK
# -------------------------
if __name__ == "__main__":
    # Test data
    fake_data = {"company_name": "Sberbank", "directors": [{"name": "Vladimir Putin"}]}
    print(run_sanctions_check(fake_data))