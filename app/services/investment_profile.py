import os

from pydantic import BaseModel

from app.schemas.investment import InvestmentProfileType, InvestorProfile, ProfileRequest
from app.services.account_data import get_portfolio
from app.services.investment import InsufficientTradeDataError, generate_structured_response
from app.services.trade_data import get_filled_orders

PROFILE_TYPES = {
    "안정 추구형": "원금 보전과 낮은 변동성을 우선하는 경향",
    "균형 추구형": "안정성과 성장 기회 사이에서 균형을 찾는 경향",
    "성장 추구형": "성장 기대가 큰 상품이나 분야를 선호하는 경향",
    "수익 추구형": "높은 수익 기회를 적극적으로 찾는 경향",
    "분산 투자형": "여러 상품이나 카테고리로 투자를 나누는 경향",
    "집중 투자형": "일부 상품이나 카테고리에 투자가 모이는 경향",
    "단기 매매형": "짧은 기간에 매매가 자주 일어나는 경향",
    "장기 보유형": "매매 횟수보다 보유를 이어가는 경향",
}

PROFILE_TYPE_GUIDE = "\n".join(f"- {name}: {definition}" for name, definition in PROFILE_TYPES.items())
PROFILE_PROMPT = f"""체결 주문과 포트폴리오 기반 투자 성향 분석을 작성하세요.
투자 성향 유형은 아래 목록 중 가장 잘 맞는 하나만 선택하세요. 목록 밖의 유형명이나 새 유형은 만들지 마세요.
{PROFILE_TYPE_GUIDE}
투자 성향 유형(profile_type) 하나와 한 문장 설명(summary)을 반환하세요.
거래 데이터에서 관찰되는 경향만 기술하고 위험 성향을 근거 없이 단정하지 마세요. 매수/매도 지시는 하지 마세요.
응답은 profile_type, summary 필드가 있는 JSON으로 반환하세요."""


class _ProfileNarrative(BaseModel):
    profile_type: InvestmentProfileType
    summary: str


async def analyze_investor_profile(request: ProfileRequest) -> InvestorProfile:
    orders, period = await get_filled_orders(request.access_token, request.from_date, request.to_date)
    minimum = int(os.getenv("MIN_FILLED_ORDERS", "10"))
    if len(orders) < minimum:
        raise InsufficientTradeDataError(
            "AI가 분석할 투자 내역이 부족해요.\n더 많은 투자 활동을 통해 AI 분석 결과를 받아보세요."
        )
    portfolio = await get_portfolio(request.access_token)
    narrative = await generate_structured_response(
        system_instruction=PROFILE_PROMPT,
        payload={"filled_orders": orders, "portfolio": portfolio, "data_period": period},
        response_model=_ProfileNarrative,
    )
    return InvestorProfile(
        profile_type=narrative.profile_type,
        summary=narrative.summary,
        data_period=period,
        trade_count=len(orders),
    )
