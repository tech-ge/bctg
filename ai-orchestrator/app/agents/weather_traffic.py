"""
Weather & Traffic Intelligence Engine
- Predictive weather (cached + external API placeholder)
- Congestion derived from fleet speed / path telemetry
- Traffic-light duration logging
- 200 m venue proximity monitoring
"""

from datetime import datetime, timedelta
from typing import Dict, Any, List
from pymongo import MongoClient
import os
import hashlib

class WeatherTrafficEngine:
    def __init__(self, mongo_uri: str = None):
        self.mongo_uri = mongo_uri or os.getenv(
            "MONGO_URI",
            "mongodb://techgeo_admin:techgeo_secure_password_2026@localhost:27017/"
        )
        self.client = MongoClient(self.mongo_uri)
        self.db = self.client["techgeo_logs"]
        self.weather = self.db["weather_cache"]
        self.traffic = self.db["traffic_route_logs"]
        self.venue = self.db["venue_proximity"]

    def _location_hash(self, lat: float, lng: float) -> str:
        return hashlib.sha256(f"{lat:.4f},{lng:.4f}".encode()).hexdigest()[:16]

    def get_prediction(self, lat: float, lng: float, hours_ahead: int = 6) -> Dict[str, Any]:
        loc_hash = self._location_hash(lat, lng)

        # Check cache first
        cached = self.weather.find_one({
            "location_hash": loc_hash,
            "expires_at": {"$gt": datetime.utcnow().isoformat()}
        })
        if cached:
            weather = cached["prediction"]
        else:
            # Placeholder – in production call OpenWeather / Kenya Met
            weather = {
                "summary": "Partly cloudy",
                "temp_c": 24.5,
                "precip_prob": 0.15,
                "wind_kmh": 12,
                "hours_ahead": hours_ahead,
                "source": "SIMULATED"
            }
            self.weather.insert_one({
                "location_hash": loc_hash,
                "lat": lat,
                "lng": lng,
                "prediction": weather,
                "expires_at": (datetime.utcnow() + timedelta(minutes=30)).isoformat()
            })

        # Congestion from recent fleet telemetry in the area
        recent = list(self.traffic.find({
            "geohash": {"$regex": f"^{loc_hash[:6]}"},
            "timestamp": {"$gt": (datetime.utcnow() - timedelta(minutes=15)).isoformat()}
        }).limit(50))

        avg_speed = 0.0
        if recent:
            speeds = [r.get("speed_kmh", 30) for r in recent]
            avg_speed = sum(speeds) / len(speeds)

        if avg_speed < 10:
            congestion = "HIGH"
            delay_estimate_min = 18
        elif avg_speed < 25:
            congestion = "MEDIUM"
            delay_estimate_min = 8
        else:
            congestion = "LOW"
            delay_estimate_min = 2

        return {
            "location": {"lat": lat, "lng": lng},
            "weather": weather,
            "traffic": {
                "congestion": congestion,
                "avg_speed_kmh": round(avg_speed, 1),
                "estimated_delay_min": delay_estimate_min,
                "samples": len(recent)
            },
            "timestamp": datetime.utcnow().isoformat()
        }

    def log_route(self, user_id: str, lat: float, lng: float, speed_kmh: float,
                  path_points: List[Dict] = None, traffic_light_stop_sec: int = 0):
        """Log live path / shortcut / traffic-light duration for future prediction."""
        entry = {
            "user_id": user_id,
            "geohash": self._location_hash(lat, lng),
            "lat": lat,
            "lng": lng,
            "speed_kmh": speed_kmh,
            "path_points": path_points or [],
            "traffic_light_stop_sec": traffic_light_stop_sec,
            "timestamp": datetime.utcnow().isoformat()
        }
        self.traffic.insert_one(entry)
        return {"status": "ROUTE_LOGGED"}

    def monitor_venue_proximity(self, venue_id: str, user_id: str,
                                venue_lat: float, venue_lng: float,
                                user_lat: float, user_lng: float,
                                radius_m: int = 200) -> Dict[str, Any]:
        """200 m radius monitoring so parties can see each other when close."""
        # Haversine approximation (simplified)
        from math import radians, cos, sin, asin, sqrt
        def haversine(lat1, lon1, lat2, lon2):
            R = 6371000  # metres
            dlat = radians(lat2 - lat1)
            dlon = radians(lon2 - lon1)
            a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
            return 2 * R * asin(sqrt(a))

        distance = haversine(venue_lat, venue_lng, user_lat, user_lng)
        inside = distance <= radius_m

        self.venue.update_one(
            {"venue_id": venue_id, "user_id": user_id},
            {"$set": {
                "distance_m": round(distance, 1),
                "inside_200m": inside,
                "last_seen": datetime.utcnow().isoformat()
            }},
            upsert=True
        )
        return {
            "venue_id": venue_id,
            "user_id": user_id,
            "distance_m": round(distance, 1),
            "inside_200m": inside
        }
