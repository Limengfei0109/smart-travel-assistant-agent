from fastapi import APIRouter

from app.agents.trip_planner_agent import TripPlannerAgent
from app.config import get_settings
from app.models.schemas import TripPlan, TripPlanRequest
from app.services.amap_service import AmapService
from app.services.unsplash_service import UnsplashService

router = APIRouter(prefix="/trip", tags=["trip"])

settings = get_settings()
amap_service = AmapService(api_key=settings.amap_api_key, timeout=settings.request_timeout)
unsplash_service = UnsplashService(access_key=settings.unsplash_access_key, timeout=settings.request_timeout)
trip_planner_agent = TripPlannerAgent(settings=settings, amap_service=amap_service)


@router.post("/plan", response_model=TripPlan)
async def create_trip_plan(request: TripPlanRequest) -> TripPlan:
    trip_plan = trip_planner_agent.plan_trip(request)

    # 为每个景点补齐图片，失败时保持为空，不影响主流程。
    for day in trip_plan.days:
        for attraction in day.attractions:
            if not attraction.image_url:
                image_url = unsplash_service.get_photo_url(f"{attraction.name} {trip_plan.city}")
                attraction.image_url = image_url

    return trip_plan
