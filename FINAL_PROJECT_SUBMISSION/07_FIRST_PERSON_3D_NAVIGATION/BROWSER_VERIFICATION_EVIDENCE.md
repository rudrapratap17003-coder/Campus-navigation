# First-Person 3D Campus Navigation — Browser Verification Evidence

**Target Application:** `http://127.0.0.1:8501`  
**Verification Harness:** Edge CDP Headless (`--enable-webgl --use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader`)  
**Machine-Readable Report:** [CDP_FPP_VERIFICATION.json](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/CDP_FPP_VERIFICATION.json)  

---

## 1. Execution Telemetry Summary

| Check | Result |
| --- | --- |
| Screenshots captured | **18** (`18` unique MD5 hashes) |
| Browser console errors | **0** |
| Uncaught runtime exceptions | **0** |
| Route (`OUT_GATE_MAIN -> OUT_DINING_COMPLEX`) | `totalDistM: 138.72`, `trackPointCount: 6` |
| Auto FPP transition on `START CALCULATING` | `mode: "first_person"`, `fov: 75`, `eyeHeightM: 1.68`, `hudVisible: true` |
| Third-Person rig visibility (`12_tpp`) | `mode: "third_person"`, `fov: 58`, `navigatorBodyVisible: true` |
| Follow-Route camera (`13_follow_route`) | `mode: "follow_route"`, `fov: 45`, `navigatorBodyVisible: true` |
| Canteen South Entrance doors (`08_canteen_entrance`) | `canteenOpenDoors: true`, `camPos: (65, 1.93, 36.2)` |
| Destination Arrival (`17_arrived`) | `walkState: "ARRIVED"`, `arrivalVisible: true`, `canteenOpenDoors: true` |
| FET 2F Multi-Floor Route (`OUT_GATE_MAIN -> FET_2F_CYBER_LAB`) | `totalDistM: 192.74`, `trackPointCount: 9`, Elevator (`fl: 1`) + 2F Corridor (`fl: 2`) verified |

---

## 2. Responsive Layout Matrix (`overflowPx == 0`)

| Viewport | `clientWidth` | `scrollWidth` | `overflowPx` | Status |
| --- | ---: | ---: | ---: | --- |
| `1366x768` (Laptop Desktop) | 1366 | 1366 | **0** | PASS |
| `768x1024` (Tablet Portrait) | 768 | 768 | **0** | PASS |
| `360x800` (Small Android Mobile) | 360 | 360 | **0** | PASS |
| `390x844` (Modern Mobile Portrait) | 390 | 390 | **0** | PASS |

---

## 3. Captured Screenshot Evidence Index (18 PNGs)

| # | Screenshot File | Resolution | Size (Bytes) | MD5 Checksum |
| --- | --- | --- | ---: | --- |
| 01 | [01_normal_campus_overview.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/01_normal_campus_overview.png) | `1920x1080` | 628,880 | `f2fdbadf3ef174c47495e93c41b584ba` |
| 02 | [02_route_calculated.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/02_route_calculated.png) | `1920x1080` | 516,992 | `f579a7287daab10d23ef10fea3d048ea` |
| 03 | [03_automatic_fpp_transition.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/03_automatic_fpp_transition.png) | `1920x1080` | 549,370 | `d96e2693e189f20f97aff607bfefd137` |
| 04 | [04_fpp_fet_exterior_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/04_fpp_fet_exterior_view.png) | `1920x1080` | 555,891 | `89a84fedc34a414c13f68cac393d2832` |
| 05 | [05_fpp_fet_entrance.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/05_fpp_fet_entrance.png) | `1920x1080` | 536,088 | `ae3256c217a50db0e03f66bc021e0c17` |
| 06 | [06_fpp_fet_corridor_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/06_fpp_fet_corridor_view.png) | `1920x1080` | 564,887 | `a9ef279f481a0737a512e7ae9dca7638` |
| 07 | [07_fpp_elevator_transition.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/07_fpp_elevator_transition.png) | `1920x1080` | 535,655 | `e8ad74ee040567d56a81d73c0850bc72` |
| 08 | [08_fpp_canteen_entrance.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/08_fpp_canteen_entrance.png) | `1920x1080` | 523,363 | `1702360a4af5e7a3c4db9ba8818c10a0` |
| 09 | [09_fpp_canteen_interior.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/09_fpp_canteen_interior.png) | `1920x1080` | 579,208 | `98144a368d6a8ef3e83b6c2e97dd2d32` |
| 10 | [10_fpp_dining_tables_chairs.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/10_fpp_dining_tables_chairs.png) | `1920x1080` | 575,131 | `b5ad62511cb8176d986ef00a2c44b00f` |
| 11 | [11_fpp_food_counter_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/11_fpp_food_counter_view.png) | `1920x1080` | 524,358 | `0183d638ea5263d982a453f9cb938512` |
| 12 | [12_third_person_walking_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/12_third_person_walking_view.png) | `1920x1080` | 585,435 | `532190b436dec6ef260ffa95051ad7d0` |
| 13 | [13_follow_route_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/13_follow_route_view.png) | `1920x1080` | 608,870 | `5b0db927361e31c5222e7a372b2ad0c8` |
| 14 | [14_junction_turning_camera.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/14_junction_turning_camera.png) | `1920x1080` | 641,084 | `e377c0b2aa113d7ab4a0a69bd154c520` |
| 15 | [15_paused_navigation.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/15_paused_navigation.png) | `1920x1080` | 576,863 | `767a34a8eebdfd259d61f57392127402` |
| 16 | [16_resumed_navigation.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/16_resumed_navigation.png) | `1920x1080` | 579,047 | `3188ad5571ee8c3bcf15594fbb3639cd` |
| 17 | [17_destination_arrival.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/17_destination_arrival.png) | `1920x1080` | 527,941 | `9ac261307ba0eefec9c3745a214eb445` |
| 18 | [18_mobile_first_person_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/18_mobile_first_person_view.png) | `390x844` | 107,116 | `70ac0bc667512406c193df408e0d4bea` |
