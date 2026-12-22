from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.config import get_settings
from app.db import get_db
from app.models import AgentRun, User
from app.schemas import AgentRunOut, ChatIn, ChatOut, ProductContentOut
from app.services import catalog
from app.services.ai.agent import run_agent
from app.services.ai.content import generate_product_content
from app.services.ai.llm import LLMClient, LLMUnavailableError, build_llm
from app.services.rate_limit import SlidingWindowLimiter

router = APIRouter(prefix="/api", tags=["ai"])
chat_limiter = SlidingWindowLimiter(get_settings().chat_rate_limit_per_minute)


def get_llm() -> LLMClient:
    try:
        return build_llm(get_settings())
    except LLMUnavailableError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from None


@router.post("/ai/chat", response_model=ChatOut)
def chat(data: ChatIn, user: User = Depends(get_current_user), llm: LLMClient = Depends(get_llm), db: Session = Depends(get_db)):
    if not chat_limiter.allow(f"user:{user.id}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Bạn hỏi nhanh quá, thử lại sau ít phút")
    try:
        result = run_agent(
            db,
            user,
            llm,
            data.message,
            history=[t.model_dump() for t in data.history],
            max_steps=get_settings().agent_max_steps,
        )
    except LLMUnavailableError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Dịch vụ AI đang bận, thử lại sau") from None
    return ChatOut(answer=result.answer, steps=result.steps, tool_calls=result.tool_calls)


@router.post("/admin/products/{product_id}/ai-content", response_model=ProductContentOut, dependencies=[Depends(require_admin)])
def product_content(product_id: int, apply: bool = False, llm: LLMClient = Depends(get_llm), db: Session = Depends(get_db)):
    """Suggest a description and image alt text. Saved only when `apply=true` (human in the loop)."""
    product = catalog.get_product(db, product_id, include_inactive=True)
    try:
        description, alt = generate_product_content(llm, product)
    except LLMUnavailableError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Dịch vụ AI đang bận, thử lại sau") from None
    if apply:
        product.description = description
        product.image_alt = alt
        db.commit()
    return ProductContentOut(description=description, image_alt=alt, applied=apply)


@router.get("/admin/agent-runs", response_model=list[AgentRunOut], dependencies=[Depends(require_admin)])
def agent_runs(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    return list(db.scalars(select(AgentRun).order_by(AgentRun.id.desc()).limit(limit)))
