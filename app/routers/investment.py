import logging

import httpx
from fastapi import APIRouter, HTTPException

from app.schemas.investment import (
    InvestmentCoaching,
    InvestorProfile,
    ProductRecommendations,
    ProfileRequest,
    TokenRequest,
)
from app.services.investment import (
    InsufficientHoldingsError,
    InsufficientRecommendationBasisError,
    InsufficientTradeDataError,
)
from app.services.investment_coach import coach_portfolio
from app.services.investment_profile import analyze_investor_profile
from app.services.investment_recommendations import recommend_products

router = APIRouter(prefix="/investment", tags=["investment"])
logger = logging.getLogger(__name__)


def _raise_upstream_error(operation: str, exc: httpx.HTTPError) -> HTTPException:
    status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
    logger.exception("Upstream HTTP error during %s", operation)
    suffix = f" (HTTP {status})" if status else " (network error)"
    return HTTPException(status_code=502, detail=f"외부 투자 데이터 API 요청 실패{suffix}.")


@router.post(
    "/profile",
    response_model=InvestorProfile,
    summary="투자 성향 분석",
    description="체결 주문 10건 이상과 포트폴리오 데이터로 고정 유형 목록 중 하나와 한 줄 요약을 반환합니다. 유형 추가·수정은 API 코드의 InvestmentProfileType 목록에서 관리합니다.",
    responses={422: {
        "description": "체결 주문이 10건 미만입니다.",
        "content": {"application/json": {"example": {
            "detail": "AI가 분석할 투자 내역이 부족해요.\n더 많은 투자 활동을 통해 AI 분석 결과를 받아보세요."
        }}},
    }},
)
async def investor_profile(request: ProfileRequest) -> InvestorProfile:
    try:
        return await analyze_investor_profile(request)
    except InsufficientTradeDataError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise _raise_upstream_error("investment profile", exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error during investment profile analysis")
        raise HTTPException(status_code=502, detail="투자 성향을 분석하지 못했습니다. 잠시 후 다시 시도해 주세요.") from exc


@router.post(
    "/coaching",
    response_model=InvestmentCoaching,
    summary="포트폴리오 집중도 코칭",
    description="보유 상품이 1개 이상일 때 최대 단일 종목 비중을 계산하고 AI 코칭 문구를 반환합니다.",
    responses={422: {
        "description": "보유 상품이 없습니다.",
        "content": {"application/json": {"example": {
            "detail": "AI 코칭에 필요한 보유 상품이 없습니다. 상품을 보유한 뒤 다시 요청해 주세요."
        }}},
    }},
)
async def portfolio_coaching(request: TokenRequest) -> InvestmentCoaching:
    try:
        return await coach_portfolio(request)
    except InsufficientHoldingsError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise _raise_upstream_error("portfolio coaching", exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error during portfolio coaching")
        raise HTTPException(status_code=502, detail="포트폴리오 코칭을 생성하지 못했습니다. 잠시 후 다시 시도해 주세요.") from exc


@router.post(
    "/recommendations",
    response_model=ProductRecommendations,
    summary="개인화 상품 추천",
    description="보유 상품 또는 관심 상품이 1개 이상일 때 연관 상품 2개와 카테고리·현재가·추천 이유를 반환합니다.",
    responses={422: {
        "description": "보유 상품과 관심 상품이 모두 없습니다.",
        "content": {"application/json": {"example": {
            "detail": "상품 추천에 필요한 보유 상품 또는 관심 상품이 없습니다. 둘 중 하나를 추가한 뒤 다시 요청해 주세요."
        }}},
    }},
)
async def product_recommendations(request: TokenRequest) -> ProductRecommendations:
    try:
        return await recommend_products(request)
    except InsufficientRecommendationBasisError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise _raise_upstream_error("product recommendation", exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error during personalized product recommendation")
        raise HTTPException(status_code=502, detail="상품 추천을 생성하지 못했습니다. 잠시 후 다시 시도해 주세요.") from exc
