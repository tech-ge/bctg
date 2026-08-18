#ifndef TECHGEO_C_API_H
#define TECHGEO_C_API_H

#ifdef __cplusplus
extern "C" {
#endif

/* Low-level audio capture / playback for on-device voice & health models */
int techgeo_pcm_capture_start(int sample_rate, int channels);
int techgeo_pcm_capture_stop(void);
int techgeo_pcm_playback(const short* buffer, int frames);

/* Hardware sensor fusion (accel, gyro, PPG) */
int techgeo_sensor_read_raw(float* out_accel, float* out_gyro, float* out_ppg);

/* SIM / radio control for workload enforcement (rest policy) */
int techgeo_sim_lock(int enable);

#ifdef __cplusplus
}
#endif

#endif /* TECHGEO_C_API_H */
