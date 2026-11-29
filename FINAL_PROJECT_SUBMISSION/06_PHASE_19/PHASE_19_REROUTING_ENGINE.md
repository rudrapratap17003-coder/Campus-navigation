# Phase 19 Report — Intelligent Route Recalculation Engine

**Project:** Accessible Campus Navigator — JAIN Global Campus  
**Module Coverage:** [`modules/route_recalculation.py`](../../modules/route_recalculation.py), [`modules/route_finder.py`](../../modules/route_finder.py)

---

## 1. Rerouting State Machine

`RouteRecalculationEngine` maintains explicit, predictable UI & logic states:

1. `ROUTE ACTIVE` — Active path aligned cleanly with observed position and zero verified pathway blocks.
2. `DEVIATION DETECTED` — Single high-confidence off-route observation logged (`consecutive_off_route_count < 2`) or anti-loop cooldown active; warns user without premature jitter rerouting.
3. `RECOMPUTING` — Graph recalculation in progress (`is_recomputing=True`).
4. `NEW ROUTE READY` — Valid detour or destination-updated path computed cleanly with refreshed `GuidanceStep` list.
5. `NO ALTERNATIVE ROUTE` — Destination unreachable under strict mode or blocked edges.
6. `POSITION NEEDS CONFIRMATION` — Low-confidence / uncertain GPS (`LOCATION UNAVAILABLE`, `GPS SIGNAL LOST`, `GPS LOW ACCURACY > max_accuracy_for_reroute_m`) safely withholds silent rerouting and invites QR/Manual confirmation.

## 2. Anti-Loop Cooldown, Hysteresis & Priority Rules

- **Hysteresis (`consecutive_off_route_threshold = 2`):** A single transient GPS spike triggers `DEVIATION DETECTED` instead of snapping routes erratically; two consecutive high-confidence off-route readings outside the accuracy buffer confirm a deviation.
- **Anti-Loop Cooldown (`cooldown_seconds = 18.0`):** Blocks rapid repeated GPS-triggered recomputations while allowing immediate recalculation whenever:
  - A verified obstacle blocks a segment along the active route (`blocked_segment is not None`), or
  - The user selects a new destination (`destination_changed=True`).
- **Trust-Ranked Rejoin Selection (`pick_closest_rejoin_node`):** Prefers exact discrete node confirmation (`QR CHECKPOINT CONFIRMED` / `MANUAL POSITION`) before snapping onto same-floor geometric nearest nodes.
