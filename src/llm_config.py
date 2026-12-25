import os
import asyncio
import time
import urllib.request
from dotenv import load_dotenv
from crewai import LLM

load_dotenv()

_MAX_CONCURRENT = int(os.getenv("GROQ_MAX_CONCURRENT_REQUESTS", "1"))
_RPM_DELAY = float(os.getenv("GROQ_RPM_DELAY_SECONDS", "2.2"))
_SEMAPHORE = asyncio.Semaphore(_MAX_CONCURRENT)
_LAST_CALL_TS = 0.0

def get_llm_provider() -> str:
    return os.getenv("LLM_PROVIDER", "mock").strip().lower()

def is_ollama_available() -> bool:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=1.5) as resp:
            return resp.status == 200
    except Exception:
        return False

def get_ollama_llm(temperature: float = 0.2) -> LLM:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    model = os.getenv("OLLAMA_MODEL", "ollama/llama3.2:3b")
    return LLM(model=model, base_url=base_url, temperature=temperature)

def get_llm(role: str = "specialist", temperature: float = 0.2) -> LLM:
    provider = get_llm_provider()
    if provider == "ollama":
        return get_ollama_llm(temperature=temperature)

    if provider == "groq":
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        if not api_key and is_ollama_available():
            return get_ollama_llm(temperature=temperature)
        model_map = {
            "router": os.getenv("GROQ_ROUTER_MODEL", "groq/openai/gpt-oss-20b"),
            "specialist": os.getenv("GROQ_SPECIALIST_MODEL", "groq/openai/gpt-oss-20b"),
            "synthesis": os.getenv("GROQ_SYNTHESIS_MODEL", "groq/openai/gpt-oss-120b"),
        }
        return LLM(model=model_map.get(role, model_map["specialist"]), api_key=api_key, temperature=temperature)

    return LLM(model="ollama/llama3.2:3b", base_url="http://localhost:11434", temperature=temperature)

async def run_with_free_tier_guard(coro_factory):
    global _LAST_CALL_TS
    if get_llm_provider() != "groq":
        return await coro_factory()
    async with _SEMAPHORE:
        elapsed = time.time() - _LAST_CALL_TS
        if elapsed < _RPM_DELAY:
            await asyncio.sleep(_RPM_DELAY - elapsed)
        result = await coro_factory()
        _LAST_CALL_TS = time.time()
        return result
