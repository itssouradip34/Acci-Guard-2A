# KRSIP: functionality and working

Kolkata Road Safety Intelligence Platform. This describes the planned design. It is not yet built or validated.

## 1. Purpose

KRSIP screens heavy vehicles **before** they reach sharp curves, bridges and high-risk straight roads. It finds possible faults, scores the risk and refers the vehicle to a human officer. It never fines or stops a vehicle by itself.

## 2. How it works

```mermaid
flowchart TD
    A[Vehicle reaches screening point] --> B[Trigger creates one pass ID]
    B --> C[Cameras and sensors capture data]
    C --> D[Plate read and records looked up]
    C --> E[Engine, wheels, load and visual checks]
    D --> F[Risk engine]
    E --> F
    F --> G{Risk level and coverage}
    G --> H[Officer dashboard]
    H --> I[Officer checks and confirms or dismisses]
    I --> J[Outcome saved for evaluation]
```

1. A trigger sensor detects the vehicle and opens a pass record.
2. Cameras, the weighing unit and weather sensor capture readings with matching timestamps.
3. The plate is read and vehicle records are retrieved (mock data in the prototype).
4. Each module produces its own result and confidence.
5. The risk engine combines the results and explains the score.
6. An officer reviews the alert, inspects the vehicle if needed and records the outcome.

## 3. Functions

| Module | What it checks | Result | Main limit |
| --- | --- | --- | --- |
| Number plate | Registration number | Plate and confidence | Dirty or damaged plates |
| Records | Category, fitness, PUC, insurance, permitted weight, history | Vehicle profile | Real access needs authorisation |
| Engine thermal | Outer heat pattern of the engine zone | Engine rating | Zone may be hidden |
| Wheel thermal | Each hub, brake area and tyre | Wheel rating | Depends on speed and recent braking |
| Load | Measured against permitted weight | Overload flag and margin | Needs calibration |
| Visual condition | Visible wheel, tyre and body defects | Defect list | Cannot see internal damage |
| Smoke | Visible excessive smoke | "Check required" | Does not prove an emission violation |
| Acoustic (later) | Unusual vehicle sounds | Anomaly score | Roadside noise |

Driver and helper monitoring is a later phase and is not part of this prototype.

## 4. Thermal checking

Engine and wheels are rated **separately** and never averaged together.

**Engine:** The system identifies the vehicle type and looks up where its engine sits (front, under cab, mid or rear). It reads that area with a radiometric thermal camera.

**Wheels:** Each wheel is measured separately and compared with the opposite wheel, other axles and similar vehicles. A very hot wheel is flagged. After a braking zone, an unusually cold wheel is flagged too, as its brake may not be working.

**Comparison with normal vehicles:** A reading is compared with confirmed normal vehicles of the same class under similar weather, speed and site conditions. With too few samples, the result is "insufficient baseline".

## 5. Screening locations

| Site | Where screening happens | Why it matters |
| --- | --- | --- |
| Sharp curve | Before the curve | Braking and stability problems are dangerous here |
| Bridge | Before the bridge approach | Little escape space and serious crash effects |
| Straight road | At a point with a safe checking area | Higher speeds; also builds normal baselines |

The same vehicle can be tracked across sites to spot rising temperatures.

## 6. Risk score

- Each module reports its own rating.
- Vehicle score (0–100) combines the available ratings using published weights.
- Alert priority adjusts that score for the site hazard, up to 100.
- One severe finding can force **High** on its own.
- Levels are Low, Medium and High.
- A check that could not be done shows as "not checked". Too many gaps make the result "incomplete".

All weights and thresholds are placeholders until tested against real inspection results.

**Example (fictional):** Truck `WB-XX-1234` approaches a bridge with normal engine readings, one very hot rear wheel and an overload. The engine rating stays low, the wheel and load ratings are high, and the alert is High. The officer sees which wheel is affected and is advised to inspect brakes and verify weight.

## 7. Officer dashboard

- Alert queue sorted by priority.
- Images, engine rating, wheel diagram, records and reasons for each alert.
- Confirm, Dismiss and Add note actions.
- Site map, sensor health, audit log and settings.
- Plain government styling, with status shown in text as well as colour.

| Role | Can do |
| --- | --- |
| Officer | Review and decide on alerts |
| Supervisor | Review decisions and reports |
| Administrator | Manage sites, devices, users and thresholds |

## 8. Security and privacy

Devices are authenticated, data is encrypted, users sign in with multi-factor login, and every view and decision is logged. Owner details are masked and data is deleted after set retention periods. A security audit and legal review are needed before real use.

## 9. Measuring success

For each module, record how many alerts were correct, how many faulty vehicles were missed and how often false alarms occurred. Test day, night, rain and different speeds. Officer decisions alone cannot show missed faults, so some unflagged vehicles must also be inspected.

## 10. What this system cannot do

It cannot guarantee a vehicle is safe, inspect internal parts, or prevent every crash. It helps officers choose which vehicles to check first.
