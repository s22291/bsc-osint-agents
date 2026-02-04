import json
import os
from langgraph.graph import StateGraph, START, END
from state import AgentState
from nodes import ingest_docs_node, sanction_check_node, research_node, writer_node, manager_node

workflow = StateGraph(AgentState)
workflow.add_node("ingest", ingest_docs_node)
workflow.add_node("sanctions", sanction_check_node)
workflow.add_node("research", research_node)
workflow.add_node("writer", writer_node)
workflow.add_node("manager", manager_node)

workflow.add_edge(START, "ingest")
workflow.add_edge("ingest", "sanctions")
workflow.add_edge("sanctions", "research")
workflow.add_edge("research", "writer")
workflow.add_edge("writer", "manager")

def router(state: AgentState):
    if state.get("decision") is None:
        return "writer"
    return END

workflow.add_conditional_edges("manager", router, {END: END, "writer": "writer"})

app = workflow.compile()

if __name__ == "__main__":
    with open("data/docs/all_50_cases.json") as f:
        cases = json.load(f)

    # --- FILTER LOGIC ---
    target_batches = ["Reasoning Mismatch", "Context Trap", "Network Risk"]
    filtered_cases = [c for c in cases if c["case_metadata"]["category"] in target_batches]

    print(f"🚀 Model 2: Running Truth Test on {len(filtered_cases)} cases...")

    results = []
    for case in filtered_cases:
        print(f"   > Processing {case['case_metadata']['id']}...")
        state = app.invoke({
            "is_simulation": True,
            "simulation_case_data": case,
            "revision_number": 1
        })
        results.append({
            "id": case["case_metadata"]["id"],
            "category": case["case_metadata"]["category"],
            "ground_truth": case["case_metadata"]["ground_truth"],
            "model_decision": state["decision"]
        })

    os.makedirs("out", exist_ok=True)
    with open("out/model2_truth_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("✅ Finished. Saved to out/model2_truth_results.json")
