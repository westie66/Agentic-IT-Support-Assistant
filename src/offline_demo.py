import asyncio
import os
os.environ.setdefault("LLM_PROVIDER", "mock")

from src.flow import run_support_ticket

async def main():
    sample_tickets = [
        "User USR-1001 cannot connect to VPN and is seeing Error 789. Check their account status and SOP steps.",
        "How do I fix Ubuntu 24.04 kernel panic after latest Nvidia driver update?",
    ]
    for idx, ticket in enumerate(sample_tickets, 1):
        print("=" * 72)
        print(f"DEMO TICKET #{idx}: {ticket}")
        state = await run_support_ticket(ticket)
        print(f"Routes Executed      : {state.decision.routes}")
        print(f"RAG->Web Fallback    : {state.rag_fallback_triggered}")
        print("-" * 72)
        print(state.final_response)
        print()

if __name__ == "__main__":
    asyncio.run(main())
