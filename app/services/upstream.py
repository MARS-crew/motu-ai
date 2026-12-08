from typing import Any

import httpx


def decode_api_response(response: httpx.Response) -> Any:
    if response.status_code in (401, 403):
        raise ValueError("투자 API 토큰이 만료되었거나 계정 데이터 조회 권한이 없습니다.")
    response.raise_for_status()
    payload = response.json()

    # The MOTU API wraps successful responses in {success: true, data: ...}.
    # Unwrap repeatedly in case a gateway or controller added another envelope.
    for _ in range(5):
        if not isinstance(payload, dict) or "success" not in payload:
            break
        if not payload["success"]:
            error = payload.get("error") or {}
            code = error.get("code", "UPSTREAM_API_ERROR")
            message = error.get("message", "투자 데이터 API 요청에 실패했습니다.")
            if code.startswith("AUTH_"):
                raise ValueError(message)
            raise RuntimeError(f"{code}: {message}")
        payload = payload.get("data")

    # Keep compatibility with endpoints that return a plain JSON body.
    return payload
