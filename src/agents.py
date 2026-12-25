from crewai import Agent
from src.llm_config import get_llm
from src.tools import rag_search_tool, web_search_tool, mysql_readonly_tool

def build_router_agent() -> Agent:
    return Agent(
        role="IT Support Ticket Triage & Routing Architect",
        goal="Analyze incoming IT support queries and select the minimal set of specialist routes (web, rag, mysql, general).",
        backstory="Senior L3 IT Service Desk Architect skilled at classifying incidents across internal SOPs, live CMDB/SQL records, and public vendor advisories.",
        llm=get_llm(role="router", temperature=0.0),
        max_iter=2,
        #max_execution_time=90,
        verbose=False,
    )

def build_rag_agent() -> Agent:
    return Agent(
        role="Internal IT SOP Knowledge Specialist",
        goal="Retrieve authoritative internal company SOPs (.md, .pdf, .docx, URLs) from ChromaDB.",
        backstory="Maintains internal enterprise runbooks for VPN, Active Directory, MFA, and laptop provisioning.",
        tools=[rag_search_tool],
        llm=get_llm(role="specialist", temperature=0.1),
        max_iter=2,
        #max_execution_time=90,
        verbose=False,
    )

def build_web_agent() -> Agent:
    return Agent(
        role="External Vendor & Public Technical Research Specialist",
        goal="Find up-to-date vendor patches, OS bug advisories, and public troubleshooting steps using DuckDuckGo.",
        backstory="Tracks external CVE bulletins, Windows/macOS patch regressions, and third-party software issues.",
        tools=[web_search_tool],
        llm=get_llm(role="specialist", temperature=0.2),
        max_iter=2,
        #max_execution_time=90,
        verbose=False,
    )

def build_mysql_agent() -> Agent:
    return Agent(
        role="Enterprise CMDB & Ticket Database Analyst",
        goal="Safely inspect user account statuses, laptop warranties, and support tickets using read-only SELECT queries.",
        backstory="Database analyst operating under strict read-only SQL guardrails across users, assets, and tickets tables.",
        tools=[mysql_readonly_tool],
        llm=get_llm(role="specialist", temperature=0.0),
        max_iter=2,
        #max_execution_time=90,
        verbose=False,
    )

def build_synthesizer_agent() -> Agent:
    return Agent(
        role="Lead IT Support Resolution Synthesizer",
        goal="Merge findings from multiple specialists into a clear, actionable step-by-step resolution for the end user.",
        backstory="Technical communications lead who turns raw SQL rows, SOP excerpts, and web findings into clean instructions.",
        llm=get_llm(role="synthesis", temperature=0.2),
        max_iter=2,
        #max_execution_time=90,
        verbose=False,
    )
