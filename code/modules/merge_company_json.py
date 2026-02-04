import os
import json
from collections import defaultdict
from typing import List, Dict, Any

# Setup output paths for debugging/auditing
OUT_DIR = "out"
if not os.path.exists(OUT_DIR):
    os.makedirs(OUT_DIR)
    
CANONICAL_PATH = os.path.join(OUT_DIR, "canonical.json")
CONFLICTS_PATH = os.path.join(OUT_DIR, "conflicts.json")

def normalize(value):
    """Cleans up data strings."""
    if value is None:
        return None
    if isinstance(value, str):
        v = value.strip()
        # Added 'unknown' based on our previous debugging
        return None if v.lower() in ["", "null", "none", "n/a", "unknown"] else v
    if isinstance(value, list):
        # Recursively normalize lists
        clean = [normalize(v) for v in value if normalize(v) is not None]
        return clean if clean else None
    return value

def merge_data(docs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Main Logic: Merges a list of dictionaries into one.
    Args:
        docs: List of dicts (passed from nodes.py)
    """
    print(f"   > [Merge Module] Processing {len(docs)} documents...")

    field_values = defaultdict(list)

    # 1. Aggregate values from the Input List (Memory)
    # (We removed the 'os.listdir' part because the Agent gives us the data directly)
    for doc in docs:
        for key, val in doc.items():
            # Skip metadata keys created by the agent
            if key == "source_file":
                continue
            
            nval = normalize(val)
            if nval is not None:
                field_values[key].append(nval)

    canonical = {}
    conflicts = {}

    # 2. Resolve Conflicts
    for key, values in field_values.items():
        dedup = []
        for v in values:
            # Handle list types (which are unhashable)
            if isinstance(v, list):
                if v not in dedup:
                    dedup.append(v)
            else:
                if v not in dedup:
                    dedup.append(v)

        if not dedup:
            continue

        if len(dedup) == 1:
            canonical[key] = dedup[0]
        else:
            # Conflict: Pick the first one, flag the rest
            canonical[key] = dedup[0]
            conflicts[key] = {
                "values_found": dedup,
                "selected": dedup[0],
                "conflict": True
            }

    # 3. Save to disk (Optional: Keeps your original auditing behavior)
    try:
        with open(CANONICAL_PATH, "w", encoding="utf-8") as f:
            json.dump(canonical, f, indent=2, ensure_ascii=False)
        with open(CONFLICTS_PATH, "w", encoding="utf-8") as f:
            json.dump(conflicts, f, indent=2, ensure_ascii=False)
        print(f"   > [Merge Module] Debug files saved to {OUT_DIR}")
    except Exception as e:
        print(f"   > [Warning] Could not write debug files: {e}")

    # 4. Return the result to the Agent
    return {
        "canonical": canonical,
        "conflicts": conflicts
    }

