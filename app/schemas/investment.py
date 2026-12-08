from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TokenRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "example": {"access_token": "your-investment-api-access-token"}
    })

    access_token: str = Field(
        min_length=1,
        max_length=4096,
        description="투자 API Bearer 액세스 토큰. 저장하지 않습니다.",
    )


class ProfileRequest(TokenRequest):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "access_token": "your-investment-api-access-token",
            "from_date": "2026-01-01",
            "to_date": "2026-01-31",
        }
    })

    from_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="조회 시작일 (YYYY-MM-DD, 선택)")
    to_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="조회 종료일 (YYYY-MM-DD, 선택)")


class InvestmentProfileType(str, Enum):
    STABLE = "안정 추구형"
    BALANCED = "균형 추구형"
    GROWTH = "성장 추구형"
    PROFIT = "수익 추구형"
    DIVERSIFIED = "분산 투자형"
    CONCENTRATED = "집중 투자형"
    SHORT_TERM = "단기 매매형"
    LONG_TERM = "장기 보유형"


class InvestorProfile(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "profile_type": "수익 추구형",
            "summary": "AI 플랫폼 상품에 대한 선호와 성장 중심의 투자 경향이 나타납니다.",
            "data_period": "2026-01-01 ~ 2026-01-31",
            "trade_count": 12,
        }
    })

    profile_type: InvestmentProfileType = Field(description="고정 유형 목록에서 선택한 투자 성향 하나")
    summary: str = Field(description="성향을 설명하는 한 문장")
    data_period: str
    trade_count: int


class InvestmentCoaching(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "concentration_level": "HIGH",
            "largest_holding_name": "PLI",
            "largest_holding_ratio": 58.0,
            "holding_count": 4,
            "coaching_title": "포트폴리오 집중도가 높아요",
            "coaching_message": "PLI 비중이 전체 보유 상품 평가금액의 58%입니다. 다양한 카테고리의 상품도 함께 살펴보세요.",
        }
    })

    concentration_level: Literal["LOW", "MEDIUM", "HIGH"] = Field(description="집중도 구분: LOW, MEDIUM 또는 HIGH")
    largest_holding_name: str
    largest_holding_ratio: float = Field(description="보유 상품 평가금액 합계 대비 최대 단일 상품 비중 (%)")
    holding_count: int
    coaching_title: str
    coaching_message: str


class SuggestedProduct(BaseModel):
    stock_id: int
    name: str
    category: str
    current_price: str
    reason: str


class ProductRecommendations(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "recommendations": [
                {"stock_id": 11, "name": "CloudWorks", "category": "SaaS", "current_price": "7,120 P", "reason": "AI·클라우드 관심 분야와 유사합니다."},
                {"stock_id": 24, "name": "BrainNote", "category": "AI/데이터", "current_price": "8,450 P", "reason": "최근 AI 상품 거래 비중을 반영했습니다."},
            ]
        }
    })

    recommendations: list[SuggestedProduct] = Field(min_length=2, max_length=2)
