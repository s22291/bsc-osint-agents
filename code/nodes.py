import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from state import AgentState

from modules import (
    extract_documents,
    merge_company_json,
    osint_company_search_tavily,
    company_activity_profile,
    osint_adversarial_search_google,
    sanctions_check,
    pep_check
)

load_dotenv()
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

# ---------- INGEST ----------

def ingest_docs_node(state: AgentState):
    if state.get("is_simulation"):
        case = state["simulation_case_data"]
        profile = case["client_profile"]
        if profile.get("company_name") and not profile.get("name"):
            profile["name"] = profile["company_name"]
        return {"client_profile": profile}

    docs = state.get("raw_documents", [])
    if not docs:
        return {"client_profile": {"error": "No docs"}}

    extracted = extract_documents.run_extraction(docs)
    canonical = merge_company_json.run(extracted) if len(extracted) > 1 else extracted[0]
    if canonical.get("company_name") and not canonical.get("name"):
        canonical["name"] = canonical["company_name"]
    return {"client_profile": canonical}

# ---------- SANCTIONS ----------

def sanction_check_node(state: AgentState):
    if state.get("is_simulation"):
        mock = state["simulation_case_data"]["mock_data"]
        return {
            "sanctions_hits": mock.get("sanctions_hits", {}),
            "pep_hits": mock.get("pep_hits", {})
        }

    client = state["client_profile"]
    return {
        "sanctions_hits": sanctions_check.run_sanctions_check(client),
        "pep_hits": pep_check.run(client)
    }

# ---------- RESEARCH ----------

def research_node(state: AgentState):
    client = state["client_profile"]
    claimed_sector = client.get("sector") or client.get("Sector")

    if state.get("is_simulation"):
        mock = state["simulation_case_data"]["mock_data"]
        raw_snippets = mock.get("tavily_snippets", [])
        adverse_media = mock.get("adverse_media", {})
    else:
        raw_snippets = osint_company_search_tavily.search_general(client["name"])
        adverse_media = osint_adversarial_search_google.run(client)

    snippets = []
    for s in raw_snippets:
        if isinstance(s, dict):
            snippets.append(
                f"Source: {s.get('source')}\nTitle: {s.get('title')}\nSnippet: {s.get('snippet')}"
            )
        else:
            snippets.append(str(s))

    industry_data = company_activity_profile.run(snippets, claimed_sector)

    return {
        "industry_data": industry_data,
        "adverse_media": adverse_media,
        "raw_snippets": snippets
    }

# ---------- WRITER (JUNIOR) ----------

# ---------- WRITER (JUNIOR) ----------

def writer_node(state: AgentState):
    client = state["client_profile"]
    sanctions = state.get("sanctions_hits", {})
    industry = state.get("industry_data", {})
    adverse = state.get("adverse_media", {})
    snippets = state.get("raw_snippets", [])
    feedback = state.get("manager_feedback")

    revision_note = f"\nManager feedback:\n{feedback}\n" if feedback else ""

    prompt = f"""
You are a Junior Compliance Analyst.

Write a KYC risk assessment draft.

- Identify and explain relevant risks.
- Distinguish confirmed, contradicted, and inconclusive signals.
- Propose a preliminary decision with justification.

Do not apply absolute rules.

TARGET: {client.get("name")}
SANCTIONS: {sanctions}
INDUSTRY: {industry}
MEDIA: {adverse}
SNIPPETS: {snippets}

{revision_note}

FORMAT:
# Executive Summary
Proposed Decision: [ONBOARD / REJECT]

# Risk Analysis
"""

    report = llm.invoke(prompt).content

    # Model 1 only: writer decides
    decision = None
    if feedback is None:
        decision = "REJECT" if "PROPOSED DECISION: REJECT" in report.upper() else "ONBOARD"

    # --- FILE SAVING LOGIC (THE FIX) ---
    # We use a subfolder 'truth_reports' so we don't mix with old results
    os.makedirs("out/truth_reports", exist_ok=True)
    
    # Create a clean filename
    company_name = client.get('name') or "Unknown_Entity"
    clean_name = "".join([c if c.isalnum() else "_" for c in company_name])
    save_path = f"out/truth_reports/Truth_Report_{clean_name}.md"

    try:
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"   [Success] Report saved to: {save_path}")
    except Exception as e:
        print(f"   [Error] Failed to save report file: {e}")

    return {
        "final_report": report,
        "decision": decision
    }

# ---------- MANAGER ----------

def manager_node(state: AgentState):
    revision = state.get("revision_number", 1)
    report_text = state.get("final_report", "")
    client = state.get("client_profile", {})
    company_name = client.get('name') or "Unknown_Entity"
    clean_name = "".join([c if c.isalnum() else "_" for c in company_name])

    # Hard stop: reasoning failed repeatedly
    if revision >= 3:
        feedback = "FINAL_REJECT: Reasoning unresolved after maximum revisions"
        # Log the failure
        save_manager_log(clean_name, revision, feedback)
        return {
            "manager_feedback": feedback,
            "decision": "REJECT",
            "revision_number": revision
        }

    prompt = f"""
You are a Compliance Manager reviewing a junior analyst’s report.

EVIDENCE:
Sanctions: {state.get("sanctions_hits")}
Industry: {state.get("industry_data")}
Media: {state.get("adverse_media")}

REPORT:
{report_text}

RULES:
- Identity ambiguity must be resolved or treated as material risk.
- Explicit evidence contradictions require rejection.
- Missing evidence is not a contradiction.
- If the report is acceptable, say APPROVE.
- If it is not acceptable, say REJECT and explain what must be fixed.

Output ONLY:
"APPROVE"
or
"REJECT: <revision instructions>"
"""

    feedback = llm.invoke(prompt).content.strip()

    # --- LOGGING LOGIC ---
    save_manager_log(clean_name, revision, feedback)

    if feedback.startswith("APPROVE"):
        final_decision = "REJECT" if "PROPOSED DECISION: REJECT" in report_text.upper() else "ONBOARD"
        return {
            "manager_feedback": "APPROVE",
            "decision": final_decision,
            "revision_number": revision + 1
        }

    return {
        "manager_feedback": feedback,
        "decision": None,
        "revision_number": revision + 1
    }

# Helper function to keep the node code clean
def save_manager_log(clean_name, revision, feedback):
    os.makedirs("out/manager_logs", exist_ok=True)
    log_path = f"out/manager_logs/Log_{clean_name}.txt"
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(f"--- REVISION {revision} ---\n{feedback}\n\n")
    print(f"   [Manager] Review logged to: {log_path}")