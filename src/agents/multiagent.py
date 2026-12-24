# Keep the standalone learner entry point and the public fallback distinct. Re-entering the
# transaction service while resolving a lookup would repeat the turn.

"""Route customer requests to specialists and compose one response."""
from typing import Optional
from datetime import datetime, timedelta, timezone
from uuid import uuid4

if __package__:
    from .rag_agent import focused_reply
    from .agent_runtime import read_request
    from .coordinator_agent import dispatch, plan_route
    from .composer_agent import compose_reply
else:
    from rag_agent import focused_reply
    from agent_runtime import read_request
    from coordinator_agent import dispatch, plan_route
    from composer_agent import compose_reply


def handle_customer_message(message: str, history: Optional[list] = None, *,
                            verified_email=None, send_email=False, phone=None,
                            at=None, event_id=None, evidence=None, store=None):
    """Supply a trusted sender number for persistent, transactional processing."""
    if not __package__:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src.services.conversation import handle, temporary_reply
    from src.services.response_validator import check_draft
    from src.agents.agent_models import DraftReply, FinalResponse
    from src.services import academy_policy as sop
    from src.services.store import default_store
    singapore = timezone(timedelta(hours=8))
    if isinstance(at, str):
        at = datetime.fromisoformat(at)
    request_time = at
    at = at or datetime.now(singapore)
    if at.tzinfo:
        at = at.astimezone(singapore)
    if not phone:
        from src.services import knowledge_manager as manager
        try:
            manager.require_ready()
        except manager.Maintenance:
            return manager.NOTICE, "Knowledge maintenance"
        if evidence is not None:
            raise ValueError("Payment evidence requires an authenticated sender.")
        approved = temporary_reply(message, history, store, at.date())
        result = (approved, "CADC Reply Templates and FAQ") if approved else _route(
            message, history, verified_email, send_email)
        if isinstance(result, FinalResponse):
            return result.reply, result.trace + "\nCritic: " + result.reviews[-1].decision
        reply, trace = result
        decision = check_draft(message, DraftReply(text=reply))
        if decision.decision != "APPROVE":
            reply = sop.DECLINE if decision.decision == "BLOCK" else sop.UNSUPPORTED
        return reply, trace + "\nCritic: " + decision.decision
    if evidence is None and (store is None or store.lookups is None):
        from src.services.message_service import process_message
        result = process_message(message, phone, request_time, store=store or default_store(),
                                 handle=handle_customer_message, mail_folder=None, event_id=event_id)
        return result["reply"], result["trace"]
    return handle(store or default_store(), phone, message, at, event_id or uuid4().hex,
                  lambda text, prior: _route(text, prior, verified_email, send_email), evidence)


# Q3.1 | R8a Coordinator and typed specialist hand-offs
def _route(message, history, verified_email, send_email):
    """Route public enquiries and review composed drafts before returning them."""
    from src.services import academy_policy as sop
    from src.services.store import mask
    message = mask(message)
    if sop.UNSAFE.search(message):
        return sop.DECLINE, "E5 · protected request"
    # The caller supplies chat history. Only the four most recent entries go to the coordinator.
    history = history or []
    focused = focused_reply(message, history[-4:])
    if focused:
        return focused, "**Routed to:**\n- `rag` (local evidence)"
    history_text = "\n".join(f"{m['role']}: {sop.private_prompt(mask(m['content']))}" for m in history[-4:]) \
                   or "(no earlier messages)"

    prompt = sop.private_prompt(message)
    plan     = plan_route(prompt, history_text)      # stage 1: decide
    findings = dispatch(plan, original_request=message, history=history[-4:], verified_email=verified_email,
                        send_email=send_email)
    findings = [f for f in findings if f.specialist in ("database", "rag", "email")
                and not f.note.startswith(("No matching guidance", "Knowledge index missing",
                                               "Class information is currently unavailable"))]
    # A routing plan describes work, not evidence. With no eligible result, request staff help
    # instead of asking for a speculative draft.
    if not findings:
        return sop.UNSUPPORTED, "E3 · no approved evidence"
    # Keep the routing trace separate so a developer can inspect the selected specialists
    # without including internal notes in the customer reply.
    trace = [f"**Intent:** {plan.customer_intent}", "", "**Routed to:**"]
    for f in findings:
        trace.append(f"- `{f.specialist}`")
    from src.agents.critic_agent import compose_checked
    return compose_checked(prompt, findings, compose_reply, "\n".join(trace))


if __name__ == "__main__":
    args = read_request("Multiagent:User", learner=True)
    reply, trace = handle_customer_message(args.request, phone=args.phone, at=args.at,
                                           event_id=args.event_id)
    print("REPLY TO CUSTOMER:", reply, sep="\n")
    print("ROUTING TRACE:", trace, sep="\n")
