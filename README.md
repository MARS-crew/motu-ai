# Motu AI 투자 코치

FastAPI가 사용자 투자 API의 체결 내역을 읽고, Gemini가 투자 성향 유형 하나·한 줄 요약·코칭과 상품 2개를 구성하는 API 서비스입니다.

## 실행하기

1. `uv`와 Python 3.10 이상을 준비합니다. 프로젝트 폴더에서 아래 명령으로 `.venv`를 만들고 패키지를 설치합니다.

   ```powershell
   uv sync
   ```

2. `.env.example`을 `.env`로 복사하고 Google AI Studio에서 발급한 `GEMINI_API_KEY`와 사용할 `GEMINI_MODEL`을 설정합니다.

   ```powershell
   Copy-Item .env.example .env
   ```

3. 서버를 실행합니다. `uv run`이 프로젝트 가상환경을 사용합니다.

   ```powershell
   uv run uvicorn app.main:app --reload
   ```

서비스는 API 전용입니다. Swagger UI는 `http://127.0.0.1:8000/docs`, ReDoc은 `/redoc`, OpenAPI JSON은 `/openapi.json`, 상태 확인은 `/health`에서 볼 수 있습니다.

## AI 분석 API

세 API는 각각 필요한 투자 데이터를 조회해 JSON으로 반환합니다. `/docs`에서 `Try it out`으로 호출하거나 프런트엔드에서 POST 요청을 보내세요.

| API | 입력 조건 | 결과 |
|---|---|---|
| `POST /api/investment/profile` | 체결 주문 10건 이상 | 고정된 투자 성향 유형 하나, 한 줄 요약 |
| `POST /api/investment/coaching` | 보유 상품 1개 이상 | 최대 종목 집중도, 낮음·중간·높음 구분, 코칭 |
| `POST /api/investment/recommendations` | 보유 또는 관심 상품 1개 이상 | 연관 상품 2개, 카테고리, 현재가, 추천 근거 |

투자 성향 분석 요청 예시:

```json
{
  "access_token": "your-investment-api-access-token",
  "from_date": "2026-01-01",
  "to_date": "2026-01-31"
}
```

코칭과 상품 추천 요청은 `access_token`만 전달합니다. 체결 기간을 생략하면 이번 달 1일부터 오늘까지 조회합니다.

성향 유형은 `InvestmentProfileType`에 고정 목록으로 정의합니다: 안정 추구형, 균형 추구형, 성장 추구형, 수익 추구형, 분산 투자형, 집중 투자형, 단기 매매형, 장기 보유형. Gemini는 이 목록 중 하나만 선택하며 유형을 임의로 추가하지 않습니다.

## 투자 데이터 연동

- API 요청 본문으로 전달된 Bearer 토큰을 사용해 `GET /api/trade-histories/filled-orders`를 호출합니다.
- upstream 성공 응답은 공통 래퍼 `{ "success": true, "data": ... }`에서 `data`를 꺼내 처리합니다.
- 기간은 `from`, `to` (한국 날짜)를 전달하며, 페이지당 50건씩 최대 10페이지를 읽습니다.
- 투자 성향 API는 체결 주문이 10건 미만이면 HTTP 422와 함께 `AI가 분석할 투자 내역이 부족해요.\n더 많은 투자 활동을 통해 AI 분석 결과를 받아보세요.`를 반환합니다. 기준은 `.env`의 `MIN_FILLED_ORDERS`로 조정할 수 있습니다.
- 포트폴리오 코칭의 집중도는 전체 보유 상품 평가금액 합계 중 가장 큰 단일 종목의 비중으로 계산합니다. 30% 미만은 낮음, 30% 이상 50% 미만은 중간, 50% 이상은 높음입니다.
- 상품 추천은 보유·관심 상품을 기반으로 하고, 거래대금 순 공개 상품 목록에서 이미 보유하거나 관심 등록한 상품을 제외해 후보를 고릅니다. 최근 체결 내역 최대 50건 중 현재 상품 카탈로그에서 카테고리를 확인할 수 있는 주문의 AI 카테고리 거래 금액 비중을 참고합니다.
- 카테고리는 공개 `GET /api/sectors`, 추천 후보와 현재가는 공개 `GET /api/stocks?sort=TRADE_AMOUNT&size=50`에서 커서 페이지로 최대 200개까지 가져옵니다. Gemini 후보에서는 보유·관심 상품을 제외한 최대 50개를 사용합니다. 거래 상태가 `ACTIVE`이고 현재가가 있는 상품만 후보이며 가격 단위는 `P`(포인트)입니다.
- 토큰은 서버 파일에 저장하지 않고 해당 요청의 upstream 인증 헤더에만 사용합니다. AI에는 토큰을 보내지 않습니다.
- AI는 상품 인덱스와 추천 근거만 고르고, 실제 이름·카테고리·현재가는 백엔드가 API 응답에서 채워 허위 가격이 표시되지 않게 합니다.
- API 문서: [상품·카테고리](https://github.com/MARS-crew/motu-backend/blob/dev/docs/api/stocks.md), [차트·시세](https://github.com/MARS-crew/motu-backend/blob/dev/docs/api/charts.md), [체결 주문](https://github.com/MARS-crew/motu-backend/blob/dev/docs/api/trade-histories.md).

## 구성

```text
app/
├── main.py                     # FastAPI 앱과 Swagger/OpenAPI 설정
├── routers/investment.py       # 투자 코치 엔드포인트
├── schemas/investment.py       # 요청·응답 스키마
├── services/account_data.py    # 포트폴리오·관심상품 조회
├── services/trade_data.py      # 체결 내역 API 호출
├── services/market_data.py     # 상품·현재가 API 호출
├── services/investment.py      # Gemini 구조화 출력 공통 처리
├── services/investment_profile.py # 투자 성향 분석
├── services/investment_coach.py # 포트폴리오 집중도 코칭
└── services/investment_recommendations.py # 개인화 상품 추천
```
