from typing import List, Literal
from pydantic import BaseModel, Field

RouteType = Literal["web", "rag", "mysql", "general"]

class RoutingDecision(BaseModel):
    routes: List[RouteType] = Field(default_factory=lambda: ["general"])
    reasoning: str = Field(default="")
    extracted_entities: List[str] = Field(default_factory=list)
    requires_synthesis: bool = Field(default=False)

class SupportFlowState(BaseModel):
    user_prompt: str = ""
    session_id: str = "default-session"
    llm_provider: str = "mock"
    decision: RoutingDecision = Field(default_factory=RoutingDecision)
    agent_outputs: dict = Field(default_factory=dict)
    rag_fallback_triggered: bool = False
    final_response: str = ""
    execution_logs: List[str] = Field(default_factory=list)
