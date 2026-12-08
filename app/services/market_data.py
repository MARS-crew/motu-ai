from typing import Any

import httpx

from app.services.trade_data import get_trade_api_base_url
from app.services.upstream import decode_api_response


async def get_market_products(exclude_stock_ids: set[Any] | None = None, limit: int = 50) -> list[dict[str, Any]]:
    base_url = get_trade_api_base_url()
    exclude_stock_ids = exclude_stock_ids or set()
    async with httpx.AsyncClient(timeout=15.0) as client:
        sectors_response = await client.get(f"{base_url}/api/sectors")
        sectors_payload = decode_api_response(sectors_response)
        sectors = sectors_payload.get("items", []) if isinstance(sectors_payload, dict) else []
        sector_names = {
            sector.get("sectorCode"): sector.get("sectorName")
            for sector in sectors
            if isinstance(sector, dict)
        }

        normalized = []
        cursor = None
        for _ in range(10):
            params: dict[str, Any] = {"sort": "TRADE_AMOUNT", "size": 50}
            if cursor:
                params["cursor"] = cursor
            response = await client.get(f"{base_url}/api/stocks", params=params)
            payload = decode_api_response(response)
            if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
                raise RuntimeError("상품 API가 예상한 items 목록을 반환하지 않았습니다.")
            for item in payload["items"]:
                if not isinstance(item, dict) or item.get("tradeStatus") != "ACTIVE":
                    continue
                if item.get("stockId") in exclude_stock_ids:
                    continue
                name = item.get("name")
                price = item.get("currentPrice")
                category = item.get("sectorName") or sector_names.get(item.get("sectorCode"))
                if name is None or price is None or category is None:
                    continue
                normalized.append({
                    "stock_id": item.get("stockId"),
                    "name": str(name),
                    "category": str(category),
                    "current_price": str(price),
                    "currency": "P",
                })
                if len(normalized) >= limit:
                    break
            cursor = payload.get("nextCursor")
            if len(normalized) >= limit or not cursor:
                break

    if not normalized:
        raise RuntimeError("현재가가 확인되는 거래 가능 상품이 없습니다.")
    return normalized
