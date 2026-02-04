Supervisor-Agent Architectures for Contextual Disambiguation in OSINT Risk Screening

This repository contains the source code, experimental framework, and benchmarking data developed for the Bachelor's Thesis: "Multi-Agent AI Systems for Adverse Media Detection in Open-Source
Compliance Workflows".

🎯 Overview

Traditional automated screening systems often suffer from "Rigidity Bias," leading to high false-positive rates in common-name scenarios. This project implements a stateful Multi-Agent System (MAS) using LangGraph to move beyond keyword matching toward Contextual Evidence Synthesis.

The core innovation is an Actor-Critic (Writer-Manager) loop that allows the system to autonomously identify hidden network risks and resolve identity collisions (e.g., distinguishing between individuals with the same name based on biographical OSINT data).
🏗️ System Architecture

The pipeline is orchestrated as a stateful graph where each node represents a specific functional or reasoning role:

    Linear Baseline (Model 1): A standard sequential pipeline (Ingestion → Sanctions → OSINT → Reporting).

    Supervisor Agent (Model 2): An iterative loop where a "Compliance Manager" node critiques the "Junior Analyst" report, forcing revisions if reasoning gaps are detected.

    Human-in-the-Loop (Model 3): An augmented framework where the final agentic recommendation is audited by a human professional for contextual finality.

📊 The Adversarial Benchmark

To evaluate the models, an Adversarial Synthetic Dataset of 50 complex cases was developed. This dataset is included in /data/all_50_cases.json and serves as a standardized "Test Bench" to ensure reproducibility without requiring live access to private banking documents or costly OSINT APIs.
Logic Batches:

    Identity Collision: Testing disambiguation of common names (e.g., "Mike Wang").

    Network Risk: Identifying hidden links to sanctioned parent companies (e.g., VTB Bank).

    Semantic Mismatch: Detecting contradictions between claimed sectors and web activity.

🚀 Installation & Usage
Prerequisites

    Python 3.11+

    uv (High-performance Python package manager)

    OpenAI API Key (for reasoning nodes)

    Ollama (for local extraction via Qwen 2.5)

Setup

This project uses uv for dependency management and reproducibility.
code Bash

# 1. Clone the repository
git clone [YOUR_REPO_URL]
cd kyc-agent-thesis

# 2. Sync dependencies
uv sync

# 3. Configure environment
# Create a .env file and add your keys:
# OPENAI_API_KEY=your_key_here

Running the Benchmark

The system is configured in Simulation Mode by default. It will ingest cases from the JSON dataset and simulate the OSINT/Sanctions responses to test the Agent's reasoning logic.
code Bash

# Run the Supervisor Agent Benchmark (Model 2)
uv run python model2.py

📈 Key Findings

    Intelligence Gain: The iterative Supervisor model (M2) successfully identified 90% of hidden network risks that were missed by the linear baseline.

    The Paranoia Trap: Autonomous models showed a tendency toward "Structural Conservatism," prioritizing safety-rules over context in 100% of identity collision cases.

    HITL Necessity: Model 3 (Human-in-the-Loop) achieved 98% accuracy and a 1.00 Recall score, proving that human oversight is a technical requirement for resolving OSINT ambiguities.

⚖️ Disclaimer

This repository is a research artifact. The /modules folder contains deterministic logic intended for live API integration (Tavily, Google, OpenSanctions), but these are bypassed during the benchmarking phase to allow for local evaluation using the synthetic dataset.