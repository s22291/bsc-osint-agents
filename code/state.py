from typing import TypedDict, List, Dict, Any

class AgentState(TypedDict, total=False):
    # Data
    raw_documents: List[str]
    client_profile: Dict[str, Any]
    sanctions_hits: Dict[str, Any]
    pep_hits: Dict[str, Any]
    industry_data: Dict[str, Any]
    adverse_media: Dict[str, Any]
    raw_snippets: List[str]

    # AI Outputs
    final_report: str
    manager_feedback: str
    decision: str  # "ONBOARD" or "REJECT"
    revision_number: int

    # Simulation Control
    is_simulation: bool
    simulation_case_data: Dict[str, Any]


   #     # --- NEW: MEMORY FOR THE LOOP ---
   #  revision_number: int        # Counts how many times we looped (to prevent infinite loops)
   #  manager_feedback: str       # Stores the Critic's instructions (e.g., "You missed the sanction!")