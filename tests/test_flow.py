import os
import pytest
from docx import Document as DocxDocument

os.environ["LLM_PROVIDER"] = "mock"

from src.ingest_docs import ingest_sops
from src.db_interface import validate_read_only_sql, execute_safe_select
from src.flow import run_support_ticket

@pytest.fixture(scope="session", autouse=True)
def setup_chroma():
    docx_path = os.path.join("docs", "_test_docker_sop.docx")
    doc = DocxDocument()
    doc.add_heading("SOP-104: Docker Desktop WSL2 Memory Tuning", level=1)
    doc.add_paragraph("To limit WSL2 memory usage on Windows laptops, configure .wslconfig with memory=6GB.")
    doc.save(docx_path)
    try:
        ingest_sops()
        yield
    finally:
        if os.path.exists(docx_path):
            os.remove(docx_path)

def test_sql_guardrail_blocks_destructive_queries():
    with pytest.raises(ValueError, match="SECURITY BLOCK"):
        validate_read_only_sql("DROP TABLE users;")

    with pytest.raises(ValueError, match="SECURITY BLOCK"):
        validate_read_only_sql("UPDATE users SET account_status='ACTIVE' WHERE user_id='USR-1001'")

    rows = execute_safe_select("SELECT user_id, account_status FROM users WHERE user_id='USR-1001'")
    assert len(rows) == 1
    assert rows[0]["account_status"] == "LOCKED"

@pytest.mark.asyncio
async def test_rag_match_on_internal_vpn_sop():
    state = await run_support_ticket("How do we fix corporate VPN Error 789?")
    assert "rag" in state.decision.routes
    assert state.rag_fallback_triggered is False
    assert "IKEEXT" in state.final_response

@pytest.mark.asyncio
async def test_rag_match_on_docx_sop():
    state = await run_support_ticket("How do I limit Docker Desktop WSL2 memory usage using wslconfig SOP?")
    assert "rag" in state.decision.routes
    assert "6GB" in state.final_response

@pytest.mark.asyncio
async def test_rag_to_web_fallback_when_similarity_below_threshold():
    state = await run_support_ticket("How do I fix Ubuntu 24.04 kernel panic on a brand new gaming laptop?")
    assert "rag" in state.decision.routes
    assert "web" in state.decision.routes
    assert state.rag_fallback_triggered is True

@pytest.mark.asyncio
async def test_multiroute_mysql_and_rag():
    state = await run_support_ticket("User USR-1001 has VPN Error 789. Check account status and SOP steps.")
    assert "mysql" in state.decision.routes
    assert "rag" in state.decision.routes
    assert "Alice Tan" in state.final_response
    assert "LOCKED" in state.final_response
