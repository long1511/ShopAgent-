"""A small provider-agnostic interface over chat models with tool calling.

`OpenAIClient` talks to the real API. `FakeLLM` is a deterministic stand-in used by the
test suite and by the demo when no API key is configured: it follows the same protocol
(ask for a tool, read the tool result, answer), so the agent loop is exercised end to end.
"""

import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.core.config import Settings


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMClient(Protocol):
    name: str

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        json_mode: bool = False,
    ) -> LLMResponse: ...


class LLMUnavailableError(RuntimeError):
    pass


class OpenAIClient:
    name = "openai"

    def __init__(self, api_key: str, model: str, client: Any = None):
        if client is None:
            from openai import OpenAI

            client = OpenAI(api_key=api_key, timeout=30, max_retries=2)
        self._client = client
        self._model = model

    def chat(self, messages, tools=None, json_mode=False) -> LLMResponse:
        kwargs: dict[str, Any] = {"model": self._model, "messages": messages, "temperature": 0.2}
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            response = self._client.chat.completions.create(**kwargs)
        except Exception as exc:  # network, quota, auth...
            raise LLMUnavailableError(str(exc)) from exc

        message = response.choices[0].message
        calls = []
        for call in message.tool_calls or []:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {"_invalid_json": call.function.arguments}
            calls.append(ToolCall(id=call.id, name=call.function.name, arguments=args))
        return LLMResponse(content=message.content, tool_calls=calls)


ORDER_CODE = re.compile(r"\bSA\d{6}-[A-Z0-9]{6}\b")
POLICY_WORDS = (
    "đổi trả",
    "trả hàng",
    "hoàn tiền",
    "bảo hành",
    "giao hàng",
    "phí ship",
    "vận chuyển",
    "thanh toán",
    "trả góp",
    "chính sách",
)
STOCK_WORDS = ("còn hàng", "tồn kho", "còn bao nhiêu", "in stock", "stock")
PRICE_LIMIT = re.compile(r"(?:dưới|under|<)\s*(\d+(?:[.,]\d+)?)\s*(triệu|tr|k|nghìn)?", re.IGNORECASE)


def vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


class FakeLLM:
    """Rule-based model with the same contract as a real one. No network, fully deterministic."""

    name = "fake"

    def chat(self, messages, tools=None, json_mode=False) -> LLMResponse:
        if json_mode:
            return self._product_content(messages[-1]["content"])
        last = messages[-1]
        if last["role"] == "tool":
            return LLMResponse(content=self._answer_from_tools(messages))
        return self._pick_tool(last["content"])

    @staticmethod
    def _call(name: str, arguments: dict[str, Any]) -> LLMResponse:
        return LLMResponse(content=None, tool_calls=[ToolCall(f"call_{uuid.uuid4().hex[:8]}", name, arguments)])

    def _pick_tool(self, text: str) -> LLMResponse:
        if match := ORDER_CODE.search(text):
            return self._call("get_order_status", {"order_code": match.group(0)})
        query = re.sub(r"[?!.]", " ", text).strip()
        if any(word in text.lower() for word in POLICY_WORDS):
            return self._call("search_knowledge", {"query": query})
        if any(word in text.lower() for word in STOCK_WORDS):
            return self._call("check_stock", {"query": query})
        args: dict[str, Any] = {"query": query, "limit": 3}
        if match := PRICE_LIMIT.search(text):
            amount = float(match.group(1).replace(",", "."))
            unit = (match.group(2) or "").lower()
            multiplier = 1_000_000 if unit in ("triệu", "tr") else 1_000 if unit in ("k", "nghìn") else 1
            args["max_price"] = int(amount * multiplier)
            args["query"] = PRICE_LIMIT.sub("", query).strip()
        return self._call("search_products", args)

    @staticmethod
    def _answer_from_tools(messages) -> str:
        results = []
        for message in reversed(messages):
            if message["role"] != "tool":
                break
            results.append(json.loads(message["content"]))
        lines = []
        for result in reversed(results):
            if "error" in result:
                lines.append(result["error"])
            elif "chunks" in result:
                if not result["chunks"]:
                    lines.append("Mình chưa có thông tin về vấn đề này trong chính sách cửa hàng.")
                else:
                    top = result["chunks"][0]
                    lines.append(f"{top['text']} (Nguồn: {top['source']})")
            elif "order" in result:
                order = result["order"]
                lines.append(f"Đơn {order['code']} đang ở trạng thái '{order['status']}', tổng {vnd(order['total'])}.")
            elif "products" in result:
                products = result["products"]
                if not products:
                    lines.append("Mình chưa tìm thấy sản phẩm phù hợp.")
                for p in products:
                    stock = f"còn {p['stock']}" if p["stock"] > 0 else "hết hàng"
                    lines.append(f"- {p['name']}: {vnd(p['price'])} ({stock})")
        return "\n".join(lines) or "Mình chưa có thông tin để trả lời."

    @staticmethod
    def _product_content(prompt: str) -> LLMResponse:
        facts = json.loads(prompt.split("PRODUCT_JSON:", 1)[1])
        description = (
            f"{facts['name']} thuộc danh mục {facts['category']}, giá {vnd(facts['price'])}. "
            f"{facts.get('description') or 'Sản phẩm chính hãng, đổi trả trong 7 ngày.'}"
        ).strip()
        alt = f"{facts['name']} - {facts['category']}"
        return LLMResponse(content=json.dumps({"description": description, "image_alt": alt}, ensure_ascii=False))


def build_llm(settings: Settings) -> LLMClient:
    if settings.llm_provider == "openai":
        if not settings.openai_api_key:
            raise LLMUnavailableError("OPENAI_API_KEY chưa được cấu hình")
        return OpenAIClient(settings.openai_api_key, settings.openai_model)
    return FakeLLM()
