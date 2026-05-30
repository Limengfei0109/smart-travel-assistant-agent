from __future__ import annotations

import json
import logging
import math
from datetime import timedelta
from typing import Dict, List, Optional

from app.agents.prompts import PLANNER_AGENT_PROMPT
from app.config import Settings
from app.models.schemas import (
    Attraction,
    Budget,
    DayPlan,
    Hotel,
    Meal,
    TripPlan,
    TripPlanRequest,
    WeatherInfo,
)
from app.services.amap_service import AmapService

try:
    from openai import OpenAI
except Exception:  # pragma: no cover - optional dependency at runtime
    OpenAI = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


class AttractionSearchAgent:
    def __init__(self, amap_service: AmapService) -> None:
        self.amap_service = amap_service

    def run(self, request: TripPlanRequest) -> List[Attraction]:
        keywords = self._build_keywords(request.preferences)
        raw_rows = []
        for keyword in keywords:
            raw_rows.extend(self.amap_service.search_poi(keywords=keyword, city=request.city, limit=8))

        unique: Dict[str, Dict] = {}
        for row in raw_rows:
            name = (row.get("name") or "").strip()
            if name and name not in unique:
                unique[name] = row

        max_items = max(6, request.days * 3)
        attractions: List[Attraction] = []
        for row in list(unique.values())[:max_items]:
            ticket_price = self._estimate_ticket_price(row.get("type", ""), request.budget)
            attractions.append(
                Attraction(
                    name=row.get("name", "未知景点"),
                    address=row.get("address", ""),
                    location=row.get("location"),
                    visit_duration=120,
                    description=f"适合{request.preferences}偏好的推荐景点。",
                    category=row.get("type") or "景点",
                    rating=row.get("rating"),
                    ticket_price=ticket_price,
                )
            )
        return attractions

    @staticmethod
    def _build_keywords(preferences: str) -> List[str]:
        base = ["景点"]
        for item in preferences.replace("，", ",").replace("、", ",").split(","):
            piece = item.strip()
            if piece:
                base.append(piece)

        mapping = {
            "历史": ["博物馆", "古迹"],
            "文化": ["美术馆", "人文景区"],
            "自然": ["公园", "山水景区"],
            "亲子": ["主题乐园", "动物园"],
            "美食": ["美食街", "夜市"],
        }

        expanded = list(base)
        for word in base:
            for key, values in mapping.items():
                if key in word:
                    expanded.extend(values)

        dedup = []
        seen = set()
        for word in expanded:
            if word not in seen:
                dedup.append(word)
                seen.add(word)
        return dedup

    @staticmethod
    def _estimate_ticket_price(attraction_type: str, budget_level: str) -> int:
        baseline = 60
        if any(key in attraction_type for key in ["公园", "步道", "街区"]):
            baseline = 20
        elif any(key in attraction_type for key in ["博物馆", "艺术", "展览"]):
            baseline = 40
        elif any(key in attraction_type for key in ["乐园", "主题"]):
            baseline = 120

        factor = 1.0
        if "经济" in budget_level or "低" in budget_level:
            factor = 0.8
        elif "高" in budget_level or "豪华" in budget_level:
            factor = 1.2
        return int(baseline * factor)


class WeatherQueryAgent:
    def __init__(self, amap_service: AmapService) -> None:
        self.amap_service = amap_service

    def run(self, request: TripPlanRequest) -> List[WeatherInfo]:
        raw = self.amap_service.get_weather(city=request.city)
        weather_rows: List[WeatherInfo] = []
        for idx in range(request.days):
            row = raw[idx] if idx < len(raw) else {}
            plan_date = request.start_date + timedelta(days=idx)
            weather_rows.append(
                WeatherInfo(
                    date=str(row.get("date") or plan_date),
                    day_weather=row.get("day_weather", "多云"),
                    night_weather=row.get("night_weather", "晴"),
                    day_temp=row.get("day_temp", 26),
                    night_temp=row.get("night_temp", 19),
                    wind_direction=row.get("wind_direction", "东南"),
                    wind_power=row.get("wind_power", "3级"),
                )
            )
        return weather_rows


class HotelAgent:
    def __init__(self, amap_service: AmapService) -> None:
        self.amap_service = amap_service

    def run(self, request: TripPlanRequest) -> List[Hotel]:
        keyword = f"{request.accommodation} 酒店"
        raw_rows = self.amap_service.search_poi(keywords=keyword, city=request.city, limit=6)
        cost_per_night = self._estimate_nightly_cost(request.budget, request.accommodation)

        hotels: List[Hotel] = []
        for row in raw_rows:
            hotels.append(
                Hotel(
                    name=row.get("name", "精选酒店"),
                    address=row.get("address", ""),
                    location=row.get("location"),
                    price_range=self._price_range_text(cost_per_night),
                    rating=str(row.get("rating") or "4.3"),
                    distance="距核心景区约2-5公里",
                    type=request.accommodation,
                    estimated_cost=cost_per_night,
                )
            )
        return hotels

    @staticmethod
    def _estimate_nightly_cost(budget_level: str, accommodation: str) -> int:
        if "豪华" in accommodation or "高" in budget_level:
            return 900
        if "中" in budget_level or "舒适" in accommodation:
            return 500
        return 280

    @staticmethod
    def _price_range_text(cost: int) -> str:
        return f"约{max(100, cost - 120)}-{cost + 120}元/晚"


class PlannerAgent:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = None
        if settings.openai_api_key and OpenAI is not None:
            kwargs = {"api_key": settings.openai_api_key}
            if settings.openai_base_url:
                kwargs["base_url"] = settings.openai_base_url
            self.client = OpenAI(**kwargs)

    def run(
        self,
        request: TripPlanRequest,
        attractions: List[Attraction],
        weather_info: List[WeatherInfo],
        hotels: List[Hotel],
    ) -> TripPlan:
        # 仅在基础上下文足够时才让 LLM 规划，避免在 POI 为空时“脑补”跨城市景点。
        use_llm = bool(self.client) and len(attractions) >= max(2, request.days) and len(hotels) >= 1
        if use_llm:
            try:
                llm_trip = self._run_with_llm(request, attractions, weather_info, hotels)
                if llm_trip:
                    return llm_trip
            except Exception as exc:
                logger.warning("LLM planning failed, fallback to rule-based planner: %s", exc)

        return self._run_rule_based(request, attractions, weather_info, hotels)

    def _run_with_llm(
        self,
        request: TripPlanRequest,
        attractions: List[Attraction],
        weather_info: List[WeatherInfo],
        hotels: List[Hotel],
    ) -> Optional[TripPlan]:
        if not self.client:
            return None

        user_payload = {
            "request": request.model_dump(mode="json"),
            "attractions": [a.model_dump(mode="json") for a in attractions[:15]],
            "weather_info": [w.model_dump(mode="json") for w in weather_info],
            "hotels": [h.model_dump(mode="json") for h in hotels[:5]],
        }

        completion = self.client.chat.completions.create(
            model=self.settings.openai_model,
            response_format={"type": "json_object"},
            temperature=0.3,
            messages=[
                {"role": "system", "content": PLANNER_AGENT_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "请生成可直接被 Pydantic TripPlan 解析的 JSON。"
                        "务必确保 days 数组长度等于请求天数，day_index 从 0 开始。\n\n"
                        f"输入数据:\n{json.dumps(user_payload, ensure_ascii=False)}"
                    ),
                },
            ],
        )

        content = completion.choices[0].message.content or "{}"
        payload = json.loads(content)
        trip = TripPlan.model_validate(payload)
        return self._with_budget_fallback(trip, request, hotels)

    def _run_rule_based(
        self,
        request: TripPlanRequest,
        attractions: List[Attraction],
        weather_info: List[WeatherInfo],
        hotels: List[Hotel],
    ) -> TripPlan:
        days: List[DayPlan] = []

        attractions_per_day = max(2, min(3, math.ceil(len(attractions) / request.days)))
        meal_cost_per_day = self._meal_cost_per_day(request.budget)
        transportation_total = self._transport_cost(request.transportation, request.days)

        for idx in range(request.days):
            day_date = request.start_date + timedelta(days=idx)
            start = idx * attractions_per_day
            end = start + attractions_per_day
            selected = attractions[start:end]
            if not selected and attractions:
                selected = [attractions[idx % len(attractions)]]

            hotel = hotels[idx % len(hotels)] if hotels else None
            meals = [
                Meal(type="breakfast", name="酒店早餐或本地早餐店", estimated_cost=int(meal_cost_per_day * 0.2)),
                Meal(type="lunch", name="人气本地餐馆", estimated_cost=int(meal_cost_per_day * 0.4)),
                Meal(type="dinner", name="特色餐厅", estimated_cost=int(meal_cost_per_day * 0.4)),
            ]

            day_description = (
                f"第{idx + 1}天以{request.preferences}主题游览为主，"
                f"建议使用{request.transportation}串联景点，控制步行与换乘节奏。"
            )

            days.append(
                DayPlan(
                    date=str(day_date),
                    day_index=idx,
                    description=day_description,
                    transportation=request.transportation,
                    accommodation=request.accommodation,
                    hotel=hotel,
                    attractions=selected,
                    meals=meals,
                )
            )

        budget = self._calculate_budget(days=days, transportation_total=transportation_total)
        overall = self._build_overall_suggestions(request, weather_info)

        return TripPlan(
            city=request.city,
            start_date=str(request.start_date),
            end_date=str(request.end_date),
            days=days,
            weather_info=weather_info,
            overall_suggestions=overall,
            budget=budget,
        )

    def _with_budget_fallback(self, trip: TripPlan, request: TripPlanRequest, hotels: List[Hotel]) -> TripPlan:
        # LLM 输出常见缺失：budget 或字段不全，这里统一补齐。
        if not trip.budget:
            days = trip.days or []
            if not days:
                trip = self._run_rule_based(request, [], trip.weather_info, hotels)
                return trip
            trip.budget = self._calculate_budget(
                days=days,
                transportation_total=self._transport_cost(request.transportation, request.days),
            )
        return trip

    @staticmethod
    def _meal_cost_per_day(budget_level: str) -> int:
        if "高" in budget_level or "豪华" in budget_level:
            return 360
        if "中" in budget_level:
            return 220
        return 140

    @staticmethod
    def _transport_cost(transportation: str, days: int) -> int:
        if "打车" in transportation or "租车" in transportation:
            return 220 * days
        if "地铁" in transportation or "公共" in transportation:
            return 70 * days
        return 100 * days

    @staticmethod
    def _calculate_budget(days: List[DayPlan], transportation_total: int) -> Budget:
        total_attractions = sum(a.ticket_price for day in days for a in day.attractions)
        total_hotels = sum((day.hotel.estimated_cost if day.hotel else 0) for day in days)
        total_meals = sum(meal.estimated_cost for day in days for meal in day.meals)
        total = total_attractions + total_hotels + total_meals + transportation_total
        return Budget(
            total_attractions=total_attractions,
            total_hotels=total_hotels,
            total_meals=total_meals,
            total_transportation=transportation_total,
            total=total,
        )

    @staticmethod
    def _build_overall_suggestions(request: TripPlanRequest, weather_info: List[WeatherInfo]) -> str:
        weather_tip = "旅途中注意补水和防晒。"
        if any("雨" in w.day_weather or "雨" in w.night_weather for w in weather_info):
            weather_tip = "预计有降雨，建议携带雨具并预留室内备选景点。"

        return (
            f"本次{request.days}天{request.city}行程以{request.preferences}为主线，"
            f"优先采用{request.transportation}出行。{weather_tip}"
        )


class TripPlannerAgent:
    """多 Agent 编排器。"""

    def __init__(self, settings: Settings, amap_service: AmapService) -> None:
        self.attraction_agent = AttractionSearchAgent(amap_service)
        self.weather_agent = WeatherQueryAgent(amap_service)
        self.hotel_agent = HotelAgent(amap_service)
        self.planner_agent = PlannerAgent(settings)

    def plan_trip(self, request: TripPlanRequest) -> TripPlan:
        attractions = self.attraction_agent.run(request)
        weather = self.weather_agent.run(request)
        hotels = self.hotel_agent.run(request)
        return self.planner_agent.run(
            request=request,
            attractions=attractions,
            weather_info=weather,
            hotels=hotels,
        )
