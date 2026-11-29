# Phase 18 Performance Optimization & WebGL Telemetry Report

**Engine:** Three.js r128 (Self-Contained Embedded Digital Twin) + `modules/campus_architecture.py`  
**Telemetry Exposure:** `window.SCENE_PERF_METRICS`  
**Audit Harness:** Headless Microsoft Edge (SwiftShader CPU WebGL rasterizer, 5 viewports)

---

## 1. Optimization Architecture

Initial Phase 18 unbatched door/window prototyping generated **`2,827` WebGL draw calls**, motivating an immediate instancing pass (`ArchBatchCollector` + shared geometries/materials + door hinge culling on interior single doors):

1. **Shared Resource Registries (`SHARED_ARCH_GEO`, `ARCH_MAT`, `regArchGeo`, `regArchMat`, `regArchTex`):** Reuses unit box, cylindrical handle/hinge/column/pole/bin, chair, ceiling light, and shrub geometries across all buildings and fixtures.
2. **Per-Floor Instanced Batching (`createArchBatcher` / `collectWindowBayInto`):** Consolidates exterior octagonal window mullions/frames/panes/sills, inner courtyard clerestory windows, glass atrium balustrades, stainless cap rails, and stairwell handrails into a minimal set of `THREE.InstancedMesh` batches per FET floor (`fetFloorGroups[0..4]`) preserving vertical Exploded-View transforms cleanly.
3. **Instanced Environment & Furniture Meshes:**
   - Canteen chairs (`40` instances -> `1` draw call) & Canteen table tops/legs (`50` boxes -> `2` draw calls).
   - Recessed FET corridor ceiling lights (`56` instances desktop / `32` mobile -> `1` draw call).
   - Campus trees (`130` trunk + foliage instances -> `2` draw calls), perimeter shrubs (`<=85` / `<=48` mobile -> `1` draw call), and campus streetlights (`17` poles + `17` LED luminaires -> `2` draw calls).
4. **Mobile Viewport Reduced-Detail Mode (`isMobileViewport`):** Automatically omits non-essential inner courtyard clerestory windows, door hinge barrels, and caps foliage/fixture counts at viewport widths `< 768px`.
5. **Lifecycle Disposal (`disposeSceneResources`):** Registered on `beforeunload` and `pagehide` to dispose tracked geometries, materials, canvas textures, scene graph meshes, and the `THREE.WebGLRenderer` context.

---

## 2. Measured Telemetry (`cdp_audit_metrics.json`)

Measured live inside Edge CDP against `http://127.0.0.1:8501` (`SwiftShader CPU WebGL` software backend — note hardware GPU WebGL achieves substantially higher FPS for identical draw-call counts):

| Viewport / View State | Draw Calls | Triangles | Animated Doors | Cutaway Active | Lighting Mode | Horizontal Overflow |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Desktop 1920×1080 Initial Overview** | **2,010** | 76,038 | 73 | `false` | `afternoon` | **0 px** |
| **Desktop 1920×1080 Canteen Interior Cutaway** | **229** | 43,692 | 73 | `true` | `afternoon` | **0 px** |
| **Desktop 1920×1080 Evening Preset** | **2,008** | 75,966 | 73 | `false` | `evening` | **0 px** |
| **Mobile 360×800 Reduced Detail** | **1,661** | 66,834 | 73 | `false` | `afternoon` | **0 px** |

> **Key Outcome:** Unbatched architectural detailing dropped from `2,827` draw calls to `2,010` full-campus (`-28.9%`), `1,661` mobile (`-41.2%`), and `229` during Canteen interior focus, with **zero WebGL crashes, zero console errors, and zero JS exceptions** across all 24 interactions and 5 viewport sizes (`1920×1080`, `1366×768`, `768×1024`, `390×844`, `360×800`).
