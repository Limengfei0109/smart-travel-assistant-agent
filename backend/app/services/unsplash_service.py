from __future__ import annotations

import logging
from typing import Dict, List, Optional

import requests

logger = logging.getLogger(__name__)


class UnsplashService:
    """Unsplash 图片服务。"""

    def __init__(self, access_key: Optional[str], timeout: int = 10):
        self.access_key = access_key
        self.timeout = timeout
        self.base_url = "https://api.unsplash.com"

    def search_photos(self, query: str, per_page: int = 10) -> List[Dict]:
        if not self.access_key:
            return []

        try:
            url = f"{self.base_url}/search/photos"
            params = {
                "query": query,
                "per_page": per_page,
                "client_id": self.access_key,
            }
            response = requests.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()

            data = response.json()
            results = data.get("results", [])
            photos = []
            for result in results:
                photos.append(
                    {
                        "url": result.get("urls", {}).get("regular", ""),
                        "description": result.get("description") or result.get("alt_description") or "",
                        "photographer": result.get("user", {}).get("name", ""),
                    }
                )
            return photos
        except Exception as exc:
            logger.warning("Unsplash search failed: %s", exc)
            return []

    def get_photo_url(self, query: str) -> Optional[str]:
        photos = self.search_photos(query=query, per_page=1)
        if not photos:
            return None
        return photos[0].get("url") or None
