import os
import json
import pymupdf # type: ignore
from docling.document_converter import DocumentConverter # type: ignore
from ollama import Client # type: ignore
from typing import List, Dict, Any

# -------------------------
# CONFIG & INIT
# -------------------------
try:
    converter = DocumentConverter()
    client = Client(host="http://localhost:11434")
    # Qwen 2.5 is excellent, but we need to prompt it strictly
    MODEL_NAME = "qwen2.5:7b-instruct-q4_K_M"
except Exception as e:
    print(f"WARNING: Init failed (Ollama/Docling might be missing): {e}")
    converter = None
    client = None

# -------------------------
# HELPER FUNCTIONS
# -------------------------

def extract_layout_aware(pdf_path):
    """
    Attempt 2: Sorts text blocks spatially (Top->Bottom, Left->Right).
    Good for: Multi-column documents.
    """
    try:
        doc = pymupdf.open(pdf_path)
        full_text = []
        for page in doc:
            blocks = page.get_text("blocks")
            # Sort by vertical position (y), then horizontal (x)
            sorted_blocks = sorted(blocks, key=lambda b: (b[1], b[0]))
            text = "\n".join([b[4].strip() for b in sorted_blocks if b[4].strip()])
            full_text.append(text)
        return "\n\n".join(full_text)
    except Exception:
        return ""

def extract_raw_stream(pdf_path):
    """
    Attempt 3: Reads text exactly as it appears in the byte stream.
    Good for: Vertical Forms (Header on line 1, Value on line 2).
    """
    try:
        doc = pymupdf.open(pdf_path)
        full_text = []
        for page in doc:
            # "text" mode preserves simple newlines better than blocks
            full_text.append(page.get_text("text"))
        return "\n".join(full_text)
    except Exception:
        return ""
    
def clean_json_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitizes the LLM output to remove hallucinations and bad data types.
    """
    if not isinstance(data, dict):
        return {}

    # 1. Clean Top-Level Fields
    for key, val in data.items():
        if isinstance(val, str):
            # Check for bad strings
            clean_val = val.strip()
            if clean_val.lower() in ["null", "none", "unknown", "n/a", "blank", ""]:
                data[key] = None
    
    # 2. Clean Directors/Shareholders Lists
    # We remove entries where the NAME is missing or looks fake
    for key in ["directors", "shareholders"]:
        raw_list = data.get(key, [])
        clean_list = []
        if isinstance(raw_list, list):
            for item in raw_list:
                # Must be a dict
                if not isinstance(item, dict): continue
                
                # Must have a name
                name = item.get("name")
                if not name or not isinstance(name, str): continue
                
                # Name must NOT be generic
                name_lower = name.lower()
                if name_lower in ["director", "shareholder", "name here", "actual name", "unknown", "null"]:
                    continue
                
                # If we survived, keep it
                clean_list.append(item)
        
        data[key] = clean_list

    return data

def ask_llm(text_content, extraction_type="Generic"):
    """
    Sends text to LLM and automatically removes empty/invalid entries before returning.
    """
    if not text_content or not client:
        return {}
        
    prompt = f"""
    You are a Data Extraction Expert. 
    Analyze the text below. It comes from a document using strategy: {extraction_type}.
    
    CRITICAL INSTRUCTIONS:
    1. **REAL DATA ONLY**: 
       - Do NOT return placeholders like "Name Here", "Unknown", or "John Doe". 
       - If a value is missing, return null.
       
    2. **IGNORE OFFICIALS**: 
       - Do NOT extract Judges, Notaries, Ministers, or Clerks as Shareholders/Directors.
       
    3. **SYNONYM MAPPING**:
       - "Sector" = "Industry", "Nature of Business", "Activity".
       - "Shareholders" = "Owners", "Capital", "Subscribers".

    REQUIRED JSON STRUCTURE:
    {{
      "company_name": null, 
      "sector": null, 
      "country": null,            
      "registration_number": null,
      "tax_id": null,
      "incorporation_date": null,
      "state_of_incorporation": null,
      "registered_agent": null,
      "registered_agent_address": null,
      "principal_address": null,
      "directors": [ {{ "name": "Actual Name", "title": "Director" }} ],
      "shareholders": [ {{ "name": "Actual Name", "percentage": "100%" }} ],
      "signatories": [],
      "contact_emails": []
    }}
    
    DOCUMENT TEXT:
    {text_content[:15000]}
    """

    try:
        resp = client.chat(model=MODEL_NAME, messages=[{"role": "user", "content": prompt}])
        content = resp["message"]["content"]
        
        # 1. Clean String
        cleaned = content.strip()
        if "```json" in cleaned:
            cleaned = cleaned.split("```json")[1].split("```")[0]
        elif "```" in cleaned:
            cleaned = cleaned.split("```")[1].split("```")[0]
        
        data = json.loads(cleaned.strip())

        # 2. SANITIZE DATA (The Fix) ----------------------------
        
        # Remove null items from lists (Fixes: [{"name": null, "title": "Director"}])
        for key in ["directors", "shareholders"]:
            raw_list = data.get(key, [])
            valid_items = []
            if isinstance(raw_list, list):
                for item in raw_list:
                    # Only keep if name exists and is not "null"/"unknown"
                    if item.get("name") and str(item["name"]).lower() not in ["null", "none", "unknown", "name here"]:
                        valid_items.append(item)
            data[key] = valid_items

        # Clean Company Name
        if data.get("company_name") and str(data["company_name"]).lower() in ["null", "none", "unknown"]:
            data["company_name"] = None
            
        # -------------------------------------------------------

        return data

    except Exception as e:
        return {}
    
    
def process_single_pdf(pdf_path: str) -> Dict[str, Any]:
    fname = os.path.basename(pdf_path)
    print(f"   > Processing PDF: {fname}")
    
    # ---------------------------------------------------------
    # STRATEGY 1: Docling (Best for Tables)
    # ---------------------------------------------------------
    json_data = {}
    try:
        if converter:
            result = converter.convert(pdf_path)
            doc = result.document
            markdown = doc.export_to_markdown() if hasattr(doc, "export_to_markdown") else str(doc)
            if markdown:
                json_data = ask_llm(markdown, "Markdown Table")
    except Exception:
        pass

    # Check 1: Did Docling work?
    if json_data and json_data.get("company_name"):
        return json_data

    # ---------------------------------------------------------
    # STRATEGY 2: PyMuPDF Layout (Best for Columns)
    # ---------------------------------------------------------
    print("     [Retry] Strategy 1 failed. Trying Layout Analysis...")
    layout_text = extract_layout_aware(pdf_path)
    if layout_text:
        json_data = ask_llm(layout_text, "Spatial Layout")
    
    # Check 2: Did Layout work?
    if json_data and json_data.get("company_name"):
        print("     [Success] Extracted via Layout Analysis.")
        return json_data

    # ---------------------------------------------------------
    # STRATEGY 3: PyMuPDF Raw Stream (Best for Vertical Forms)
    # ---------------------------------------------------------
    print("     [Retry] Strategy 2 failed. Trying Raw Stream (Vertical Mode)...")
    raw_text = extract_raw_stream(pdf_path)
    if raw_text:
        json_data = ask_llm(raw_text, "Raw Stream")
        
    if json_data and json_data.get("company_name"):
        print("     [Success] Extracted via Raw Stream.")
        return json_data

    print("     [Failure] All 3 strategies failed to extract meaningful data.")
    return {}

# -------------------------
# ENTRY POINT
# -------------------------

def run_extraction(pdf_paths: List[str]) -> List[Dict]:
    results = []
    
    if isinstance(pdf_paths, str):
        pdf_paths = [pdf_paths]
        
    for path in pdf_paths:
        if os.path.exists(path):
            data = process_single_pdf(path)
            # Filter out empty results
            if data and any(v is not None for v in data.values()):
                data['source_file'] = os.path.basename(path)
                results.append(data)
            else:
                print(f"❌ [FAILURE] Could not extract JSON from: {os.path.basename(path)}")
        else:
            print(f"❌ [Error] File not found: {path}")
            
    return results