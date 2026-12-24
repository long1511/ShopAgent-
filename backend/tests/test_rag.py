from pathlib import Path

from app.services.ai.embeddings import HashingEmbedder, OpenAIEmbedder, normalize
from app.services.ai.rag import KnowledgeBase, load_chunks
from tests.conftest import auth


def test_documents_are_chunked_by_section_with_citable_sources():
    chunks = load_chunks()
    sources = {c.source for c in chunks}
    assert "doi-tra#Thời hạn đổi trả" in sources
    assert "bao-hanh#Thời gian bảo hành" in sources
    assert all(c.text and "\n" not in c.text for c in chunks)


def test_retrieval_ranks_the_right_section_first():
    kb = KnowledgeBase(HashingEmbedder())
    cases = {
        "Mua về bao nhiêu ngày thì được đổi trả?": "doi-tra#Thời hạn đổi trả",
        "Laptop được bảo hành mấy tháng?": "bao-hanh#Thời gian bảo hành",
        "Đơn bao nhiêu thì miễn phí giao hàng?": "van-chuyen#Phí vận chuyển",
        "Có trả góp không?": "thanh-toan#Trả góp",
    }
    for question, expected in cases.items():
        assert kb.search(question)[0][0].source == expected, question


def test_unrelated_question_returns_nothing():
    kb = KnowledgeBase(HashingEmbedder())
    assert kb.search("thời tiết Hà Nội hôm nay") == []


def test_accent_insensitive_matching():
    assert normalize("Đổi TRẢ") == "doi tra"
    kb = KnowledgeBase(HashingEmbedder())
    assert kb.search("doi tra may ngay")[0][0].source.startswith("doi-tra")


def test_agent_answers_policy_question_with_source(client, customer, catalog):
    r = client.post("/api/ai/chat", json={"message": "Chính sách đổi trả mấy ngày?"}, headers=auth(customer))
    body = r.json()
    assert body["tool_calls"][0]["name"] == "search_knowledge"
    assert "7 ngày" in body["answer"]
    assert "Nguồn: doi-tra#" in body["answer"]


def test_agent_admits_missing_policy(client, customer, catalog):
    r = client.post("/api/ai/chat", json={"message": "Chính sách cho thú cưng vào cửa hàng?"}, headers=auth(customer))
    assert "chưa có thông tin" in r.json()["answer"]


def test_openai_embedder_normalises_vectors():
    class Obj:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    class Embeddings:
        def create(self, model, input):
            return Obj(data=[Obj(embedding=[3.0, 4.0]) for _ in input])

    vectors = OpenAIEmbedder("k", client=Obj(embeddings=Embeddings())).embed(["a", "b"])
    assert vectors == [[0.6, 0.8], [0.6, 0.8]]


def test_empty_knowledge_dir_is_safe(tmp_path: Path):
    kb = KnowledgeBase(HashingEmbedder(), chunks=load_chunks(tmp_path))
    assert kb.search("đổi trả") == []
