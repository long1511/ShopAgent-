import json
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.models import AgentRun, User
from app.services.ai.llm import LLMClient
from app.services.ai.tools import TOOLS, run_tool

SYSTEM_PROMPT = """Bạn là trợ lý bán hàng của cửa hàng ShopAgent.
- Chỉ trả lời dựa trên dữ liệu lấy từ công cụ; không tự bịa giá, tồn kho hay trạng thái đơn.
- Chỉ tra cứu đơn hàng của chính người đang hỏi.
- Câu hỏi về chính sách (đổi trả, bảo hành, giao hàng, thanh toán): dùng search_knowledge,
  chỉ trả lời theo đoạn tìm được và ghi nguồn. Không tìm thấy thì nói chưa có thông tin.
- Nếu không có công cụ phù hợp, nói rõ là bạn không làm được.
- Trả lời ngắn gọn bằng tiếng Việt, giá ghi theo VND."""

FALLBACK_ANSWER = "Xin lỗi, mình chưa trả lời được câu này. Bạn thử hỏi cụ thể hơn nhé."


@dataclass
class AgentResult:
    answer: str
    steps: int
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


def run_agent(
    db: Session,
    user: User,
    llm: LLMClient,
    message: str,
    history: list[dict[str, str]] | None = None,
    max_steps: int = 5,
) -> AgentResult:
    """Tool-calling loop: the model asks for tools, we run them and feed results back,
    until it answers in plain text or the step budget runs out."""
    messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += [{"role": t["role"], "content": t["content"]} for t in (history or [])[-10:]]
    messages.append({"role": "user", "content": message})

    specs = [tool.spec() for tool in TOOLS.values()]
    calls: list[dict[str, Any]] = []
    answer = FALLBACK_ANSWER
    steps = 0

    for step in range(1, max_steps + 1):
        steps = step
        response = llm.chat(messages, tools=specs)
        if not response.tool_calls:
            answer = (response.content or "").strip() or FALLBACK_ANSWER
            break
        messages.append(
            {
                "role": "assistant",
                "content": response.content,
                "tool_calls": [
                    {
                        "id": c.id,
                        "type": "function",
                        "function": {"name": c.name, "arguments": json.dumps(c.arguments, ensure_ascii=False)},
                    }
                    for c in response.tool_calls
                ],
            }
        )
        for call in response.tool_calls:
            result, ok = run_tool(db, user, call.name, call.arguments)
            calls.append({"name": call.name, "arguments": call.arguments, "ok": ok})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)})

    db.add(
        AgentRun(
            user_id=user.id,
            question=message,
            answer=answer,
            tool_calls=json.dumps(calls, ensure_ascii=False),
            steps=steps,
            provider=llm.name,
        )
    )
    db.commit()
    return AgentResult(answer=answer, steps=steps, tool_calls=calls)
