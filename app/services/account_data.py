from typing import Any

import httpx

from app.services.trade_data import get_trade_api_base_url
from app.services.upstream import decode_api_response


async def _get_json(path: str, token: str, params: dict[str, Any] | None = None) -> Any:
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            f"{get_trade_api_base_url()}{path}",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
        )
        return decode_api_response(response)


async def get_portfolio(token: str) -> dict[str, Any]:
    payload = await _get_json("/api/portfolio", token)
    portfolio = _find_portfolio(payload)
    if portfolio is None:
        if isinstance(payload, dict):
            keys = ", ".join(str(key) for key in payload.keys()) or "없음"
            actual = f"객체 (필드: {keys})"
        else:
            actual = type(payload).__name__
        raise RuntimeError(
            "포트폴리오 API에서 holdings 배열을 찾지 못했습니다. "
            f"응답 구조: {actual}. 서버를 재시작한 뒤 다시 요청해 주세요."
        )
    return portfolio


def _find_portfolio(payload: Any) -> dict[str, Any] | None:
    current = payload
    for _ in range(5):
        if isinstance(current, dict) and isinstance(current.get("holdings"), list):
            return current
        if not isinstance(current, dict):
            return None
        current = next(
            (current[key] for key in ("data", "portfolio", "result") if isinstance(current.get(key), dict)),
            None,
        )
        if current is None:
            return None
    return None


async def get_wishlist(token: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    cursor = None
    for _ in range(10):
        params: dict[str, Any] = {"size": 50}
        if cursor:
            params["cursor"] = cursor
        payload = await _get_json("/api/wishlists", token, params)
        if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
            raise RuntimeError("관심상품 API 응답 형식이 올바르지 않습니다.")
        items.extend(item for item in payload["items"] if isinstance(item, dict))
        cursor = payload.get("nextCursor")
        if not cursor:
            break
    return items
