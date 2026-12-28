import re
from typing import TypedDict

import httpx
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..defaults import AGENTS
from ..models import AgentConfig, Business
from .knowledge import product_context, search_knowledge

FACT_TOPICS = re.compile(r"price|pricing|cost|delivery|shipping|refund|policy|warrant|hours|schedule|product|quotation|quote", re.IGNORECASE)


class AnthropicProvider:
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def generate(self, prompt: str) -> str:
        response = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": self.model, "max_tokens": 700, "messages": [{"role": "user", "content": prompt}]},
            timeout=45
        )
        response.raise_for_status()
        return "".join(block.get("text", "") for block in response.json().get("content", []))


class GeminiProvider:
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def generate(self, prompt: str) -> str:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"x-goog-api-key": self.api_key, "content-type": "application/json"},
            json={"contents": [{"role": "user", "parts": [{"text": prompt}]}]},
            timeout=45
        )
        response.raise_for_status()
        data = response.json()
        return "".join(part.get("text", "") for part in data["candidates"][0]["content"]["parts"])


def get_provider():
    settings = get_settings()
    if settings.ai_provider == "anthropic" and settings.anthropic_api_key:
        return AnthropicProvider(settings.anthropic_api_key, settings.anthropic_model)
    if settings.ai_provider == "gemini" and settings.gemini_api_key:
        return GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    return None


class OrchestrationState(TypedDict, total=False):
    input: str
    context: str
    sources: list[dict]
    draft: str
    provider_used: bool


def build_context(db: Session, business: Business, input_text: str) -> tuple[str, list[dict]]:
    sources = search_knowledge(db, business.id, input_text)
    settings = business.settings or {}
    sections = [
        f"Business: {business.name}",
        f"Owner instructions: {settings.get('instructions', 'Not configured')}",
        f"Policies: {settings.get('policies', 'Not configured')}",
        f"FAQs: {settings.get('faqs', 'Not configured')}",
        f"Delivery arrangements: {settings.get('delivery', 'Not configured')}",
        f"Products and verified prices:\n{product_context(db, business.id)}",
        "Knowledge base excerpts:"
    ]
    sections.extend(f"- {source['filename']}: {source['excerpt']}" for source in sources)
    return "\n".join(sections), sources


def fallback_reply(input_text: str, context: str) -> str:
    if FACT_TOPICS.search(input_text) and ("Not configured" in context or "No active products" in context or "Knowledge base excerpts:\n" in context):
        return "I don’t have verified information for that yet. Please contact the business owner so they can provide the confirmed details."
    return "Thanks for reaching out. A member of the business team will review your message and follow up with confirmed information."


def execute_agent(db: Session, context, agent_key: str, input_text: str, customer_id: str | None = None) -> dict:
    business = context.business
    if business.emergency_stopped:
        raise PermissionError("AI operations are paused by the emergency stop")
    definition = next((agent for agent in AGENTS if agent["key"] == agent_key), None)
    if not definition:
        raise ValueError("Unknown agent")
    config = db.scalar(select(AgentConfig).where(AgentConfig.business_id == business.id, AgentConfig.key == agent_key))
    mode = config.mode if config else business.ai_mode
    enabled = config.enabled if config else True
    if not enabled or mode == "disabled":
        raise PermissionError("This agent is disabled")
    prompt_context, sources = build_context(db, business, input_text)
    provider = get_provider()

    def retrieve(state: OrchestrationState) -> dict:
        return {"context": state.get("context", ""), "sources": sources}

    def generate(state: OrchestrationState) -> dict:
        if not provider:
            return {"draft": fallback_reply(input_text, state["context"]), "provider_used": False}
        prompt = (
            "You are the approved business assistant. Use only the supplied business context. "
            "Never invent prices, product specifications, delivery dates, or policies. If the context does not contain the answer, "
            "say that confirmed information is unavailable and offer owner follow-up. Do not make financial commitments.\n\n"
            f"Business context:\n{state['context']}\n\nCustomer message:\n{input_text}"
        )
        return {"draft": provider.generate(prompt), "provider_used": True}

    if get_settings().langgraph_enabled:
        graph = StateGraph(OrchestrationState)
        graph.add_node("retrieve", retrieve)
        graph.add_node("generate", generate)
        graph.add_edge(START, "retrieve")
        graph.add_edge("retrieve", "generate")
        graph.add_edge("generate", END)
        result = graph.compile().invoke({"input": input_text, "context": prompt_context, "sources": sources})
    else:
        result = {"draft": generate({"context": prompt_context})["draft"], "provider_used": provider is not None, "sources": sources}
    return {
        "agent_key": agent_key,
        "agent_name": definition["name"],
        "customer_id": customer_id,
        "draft": result["draft"],
        "provider_used": result.get("provider_used", False),
        "mode": mode,
        "requires_approval": mode != "autonomous",
        "sources": sources
    }


def agent_inventory(db: Session, business_id: str) -> list[dict]:
    configs = {config.key: config for config in db.scalars(select(AgentConfig).where(AgentConfig.business_id == business_id)).all()}
    inventory = []
    for definition in AGENTS:
        config = configs.get(definition["key"])
        inventory.append({
            "key": definition["key"],
            "name": definition["name"],
            "description": definition["description"],
            "mode": config.mode if config else "approval",
            "enabled": config.enabled if config else True,
            "permissions": config.permissions if config else definition["permissions"]
        })
    return inventory


def classify_text(text: str) -> dict:
    lowered = text.lower()
    if re.search(r"urgent|asap|emergency|complaint|angry|refund", lowered):
        category = "urgent_support"
        priority = "high"
    elif re.search(r"price|pricing|quote|quotation|buy|purchase|order", lowered):
        category = "sales"
        priority = "normal"
    elif re.search(r"partner|partnership|supplier|wholesale", lowered):
        category = "partnership"
        priority = "normal"
    else:
        category = "general_enquiry"
        priority = "normal"
    return {"category": category, "priority": priority}
