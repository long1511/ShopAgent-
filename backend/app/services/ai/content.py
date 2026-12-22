import json

from app.core.errors import BusinessError
from app.models import Product
from app.services.ai.llm import LLMClient

PROMPT = """Viết nội dung cho trang sản phẩm thương mại điện tử.
Trả về JSON với đúng 2 khoá:
- "description": mô tả 2-4 câu, tiếng Việt, chỉ dùng thông tin được cung cấp, không bịa thông số.
- "image_alt": alt text cho ảnh sản phẩm, tối đa 125 ký tự, mô tả cái có trong ảnh, không nhồi từ khoá.
PRODUCT_JSON:"""


def generate_product_content(llm: LLMClient, product: Product) -> tuple[str, str]:
    facts = {
        "name": product.name,
        "category": product.category.name,
        "price": product.price,
        "description": product.description[:1000],
    }
    response = llm.chat(
        [
            {"role": "system", "content": "Bạn là copywriter cho cửa hàng trực tuyến. Chỉ trả về JSON."},
            {"role": "user", "content": PROMPT + json.dumps(facts, ensure_ascii=False)},
        ],
        json_mode=True,
    )
    # Model output is untrusted: parse and validate before anything is saved.
    try:
        data = json.loads(response.content or "")
        description = str(data["description"]).strip()
        alt = str(data["image_alt"]).strip()
    except (json.JSONDecodeError, KeyError, TypeError):
        raise BusinessError("AI trả về dữ liệu không hợp lệ, thử lại sau", 502) from None
    if not description or not alt:
        raise BusinessError("AI trả về nội dung rỗng, thử lại sau", 502)
    return description[:5000], alt[:125]
