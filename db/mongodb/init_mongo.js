// TechGeo MongoDB Gold Log & Telemetry Database Initialization
// Phase 1 + scaffolding for activity, traffic, weather, voice

db = db.getSiblingDB('techgeo_logs');

// Authenticate as root (runs in init context)
db.createUser({
  user: "techgeo_admin",
  pwd: "techgeo_secure_password_2026",
  roles: [{ role: "readWrite", db: "techgeo_logs" }]
});

// Core collections
db.createCollection('activity_gold_logs');      // Intent + location + context for Shadow Student
db.createCollection('traffic_route_logs');      // Live path, congestion, traffic-light durations
db.createCollection('weather_cache');           // Predictive weather snapshots
db.createCollection('voice_models');            // Account-bound voice clone metadata (no raw audio)
db.createCollection('emergency_events');        // Accident / health / unusual activity logs
db.createCollection('venue_proximity');         // 200 m radius monitoring for appointments

// Indexes for high-speed chronological & spatial training extraction
db.activity_gold_logs.createIndex({ "user_id": 1, "timestamp": -1 });
db.activity_gold_logs.createIndex({ "intent": "text" });

db.traffic_route_logs.createIndex({ "geohash": 1, "timestamp": -1 });
db.traffic_route_logs.createIndex({ "user_id": 1, "timestamp": -1 });

db.weather_cache.createIndex({ "location_hash": 1, "expires_at": 1 });
db.voice_models.createIndex({ "user_id": 1 }, { unique: true });
db.emergency_events.createIndex({ "user_id": 1, "timestamp": -1 });
db.venue_proximity.createIndex({ "venue_id": 1, "user_id": 1 });

print("TechGeo MongoDB Gold Log & Telemetry Database Initialized Successfully.");
