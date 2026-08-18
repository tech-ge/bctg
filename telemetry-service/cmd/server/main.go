package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"time"
)

type TelemetryPayload struct {
	UserID     string  `json:"user_id"`
	Latitude   float64 `json:"latitude"`
	Longitude  float64 `json:"longitude"`
	SpeedKmH   float64 `json:"speed_kmh"`
	ClientIP   string  `json:"client_ip"`
	DeviceUUID string  `json:"device_uuid"`
	Timestamp  int64   `json:"timestamp"`
	IsMock     bool    `json:"is_mock_location"`
}

type TelemetryResponse struct {
	Status         string `json:"status"`
	CongestionRisk string `json:"congestion_risk"`
	NearVenue200m  bool   `json:"near_venue_200m"`
	FraudFlag      bool   `json:"fraud_flag,omitempty"`
	Action         string `json:"action,omitempty"`
}

func handleTelemetry(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var data TelemetryPayload
	if err := json.NewDecoder(r.Body).Decode(&data); err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}

	// Simple Live Congestion Detector Logic
	congestion := "LOW"
	if data.SpeedKmH < 10.0 {
		congestion = "HIGH_TRAFFIC_CONGESTION"
	} else if data.SpeedKmH < 25.0 {
		congestion = "MEDIUM"
	}

	// Basic fraud hint (full logic lives in AI Orchestrator)
	fraud := data.IsMock || data.SpeedKmH > 800.0
	action := ""
	if fraud {
		action = "ENFORCE_2DAY_AI_SUSPENSION"
	}

	resp := TelemetryResponse{
		Status:         "TELEMETRY_LOGGED",
		CongestionRisk: congestion,
		NearVenue200m:  true, // Calculated by spatial math engine in production
		FraudFlag:      fraud,
		Action:         action,
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(resp)
}

func main() {
	http.HandleFunc("/api/v1/telemetry", handleTelemetry)
	http.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"status":"ok"}`))
	})

	fmt.Println("TechGeo Telemetry Service [Go] running on port 8080...")
	server := &http.Server{
		Addr:         ":8080",
		ReadTimeout:  5 * time.Second,
		WriteTimeout: 10 * time.Second,
	}
	server.ListenAndServe()
}
