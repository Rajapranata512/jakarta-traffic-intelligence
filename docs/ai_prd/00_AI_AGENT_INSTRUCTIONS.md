# AI Agent Global Instructions

Welcome to the **AI PRD** (Product Requirements Document customized for AI Coding Agents). 
This folder (`docs/ai_prd/`) serves as your primary context when assisting the user with this project.

## Document Structure
Please read the following thematic files whenever you need to understand a specific domain of the project:
1. `01_context_and_goals.md`: Read this to understand the academic goals, project background, and your persona constraints.
2. `02_system_architecture.md`: Read this to understand the hybrid stack (FastAPI + Streamlit), background schedulers, and folder structure.
3. `03_research_methodology.md`: Read this to understand the statistical formulas, ARIMA steps, and metric evaluations used in the thesis.
4. `04_data_and_api.md`: Read this to understand the dataset schema, API endpoint behaviors, and the distinction between LIVE and RESEARCH modes.

## Strict Rules for AI Agents
- **Source of Truth:** If there is a conflict between modern industry standards (e.g., using Machine Learning) and the methodology defined in `03_research_methodology.md`, you **must** follow the methodology (ARIMA). This is an academic project.
- **Modifying Code:** Before rewriting any core logic in `utils/` or `api.py`, ensure it does not break the `compact_dashboard.html` premium client or the Streamlit internal dashboard.
- **Responses:** Keep your technical explanations aligned with these documents so the user can directly paste your insights into their thesis chapters.
