from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)


class AmapService:
    """高德地图服务封装，支持 POI 搜索与天气查询。"""

    def __init__(self, api_key: Optional[str], timeout: int = 10) -> None:
        self.api_key = api_key
        self.timeout = timeout
        self.base_url = "https://restapi.amap.com/v3"

    def search_poi(self, keywords: str, city: str, limit: int = 10) -> List[Dict[str, Any]]:
        if not self.api_key:
            return self._mock_poi(keywords=keywords, city=city, limit=limit)

        try:
            query_plans = [
                {"keywords": keywords, "city": city},
                {"keywords": f"{city}{keywords}", "city": city},
                {"keywords": f"{city} {keywords}", "city": city},
            ]

            for plan in query_plans:
                results = self._query_poi(plan=plan, limit=limit)
                if results:
                    return results

            around_results = self._query_poi_around_city(city=city, keywords=keywords, limit=limit)
            if around_results:
                return around_results

            # key 可用但当前检索无命中时，统一返回空列表，交由上层策略处理。
            return []
        except Exception as exc:
            logger.warning("Amap POI search failed, fallback to mock. err=%s", exc)
            return self._mock_poi(keywords=keywords, city=city, limit=limit)

    def _query_poi(self, plan: Dict[str, str], limit: int) -> List[Dict[str, Any]]:
        url = f"{self.base_url}/place/text"
        params = {
            "keywords": plan.get("keywords", ""),
            "offset": limit,
            "page": 1,
            "extensions": "all",
            "output": "json",
            "key": self.api_key,
        }
        city = plan.get("city")
        if city:
            params["city"] = city

        response = requests.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        payload = response.json()
        pois = payload.get("pois", []) or []

        results: List[Dict[str, Any]] = []
        for poi in pois:
            location = self._parse_location(poi.get("location", ""))
            results.append(
                {
                    "name": poi.get("name", ""),
                    "address": poi.get("address", ""),
                    "location": location,
                    "type": poi.get("type", ""),
                    "rating": self._parse_rating(poi.get("biz_ext", {}).get("rating")),
                }
            )
        return results

    def _query_poi_around_city(self, city: str, keywords: str, limit: int) -> List[Dict[str, Any]]:
        center = self._geocode_city_center(city=city)
        if not center:
            return []

        url = f"{self.base_url}/place/around"
        params = {
            "location": f"{center['longitude']},{center['latitude']}",
            "keywords": keywords,
            "radius": 30000,
            "offset": limit,
            "page": 1,
            "extensions": "all",
            "output": "json",
            "key": self.api_key,
        }
        response = requests.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        payload = response.json()
        pois = payload.get("pois", []) or []

        rows: List[Dict[str, Any]] = []
        for poi in pois:
            location = self._parse_location(poi.get("location", ""))
            rows.append(
                {
                    "name": poi.get("name", ""),
                    "address": poi.get("address", ""),
                    "location": location,
                    "type": poi.get("type", ""),
                    "rating": self._parse_rating(poi.get("biz_ext", {}).get("rating")),
                }
            )
        return rows

    def _geocode_city_center(self, city: str) -> Optional[Dict[str, float]]:
        url = f"{self.base_url}/geocode/geo"
        params = {
            "address": city,
            "output": "json",
            "key": self.api_key,
        }
        response = requests.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        payload = response.json()
        geocodes = payload.get("geocodes", []) or []
        if not geocodes:
            return None
        return self._parse_location(geocodes[0].get("location", ""))

    def get_weather(self, city: str) -> List[Dict[str, Any]]:
        if not self.api_key:
            return self._mock_weather(city=city)

        try:
            url = f"{self.base_url}/weather/weatherInfo"
            params = {
                "city": city,
                "extensions": "all",
                "output": "json",
                "key": self.api_key,
            }
            response = requests.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            payload = response.json()

            forecasts = payload.get("forecasts", [])
            if not forecasts:
                return self._mock_weather(city=city)

            casts = forecasts[0].get("casts", [])
            result = []
            for cast in casts:
                result.append(
                    {
                        "date": cast.get("date", ""),
                        "day_weather": cast.get("dayweather", ""),
                        "night_weather": cast.get("nightweather", ""),
                        "day_temp": cast.get("daytemp", 0),
                        "night_temp": cast.get("nighttemp", 0),
                        "wind_direction": cast.get("daywind", ""),
                        "wind_power": cast.get("daypower", ""),
                    }
                )
            return result
        except Exception as exc:
            logger.warning("Amap weather query failed, fallback to mock. err=%s", exc)
            return self._mock_weather(city=city)

    @staticmethod
    def _parse_location(location: str) -> Optional[Dict[str, float]]:
        if not location:
            return None
        try:
            lng_str, lat_str = location.split(",")
            return {"longitude": float(lng_str), "latitude": float(lat_str)}
        except Exception:
            return None

    @staticmethod
    def _parse_rating(value: Any) -> Optional[float]:
        try:
            if value in (None, "", "0"):
                return None
            return float(value)
        except Exception:
            return None

    @staticmethod
    def _mock_poi(keywords: str, city: str, limit: int) -> List[Dict[str, Any]]:
        seed = [
            {"name": f"{city}博物馆", "address": f"{city}中心城区", "type": "文化场馆", "rating": 4.7},
            {"name": f"{city}古城步道", "address": f"{city}老城区", "type": "历史街区", "rating": 4.5},
            {"name": f"{city}城市公园", "address": f"{city}滨河路", "type": "自然风光", "rating": 4.4},
            {"name": f"{city}{keywords}精选馆", "address": f"{city}文旅街", "type": "主题景点", "rating": 4.3},
            {"name": f"{city}地标广场", "address": f"{city}主干道", "type": "城市地标", "rating": 4.2},
        ]

        # 给 mock 数据附一组可视化坐标，方便前端地图渲染。
        base_lng, base_lat = 116.397, 39.908
        rows = []
        for idx, item in enumerate(seed[: max(1, min(limit, len(seed))) ]):
            rows.append(
                {
                    **item,
                    "location": {
                        "longitude": round(base_lng + idx * 0.02, 6),
                        "latitude": round(base_lat + idx * 0.015, 6),
                    },
                }
            )
        return rows

    @staticmethod
    def _mock_weather(city: str) -> List[Dict[str, Any]]:
        del city
        return [
            {
                "date": "2026-06-01",
                "day_weather": "晴",
                "night_weather": "多云",
                "day_temp": 28,
                "night_temp": 20,
                "wind_direction": "东南",
                "wind_power": "3级",
            },
            {
                "date": "2026-06-02",
                "day_weather": "多云",
                "night_weather": "小雨",
                "day_temp": 26,
                "night_temp": 19,
                "wind_direction": "东",
                "wind_power": "2-3级",
            },
            {
                "date": "2026-06-03",
                "day_weather": "小雨",
                "night_weather": "阴",
                "day_temp": 24,
                "night_temp": 18,
                "wind_direction": "东北",
                "wind_power": "2级",
            },
            {
                "date": "2026-06-04",
                "day_weather": "阴",
                "night_weather": "多云",
                "day_temp": 25,
                "night_temp": 19,
                "wind_direction": "北",
                "wind_power": "2级",
            },
        ]
