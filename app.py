import os
import asyncio
import streamlit as st
import chromadb
from dotenv import load_dotenv
from src.flow import run_support_ticket
from src.llm_config import is_ollama_available

load_dotenv()

st.set_page_config(page_title="Enterprise IT Support Multi-Agent System", page_icon="🛠️", layout="wide")

st.title("🛠️ Enterprise Multi-Agent IT Support System")
st.caption("CrewAI Flows • Multi-Format ChromaDB RAG (.md, .pdf, .docx, URLs) • Read-Only MySQL • Triple-Mode LLM")

with st.sidebar:
    st.header("⚙️ Execution Backend")
    provider = st.selectbox(
        "LLM Execution Backend",
        options=["mock", "ollama", "groq"],
        index=["mock", "ollama", "groq"].index(os.getenv("LLM_PROVIDER", "mock")),
        help="mock = zero-API offline engine; ollama = local LLM; groq = Groq free tier + Ollama failover",
    )
    os.environ["LLM_PROVIDER"] = provider

    ollama_online = is_ollama_available()
    st.metric("Local Ollama Status", "Online (11434)" if ollama_online else "Not Detected")
    st.info("Web Search uses **keyless DuckDuckGo** by default (no API key needed).")

    st.divider()
    st.subheader("📋 Sample Test Prompts")
    sample_choice = st.radio(
        "Load a preset scenario:",
        [
            "Custom Prompt",
            "Multi-Route (MySQL + SOP RAG): USR-1001 VPN Error 789 & Account Lockout",
            "RAG -> Web Fallback: Ubuntu 24.04 Wayland screen flickering fix",
            "MySQL Warranty Check: Check laptop warranty for USR-1002 and TKT-9002",
        ],
    )

preset_map = {
    "Multi-Route (MySQL + SOP RAG): USR-1001 VPN Error 789 & Account Lockout": (
        "User USR-1001 cannot connect to VPN and is getting Error 789. Check their AD account status and give the internal SOP fix."
    ),
    "RAG -> Web Fallback: Ubuntu 24.04 Wayland screen flickering fix": (
        "How do I fix Ubuntu 24.04 Wayland screen flickering on external monitors?"
    ),
    "MySQL Warranty Check: Check laptop warranty for USR-1002 and TKT-9002": (
        "Check the laptop warranty status for USR-1002 and summarize ticket TKT-9002."
    ),
}

default_text = preset_map.get(sample_choice, "")
prompt = st.text_area("Enter IT Support Ticket / Query:", value=default_text, height=100)

if st.button("🚀 Run Multi-Agent Diagnosis", type="primary") and prompt.strip():
    with st.spinner("Triaging ticket and dispatching specialist agents..."):
        st.session_state["last_state"] = asyncio.run(run_support_ticket(prompt.strip()))

if "last_state" in st.session_state:
    state = st.session_state["last_state"]
    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader("✅ Resolution Output")
        st.markdown(state.final_response)
    with col2:
        st.subheader("📊 Execution Telemetry")
        st.json(
            {
                "llm_provider": state.llm_provider,
                "selected_routes": state.decision.routes,
                "extracted_entities": state.decision.extracted_entities,
                "rag_to_web_fallback_triggered": state.rag_fallback_triggered,
                "requires_synthesis": state.decision.requires_synthesis,
            }
        )
        with st.expander("🔍 Agent Trace Logs", expanded=True):
            for line in state.execution_logs:
                st.code(line, language="text")

st.divider()
with st.expander("📚 ChromaDB RAG Chunk Inspector (View Indexed .md, .pdf, .docx & URLs)", expanded=False):
    persist_dir = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    collection_name = os.getenv("CHROMA_COLLECTION_NAME", "it_support_sops")
    if not os.path.exists(persist_dir):
        st.warning("ChromaDB directory not found yet. Run `python -m src.ingest_docs` first.")
    else:
        try:
            client = chromadb.PersistentClient(path=persist_dir)
            col = client.get_collection(collection_name)
            total_chunks = col.count()
            st.write(f"**Collection:** `{collection_name}` | **Total Indexed Chunks:** `{total_chunks}`")
            filter_type = st.selectbox("Filter by Source Type:", ["ALL", "md", "pdf", "docx", "url"])
            where_clause = None if filter_type == "ALL" else {"source_type": filter_type}
            records = col.get(where=where_clause, limit=50, include=["documents", "metadatas"])
            if not records["ids"]:
                st.info("No chunks found for the selected filter.")
            else:
                for cid, meta, doc_text in zip(records["ids"], records["metadatas"], records["documents"]):
                    st.markdown(
                        f"**ID:** `{cid}` | **Source:** `{meta.get('source')}` "
                        f"| **Type:** `{meta.get('source_type', 'md')}` | **Chunk:** `{meta.get('chunk')}`"
                    )
                    st.code(doc_text[:600] + ("..." if len(doc_text) > 600 else ""), language="text")
        except Exception as exc:
            st.error(f"Unable to read ChromaDB collection: {exc}")
