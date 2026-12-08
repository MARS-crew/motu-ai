import json
import logging
import os
from typing import TypeVar

from google import genai
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger(__name__)


async def generate_structured_response(*, system_instruction: str, payload: dict, response_model: type[T]) -> T:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "your-gemini-api-key-here":
        raise RuntimeError("GEMINI_API_KEY를 .env 파일에 설정해 주세요.")

    try:
        async with genai.Client(api_key=api_key).aio as client:
            response = await client.models.generate_content(
                model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
                contents=json.dumps(payload, ensure_ascii=False),
                config={
                    "system_instruction": system_instruction,
                    "response_mime_type": "application/json",
                    "response_json_schema": response_model.model_json_schema(),
                },
            )
    except Exception as exc:
        error_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        logger.warning("Gemini request failed: type=%s code=%s", type(exc).__name__, error_code)
        code_text = f", code={error_code}" if error_code is not None else ""
        raise RuntimeError(f"Gemini API 요청 실패 ({type(exc).__name__}{code_text}).") from exc
    if not response.text:
        raise RuntimeError("Gemini 분석 결과가 비어 있습니다.")
    try:
        return response_model.model_validate_json(response.text)
    except Exception as exc:
        logger.warning("Gemini JSON schema validation failed: type=%s", type(exc).__name__)
        raise RuntimeError(f"Gemini 응답 형식이 스키마와 맞지 않습니다 ({type(exc).__name__}).") from exc


class InsufficientTradeDataError(Exception):
    """The user has not reached the minimum filled-order count."""


class InsufficientHoldingsError(Exception):
    """Portfolio coaching requires at least one holding."""


class InsufficientRecommendationBasisError(Exception):
    """Recommendations require a holding or a watchlisted product."""
