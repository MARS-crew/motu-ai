from dotenv import load_dotenv
from fastapi import FastAPI

from app.routers import investment

load_dotenv()

app = FastAPI(
    title="Motu AI 투자 코치 API",
    summary="체결 내역 기반 투자 성향 분석과 상품 추천 API",
    description=(
        "사용자 Bearer 토큰으로 필요한 투자 데이터를 조회합니다. "
        "투자 성향은 `POST /api/investment/profile`, 포트폴리오 코칭은 "
        "`POST /api/investment/coaching`, 상품 추천은 "
        "`POST /api/investment/recommendations`입니다. 상태 확인은 `GET /health`입니다."
    ),
    version="0.4.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    openapi_tags=[
        {"name": "investment", "description": "체결 내역 기반 투자 성향·코칭·추천 결과"},
        {"name": "health", "description": "서비스 상태 확인"},
    ],
)
app.include_router(investment.router, prefix="/api")


@app.get("/health", tags=["health"], summary="서비스 상태 확인")
async def health() -> dict[str, str]:
    return {"status": "ok"}
