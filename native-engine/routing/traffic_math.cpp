// TechGeo – Congestion & traffic-light duration helpers
// Used by telemetry service and Shadow Student predictions

#include <cmath>

namespace techgeo {

double estimate_delay_minutes(double avg_speed_kmh, double free_flow_speed_kmh = 40.0) {
    if (avg_speed_kmh <= 0.1) return 30.0;
    double ratio = free_flow_speed_kmh / avg_speed_kmh;
    if (ratio < 1.2) return 1.0;
    if (ratio < 2.0) return 8.0;
    return 18.0;
}

} // namespace techgeo
