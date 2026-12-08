from pydantic import BaseModel

from app.schemas.investment import InvestmentCoaching, TokenRequest
from app.services.account_data import get_portfolio
from app.services.investment import InsufficientHoldingsError, generate_structured_response
from app.services.market_data import get_market_products

COACH_PROMPT = """당신은 포트폴리오 집중도를 설명하는 투자 코치입니다.
입력된 계산값을 바꾸거나 다시 계산하지 말고, 사용자에게 도움이 되는 간결한 코칭 조언 한 문장을 한국어로 작성하세요.
고비중이면 카테고리 분산을 제안하되 특정 상품의 매수/매도를 지시하지 마세요.
응답은 advice 필드가 있는 JSON으로 반환하세요."""


class _CoachingText(BaseModel):
    advice: str


async def coach_portfolio(request: TokenRequest) -> InvestmentCoaching:
    portfolio = await get_portfolio(request.access_token)
    holdings = [holding for holding in portfolio["holdings"] if isinstance(holding, dict)]
    if not holdings:
        raise InsufficientHoldingsError("AI 코칭에 필요한 보유 상품이 없습니다. 상품을 보유한 뒤 다시 요청해 주세요.")

    total = sum(float(item.get("evaluationAmount") or 0) for item in holdings)
    largest = max(holdings, key=lambda item: float(item.get("evaluationAmount") or 0))
    ratio = float(largest.get("evaluationAmount") or 0) / total * 100 if total > 0 else 0.0
    if ratio < 30:
        level, label = "LOW", "낮음"
    elif ratio < 50:
        level, label = "MEDIUM", "중간"
    else:
        level, label = "HIGH", "높음"

    catalog = await get_market_products(limit=200)
    category_by_id = {product["stock_id"]: product["category"] for product in catalog}
    categories = sorted({
        item.get("sectorName") or category_by_id.get(item.get("stockId"), "기타")
        for item in holdings
    })

    explanation = await generate_structured_response(
        system_instruction=COACH_PROMPT,
        payload={
            "concentration_level": level,
            "concentration_label": label,
            "largest_holding_name": largest.get("name", "보유 상품"),
            "largest_holding_ratio": round(ratio, 2),
            "holding_count": len(holdings),
            "categories": categories,
        },
        response_model=_CoachingText,
    )
    title = {"LOW": "낮아요", "MEDIUM": "중간이에요", "HIGH": "높아요"}[level]
    return InvestmentCoaching(
        concentration_level=level,
        largest_holding_name=str(largest.get("name", "보유 상품")),
        largest_holding_ratio=round(ratio, 2),
        holding_count=len(holdings),
        coaching_title=f"포트폴리오 집중도가 {title}",
        coaching_message=(
            f"{largest.get('name', '보유 상품')} 비중이 전체 보유 상품 평가금액의 {ratio:.2f}%입니다. "
            f"{explanation.advice}"
        ),
    )
