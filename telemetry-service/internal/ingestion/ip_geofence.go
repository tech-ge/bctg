package ingestion

import (
	"net"
	"strings"
)

// IsCorporateIP checks whether the client IP matches a registered static office IP
// (exact match or simple CIDR for future expansion).
func IsCorporateIP(clientIP, officeStaticIP string) bool {
	clientIP = strings.TrimSpace(clientIP)
	officeStaticIP = strings.TrimSpace(officeStaticIP)

	if clientIP == "" || officeStaticIP == "" {
		return false
	}

	// Exact match for single static IP
	if clientIP == officeStaticIP {
		return true
	}

	// Optional: treat officeStaticIP as a /32 or simple prefix
	ip := net.ParseIP(clientIP)
	if ip == nil {
		return false
	}

	// Future: support CIDR strings stored in organizations.office_static_ip
	return false
}

// DualLayerPresence returns true only when both IP and GPS geofence succeed.
func DualLayerPresence(ipMatch bool, gpsInsideFence bool) string {
	if ipMatch && gpsInsideFence {
		return "AUTOMATIC_GEO_MATCH"
	}
	if !ipMatch {
		return "FAILED_IP"
	}
	return "FAILED_GPS"
}
