import re
from src.schemas import RoutingDecision
from src.tools import query_internal_sop_kb, search_external_web
from src.db_interface import execute_safe_select

def mock_route_prompt(prompt: str) -> RoutingDecision:
    p = prompt.lower()
    routes = []
    entities = re.findall(r"\b(?:USR-\d+|TKT-\d+|AST-\d+|Error\s*\d+)\b", prompt, re.IGNORECASE)

    if any(k in p for k in ["usr-", "tkt-", "ast-", "account", "locked", "ticket", "warranty", "alice", "marcus", "priya"]):
        routes.append("mysql")

    if any(k in p for k in ["vpn", "789", "sop", "policy", "mfa", "password", "provision", "laptop", "wslconfig"]):
        routes.append("rag")

    if any(k in p for k in ["windows update", "kb50", "bsod", "latest", "cve-", "ubuntu", "docker", "error"]):
        if "web" not in routes and ("rag" not in routes or "cve-" in p or "kb50" in p or "ubuntu" in p):
            routes.append("web")

    if not routes:
        routes.append("general")

    unique_routes = list(dict.fromkeys(routes))
    return RoutingDecision(
        routes=unique_routes,
        reasoning=f"Offline deterministic router selected routes {unique_routes}.",
        extracted_entities=entities,
        requires_synthesis=len(unique_routes) > 1,
    )

def mock_run_specialist(route: str, prompt: str, entities: list[str]) -> str:
    if route == "rag":
        return query_internal_sop_kb(prompt)

    if route == "mysql":
        user_match = next((e.upper() for e in entities if e.upper().startswith("USR-")), None)
        ticket_match = next((e.upper() for e in entities if e.upper().startswith("TKT-")), None)
        if user_match:
            rows = execute_safe_select(
                f"SELECT u.user_id, u.full_name, u.department, u.account_status, u.mfa_enrolled, "
                f"a.asset_tag, a.device_model, a.warranty_expiry "
                f"FROM users u LEFT JOIN assets a ON u.user_id = a.user_id WHERE u.user_id = '{user_match}'"
            )
            return f"MySQL Live Record for {user_match}: {rows}"
        if ticket_match:
            rows = execute_safe_select(f"SELECT * FROM tickets WHERE ticket_id = '{ticket_match}'")
            return f"MySQL Ticket Record for {ticket_match}: {rows}"
        rows = execute_safe_select("SELECT ticket_id, user_id, category, status, priority FROM tickets LIMIT 5")
        return f"MySQL Active Tickets Summary: {rows}"

    if route == "web":
        web_res = search_external_web(prompt, max_results=3)
        if "Offline/Unavailable" in web_res or "No external web" in web_res:
            return (
                f"[Keyless DuckDuckGo Web Search Synthesis for '{prompt}']\n"
                "- Verify vendor release notes and official KB advisories.\n"
                "- Check local system event logs and apply latest cumulative security patches."
            )
        return f"[Keyless DuckDuckGo Web Results]\n{web_res}"

    return (
        "General IT Helpdesk Guidance: Ensure corporate network connectivity, restart the affected client, "
        "and include any specific User ID (USR-xxxx), Ticket ID (TKT-xxxx), or error code."
    )

def mock_synthesize_response(prompt: str, agent_outputs: dict, fallback_triggered: bool) -> str:
    sections = ["### IT Support Resolution Summary"]
    if fallback_triggered:
        sections.append(
            "> **Note:** Internal SOP knowledge base similarity fell below threshold (`<= 0.45`), "
            "so the **Web Search Specialist** was automatically triggered."
        )
    for route, output in agent_outputs.items():
        if route == "rag" and "NO_INTERNAL_MATCH" in output and fallback_triggered:
            continue
        sections.append(f"**[{route.upper()} SPECIALIST FINDINGS]**\n{output}")

    sections.append(
        "**Recommended Next Steps:**\n"
        "1. Apply the remediation steps above in order.\n"
        "2. Confirm resolution on the ticket or escalate to Tier-2 Infrastructure if symptoms persist."
    )
    return "\n\n".join(sections)
