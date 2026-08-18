import os
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://techgeo_admin:techgeo_secure_password_2026@localhost:27017/"
)
POSTGRES_URI = os.getenv(
    "POSTGRES_URI",
    "postgresql://techgeo_admin:techgeo_secure_password_2026@localhost:5432/techgeo_db"
)
AI_SUSPENSION_DAYS = 2
TELEPORT_THRESHOLD_KMH = 800.0
GEOFENCE_DEFAULT_M = 50
VENUE_PROXIMITY_M = 200
