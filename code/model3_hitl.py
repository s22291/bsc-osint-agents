import os
import json
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from state import AgentState
from nodes import ingest_docs_node, sanction_check_node, research_node, writer_node, manager_node, human_review_node

load_dotenv()

workflow = StateGraph(AgentState)
workflow.add_node("extractor", ingest_docs_node)
workflow.add_node("sanctions", sanction_check_node)
workflow.add_node("industry", research_node)
workflow.add_node("writer", writer_node)
workflow.add_node("manager", manager_node)
workflow.add_node("final_signoff", human_review_node)

workflow.add_edge(START, "extractor")
workflow.add_edge("extractor", "sanctions")
workflow.add_edge("sanctions", "industry")
workflow.add_edge("industry", "writer")
workflow.add_edge("writer", "manager")

def router_logic(state):
    feedback = state.get("manager_feedback", "")
    return "human" if "APPROVE" in feedback else "retry"

workflow.add_conditional_edges("manager", router_logic, {"human": "final_signoff", "retry": "writer"})
workflow.add_edge("final_signoff", END)
app = workflow.compile()

if __name__ == "__main__":
    MODE = "simulation"
    current_dir = os.path.dirname(os.path.abspath(__file__))

    if MODE == "simulation":
        print("--- RUNNING MODEL 3: 50-CASE BENCHMARK (HITL) ---")
        json_path = os.path.join(current_dir, "data", "docs", "all_50_cases.json")
        with open(json_path, "r", encoding="utf-8") as f:
            all_cases = json.load(f)

        results = []
        for case in all_cases:
            print(f"\n🚀 Case {case['case_metadata']['id']} | {case['case_metadata']['category']}")
            initial_input = {"is_simulation": True, "simulation_case_data": case, "revision_number": 1}
            
            # Use stream to show progress because it's interactive
            final_decision = "PENDING"
            for event in app.stream(initial_input):
                for key, value in event.items():
                    if key == "final_signoff":
                        final_decision = value.get("decision")

            results.append({
                "id": case["case_metadata"]["id"],
                "category": case["case_metadata"]["category"],
                "ground_truth": case["case_metadata"]["ground_truth"],
                "model_decision": final_decision
            })
            
        with open("out/model3_results.json", "w") as f:
            json.dump(results, f, indent=4)