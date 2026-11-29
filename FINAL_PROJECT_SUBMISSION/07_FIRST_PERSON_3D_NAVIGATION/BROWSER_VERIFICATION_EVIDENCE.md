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
| 01 | [01_normal_campus_overview.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/01_normal_campus_overview.png) | `1920x1080` | 628,850 | `afcca4103d3d5d93df9cc414ee6ad0c3` |
| 02 | [02_route_calculated.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/02_route_calculated.png) | `1920x1080` | 516,998 | `0a6b3f43c43c743c6a2d638dc960a74f` |
| 03 | [03_automatic_fpp_transition.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/03_automatic_fpp_transition.png) | `1920x1080` | 549,313 | `bf6dc8ecca522ec4a28ccae2c049c930` |
| 04 | [04_fpp_fet_exterior_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/04_fpp_fet_exterior_view.png) | `1920x1080` | 555,133 | `3e6c4f6c34bdb8ee2665e2b4b85b2283` |
| 05 | [05_fpp_fet_entrance.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/05_fpp_fet_entrance.png) | `1920x1080` | 534,559 | `fcea8d8fee7a0cdf012f5349c4cb2dd3` |
| 06 | [06_fpp_fet_corridor_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/06_fpp_fet_corridor_view.png) | `1920x1080` | 564,975 | `b211ee51f49b4bf95f3f74733464b8a6` |
| 07 | [07_fpp_elevator_transition.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/07_fpp_elevator_transition.png) | `1920x1080` | 535,647 | `bce35e6cc58f45adab11c1d81ba7d144` |
| 08 | [08_fpp_canteen_entrance.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/08_fpp_canteen_entrance.png) | `1920x1080` | 523,364 | `cc18267e3aa8c062ad5c59b2bcf95f11` |
| 09 | [09_fpp_canteen_interior.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/09_fpp_canteen_interior.png) | `1920x1080` | 579,209 | `078b7bfe22443a680ef277fc2cb6a2e3` |
| 10 | [10_fpp_dining_tables_chairs.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/10_fpp_dining_tables_chairs.png) | `1920x1080` | 575,131 | `cceb329ca5f677b7c7c650729fa32d07` |
| 11 | [11_fpp_food_counter_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/11_fpp_food_counter_view.png) | `1920x1080` | 524,358 | `3460977105eccde217eb18c3c86f6dee` |
| 12 | [12_third_person_walking_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/12_third_person_walking_view.png) | `1920x1080` | 585,270 | `9a3395a163bdded9867b7e8e052c86e6` |
| 13 | [13_follow_route_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/13_follow_route_view.png) | `1920x1080` | 609,649 | `f64bb72f4ddf8118ee14ec9d4c672f3a` |
| 14 | [14_junction_turning_camera.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/14_junction_turning_camera.png) | `1920x1080` | 641,093 | `bf91ac8b9eafd55a2d9f93a9462d8668` |
| 15 | [15_paused_navigation.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/15_paused_navigation.png) | `1920x1080` | 578,035 | `1494df23a7de0d3e2a5094d92fe8649b` |
| 16 | [16_resumed_navigation.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/16_resumed_navigation.png) | `1920x1080` | 579,943 | `0ee2cc0254c2f02378b359ceb9e2385f` |
| 17 | [17_destination_arrival.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/17_destination_arrival.png) | `1920x1080` | 527,938 | `7bf1b6d659475a8b0722ac7b3970d4b8` |
| 18 | [18_mobile_first_person_view.png](file:///c:/Users/rudra%20pratap/OneDrive/Documents/Campus%20navigation/FINAL_PROJECT_SUBMISSION/07_FIRST_PERSON_3D_NAVIGATION/SCREENSHOTS/18_mobile_first_person_view.png) | `390x844` | 107,145 | `279b4560629e2e3544d5fff7c870104c` |
