from pydantic import BaseModel, Field

from app.schemas.investment import ProductRecommendations, SuggestedProduct, TokenRequest
from app.services.account_data import get_portfolio, get_wishlist
from app.services.investment import InsufficientRecommendationBasisError, generate_structured_response
from app.services.market_data import get_market_products
from app.services.trade_data import get_filled_orders

RECOMMENDATION_PROMPT = """포트폴리오와 관심상품, 최근 체결 내역의 AI 카테고리 거래 금액 비중, 거래 가능한 상품 목록을 보고 연관 상품 두 개를 고르세요.
사용자가 보유하거나 관심 등록한 상품 자체는 추천하지 말고 서로 다른 상품 2개를 고르세요.
사용자의 보유/관심 분야와 투자 성향을 고려하세요. 최근 AI 카테고리 거래 비중도 후보 선택과 추천 이유에 반영하세요.
상품 목록의 0부터 시작하는 인덱스와 간결한 한국어 추천 이유만 반환하세요. 상품에 없는 정보를 만들지 마세요."""


class _RecommendationReason(BaseModel):
    product_index: int = Field(ge=0)
    reason: str


class _RecommendationSelection(BaseModel):
    recommendations: list[_RecommendationReason] = Field(min_length=2, max_length=2)


async def recommend_products(request: TokenRequest) -> ProductRecommendations:
    portfolio = await get_portfolio(request.access_token)
    holdings = [item for item in portfolio["holdings"] if isinstance(item, dict)]
    wishlist = await get_wishlist(request.access_token)
    if not holdings and not wishlist:
        raise InsufficientRecommendationBasisError(
            "상품 추천에 필요한 보유 상품 또는 관심 상품이 없습니다. 둘 중 하나를 추가한 뒤 다시 요청해 주세요."
        )

    orders, period = await get_filled_orders(request.access_token, None, None)
    recent_orders = orders[:50]
    owned_ids = {item.get("stockId") for item in holdings}
    watched_ids = {item.get("stockId") for item in wishlist}
    excluded_ids = owned_ids | watched_ids
    catalog = await get_market_products(limit=200)
    category_by_id = {item["stock_id"]: item["category"] for item in catalog}
    category_by_id.update({
        item.get("stockId"): item.get("sectorName")
        for item in holdings + wishlist
        if item.get("stockId") is not None and item.get("sectorName")
    })
    categorized_orders = [order for order in recent_orders if order.get("stockId") in category_by_id]
    total_trade_amount = sum(float(order.get("filledAmount") or 0) for order in categorized_orders)
    ai_trade_amount = sum(
        float(order.get("filledAmount") or 0)
        for order in categorized_orders
        if "AI" in category_by_id.get(order.get("stockId"), "").upper()
    )
    ai_trade_ratio = round(ai_trade_amount / total_trade_amount * 100, 2) if total_trade_amount else 0.0
    candidates = [product for product in catalog if product.get("stock_id") not in excluded_ids][:50]
    if len(candidates) < 2:
        raise RuntimeError("추천할 수 있는 다른 거래 가능 상품이 2개 미만입니다.")

    selection = await generate_structured_response(
        system_instruction=RECOMMENDATION_PROMPT,
        payload={
            "portfolio_holdings": holdings,
            "watchlist": wishlist,
            "recent_filled_orders": recent_orders,
            "trade_period": period,
            "recent_ai_trade_ratio_percent": ai_trade_ratio,
            "candidate_products": candidates,
        },
        response_model=_RecommendationSelection,
    )
    indexes = [item.product_index for item in selection.recommendations]
    if len(set(indexes)) != 2 or any(index >= len(candidates) for index in indexes):
        raise RuntimeError("AI가 추천 상품 목록과 맞지 않는 응답을 반환했습니다.")
    return ProductRecommendations(recommendations=[
        SuggestedProduct(
            stock_id=candidates[item.product_index]["stock_id"],
            name=candidates[item.product_index]["name"],
            category=candidates[item.product_index]["category"],
            current_price=f"{candidates[item.product_index]['current_price']} P",
            reason=item.reason,
        )
        for item in selection.recommendations
    ])
