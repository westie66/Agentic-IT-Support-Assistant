import asyncio
from crewai import Task, Crew
from crewai.flow.flow import Flow, start, listen
from src.schemas import SupportFlowState, RoutingDecision
from src.llm_config import get_llm_provider, run_with_free_tier_guard
from src.agents import (
    build_router_agent,
    build_rag_agent,
    build_web_agent,
    build_mysql_agent,
    build_synthesizer_agent,
)
from src.mock_llm import mock_route_prompt, mock_run_specialist, mock_synthesize_response

class ITSupportMultiAgentFlow(Flow[SupportFlowState]):
    def _log(self, msg: str):
        self.state.execution_logs.append(msg)
        print(msg)

    @start()
    async def classify_prompt(self):
        self.state.llm_provider = get_llm_provider()
        self._log(f"[ROUTER] Provider={self.state.llm_provider} | Triaging prompt: {self.state.user_prompt}")

        if self.state.llm_provider == "mock":
            self.state.decision = mock_route_prompt(self.state.user_prompt)
            self._log(f"[ROUTER] Selected routes={self.state.decision.routes}")
            return

        async def _live_route():
            router = build_router_agent()
            task = Task(
                description=(
                    f"Classify this IT support request into one or more routes from ['web', 'rag', 'mysql', 'general'].\n"
                    f"Respond ONLY with a valid JSON object (no markdown fences) matching:\n"
                    f'{{"routes": ["mysql", "rag"], "reasoning": "...", "extracted_entities": ["USR-1001", "Error 789"], "requires_synthesis": true}}\n\n'
                    f"Request: {self.state.user_prompt}\n"
                    f"Rules:\n"
                    f"- Include 'mysql' for user IDs (USR-xxxx), ticket IDs (TKT-xxxx), account lockouts, or asset warranties.\n"
                    f"- Include 'rag' for internal SOPs (VPN Error 789, password/MFA policy, laptop provisioning).\n"
                    f"- Include 'web' for external OS/software bugs or public vendor errors.\n"
                    f"- Include 'general' only if none of the above apply.\n"
                    f"- Set 'requires_synthesis' to true whenever 2 or more routes are selected."
                ),
                expected_output="Valid raw JSON matching RoutingDecision.",
                agent=router,
            )
            crew = Crew(agents=[router], tasks=[task], verbose=False)
            raw = str(await asyncio.to_thread(crew.kickoff)).strip()
            # Strip accidental markdown code fences if present
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
            decision = RoutingDecision.model_validate_json(raw)
            decision.requires_synthesis = len(decision.routes) > 1
            return decision

        try:
            self.state.decision = await run_with_free_tier_guard(_live_route)
        except Exception as exc:
            self._log(f"[ROUTER FALLBACK] Live routing failed ({exc}); using deterministic fallback.")
            self.state.decision = mock_route_prompt(self.state.user_prompt)

        self._log(f"[ROUTER] Selected routes={self.state.decision.routes}")

    async def _run_single_specialist(self, route: str) -> str:
        if self.state.llm_provider == "mock":
            return mock_run_specialist(route, self.state.user_prompt, self.state.decision.extracted_entities)

        async def _live_specialist():
            agent_builders = {"rag": build_rag_agent, "web": build_web_agent, "mysql": build_mysql_agent}
            if route not in agent_builders:
                return mock_run_specialist("general", self.state.user_prompt, [])
            agent = agent_builders[route]()
            task = Task(
                description=(
                    f"Investigate this IT support ticket using your specialized tool.\n"
                    f"Ticket: {self.state.user_prompt}\n"
                    f"Extracted Entities: {self.state.decision.extracted_entities}"
                ),
                expected_output="Concise, factual findings from your tool.",
                agent=agent,
            )
            crew = Crew(agents=[agent], tasks=[task], verbose=False)
            return str(await asyncio.to_thread(crew.kickoff))

        try:
            return await run_with_free_tier_guard(_live_specialist)
        except Exception as exc:
            self._log(f"[SPECIALIST FALLBACK:{route}] Live call failed ({exc}); running local tool fallback.")
            return mock_run_specialist(route, self.state.user_prompt, self.state.decision.extracted_entities)

    @listen(classify_prompt)
    async def dispatch_specialists(self):
        for route in list(self.state.decision.routes):
            self._log(f"[DISPATCH] Executing specialist: {route}")
            self.state.agent_outputs[route] = await self._run_single_specialist(route)

        rag_output = self.state.agent_outputs.get("rag", "")
        if "no_internal_match" in rag_output.lower() and "web" not in self.state.agent_outputs:
            self._log("[FALLBACK] ChromaDB similarity threshold not met -> Triggering Web Search Agent")
            self.state.rag_fallback_triggered = True
            self.state.decision.routes.append("web")
            self.state.decision.requires_synthesis = True
            self.state.agent_outputs["web"] = await self._run_single_specialist("web")

    @listen(dispatch_specialists)
    async def synthesize_response(self):
        active_outputs = {
            k: v
            for k, v in self.state.agent_outputs.items()
            if not (k == "rag" and "no_internal_match" in v.lower() and self.state.rag_fallback_triggered)
        }

        if len(active_outputs) == 1 and not self.state.rag_fallback_triggered:
            only_route, only_output = next(iter(active_outputs.items()))
            self._log(f"[SYNTHESIS BYPASS] Single route '{only_route}' -> returning direct specialist output.")
            self.state.final_response = only_output
            return

        if self.state.llm_provider == "mock":
            self.state.final_response = mock_synthesize_response(
                self.state.user_prompt, self.state.agent_outputs, self.state.rag_fallback_triggered
            )
            return

        async def _live_synthesis():
            synthesizer = build_synthesizer_agent()
            task = Task(
                description=(
                    f"Synthesize a clear, step-by-step IT support resolution for the user.\n"
                    f"User Prompt: {self.state.user_prompt}\n"
                    f"Specialist Outputs: {active_outputs}"
                ),
                expected_output="Clean Markdown response with actionable troubleshooting steps.",
                agent=synthesizer,
            )
            crew = Crew(agents=[synthesizer], tasks=[task], verbose=False)
            return str(await asyncio.to_thread(crew.kickoff))

        try:
            self.state.final_response = await run_with_free_tier_guard(_live_synthesis)
        except Exception as exc:
            self._log(f"[SYNTHESIS FALLBACK] Live synthesis failed ({exc}); using deterministic merge.")
            self.state.final_response = mock_synthesize_response(
                self.state.user_prompt, self.state.agent_outputs, self.state.rag_fallback_triggered
            )

async def run_support_ticket(prompt: str) -> SupportFlowState:
    flow = ITSupportMultiAgentFlow()
    flow.state.user_prompt = prompt
    await flow.kickoff_async()
    return flow.state
