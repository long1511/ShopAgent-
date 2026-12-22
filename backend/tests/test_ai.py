import json

from app.api import ai as ai_api
from app.main import app
from app.models import AgentRun
from app.services.ai.agent import run_agent
from app.services.ai.llm import FakeLLM, LLMResponse, OpenAIClient, ToolCall
from app.services.rate_limit import SlidingWindowLimiter
from tests.conftest import auth, make_user


def chat(client, user, message, history=None):
    return client.post("/api/ai/chat", json={"message": message, "history": history or []}, headers=auth(user))


def test_agent_searches_catalog_with_price_filter(client, customer, catalog):
    r = chat(client, customer, "Có điện thoại nào dưới 5 triệu không?")
    body = r.json()
    assert r.status_code == 200
    assert body["tool_calls"][0]["name"] == "search_products"
    assert body["tool_calls"][0]["arguments"]["max_price"] == 5_000_000
    assert "Redmi Note 13" in body["answer"]
    assert "iPhone" not in body["answer"]
    assert body["steps"] == 2


def test_agent_reads_own_order_but_not_others(client, db, customer, catalog):
    items = [{"product_id": catalog["redmi"].id, "quantity": 1}]
    code = client.post("/api/orders", json={"items": items}, headers=auth(customer)).json()["code"]
    mine = chat(client, customer, f"Đơn {code} của tôi tới đâu rồi?").json()
    assert "pending" in mine["answer"]

    stranger = make_user(db, "c@test.dev")
    theirs = chat(client, stranger, f"Đơn {code} tới đâu rồi?").json()
    assert theirs["tool_calls"][0]["ok"] is False
    assert "Không tìm thấy" in theirs["answer"]


def test_agent_never_shows_inactive_products(client, customer, catalog):
    body = chat(client, customer, "Điện thoại cũ còn hàng không?").json()
    assert "Điện thoại cũ" not in body["answer"]


def test_each_run_is_logged(client, db, admin, customer, catalog):
    chat(client, customer, "laptop")
    runs = client.get("/api/admin/agent-runs", headers=auth(admin)).json()
    assert runs[0]["question"] == "laptop"
    assert json.loads(runs[0]["tool_calls"])[0]["name"] == "search_products"
    assert client.get("/api/admin/agent-runs", headers=auth(customer)).status_code == 403


class ScriptedLLM:
    """Replays fixed responses so the loop logic can be tested in isolation."""

    name = "scripted"

    def __init__(self, responses):
        self.responses = list(responses)
        self.seen = []

    def chat(self, messages, tools=None, json_mode=False):
        self.seen.append([dict(m) for m in messages])
        return self.responses.pop(0)


def test_loop_feeds_tool_errors_back_and_stops_at_budget(db, customer, catalog):
    bad_call = LLMResponse(None, [ToolCall("1", "drop_database", {})])
    llm = ScriptedLLM([bad_call] * 3)
    result = run_agent(db, customer, llm, "hack", max_steps=3)
    assert result.steps == 3
    assert result.answer.startswith("Xin lỗi")
    tool_message = llm.seen[1][-1]
    assert tool_message["role"] == "tool"
    assert "không tồn tại" in json.loads(tool_message["content"])["error"]
    assert db.query(AgentRun).count() == 1


def test_invalid_tool_arguments_are_reported_not_raised(db, customer, catalog):
    llm = ScriptedLLM([LLMResponse(None, [ToolCall("1", "get_product", {"product_id": "abc"})]), LLMResponse("Xong", [])])
    result = run_agent(db, customer, llm, "?")
    assert result.tool_calls == [{"name": "get_product", "arguments": {"product_id": "abc"}, "ok": False}]
    assert result.answer == "Xong"


def test_history_is_trimmed_to_last_ten_turns(db, customer, catalog):
    llm = ScriptedLLM([LLMResponse("ok", [])])
    history = [{"role": "user", "content": f"q{i}"} for i in range(15)]
    run_agent(db, customer, llm, "now", history=history)
    sent = llm.seen[0]
    assert len(sent) == 1 + 10 + 1
    assert sent[1]["content"] == "q5"


def test_chat_rate_limit(client, customer, catalog):
    ai_api.chat_limiter = SlidingWindowLimiter(2)
    assert chat(client, customer, "a").status_code == 200
    assert chat(client, customer, "b").status_code == 200
    assert chat(client, customer, "c").status_code == 429


def test_chat_requires_login(client):
    assert client.post("/api/ai/chat", json={"message": "hi"}).status_code == 401


def test_product_content_suggest_then_apply(client, db, admin, catalog):
    iphone = catalog["iphone"]
    url = f"/api/admin/products/{iphone.id}/ai-content"
    suggestion = client.post(url, headers=auth(admin)).json()
    assert suggestion["applied"] is False
    assert suggestion["image_alt"] == "iPhone 15 - Điện thoại"
    db.refresh(iphone)
    assert iphone.image_alt is None  # nothing saved without explicit approval

    client.post(url, params={"apply": True}, headers=auth(admin))
    db.refresh(iphone)
    assert iphone.image_alt == "iPhone 15 - Điện thoại"


def test_invalid_model_output_is_rejected(client, admin, catalog):
    class BrokenLLM(FakeLLM):
        def chat(self, messages, tools=None, json_mode=False):
            return LLMResponse("not json")

    app.dependency_overrides[ai_api.get_llm] = lambda: BrokenLLM()
    r = client.post(f"/api/admin/products/{catalog['iphone'].id}/ai-content", params={"apply": True}, headers=auth(admin))
    assert r.status_code == 502


def test_openai_client_maps_tool_calls():
    class Obj:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    captured = {}

    class Completions:
        def create(self, **kwargs):
            captured.update(kwargs)
            call = Obj(id="c1", function=Obj(name="search_products", arguments='{"query": "iphone"}'))
            return Obj(choices=[Obj(message=Obj(content=None, tool_calls=[call]))])

    fake_sdk = Obj(chat=Obj(completions=Completions()))
    client = OpenAIClient("key", "gpt-test", client=fake_sdk)
    response = client.chat([{"role": "user", "content": "iphone"}], tools=[{"type": "function"}])
    assert response.tool_calls[0].name == "search_products"
    assert response.tool_calls[0].arguments == {"query": "iphone"}
    assert captured["model"] == "gpt-test"
    assert captured["tool_choice"] == "auto"


def test_unconfigured_openai_returns_503(client, customer, monkeypatch):
    from app.core.config import get_settings

    app.dependency_overrides.pop(ai_api.get_llm)
    monkeypatch.setattr(get_settings(), "llm_provider", "openai")
    monkeypatch.setattr(get_settings(), "openai_api_key", None)
    assert chat(client, customer, "hi").status_code == 503
