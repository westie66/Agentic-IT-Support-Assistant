# Multi-Agent IT Support System (`v5`)

Enterprise **Multi-Agent IT Support \& Troubleshooting System** built with **CrewAI Flows**, **Multi-Format ChromaDB RAG (`.md`, `.pdf`, `.docx`, and `docs/urls.txt`)**, **Read-Only MySQL Guardrails**, **Streamlit (with ChromaDB Chunk Inspector)**, and **Triple-Mode LLM Execution** (`mock`, `ollama`, `groq`).

## Adding Documents to RAG

1. Place `.md`, `.pdf`, or `.docx` files inside `docs/`.
2. Add internal wiki or vendor documentation URLs (one per line) to `docs/urls.txt`.
3. Run `python -m src.ingest\\\_docs` (or trigger **Tasks: Run Task -> Ingest SOPs into ChromaDB** in VS Code).
4. Inspect indexed chunks directly inside the Streamlit UI under **ChromaDB RAG Chunk Inspector**.



\## Repository map



```text

.

|-- .github/                 review checklist for changes

|-- application.py            desktop launcher

|-- test\_application.py       launcher lifecycle tests

|-- docker-compose.yml        MySQL and phpMyAdmin

|-- Assignment/               guide, student kit and local PDF overrides

|-- docs/

|   |-- design/               report, diagrams, decisions and presentation

|   |-- requirements.tsv      editable source for the Q3.1 matrix

|   `-- TRACEABILITY.md       generated code and test links

|-- src/

|   |-- agents/               routing, specialist adapters, ingestion and critique

|   |-- api/                  webhook, staff routes and export schema

|   |-- chatbot/              learner, UAT and staff interfaces

|   |-- services/             transactions, policy, OCR, audit and reporting

|   `-- sql/                  workbook, setup and Docker helpers

|-- runner/                   scenario CLI, workbooks and traceability tools

|-- openspec/                 earlier planning material

|-- archive/                  disabled examples and optional S01 regression

`-- ITI122 Architecture and Work Plan.pptx

```

