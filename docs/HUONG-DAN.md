# Hướng dẫn ShopAgent (tiếng Việt)

Tài liệu để bạn hiểu code và trả lời phỏng vấn. Đây là dự án học Python/FastAPI và AI Agent:
khi được hỏi, hãy nói thật là dự án cá nhân để học stack Python, không phải kinh nghiệm đi làm.

## 1. Chạy thử

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload        # mở http://localhost:8000/docs

cd ../frontend
npm install && npm run dev           # mở http://localhost:5173
```

Tài khoản: `customer@shopagent.test` và `admin@shopagent.test`, mật khẩu `password123`.
Không cần API key: mặc định dùng `FakeLLM`. Muốn dùng OpenAI thật thì đặt `LLM_PROVIDER=openai` và `OPENAI_API_KEY`.

## 2. Đọc code theo thứ tự

1. `app/models.py`: bảng dữ liệu. Tiền lưu số nguyên VND, `order_items` lưu bản chụp giá, `ORDER_TRANSITIONS` là máy trạng thái đơn hàng.
2. `app/services/orders.py`: đặt hàng trong transaction, `with_for_update()` khoá dòng sản phẩm theo thứ tự id (tránh deadlock), hết hàng thì rollback toàn bộ.
3. `app/services/ai/llm.py`: interface `LLMClient`; `OpenAIClient` gọi API thật; `FakeLLM` giả lập để test.
4. `app/services/ai/tools.py`: các công cụ AI được gọi. Mỗi công cụ có schema (Pydantic) và chạy **bằng quyền của người hỏi**.
5. `app/services/ai/agent.py`: vòng lặp agent: gửi tin nhắn + danh sách công cụ → model đòi công cụ → chạy → gửi kết quả lại → đến khi model trả lời, tối đa 5 bước. Mỗi lần chạy được lưu vào `agent_runs`.
6. `app/services/ai/content.py`: sinh mô tả và alt ảnh, ép JSON, kiểm tra kết quả trước khi lưu.
7. `frontend/src/lib/api.ts`: client gọi API có kiểu TypeScript; `pages/ChatPage.tsx`: giao diện chat hiện cả công cụ agent đã dùng.

## 3. Câu hỏi phỏng vấn hay gặp

**AI Agent khác gọi LLM thường thế nào?**
Gọi thường: gửi câu hỏi, nhận câu trả lời. Agent: model được cho danh sách công cụ (function calling), tự quyết định gọi công cụ nào, hệ thống chạy công cụ rồi đưa kết quả lại cho model, lặp đến khi model trả lời được. Ở đây công cụ là tìm sản phẩm, kiểm tra tồn kho, tra đơn hàng.

**Làm sao để AI không lộ dữ liệu người khác?**
Không tin model. Quyền nằm ở công cụ: `get_order_status` chỉ tìm đơn của chính user (admin thì tất cả). Đơn của người khác trả về "không tìm thấy" giống đơn không tồn tại. Có test riêng.

**Làm sao để AI không bịa?**
Prompt yêu cầu chỉ dùng dữ liệu từ công cụ; giá, tồn kho lấy từ DB. Nội dung AI viết cho admin chỉ là gợi ý, admin sửa và bấm lưu mới ghi.

**Nếu model trả về rác hoặc gọi công cụ sai?**
Tham số được validate bằng Pydantic; lỗi được gửi lại cho model dưới dạng dữ liệu để nó tự sửa, không làm sập request. Có giới hạn 5 bước để không lặp vô hạn. Nội dung JSON sai định dạng → trả 502, không lưu gì.

**Test AI thế nào khi không có API key?**
`LLMClient` là interface. Test dùng `FakeLLM` (xác định, không mạng) và `ScriptedLLM` (phát lại câu trả lời cố định) để kiểm tra vòng lặp. `OpenAIClient` được test bằng SDK giả.

**Vì sao FastAPI + SQLAlchemy + Alembic?**
FastAPI: validate bằng Pydantic, tự sinh tài liệu OpenAPI ở `/docs`. SQLAlchemy 2.0: ORM có kiểu. Alembic: migration có phiên bản; có test so migration với model để không lệch nhau.

**Chống bán quá tồn kho?**
Transaction + `SELECT ... FOR UPDATE` trên PostgreSQL, khoá theo thứ tự id. Hết hàng thì rollback toàn bộ đơn.

**So với Magento/PHP bạn đã làm?**
Cùng tư duy: service layer ≈ service contract trong Magento, plugin/observer ≈ dependency injection và event; checkout, tồn kho, trạng thái đơn là nghiệp vụ đã làm 4 năm, chỉ đổi ngôn ngữ.

## 4. Việc nên tự làm thêm

1. Deploy lên AWS (EC2 + RDS hoặc ECS) và ghi lại các bước. *Trung bình*, rất hợp JD có AWS.
2. Streaming câu trả lời (Server-Sent Events). *Trung bình.*
3. Tìm kiếm ngữ nghĩa bằng embedding (pgvector). *Khó.*
4. Rate limit bằng Redis khi chạy nhiều worker. *Dễ.*
