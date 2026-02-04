import os
import json
from collections import Counter
from ollama import Client
from typing import List, Dict, Any

# -------------------------
# CONFIG
# -------------------------

try:
    client = Client(host="http://localhost:11434")
except Exception:
    print("WARNING: Ollama not connected. Make sure it is running.")
    client = None

MODEL_NAME = "qwen2.5:7b-instruct-q4_K_M"

# -------------------------
# HELPER: BATCH LLM
# -------------------------

def local_llm_batch(snippets: List[str]):
    """
    Sends snippets to Qwen to extract business activity keywords.
    """
    if not snippets:
        return []

    # Efficient Batch Prompt
    prompt_header = (
        "You are a business classifier. Analyze the snippets below.\n"
        "For EACH snippet, extract the specific 'Business Activity' (e.g. 'Software SaaS', 'Real Estate', 'Crypto Exchange').\n"
        "If the snippet is useless, output empty string.\n\n"
        "FORMAT: Valid JSON object mapping index to string.\n"
        "Example: { \"0\": \"real estate\", \"1\": \"\" }\n\n"
        "Snippets:\n"
    )

    prompt_body = ""
    for i, s in enumerate(snippets):
        # Truncate to save tokens
        clean_s = s.replace("\n", " ")[:300] 
        prompt_body += f"[{i}] {clean_s}\n"

    full_prompt = prompt_header + prompt_body + "\nOutput the JSON object now."

    try:
        resp = client.chat(
            model=MODEL_NAME, 
            messages=[{"role": "user", "content": full_prompt}]
        )
        content = resp["message"]["content"]
        
        # Clean JSON
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.lstrip("`").split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned.rsplit("```", 1)[0]
        
        obj = json.loads(cleaned.strip())
        
        # Order results
        extracted = []
        for i in range(len(snippets)):
            extracted.append(obj.get(str(i), ""))
        return extracted

    except Exception as e:
        print(f"     [Error] Consensus LLM failed: {e}")
        return [""] * len(snippets)

# -------------------------
# CORE LOGIC
# -------------------------

def run_analysis(snippets: List[str], claimed_sector: str = None) -> Dict[str, Any]:
    """
    Main Entry Point.
    Args:
        snippets: List of text from Tavily.
        claimed_sector: The 'Sector' extracted from the PDF (Module 1).
    """
    print(f"   > [Module 4] Activity Analysis...")

    # 1. Fallback Strategy: If no web results, use Document Sector
    if not snippets:
        print("     [Warning] No web snippets found.")
        if claimed_sector:
            print(f"     [Fallback] Using PDF Sector: '{claimed_sector}'")
            return {
                "consensus": claimed_sector,
                "source": "Document Extraction (Web Failed)",
                "consistent": True
            }
        else:
            return {"consensus": "Unknown", "consistent": False}

    # 2. Get Web Consensus
    extracted = local_llm_batch(snippets)
    
    # Filter empty results
    valid_activities = [x.lower().strip() for x in extracted if x and x.strip()]
    
    consensus = "Unknown"
    consistent = False
    
    if valid_activities:
        counter = Counter(valid_activities)
        top_activity, count = counter.most_common(1)[0]
        consensus = top_activity
        # It's consistent if >50% of snippets agree, or we only have 1 good snippet
        consistent = (count >= len(valid_activities) / 2)
    
    print(f"     [Web Analysis] Consensus: '{consensus}' (based on {len(valid_activities)} valid snippets)")

    # 3. Cross-Reference with PDF Sector (The Robust Part)
    final_sector = consensus
    
    if claimed_sector:
        # If Web says "Unknown" but PDF says "Real Estate", trust PDF
        if consensus == "Unknown":
            final_sector = claimed_sector
            print(f"     [Resolution] Web failed, trusting PDF Sector: {final_sector}")
        
        # If they disagree, we usually trust the Web for *current* activity, 
        # or the PDF for *legal* activity. For now, we list both.
        elif claimed_sector.lower() not in consensus:
            # Note conflict but keep Web consensus as it's likely more descriptive
            print(f"     [Note] Web says '{consensus}', PDF says '{claimed_sector}'")
    
    return {
        "consensus": final_sector,
        "claimed_sector_pdf": claimed_sector,
        "web_consensus": consensus,
        "consistent": consistent
    }

# Expose as 'run'
run = run_analysis