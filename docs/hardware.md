# Hardware Specifications to Confirm with Vendors (`docs/hardware.md`)

> No vendor prices are invented. All specifications below are **requirements to confirm (`TODO`)** during site survey and procurement. Every reading for a single vehicle pass must share NTP/PTP-synchronised UTC timestamps and one `pass_id`.

## Per Screening Lane Inventory

| Device | Interface Adapter | Key Specs to Confirm with Vendors (`TODO`) |
| --- | --- | --- |
| **ANPR camera + IR illumination** | `AnprCameraAdapter` | Resolution, shutter speed for moving heavy vehicles, IR wavelength (850nm/940nm), IP67/IK10 rating, PoE+, glare/rain handling, RTSP/ONVIF + trigger sync |
| **Visible cameras (left & right sides, front/rear)** | `VisibleCameraAdapter` | Global shutter, frame rate, lens FOV covering wheels + engine outer panels, calibrated mounting bracket for homography stability, IP67 |
| **Radiometric thermal cameras (L wheels, R wheels, engine zone)** | `ThermalCameraAdapter` | **Must output per-pixel radiometric temperature (float32 / 16-bit raw °C/K, NOT colourised JPEG/H.264).** Confirm NETD, sensor resolution (e.g. 384×288 or 640×480), spectral band (LWIR 8–14 µm), calibration interval, emissivity presets, measurement range (-20 °C to ≥400 °C) |
| **Vehicle trigger sensor & speed radar** | `TriggerRadarAdapter` | Detection latency, accuracy at 5–100 km/h, hardware trigger pulse out for camera sync, multi-lane separation |
| **Weigh-in-motion (WIM) unit** | `WimAdapter` | Single/tandem/tridem axle load accuracy class, operating speed band, temperature compensation, periodic static-weighbridge calibration SOP |
| **Ambient temperature & weather sensor** | `WeatherAdapter` | Air temp, humidity, wind, rain status, solar radiation (affects baseline `ambient_band`) |
| **Microphone array (later phase)** | `AcousticAdapter` (stub) | Weatherproof housing, sampling rate, roadside noise suppression specs |
| **Edge computer, network link & UPS** | Edge Agent | GPU VRAM/TDP for real-time YOLO + thermal processing, industrial temp range, SSD encryption, TPM 2.0 for device keys, dual-link failover (fibre/4G/5G), UPS runtime (`TODO` minutes) |

## Site Placement Rules
- **Sharp curves & bridges:** Screening gantry **must** be placed upstream before the hazard with a safe inspection bay (`safe_pullover_area: true`). Cameras mounted directly on the curve or bridge deck are `monitoring_only: true`.
- **Straight roads:** Placed upstream of a safe checking bay; also collects confirmed-normal baseline passes.
