"""Phase 18 Realistic Campus Architectural Engine, Canteen Interior Builder & Environment Infrastructure.

Provides both:
1. Structured architectural & spatial metadata (`get_phase18_architecture_spec`) fed into the 3D payload.
2. Modular, disposable Three.js architectural builders (`get_phase18_architecture_js`) using shared
   geometries, PBR materials, and InstancedMesh batching for doors, divided windows, FET architectural
   details, the detailed canteen exterior+interior cutaway model, lighting presets, and collision-free
   campus landscaping & street furniture.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List

from modules.campus_map import CampusMap


def get_phase18_architecture_spec(campus_map: CampusMap) -> Dict[str, Any]:
    """Derive deterministic architectural specifications from validated campus data."""
    fet_room_doors: List[Dict[str, Any]] = []
    excluded_categories = {"lobby", "auditorium", "elevator", "stairs"}

    for loc in campus_map.get_all_locations():
        floor = int(loc.get("floor", -1))
        if floor < 0:
            continue
        cat = str(loc.get("category", "")).lower()
        loc_id = str(loc.get("id", ""))
        if cat in excluded_categories and "CONF" not in loc_id:
            continue

        rx = float(loc.get("x", 0.0))
        rz = float(loc.get("y", 0.0))
        dist = math.hypot(rx, rz)
        if dist < 19.0:
            continue

        # Radial unit vector pointing inward from room toward the annular corridor (radius ~21m)
        ux = -rx / dist
        uz = -rz / dist
        if "FIRE_EXIT" in loc_id:
            # Fire exits sit on perimeter wall facing outward from center
            door_r = max(29.0, dist - 0.8)
            door_x = rx * (door_r / dist)
            door_z = rz * (door_r / dist)
            yaw_rad = math.atan2(-ux, -uz)
            is_double = True
        else:
            door_r = max(20.8, dist - 4.2)
            door_x = rx * (door_r / dist)
            door_z = rz * (door_r / dist)
            yaw_rad = math.atan2(ux, uz)
            is_double = cat in ("library", "auditorium") or "SEMINAR" in loc_id or "CONF" in loc_id

        fet_room_doors.append(
            {
                "id": loc_id,
                "name": str(loc.get("name", loc_id)),
                "floor": floor,
                "category": cat,
                "door_x": round(door_x, 2),
                "door_z": round(door_z, 2),
                "yaw_rad": round(yaw_rad, 4),
                "is_double": bool(is_double),
                "wheelchair_accessible": bool(loc.get("wheelchair_accessible", True)),
            }
        )

    canteen_tables: List[Dict[str, float]] = []
    # 12 dining tables (left/right wings preserving >= 2.6m central accessible aisle & 1.5m turning circle)
    for col_x in (-11.8, -5.8, 5.8, 11.8):
        for row_z in (-0.8, 2.9, 6.6):
            # Leave South vestibule inner bays (-5.8, 6.6) and (5.8, 6.6) clear for wheelchair 1.5m turning circles
            if abs(col_x) == 5.8 and row_z == 6.6:
                continue
            canteen_tables.append({"x": col_x, "z": row_z})

    return {
        "schema_version": "phase18.1",
        "fet": {
            "portico_center": {"x": 0.0, "z": 34.2},
            "west_ramp_vestibule": {"x": -18.0, "z": 27.6},
            "elevator_shaft": {"x": -6.0, "z": 16.0, "floors": [0, 1, 2, 3, 4]},
            "stair_cores": [
                {"id": "SOUTH", "x": 6.0, "z": 20.0},
                {"id": "NORTH", "x": 0.0, "z": -22.0},
                {"id": "EAST", "x": 22.0, "z": 0.0},
                {"id": "WEST", "x": -22.0, "z": 0.0},
            ],
            "room_doors": fet_room_doors,
            "courtyard_skylight": False,
        },
        "canteen": {
            "building_id": "BLD_DINING",
            "node_id": "OUT_DINING_COMPLEX",
            "center_x": 65.0,
            "center_z": 20.0,
            "width": 36.0,
            "depth": 22.0,
            "height": 9.0,
            "interior_verification": "APPROXIMATE",
            "accessibility_verification": "UNVERIFIED",
            "ramp_specs": {
                "schematic_slope": "1:14",
                "verification_status": "UNVERIFIED — Physical slope & door width pending on-site measurement",
                "modeled_clear_aisle_m": 1.8,
                "modeled_turning_circle_m": 1.5,
            },
            "menu_board_label": "MENU BOARD (UNVERIFIED PLACEHOLDER)",
            "contains_unverified_brands": False,
            "dining_tables": canteen_tables,
        },
        "lighting_presets": {
            "morning": {
                "label": "Morning",
                "bg": "#316487",
                "fog": "#316487",
                "sun_pos": [148, 86, 98],
                "sun_color": "#FFE4B5",
                "sun_intensity": 1.44,
                "hemi_sky": "#E8F5FE",
                "hemi_ground": "#234B30",
                "hemi_intensity": 0.98,
                "ambient_intensity": 0.56,
                "exposure": 1.15,
                "lamp_emissive": 0.10,
                "window_emissive": 0.08,
            },
            "afternoon": {
                "label": "Afternoon",
                "bg": "#214D6B",
                "fog": "#214D6B",
                "sun_pos": [115, 195, 110],
                "sun_color": "#FFFDF9",
                "sun_intensity": 1.32,
                "hemi_sky": "#E0F2FE",
                "hemi_ground": "#1B3B24",
                "hemi_intensity": 0.94,
                "ambient_intensity": 0.52,
                "exposure": 1.10,
                "lamp_emissive": 0.14,
                "window_emissive": 0.08,
            },
            "evening": {
                "label": "Evening",
                "bg": "#0B162B",
                "fog": "#0B162B",
                "sun_pos": [-128, 44, 118],
                "sun_color": "#FF9E58",
                "sun_intensity": 0.92,
                "hemi_sky": "#5F8BB8",
                "hemi_ground": "#091812",
                "hemi_intensity": 0.58,
                "ambient_intensity": 0.42,
                "exposure": 1.18,
                "lamp_emissive": 1.38,
                "window_emissive": 0.44,
            },
        },
        "camera_bounds": {
            "min_x": -145.0,
            "max_x": 200.0,
            "min_z": -190.0,
            "max_z": 195.0,
            "min_y": 2.2,
            "max_y": 380.0,
        },
    }


def get_phase18_architecture_js() -> str:
    """Return modular Three.js r128 architectural builders & performance utilities for JAIN Campus."""
    return r"""
      // =========================================================================
      // PHASE 18: MODULAR ARCHITECTURAL BUILDERS, CANTEEN INTERIOR & OPTIMIZATION
      // =========================================================================
      const ARCH_SPEC = (DATA && DATA.architecture) ? DATA.architecture : {};
      const isMobileViewport = (window.innerWidth || 1280) < 768;
      const animatedDoorsList = [];
      let doorsOpenProgress = 0.0;
      let targetDoorsOpen = 0.0;
      const elevatorLandingDoors = {};
      let canteenRoofGroup = null;
      let canteenCutawayActive = false;
      let activeLightingMode = 'afternoon';
      const phase18Disposables = { geometries: [], materials: [], textures: [] };

      function regArchGeo(g) { phase18Disposables.geometries.push(g); return g; }
      function regArchMat(m) { phase18Disposables.materials.push(m); return m; }
      function regArchTex(t) { phase18Disposables.textures.push(t); return t; }

      function createProceduralSkyEnvTexture() {
        const c = document.createElement('canvas');
        c.width = 256;
        c.height = 128;
        const ctx = c.getContext('2d');
        const g = ctx.createLinearGradient(0, 0, 0, 128);
        g.addColorStop(0.0, '#1B4B72');
        g.addColorStop(0.42, '#88C4E8');
        g.addColorStop(0.50, '#E2F1FA');
        g.addColorStop(0.55, '#4A6E57');
        g.addColorStop(1.0, '#173422');
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, 256, 128);
        const tex = regArchTex(new THREE.CanvasTexture(c));
        tex.mapping = THREE.EquirectangularReflectionMapping;
        if (THREE.sRGBEncoding) tex.encoding = THREE.sRGBEncoding;
        return tex;
      }

      const proceduralEnvTex = createProceduralSkyEnvTexture();

      const ARCH_MAT = {
        frameDark: regArchMat(new THREE.MeshStandardMaterial({ color: 0x24303F, roughness: 0.34, metalness: 0.78 })),
        frameBronze: regArchMat(new THREE.MeshStandardMaterial({ color: 0x4A372B, roughness: 0.38, metalness: 0.65 })),
        stainless: regArchMat(new THREE.MeshStandardMaterial({ color: 0xCBD5E1, roughness: 0.24, metalness: 0.88 })),
        brassHandle: regArchMat(new THREE.MeshStandardMaterial({ color: 0xF5B942, roughness: 0.28, metalness: 0.85 })),
        woodDoor: regArchMat(new THREE.MeshStandardMaterial({ color: 0x8C5836, roughness: 0.54, metalness: 0.08 })),
        fireDoor: regArchMat(new THREE.MeshStandardMaterial({ color: 0x991B1B, roughness: 0.42, metalness: 0.35 })),
        elevatorDoor: regArchMat(new THREE.MeshStandardMaterial({ color: 0xCBD5E1, roughness: 0.24, metalness: 0.74 })),
        doorGlass: regArchMat(new THREE.MeshPhysicalMaterial({ color: 0x76C7F0, emissive: 0x0EA5E9, emissiveIntensity: 0.08, roughness: 0.08, metalness: 0.18, clearcoat: 1.0, clearcoatRoughness: 0.06, reflectivity: 0.94, envMap: proceduralEnvTex, envMapIntensity: 1.35, transparent: true, opacity: 0.46 })),
        windowPane: regArchMat(new THREE.MeshPhysicalMaterial({ color: 0x5FB7E8, emissive: 0x0284C7, emissiveIntensity: 0.10, roughness: 0.08, metalness: 0.20, clearcoat: 1.0, clearcoatRoughness: 0.06, reflectivity: 0.94, envMap: proceduralEnvTex, envMapIntensity: 1.38, transparent: true, opacity: 0.42 })),
        windowGlassBlue: regArchMat(new THREE.MeshPhysicalMaterial({ color: 0x5FB7E8, emissive: 0x0284C7, emissiveIntensity: 0.10, roughness: 0.08, metalness: 0.20, clearcoat: 1.0, clearcoatRoughness: 0.06, reflectivity: 0.94, envMap: proceduralEnvTex, envMapIntensity: 1.38, transparent: true, opacity: 0.42 })),
        windowGlassNeutral: regArchMat(new THREE.MeshPhysicalMaterial({ color: 0xB8C7D6, emissive: 0x475569, emissiveIntensity: 0.08, roughness: 0.09, metalness: 0.24, clearcoat: 1.0, clearcoatRoughness: 0.07, reflectivity: 0.90, envMap: proceduralEnvTex, envMapIntensity: 1.35, transparent: true, opacity: 0.48 })),
        windowGlassGreen: regArchMat(new THREE.MeshPhysicalMaterial({ color: 0x70C5A9, emissive: 0x0F766E, emissiveIntensity: 0.08, roughness: 0.09, metalness: 0.18, clearcoat: 1.0, clearcoatRoughness: 0.07, reflectivity: 0.90, envMap: proceduralEnvTex, envMapIntensity: 1.32, transparent: true, opacity: 0.44 })),
        sillStone: regArchMat(new THREE.MeshStandardMaterial({ color: 0x9CA6B2, roughness: 0.72, metalness: 0.06 })),
        stuccoWarm: regArchMat(new THREE.MeshStandardMaterial({ color: 0xEAE2D3, roughness: 0.78, metalness: 0.04 })),
        stuccoSlate: regArchMat(new THREE.MeshStandardMaterial({ color: 0x35404B, roughness: 0.78, metalness: 0.08 })),
        canteenWall: regArchMat(new THREE.MeshStandardMaterial({ color: 0xEFE6D6, roughness: 0.76, metalness: 0.04 })),
        canteenTrimSage: regArchMat(new THREE.MeshStandardMaterial({ color: 0x3C6B59, roughness: 0.56, metalness: 0.16 })),
        canteenTimber: regArchMat(new THREE.MeshStandardMaterial({ color: 0x9A633C, roughness: 0.62, metalness: 0.06 })),
        academicBlue: regArchMat(new THREE.MeshStandardMaterial({ color: 0x4A6B88, roughness: 0.58, metalness: 0.16 })),
        hostelOchre: regArchMat(new THREE.MeshStandardMaterial({ color: 0xD2A968, roughness: 0.68, metalness: 0.06 })),
        terracotta: regArchMat(new THREE.MeshStandardMaterial({ color: 0xB86A4D, roughness: 0.68, metalness: 0.06 })),
        tileLight: regArchMat(new THREE.MeshStandardMaterial({ color: 0xD9E0E6, roughness: 0.42, metalness: 0.08 })),
        tileAccent: regArchMat(new THREE.MeshStandardMaterial({ color: 0x2F5E4E, roughness: 0.5, metalness: 0.1 })),
        tableMaple: regArchMat(new THREE.MeshStandardMaterial({ color: 0xC48A52, roughness: 0.48, metalness: 0.06 })),
        chairTeal: regArchMat(new THREE.MeshStandardMaterial({ color: 0x0F766E, roughness: 0.52, metalness: 0.12 })),
        chairFrame: regArchMat(new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.32, metalness: 0.78 })),
        corridorSoffit: regArchMat(new THREE.MeshStandardMaterial({ color: 0x2E3B46, roughness: 0.70, metalness: 0.10, side: THREE.DoubleSide })),
        backsplashTile: regArchMat(new THREE.MeshStandardMaterial({ color: 0xE2E8F0, roughness: 0.35, metalness: 0.1 })),
        graniteCounter: regArchMat(new THREE.MeshStandardMaterial({ color: 0x1E293B, roughness: 0.28, metalness: 0.22 })),
        sneezeGlass: regArchMat(new THREE.MeshPhysicalMaterial({ color: 0xBAE6FD, roughness: 0.06, metalness: 0.12, clearcoat: 1.0, transparent: true, opacity: 0.34, depthWrite: false })),
        kitchenSteel: regArchMat(new THREE.MeshStandardMaterial({ color: 0x64748B, roughness: 0.35, metalness: 0.72 })),
        rampDeck: regArchMat(new THREE.MeshStandardMaterial({ color: 0x16A36A, roughness: 0.65, metalness: 0.08 })),
        rampBorder: regArchMat(new THREE.MeshStandardMaterial({ color: 0x35D99A, roughness: 0.52, metalness: 0.12 })),
        parkingPad: regArchMat(new THREE.MeshStandardMaterial({ color: 0x37414B, roughness: 0.86, metalness: 0.05 })),
        parkingAdaBlue: regArchMat(new THREE.MeshStandardMaterial({ color: 0x2563EB, roughness: 0.72, metalness: 0.08 })),
        ceilingLed: regArchMat(new THREE.MeshStandardMaterial({ color: 0xF8FAFC, emissive: 0xE0F2FE, emissiveIntensity: 0.75, roughness: 0.2 })),
        streetLampGlow: regArchMat(new THREE.MeshStandardMaterial({ color: 0xFEF08A, emissive: 0xFBBF24, emissiveIntensity: 0.28, roughness: 0.2 })),
        shrubLeaf: regArchMat(new THREE.MeshStandardMaterial({ color: 0x26663B, roughness: 0.86 })),
        shrubLight: regArchMat(new THREE.MeshStandardMaterial({ color: 0x3A834D, roughness: 0.84 })),
        planterStone: regArchMat(new THREE.MeshStandardMaterial({ color: 0xB8C0C8, roughness: 0.78 })),
        fenceMesh: regArchMat(new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.5, metalness: 0.65, wireframe: false })),
        balustradeGlass: regArchMat(new THREE.MeshPhysicalMaterial({ color: 0x7DD3FC, roughness: 0.08, metalness: 0.18, clearcoat: 0.9, transparent: true, opacity: 0.30, depthWrite: false })),
        signBack: regArchMat(new THREE.MeshStandardMaterial({ color: 0x091A14, roughness: 0.4, metalness: 0.45 }))
      };

      const SHARED_ARCH_GEO = {
        unitBox: regArchGeo(new THREE.BoxGeometry(1, 1, 1)),
        hingePin: regArchGeo(new THREE.CylinderGeometry(0.032, 0.032, 0.22, 6)),
        handleBar: regArchGeo(new THREE.CylinderGeometry(0.028, 0.028, 0.42, 8)),
        columnRound: regArchGeo(new THREE.CylinderGeometry(0.32, 0.36, 1, 12)),
        poleTaper: regArchGeo(new THREE.CylinderGeometry(0.10, 0.18, 6.2, 8)),
        lampHead: regArchGeo(new THREE.BoxGeometry(0.95, 0.22, 0.42)),
        shrubCluster: regArchGeo(new THREE.DodecahedronGeometry(0.95, 0)),
        ceilingLightBox: regArchGeo(new THREE.BoxGeometry(1.4, 0.08, 0.36)),
        chairSeat: regArchGeo(new THREE.BoxGeometry(0.48, 0.065, 0.46)),
        chairBack: regArchGeo(new THREE.BoxGeometry(0.46, 0.42, 0.06)),
        binCyl: regArchGeo(new THREE.CylinderGeometry(0.28, 0.24, 0.78, 10))
      };

      function createSignboardMesh(text, width, height, accentHex = '#35D99A', bgHex = '#091A14') {
        const c = document.createElement('canvas');
        c.width = 640;
        c.height = 96;
        const ctx = c.getContext('2d');
        ctx.fillStyle = bgHex;
        ctx.fillRect(0, 0, c.width, c.height);
        ctx.strokeStyle = accentHex;
        ctx.lineWidth = 6;
        ctx.strokeRect(4, 4, c.width - 8, c.height - 8);
        ctx.fillStyle = '#F8FAFC';
        const labelStr = String(text || '').slice(0, 42);
        const fontPx = labelStr.length > 28 ? 22 : (labelStr.length > 20 ? 25 : 28);
        ctx.font = 'bold ' + fontPx + 'px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(labelStr, c.width / 2, c.height / 2 + 1, c.width - 36);
        const tex = regArchTex(new THREE.CanvasTexture(c));
        const faceMat = regArchMat(new THREE.MeshBasicMaterial({ map: tex }));
        const grp = new THREE.Group();
        const backBox = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.signBack);
        backBox.scale.set(width, height, 0.16);
        grp.add(backBox);
        const frontPlane = new THREE.Mesh(regArchGeo(new THREE.PlaneGeometry(width - 0.12, height - 0.12)), faceMat);
        frontPlane.position.z = 0.09;
        grp.add(frontPlane);
        return grp;
      }

      function createDoorGroup(opts = {}) {
        const w = opts.width || (opts.isDouble ? 2.4 : 1.15);
        const h = opts.height || 2.55;
        const depth = opts.depth || 0.22;
        const isDouble = !!opts.isDouble;
        const leafMat = opts.isFireExit
          ? ARCH_MAT.fireDoor
          : (opts.isGlazed ? ARCH_MAT.doorGlass : ARCH_MAT.woodDoor);

        const doorRoot = new THREE.Group();
        const jambT = 0.11;

        // Top lintel + Left & Right Jambs + Threshold Sill
        const topJamb = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
        topJamb.scale.set(w + jambT * 2, jambT, depth + 0.08);
        topJamb.position.y = h + jambT * 0.5;
        doorRoot.add(topJamb);

        [-w / 2 - jambT / 2, w / 2 + jambT / 2].forEach(jx => {
          const j = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
          j.scale.set(jambT, h, depth + 0.08);
          j.position.set(jx, h / 2, 0);
          doorRoot.add(j);
        });

        const sill = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.stainless);
        sill.scale.set(w + 0.16, 0.04, depth + 0.14);
        sill.position.y = 0.02;
        doorRoot.add(sill);

        function buildLeaf(leafWidth, hingeSide) {
          // hingeSide: -1 (hinge at left), +1 (hinge at right)
          const pivot = new THREE.Group();
          const hx = hingeSide < 0 ? -w / 2 : w / 2;
          pivot.position.set(hx, 0, 0);
          const dirToCenter = hingeSide < 0 ? 1 : -1;

          const leafPanel = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, leafMat);
          leafPanel.scale.set(Math.max(0.45, leafWidth - 0.04), h - 0.08, 0.065);
          leafPanel.position.set(dirToCenter * leafWidth * 0.5, h * 0.5, 0);
          pivot.add(leafPanel);

          // Vision glass strip
          if (!opts.isGlazed) {
            const visionStrip = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.doorGlass);
            visionStrip.scale.set(leafWidth * 0.22, h * 0.42, 0.078);
            visionStrip.position.set(dirToCenter * leafWidth * 0.65, h * 0.58, 0);
            pivot.add(visionStrip);
          } else {
            // Perimeter aluminum stile frame around glass door leaf
            const stile = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
            stile.scale.set(leafWidth * 0.94, 0.24, 0.078);
            stile.position.set(dirToCenter * leafWidth * 0.5, 0.14, 0);
            pivot.add(stile);
          }

          // Push-pull handle bar
          const handleOffsets = isDouble ? [-0.065, 0.065] : [0.065];
          handleOffsets.forEach(hz => {
            const handle = new THREE.Mesh(SHARED_ARCH_GEO.handleBar, opts.isFireExit ? ARCH_MAT.brassHandle : ARCH_MAT.stainless);
            handle.position.set(dirToCenter * leafWidth * 0.84, 1.05, hz);
            pivot.add(handle);
          });

          // Hinges at jamb (double exterior doors only to minimize draw calls)
          if (isDouble && !isMobileViewport) {
            [0.45, 1.95].forEach(hy => {
              const hg = new THREE.Mesh(SHARED_ARCH_GEO.hingePin, ARCH_MAT.stainless);
              hg.position.set(dirToCenter * 0.02, hy, 0.045);
              pivot.add(hg);
            });
          }

          pivot.userData.baseRotY = 0;
          pivot.userData.openAngle = hingeSide < 0 ? 1.18 : -1.18;
          animatedDoorsList.push(pivot);
          doorRoot.add(pivot);
        }

        if (isDouble) {
          buildLeaf(w * 0.5, -1);
          buildLeaf(w * 0.5, 1);
        } else {
          buildLeaf(w, -1);
        }
        return doorRoot;
      }

      function resolveGlassVariant(variant) {
        if (variant === 'green') return { key: 'windowGlassGreen', mat: ARCH_MAT.windowGlassGreen };
        if (variant === 'neutral') return { key: 'windowGlassNeutral', mat: ARCH_MAT.windowGlassNeutral };
        return { key: 'windowGlassBlue', mat: ARCH_MAT.windowGlassBlue };
      }

      function createWindowBay(opts = {}) {
        const w = opts.width || 4.8;
        const h = opts.height || 2.4;
        const cols = Math.max(1, opts.cols || 3);
        const depth = opts.depth || 0.2;
        const frameMat = opts.warmFrame ? ARCH_MAT.frameBronze : ARCH_MAT.frameDark;
        const gVar = resolveGlassVariant(opts.variant || 'blue');
        const winGrp = new THREE.Group();

        const pane = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, gVar.mat);
        pane.scale.set(w - 0.14, h - 0.14, depth * 0.45);
        pane.position.y = h * 0.5;
        winGrp.add(pane);

        // Top header, transom divider, bottom frame & projecting limestone sill
        const hdr = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, frameMat);
        hdr.scale.set(w + 0.18, 0.13, depth);
        hdr.position.y = h;
        winGrp.add(hdr);

        const transom = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, frameMat);
        transom.scale.set(w, 0.08, depth);
        transom.position.y = h * 0.68;
        winGrp.add(transom);

        const sill = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.sillStone);
        sill.scale.set(w + 0.30, 0.15, depth + 0.24);
        sill.position.y = 0.02;
        winGrp.add(sill);

        for (let i = 0; i <= cols; i++) {
          const mx = -w / 2 + (w * i) / cols;
          const mull = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, frameMat);
          mull.scale.set(0.09, h, depth);
          mull.position.set(mx, h * 0.5, 0);
          winGrp.add(mull);
        }
        return winGrp;
      }

      function createArchBatcher() {
        const buckets = new Map();
        const dummy = new THREE.Object3D();
        return {
          addBox(matKey, mat, x, y, z, sx, sy, sz, rx = 0, ry = 0, rz = 0) {
            let b = buckets.get(matKey);
            if (!b) {
              b = { mat, matrices: [] };
              buckets.set(matKey, b);
            }
            dummy.position.set(x, y, z);
            dummy.rotation.set(rx, ry, rz);
            dummy.scale.set(sx, sy, sz);
            dummy.updateMatrix();
            b.matrices.push(dummy.matrix.clone());
          },
          flush(targetGroup) {
            buckets.forEach(b => {
              if (!b.matrices.length) return;
              const inst = new THREE.InstancedMesh(SHARED_ARCH_GEO.unitBox, b.mat, b.matrices.length);
              b.matrices.forEach((mtx, i) => inst.setMatrixAt(i, mtx));
              inst.instanceMatrix.needsUpdate = true;
              targetGroup.add(inst);
            });
          }
        };
      }

      function collectWindowBayInto(batch, cx, cy, cz, rotY, opts = {}) {
        const w = opts.width || 4.8;
        const h = opts.height || 2.4;
        const cols = Math.max(1, opts.cols || 3);
        const depth = opts.depth || 0.2;
        const gVar = resolveGlassVariant(opts.variant || 'blue');
        const cos = Math.cos(rotY);
        const sin = Math.sin(rotY);
        function addLocal(matKey, mat, lx, ly, lz = 0, sx, sy, sz) {
          batch.addBox(matKey, mat, cx + lx * cos + lz * sin, cy + ly, cz - lx * sin + lz * cos, sx, sy, sz, 0, rotY, 0);
        }
        addLocal(gVar.key, gVar.mat, 0, h * 0.5, 0, w - 0.14, h - 0.14, depth * 0.45);
        addLocal('frameDark', ARCH_MAT.frameDark, 0, h, 0, w + 0.18, 0.12, depth);
        addLocal('frameDark', ARCH_MAT.frameDark, 0, h * 0.68, 0, w, 0.08, depth);
        addLocal('sillStone', ARCH_MAT.sillStone, 0, 0.02, 0, w + 0.28, 0.14, depth + 0.22);
        for (let i = 0; i <= cols; i++) {
          const mx = -w / 2 + (w * i) / cols;
          addLocal('frameDark', ARCH_MAT.frameDark, mx, h * 0.5, 0, 0.09, h, depth);
        }
      }

      // -----------------------------------------------------------------------
      // FET TIER-1 ARCHITECTURAL DETAILING
      // -----------------------------------------------------------------------
      function enhanceFetArchitecture(ctx) {
        const { fetFloorGroups, floorElevations, verticalConnectorsGroup, fetBuildingGroup } = ctx;
        const fetSpec = ARCH_SPEC.fet || {};

        // 1. Ground Floor Grand Portico Recessed Vestibule, Inner Piers & Double Entry Doors
        const gGroup = fetFloorGroups[0];
        const gy = floorElevations[0] || 0.2;

        // Flanking inner columns under the existing portico canopy (at z = 42.5)
        [-3.4, 3.4].forEach(cx => {
          const col = new THREE.Mesh(SHARED_ARCH_GEO.columnRound, ARCH_MAT.stuccoWarm);
          col.scale.set(0.92, 5.1, 0.92);
          col.position.set(cx, 2.65, 42.5);
          col.castShadow = true;
          gGroup.add(col);
        });

        // Main Portico Double Doors mounted flush on the south facade line (z = 33.35)
        const mainDoor = createDoorGroup({ width: 3.8, height: 3.25, isDouble: true, isGlazed: true });
        mainDoor.position.set(0, gy + 0.78, 33.35);
        gGroup.add(mainDoor);

        // Building Fascia Signboard mounted on front fascia of Portico Canopy (z = 44.12)
        const fetSign = createSignboardMesh('FACULTY OF ENGINEERING & TECHNOLOGY', 16.4, 1.55, '#35D99A', '#07130F');
        fetSign.position.set(0, 5.65, 44.12);
        gGroup.add(fetSign);

        // Fire Exits (East + North Double Push-Bar Doors aligned flush with perimeter radius 33.35)
        const eastExit = createDoorGroup({ width: 2.5, height: 2.65, isDouble: true, isFireExit: true });
        eastExit.rotation.y = Math.PI / 2;
        eastExit.position.set(33.35, gy + 0.78, 0);
        gGroup.add(eastExit);

        const northExit = createDoorGroup({ width: 2.5, height: 2.65, isDouble: true, isFireExit: true });
        northExit.rotation.y = Math.PI;
        northExit.position.set(0, gy + 0.78, -33.35);
        gGroup.add(northExit);

        // West Wheelchair Ramp Vestibule Entry Door (Facing West Ramp top landing at (-18, 22))
        const westRampDoor = createDoorGroup({ width: 2.2, height: 2.65, isDouble: true, isGlazed: true });
        westRampDoor.rotation.y = -Math.PI / 4;
        westRampDoor.position.set(-22.2, gy + 0.78, 24.4);
        gGroup.add(westRampDoor);

        // 2. Divided Architectural Window Bays across ALL 5 Floors (Instanced per Floor)
        const floorBatchers = [0, 1, 2, 3, 4].map(() => createArchBatcher());
        for (let fl = 0; fl < 5; fl++) {
          const fy = floorElevations[fl] || (fl * 6.0 + 0.2);
          const flGrp = fetFloorGroups[fl];
          const fBatch = floorBatchers[fl];
          for (let seg = 0; seg < 8; seg++) {
            const ang = (seg * Math.PI) / 4;
            const radius = 33.4;
            // Skip front ground portico center glazing bay to avoid overlapping doors
            if (fl === 0 && seg === 0) continue;
            collectWindowBayInto(fBatch, Math.sin(ang) * radius, fy + 1.15, Math.cos(ang) * radius, ang, { width: 9.8, height: 2.9, cols: 4, depth: 0.24, variant: 'blue' });

            // Inner courtyard clerestory windows overlooking central amphitheater (1F-4F)
            if (fl >= 1 && !isMobileViewport) {
              collectWindowBayInto(fBatch, Math.sin(ang) * 16.5, fy + 1.25, Math.cos(ang) * 16.5, ang + Math.PI, { width: 5.4, height: 2.1, cols: 3, depth: 0.16, variant: 'neutral' });
            }
          }

          // Tempered-glass Atrium Balustrade Ring around Open Courtyard (Floors 1F-4F)
          if (fl >= 1) {
            for (let seg = 0; seg < 8; seg++) {
              const ang = (seg * Math.PI) / 4;
              const bx = Math.sin(ang) * 15.6;
              const bz = Math.cos(ang) * 15.6;
              fBatch.addBox('balustradeGlass', ARCH_MAT.balustradeGlass, bx, fy + 0.72, bz, 11.2, 1.05, 0.1, 0, ang, 0);
              fBatch.addBox('stainless', ARCH_MAT.stainless, bx, fy + 1.26, bz, 11.3, 0.08, 0.14, 0, ang, 0);
            }
          }

          // Bi-Parting Sliding Brushed-Steel Elevator Landing Doors on Corridor Side (South +Z face of shaft at X = -6, Z = 19.82)
          const elPortalGrp = new THREE.Group();
          elPortalGrp.position.set(-6.0, fy + 0.82, 19.82);
          const elJambL = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
          elJambL.scale.set(0.16, 2.7, 0.34);
          elJambL.position.set(-1.05, 1.35, 0);
          const elJambR = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
          elJambR.scale.set(0.16, 2.7, 0.34);
          elJambR.position.set(1.05, 1.35, 0);
          const elHeader = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
          elHeader.scale.set(2.4, 0.42, 0.36);
          elHeader.position.set(0, 2.72, 0);
          const elSignPill = createSignboardMesh('ELEVATOR · ' + (fl === 0 ? 'G' : fl + 'F'), 1.9, 0.38, '#38BDF8', '#07130F');
          elSignPill.position.set(0, 2.74, 0.22);
          const elDoorL = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.elevatorDoor);
          elDoorL.scale.set(0.96, 2.52, 0.08);
          elDoorL.position.set(-0.48, 1.26, 0);
          const elDoorR = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.elevatorDoor);
          elDoorR.scale.set(0.96, 2.52, 0.08);
          elDoorR.position.set(0.48, 1.26, 0);
          elPortalGrp.add(elJambL, elJambR, elHeader, elSignPill, elDoorL, elDoorR);
          flGrp.add(elPortalGrp);
          elevatorLandingDoors[fl] = { left: elDoorL, right: elDoorR, openProg: 0.0 };

          // Inner Corridor Handrails & Wall Dado Framing Strips along Octagonal Corridor Sides
          for (let seg = 0; seg < 8; seg++) {
            const ang = (seg * Math.PI) / 4;
            const rotC = ang;
            const hx = Math.sin(ang) * 16.05;
            const hz = Math.cos(ang) * 16.05;
            fBatch.addBox('stainless', ARCH_MAT.stainless, hx, fy + 1.02, hz, 8.8, 0.06, 0.06, 0, rotC, 0);
            if (fl < 4) {
              // Subtle overhead corridor acoustic fascia edge at 4.95m (doesn't occlude overhead isometric angle)
              const soffX = Math.sin(ang) * 21.8;
              const soffZ = Math.cos(ang) * 21.8;
              fBatch.addBox('corridorSoffit', ARCH_MAT.corridorSoffit, soffX, fy + 5.08, soffZ, 11.4, 0.14, 3.8, 0, rotC, 0);
            }
          }
        }

        // 3. Corridor-Aligned Interior Room Doors (No corridor blockage)
        (fetSpec.room_doors || []).forEach(rd => {
          const fl = rd.floor;
          if (fl < 0 || fl > 4 || String(rd.id || '').includes('FIRE_EXIT')) return;
          const fy = floorElevations[fl] || (fl * 6.0 + 0.2);
          const roomDoor = createDoorGroup({
            width: rd.is_double ? 2.1 : 1.12,
            height: 2.35,
            isDouble: rd.is_double,
            isGlazed: rd.category === 'library' || rd.category === 'auditorium'
          });
          roomDoor.position.set(rd.door_x, fy + 0.82, rd.door_z);
          roomDoor.rotation.y = rd.yaw_rad;
          fetFloorGroups[fl].add(roomDoor);
        });

        // 4. Continuous Stainless Stairwell Handrails across all 4 stair cores (Batched per floor)
        (fetSpec.stair_cores || []).forEach(st => {
          for (let fl = 0; fl < 4; fl++) {
            const y0 = (floorElevations[fl] || 0.2) + 0.2;
            const y1 = (floorElevations[fl + 1] || 6.2) + 0.2;
            const dx = 3.2;
            const dy = y1 - y0;
            const railLen = Math.hypot(dx, dy);
            const pitch = Math.atan2(dy, dx);
            [-0.95, 0.95].forEach(oz => {
              floorBatchers[fl].addBox('stainless', ARCH_MAT.stainless, st.x, (y0 + y1) * 0.5 + 0.95, st.z + oz, railLen, 0.08, 0.08, 0, 0, pitch);
            });
          }
        });
        for (let fl = 0; fl < 5; fl++) {
          floorBatchers[fl].flush(fetFloorGroups[fl]);
        }

        // 5. Instanced Recessed Ceiling Lighting Fixtures along Annular Corridors
        const lightDummy = new THREE.Object3D();
        const lightPositions = [];
        for (let fl = 0; fl < 4; fl++) {
          const ly = (floorElevations[fl] || 0.2) + 5.15;
          const countRing = isMobileViewport ? 8 : 14;
          for (let i = 0; i < countRing; i++) {
            const a = (i * Math.PI * 2) / countRing;
            lightPositions.push({ x: Math.sin(a) * 20.5, y: ly, z: Math.cos(a) * 20.5, rotY: a, fl });
          }
        }
        if (lightPositions.length > 0) {
          const instCeiling = new THREE.InstancedMesh(SHARED_ARCH_GEO.ceilingLightBox, ARCH_MAT.ceilingLed, lightPositions.length);
          lightPositions.forEach((lp, idx) => {
            lightDummy.position.set(lp.x, lp.y, lp.z);
            lightDummy.rotation.set(0, lp.rotY, 0);
            lightDummy.updateMatrix();
            instCeiling.setMatrixAt(idx, lightDummy.matrix);
          });
          instCeiling.instanceMatrix.needsUpdate = true;
          fetBuildingGroup.add(instCeiling);
        }
      }

      // -----------------------------------------------------------------------
      // CANTEEN (BLD_DINING) REALISTIC EXTERIOR + FULL CUTAWAY INTERIOR
      // -----------------------------------------------------------------------
      function buildCanteenComplex(bld, bGroup) {
        const w = bld.width || 36.0;
        const d = bld.depth || 22.0;
        const h = bld.height || 9.0;
        const shellGroup = new THREE.Group();
        const roofGroup = new THREE.Group();
        const interiorGroup = new THREE.Group();
        canteenRoofGroup = roofGroup;

        // 1. Interior Checkered Tile Slab Floor & 1.8m Accessible Circulation Spine
        const baseFloor = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.tileLight);
        baseFloor.scale.set(w - 0.6, 0.34, d - 0.6);
        baseFloor.position.set(0, 0.17, 0);
        baseFloor.receiveShadow = true;
        interiorGroup.add(baseFloor);

        // Visual 1.8m+ Clear Central Aisle Runner (South Double Doors -> Serving Counter)
        const aisleStrip = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.tileAccent);
        aisleStrip.scale.set(2.4, 0.36, d - 4.0);
        aisleStrip.position.set(0, 0.18, 1.2);
        interiorGroup.add(aisleStrip);

        // Explicit 1.5m Wheelchair Turning Circle Badge inside Accessible Entry Zone
        const turnRing = new THREE.Mesh(regArchGeo(new THREE.RingGeometry(0.68, 0.84, 28)), ARCH_MAT.rampBorder);
        turnRing.rotation.x = -Math.PI / 2;
        turnRing.position.set(-4.2, 0.38, 7.6);
        interiorGroup.add(turnRing);

        // 2. Perimeter Architectural Walls (4 Walls with Real Opening on South Doors)
        const wallH = h - 1.2;
        // North wall (behind kitchen/serving counter)
        const northWall = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.canteenWall);
        northWall.scale.set(w - 0.4, wallH, 0.45);
        northWall.position.set(0, wallH * 0.5 + 0.2, -d / 2 + 0.25);
        northWall.castShadow = true;
        shellGroup.add(northWall);

        // East & West walls
        [-w / 2 + 0.25, w / 2 - 0.25].forEach(wx => {
          const ew = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.canteenWall);
          ew.scale.set(0.45, wallH, d - 0.4);
          ew.position.set(wx, wallH * 0.5 + 0.2, 0);
          ew.castShadow = true;
          shellGroup.add(ew);

          // Window Bays along East & West elevations (green-tinted architectural glass + warm bronze frames)
          [-4.8, 4.8].forEach(wz => {
            const win = createWindowBay({ width: 6.8, height: 3.1, cols: 3, depth: 0.22, variant: 'green', warmFrame: true });
            win.rotation.y = wx > 0 ? Math.PI / 2 : -Math.PI / 2;
            win.position.set(wx + (wx > 0 ? 0.24 : -0.24), 1.45, wz);
            shellGroup.add(win);
          });
        });

        // South Wall split around Centered Double Glazed Doors (x in -1.9..+1.9 stays open)
        [-10.2, 10.2].forEach(sx => {
          const sw = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.canteenWall);
          sw.scale.set(14.8, wallH, 0.45);
          sw.position.set(sx, wallH * 0.5 + 0.2, d / 2 - 0.25);
          sw.castShadow = true;
          shellGroup.add(sw);

          const winS = createWindowBay({ width: 10.6, height: 3.25, cols: 4, depth: 0.22, variant: 'green', warmFrame: true });
          winS.position.set(sx, 1.35, d / 2 - 0.02);
          shellGroup.add(winS);
        });

        // Muted sage-green upper cornice trim attached to toggleable roofGroup so Canteen Cutaway opens completely
        const topSageTrim = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.canteenTrimSage);
        topSageTrim.scale.set(w + 0.3, 0.45, d + 0.3);
        topSageTrim.position.set(0, wallH + 0.18, 0);
        roofGroup.add(topSageTrim);

        // South Portico Lintel above Double Doors
        const doorLintel = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.canteenWall);
        doorLintel.scale.set(5.8, wallH - 3.0, 0.45);
        doorLintel.position.set(0, 3.2 + (wallH - 3.0) * 0.5, d / 2 - 0.25);
        shellGroup.add(doorLintel);

        // Main Wide Double Entrance Doors (South)
        const canteenDoors = createDoorGroup({ width: 3.4, height: 2.95, isDouble: true, isGlazed: true });
        canteenDoors.position.set(0, 0.34, d / 2 - 0.2);
        shellGroup.add(canteenDoors);

        // Shaded Exterior Colonnade Porch & Stepped Plaza + Schematic 1:14 Wheelchair Ramp
        const porchDeck = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.sillStone);
        porchDeck.scale.set(22.0, 0.36, 4.2);
        porchDeck.position.set(0, 0.18, d / 2 + 2.0);
        porchDeck.receiveShadow = true;
        shellGroup.add(porchDeck);

        const porchCanopy = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.canteenTrimSage);
        porchCanopy.scale.set(22.4, 0.42, 4.4);
        porchCanopy.position.set(0, 4.35, d / 2 + 2.0);
        porchCanopy.castShadow = true;
        shellGroup.add(porchCanopy);

        const porchWoodFascia = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.canteenTimber);
        porchWoodFascia.scale.set(22.5, 0.18, 4.5);
        porchWoodFascia.position.set(0, 4.08, d / 2 + 2.0);
        shellGroup.add(porchWoodFascia);

        [-8.8, -3.4, 3.4, 8.8].forEach(cx => {
          const pCol = new THREE.Mesh(SHARED_ARCH_GEO.columnRound, ARCH_MAT.canteenTimber);
          pCol.scale.set(0.85, 4.0, 0.85);
          pCol.position.set(cx, 2.2, d / 2 + 3.8);
          pCol.castShadow = true;
          shellGroup.add(pCol);
        });

        // Framed exterior planter boxes cleanly flanking the Canteen corners (outside wheelchair ramp & doorway)
        [-17.2, 17.2].forEach(px => {
          const pBox = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.planterStone);
          pBox.scale.set(2.4, 0.52, 1.4);
          pBox.position.set(px, 0.26, d / 2 + 2.4);
          const pLeaf = new THREE.Mesh(SHARED_ARCH_GEO.shrubCluster, ARCH_MAT.shrubLeaf);
          pLeaf.scale.set(0.95, 0.65, 0.72);
          pLeaf.position.set(px, 0.85, d / 2 + 2.4);
          shellGroup.add(pBox, pLeaf);
        });

        // Prominent CANTEEN Signboard on Porch Fascia
        const canteenSign = createSignboardMesh('CANTEEN · SBMJCE DINING HALL', 14.2, 1.45, '#F5B942', '#091A14');
        canteenSign.position.set(0, 5.15, d / 2 + 4.22);
        shellGroup.add(canteenSign);

        // Schematic 1:14 Wheelchair Ramp on West Side of Porch (with Dual Handrails & Landing)
        const rampGroup = new THREE.Group();
        const rampDeckMesh = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.rampDeck);
        rampDeckMesh.scale.set(5.4, 0.16, 1.9);
        rampDeckMesh.position.set(-13.6, 0.19, d / 2 + 2.1);
        rampDeckMesh.rotation.z = 0.068; // ~1:14 schematic slope
        rampGroup.add(rampDeckMesh);

        [-0.88, 0.88].forEach(rz => {
          const rail = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.stainless);
          rail.scale.set(5.6, 0.08, 0.07);
          rail.position.set(-13.6, 1.05, d / 2 + 2.1 + rz);
          rail.rotation.z = 0.068;
          rampGroup.add(rail);
          [-16.1, -13.6, -11.1].forEach(px => {
            const post = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.stainless);
            post.scale.set(0.08, 0.92, 0.08);
            post.position.set(px, 0.62, d / 2 + 2.1 + rz);
            rampGroup.add(post);
          });
        });
        const rampSign = createSignboardMesh('ACCESS RAMP (1:14 UNVERIFIED)', 3.6, 0.68, '#35D99A', '#07130F');
        rampSign.position.set(-13.6, 1.68, d / 2 + 3.02);
        rampGroup.add(rampSign);
        shellGroup.add(rampGroup);

        // Exterior Patio Café Seating Tables (East side of South Plaza)
        [13.4, 16.4].forEach(tx => {
          const pTbl = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.tableMaple);
          pTbl.scale.set(1.5, 0.1, 1.1);
          pTbl.position.set(tx, 0.78, d / 2 + 2.2);
          shellGroup.add(pTbl);
          const pPed = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
          pPed.scale.set(0.22, 0.75, 0.22);
          pPed.position.set(tx, 0.38, d / 2 + 2.2);
          shellGroup.add(pPed);
        });

        // 3. Detailed Food Serving Counter, Tray Slide Rail, Sneeze Guard, Menu Placeholder & Staff Prep Kitchen
        const mainCounter = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.graniteCounter);
        mainCounter.scale.set(19.5, 0.96, 1.35);
        mainCounter.position.set(0, 0.82, -6.0);
        interiorGroup.add(mainCounter);

        const counterTop = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.stainless);
        counterTop.scale.set(19.8, 0.08, 1.52);
        counterTop.position.set(0, 1.32, -6.0);
        interiorGroup.add(counterTop);

        // Customer Tray Slide Rail along front south edge of Food Counter
        const trayRail = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.stainless);
        trayRail.scale.set(19.2, 0.05, 0.34);
        trayRail.position.set(0, 1.12, -5.12);
        interiorGroup.add(trayRail);

        const sneezeGuard = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.sneezeGlass);
        sneezeGuard.scale.set(19.2, 0.48, 0.06);
        sneezeGuard.position.set(0, 1.60, -5.36);
        interiorGroup.add(sneezeGuard);

        // Service Bay Dividers & Steam Tray Insets on Counter
        [-6.4, -3.2, 0, 3.2, 6.4].forEach(tx => {
          const tray = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.kitchenSteel);
          tray.scale.set(2.0, 0.07, 0.80);
          tray.position.set(tx, 1.38, -6.0);
          interiorGroup.add(tray);
        });
        [-4.8, 4.8].forEach(px => {
          const post = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
          post.scale.set(0.10, 2.2, 0.10);
          post.position.set(px, 2.42, -5.9);
          interiorGroup.add(post);
        });

        // Backsplash Accent Panel, Prep Counters & Refrigeration Cabinets along North Kitchen Wall
        const backsplash = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.backsplashTile);
        backsplash.scale.set(21.5, 2.8, 0.14);
        backsplash.position.set(0, 2.4, -10.55);
        interiorGroup.add(backsplash);

        [-11.5, -5.0, 2.0, 9.0].forEach(kx => {
          const prepBench = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.kitchenSteel);
          prepBench.scale.set(4.6, 0.98, 1.25);
          prepBench.position.set(kx, 0.83, -9.1);
          interiorGroup.add(prepBench);
        });

        // Honest Proportional Menu & Serving Signboards (recessed cleanly above counter, never looming into lens)
        const menuSign = createSignboardMesh('MENU BOARD (UNVERIFIED PLACEHOLDER)', 7.6, 0.92, '#F5B942', '#0F172A');
        menuSign.position.set(1.2, 3.35, -8.8);
        interiorGroup.add(menuSign);

        const servingSign = createSignboardMesh('FOOD SERVING COUNTER', 4.6, 0.68, '#38BDF8', '#091A14');
        servingSign.position.set(-5.8, 3.35, -8.8);
        interiorGroup.add(servingSign);

        // Waste Sorting Stations near Interior Vestibule Exit
        [2.8, 3.6, 4.4].forEach((bx, bi) => {
          const bin = new THREE.Mesh(SHARED_ARCH_GEO.binCyl, bi === 0 ? ARCH_MAT.rampDeck : (bi === 1 ? ARCH_MAT.brassHandle : ARCH_MAT.frameDark));
          bin.position.set(bx, 0.72, 8.6);
          interiorGroup.add(bin);
        });

        // 4. 10 Proportioned Dining Tables + 40 Ergonomic Multi-Part Chairs (Seat, Backrest & 4 Legs Grounded Flush on Floor)
        const diningSpec = (ARCH_SPEC.canteen && ARCH_SPEC.canteen.dining_tables) ? ARCH_SPEC.canteen.dining_tables : [];
        const chairSeatMatrices = [];
        const chairBackMatrices = [];
        const dummy = new THREE.Object3D();
        const tableBatch = createArchBatcher();

        diningSpec.forEach(tb => {
          // Table surface at y = 0.34 (floor) + 0.74 = 1.08 m realistic human height
          tableBatch.addBox('tableMaple', ARCH_MAT.tableMaple, tb.x, 1.08, tb.z, 2.35, 0.075, 1.28);
          tableBatch.addBox('frameDark', ARCH_MAT.frameDark, tb.x, 1.02, tb.z, 2.15, 0.055, 1.08);
          // Grounded table legs (0.34 -> 1.06)
          [[-0.88, -0.44], [0.88, -0.44], [-0.88, 0.44], [0.88, 0.44]].forEach(([lx, lz]) => {
            tableBatch.addBox('frameDark', ARCH_MAT.frameDark, tb.x + lx, 0.70, tb.z + lz, 0.08, 0.72, 0.08);
          });
          // Neutral stainless napkin & water carafe center props (no invented food items/brands)
          tableBatch.addBox('kitchenSteel', ARCH_MAT.kitchenSteel, tb.x - 0.16, 1.18, tb.z, 0.16, 0.12, 0.10);
          tableBatch.addBox('stainless', ARCH_MAT.stainless, tb.x + 0.18, 1.21, tb.z, 0.10, 0.18, 0.10);

          // 4 multi-part chairs neatly tucked around table perimeter
          [[-0.56, -0.94, 0], [0.56, -0.94, 0], [-0.56, 0.94, Math.PI], [0.56, 0.94, Math.PI]].forEach(([cx, cz, rot]) => {
            const chX = tb.x + cx;
            const chZ = tb.z + cz;
            const backOffZ = (rot === 0) ? -0.21 : 0.21;
            // Seat cushion at y = 0.34 (floor) + 0.46 = 0.80 m
            dummy.position.set(chX, 0.80, chZ);
            dummy.rotation.set(0, rot, 0);
            dummy.scale.set(1, 1, 1);
            dummy.updateMatrix();
            chairSeatMatrices.push(dummy.matrix.clone());

            // Contoured Backrest at y = 0.80 + 0.24 = 1.04 m
            dummy.position.set(chX, 1.04, chZ + backOffZ);
            dummy.rotation.set(rot === 0 ? -0.06 : 0.06, rot, 0);
            dummy.scale.set(1, 1, 1);
            dummy.updateMatrix();
            chairBackMatrices.push(dummy.matrix.clone());

            // 4 Grounded Slender Chair Legs (y = 0.34 -> 0.78)
            [[-0.19, -0.18], [0.19, -0.18], [-0.19, 0.18], [0.19, 0.18]].forEach(([clx, clz]) => {
              tableBatch.addBox('chairFrame', ARCH_MAT.chairFrame, chX + clx, 0.56, chZ + clz, 0.045, 0.44, 0.045);
            });
          });
        });
        tableBatch.flush(interiorGroup);

        const warmInteriorLight = new THREE.PointLight(0xFFF3D6, 1.1, 44);
        warmInteriorLight.position.set(0, 5.2, 0);
        interiorGroup.add(warmInteriorLight);
        const counterFillLight = new THREE.PointLight(0xF8FAFC, 0.85, 24);
        counterFillLight.position.set(0, 3.8, -5.0);
        interiorGroup.add(counterFillLight);

        if (chairSeatMatrices.length > 0) {
          const instSeats = new THREE.InstancedMesh(SHARED_ARCH_GEO.chairSeat, ARCH_MAT.chairTeal, chairSeatMatrices.length);
          chairSeatMatrices.forEach((mtx, idx) => instSeats.setMatrixAt(idx, mtx));
          instSeats.instanceMatrix.needsUpdate = true;
          interiorGroup.add(instSeats);

          const instBacks = new THREE.InstancedMesh(SHARED_ARCH_GEO.chairBack, ARCH_MAT.chairTeal, chairBackMatrices.length);
          chairBackMatrices.forEach((mtx, idx) => instBacks.setMatrixAt(idx, mtx));
          instBacks.instanceMatrix.needsUpdate = true;
          interiorGroup.add(instBacks);
        }

        // Instanced Warm Interior Ceiling Lighting Panels
        const cLights = [];
        [-10, 0, 10].forEach(lx => {
          [-4, 4].forEach(lz => {
            dummy.position.set(lx, h - 1.25, lz);
            dummy.rotation.set(0, 0, 0);
            dummy.updateMatrix();
            cLights.push(dummy.matrix.clone());
          });
        });
        const instCLights = new THREE.InstancedMesh(SHARED_ARCH_GEO.ceilingLightBox, ARCH_MAT.ceilingLed, cLights.length);
        cLights.forEach((mtx, i) => instCLights.setMatrixAt(i, mtx));
        instCLights.instanceMatrix.needsUpdate = true;
        interiorGroup.add(instCLights);

        // 5. Toggleable Cutaway Terracotta Skylight Roof Group
        const mainRoofDeck = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.terracotta);
        mainRoofDeck.scale.set(w + 0.8, 0.65, d + 0.8);
        mainRoofDeck.position.set(0, h - 0.5, 0);
        mainRoofDeck.castShadow = true;
        roofGroup.add(mainRoofDeck);

        const skylightMonitor = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.doorGlass);
        skylightMonitor.scale.set(16.0, 0.72, 6.2);
        skylightMonitor.position.set(0, h + 0.15, 0.5);
        roofGroup.add(skylightMonitor);

        bGroup.add(interiorGroup);
        bGroup.add(shellGroup);
        bGroup.add(roofGroup);
      }

      function toggleCanteenCutaway(forceState = null) {
        canteenCutawayActive = (forceState === null) ? !canteenCutawayActive : !!forceState;
        if (canteenRoofGroup) {
          canteenRoofGroup.visible = !canteenCutawayActive;
        }
        if (typeof locationMeshMap !== 'undefined' && locationMeshMap['OUT_DINING_COMPLEX']) {
          locationMeshMap['OUT_DINING_COMPLEX'].visible = !canteenCutawayActive;
        }
        if (typeof buildingGroupMap !== 'undefined' && buildingGroupMap['BLD_DINING']) {
          buildingGroupMap['BLD_DINING'].children.forEach(ch => {
            if (ch.isSprite) ch.visible = !canteenCutawayActive;
          });
        }
        if (typeof labelsGroup !== 'undefined' && labelsGroup) {
          labelsGroup.visible = !canteenCutawayActive && (typeof isSmartLabelsOn !== 'undefined' ? isSmartLabelsOn : true);
        }
        const btnCanteenCut = document.getElementById('btn-canteen-cutaway');
        if (btnCanteenCut) btnCanteenCut.classList.toggle('active', canteenCutawayActive);
      }

      // -----------------------------------------------------------------------
      // SECONDARY CAMPUS BUILDINGS ARCHITECTURAL ENHANCEMENT
      // -----------------------------------------------------------------------
      function enhanceSecondaryBuildings(bld, bGroup) {
        const bid = bld.id;
        const w = bld.width || 24;
        const d = bld.depth || 18;
        const h = bld.height || 10;

        if (bid === 'BLD_HOSTELS') {
          [-11.5, 11.5].forEach((wx, idx) => {
            const wingDoor = createDoorGroup({ width: 2.2, height: 2.5, isDouble: true, isGlazed: true });
            wingDoor.position.set(wx, 0.18, 17.0);
            bGroup.add(wingDoor);

            for (let fl = 0; fl < 3; fl++) {
              const winS = createWindowBay({ width: 12.6, height: 2.1, cols: 5, depth: 0.2, variant: 'neutral', warmFrame: true });
              winS.position.set(wx, 3.5 + fl * 3.8, 17.05);
              bGroup.add(winS);

              const winN = createWindowBay({ width: 12.6, height: 2.1, cols: 5, depth: 0.2, variant: 'neutral', warmFrame: true });
              winN.rotation.y = Math.PI;
              winN.position.set(wx, 3.5 + fl * 3.8, -17.05);
              bGroup.add(winN);
            }
            const sign = createSignboardMesh(idx === 0 ? 'HOSTEL WING WEST' : 'HOSTEL WING EAST', 8.5, 0.95, '#60A5FA');
            sign.position.set(wx, 3.1, 17.22);
            bGroup.add(sign);
          });
        } else if (bid === 'BLD_ADMIN') {
          const admDoor = createDoorGroup({ width: 3.0, height: 2.9, isDouble: true, isGlazed: true });
          admDoor.position.set(0, 0.4, d * 0.46 + 0.1);
          bGroup.add(admDoor);
          const admCurtain = createWindowBay({ width: 12.0, height: 3.2, cols: 5, depth: 0.22, variant: 'neutral' });
          admCurtain.position.set(0, 4.9, d * 0.46 + 0.12);
          bGroup.add(admCurtain);
          [-w * 0.5 - 0.05, w * 0.5 + 0.05].forEach(ex => {
            const sideWin = createWindowBay({ width: 12.4, height: 2.6, cols: 4, depth: 0.2, variant: 'neutral' });
            sideWin.rotation.y = ex > 0 ? Math.PI / 2 : -Math.PI / 2;
            sideWin.position.set(ex, 4.6, 0);
            bGroup.add(sideWin);
          });
          [-8.2, 8.2].forEach(px => {
            const plBox = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.planterStone);
            plBox.scale.set(2.2, 0.48, 1.5);
            plBox.position.set(px, 0.24, d * 0.48 + 1.8);
            const plShrub = new THREE.Mesh(SHARED_ARCH_GEO.shrubCluster, ARCH_MAT.shrubLeaf);
            plShrub.scale.set(0.82, 0.58, 0.65);
            plShrub.position.set(px, 0.78, d * 0.48 + 1.8);
            bGroup.add(plBox, plShrub);
          });
          const admSign = createSignboardMesh('ADMINISTRATION BLOCK', 10.2, 1.05, '#35D99A');
          admSign.position.set(0, 4.15, d * 0.48 + 0.1);
          bGroup.add(admSign);
        } else if (bid === 'BLD_EAST_ACADEMIC') {
          const eastDoor = createDoorGroup({ width: 2.6, height: 2.7, isDouble: true, isGlazed: true });
          eastDoor.rotation.y = -Math.PI / 2;
          eastDoor.position.set(-20.1, 0.2, 0);
          bGroup.add(eastDoor);
          for (let fl = 0; fl < 2; fl++) {
            const eastWinW = createWindowBay({ width: 22.0, height: 2.6, cols: 7, depth: 0.22, variant: 'blue' });
            eastWinW.rotation.y = -Math.PI / 2;
            eastWinW.position.set(-20.1, 3.8 + fl * 4.4, 0);
            bGroup.add(eastWinW);

            const eastWinS = createWindowBay({ width: 18.0, height: 2.6, cols: 6, depth: 0.22, variant: 'blue' });
            eastWinS.position.set(8.0, 3.6 + fl * 4.2, 13.1);
            bGroup.add(eastWinS);
          }
          // Vertical muted architectural blue sunshade fins along East hall wing
          for (let fz = -9; fz <= 9; fz += 6) {
            const fin = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.academicBlue);
            fin.scale.set(0.55, 10.4, 0.35);
            fin.position.set(20.1, 5.2, fz);
            bGroup.add(fin);
          }
          const eastSign = createSignboardMesh('EAST ACADEMIC COMPLEX', 10.6, 1.05, '#35D99A');
          eastSign.rotation.y = -Math.PI / 2;
          eastSign.position.set(-20.3, 3.9, 0);
          bGroup.add(eastSign);
        } else if (bid === 'BLD_COLOSSEUM') {
          const arenaGlass = createWindowBay({ width: 12.0, height: 3.4, cols: 5, depth: 0.24, variant: 'neutral' });
          arenaGlass.position.set(0, 4.2, 19.6);
          bGroup.add(arenaGlass);
          const arenaDoor = createDoorGroup({ width: 3.6, height: 3.1, isDouble: true, isGlazed: true });
          arenaDoor.position.set(0, 0.2, 20.1);
          bGroup.add(arenaDoor);
          const colSign = createSignboardMesh('THE COLOSSEUM ARENA', 11.4, 1.15, '#F5B942');
          colSign.position.set(0, 8.2, 20.3);
          bGroup.add(colSign);
        } else if (bid === 'BLD_AQUATICS') {
          const aqDoor = createDoorGroup({ width: 2.4, height: 2.5, isDouble: true, isGlazed: true });
          aqDoor.position.set(0, 0.2, d * 0.48);
          bGroup.add(aqDoor);
          const aqSideWin = createWindowBay({ width: 14.0, height: 2.8, cols: 5, depth: 0.18, variant: 'blue' });
          aqSideWin.rotation.y = Math.PI / 2;
          aqSideWin.position.set(-9.9, 1.5, 0);
          bGroup.add(aqSideWin);
        } else if (bid === 'BLD_AEROSPACE') {
          const hDoor = createDoorGroup({ width: 3.8, height: 3.2, isDouble: true, isGlazed: true });
          hDoor.position.set(0, 0.2, d * 0.48);
          bGroup.add(hDoor);
          const clere = createWindowBay({ width: 18.0, height: 1.5, cols: 6, depth: 0.2, variant: 'blue' });
          clere.rotation.y = Math.PI / 2;
          clere.position.set(11.1, 3.2, 0);
          bGroup.add(clere);
          const hSign = createSignboardMesh('AEROSPACE RESEARCH HANGAR', 11.2, 1.0, '#60A5FA');
          hSign.position.set(0, 4.4, d * 0.5);
          bGroup.add(hSign);
        } else if (bid === 'BLD_HOSTEL_NORTH') {
          [-17, 0, 17].forEach(hx => {
            const win = createWindowBay({ width: 10.6, height: 2.2, cols: 4, depth: 0.18, variant: 'neutral', warmFrame: true });
            win.position.set(hx, 3.8, 7.05);
            bGroup.add(win);
            const winBack = createWindowBay({ width: 10.6, height: 2.2, cols: 4, depth: 0.18, variant: 'neutral', warmFrame: true });
            winBack.rotation.y = Math.PI;
            winBack.position.set(hx, 3.8, -7.05);
            bGroup.add(winBack);
          });
          const nhSign = createSignboardMesh('NORTH HOSTEL CLUSTER', 10.4, 0.95, '#60A5FA');
          nhSign.position.set(0, 7.6, 7.25);
          bGroup.add(nhSign);
        } else if (bid === 'BLD_WEST_SUBSTATION') {
          const utilDoor = createDoorGroup({ width: 1.6, height: 2.2, isDouble: false, isFireExit: true });
          utilDoor.position.set(0, 0.2, d * 0.48);
          bGroup.add(utilDoor);
        }
      }

      // -----------------------------------------------------------------------
      // COLLISION-CHECKED LANDSCAPING, STREETLIGHTS, COURTS & PARKING MARKINGS
      // -----------------------------------------------------------------------
      function distToSegmentSq(px, pz, x1, z1, x2, z2) {
        const l2 = (x2 - x1) * (x2 - x1) + (z2 - z1) * (z2 - z1);
        if (l2 === 0) return (px - x1) * (px - x1) + (pz - z1) * (pz - z1);
        let t = ((px - x1) * (x2 - x1) + (pz - z1) * (z2 - z1)) / l2;
        t = Math.max(0, Math.min(1, t));
        const dx = px - (x1 + t * (x2 - x1));
        const dz = pz - (z1 + t * (z2 - z1));
        return dx * dx + dz * dz;
      }

      function isClearForLandscaping(x, z, pad = 3.2) {
        const blds = DATA.buildings || [];
        for (let i = 0; i < blds.length; i++) {
          const b = blds[i];
          const hw = (b.width || 24) * 0.5 + pad + 1.8;
          const hd = (b.depth || 20) * 0.5 + pad + 1.8;
          if (Math.abs(x - b.center_x) < hw && Math.abs(z - b.center_z) < hd) return false;
        }
        // Protect FET radial portico & West accessible ramp apron explicitly
        if (Math.hypot(x, z) < 42.5 + pad) return false;
        if (Math.abs(x) < 12 && z >= 28 && z <= 48) return false;

        const roads = DATA.roads || [];
        for (let i = 0; i < roads.length; i++) {
          const pts = roads[i].points || [];
          const halfW = (roads[i].width_m || 5.0) * 0.5 + pad + 0.6;
          for (let j = 0; j < pts.length - 1; j++) {
            if (distToSegmentSq(x, z, pts[j][0], pts[j][1], pts[j + 1][0], pts[j + 1][1]) < halfW * halfW) {
              return false;
            }
          }
        }
        // Protect ALL outdoor walkable pathways & wheelchair turning zones from tree/bush placement
        const pws = DATA.pathways || [];
        const pathClearSq = Math.max(2.6, pad) * Math.max(2.6, pad);
        for (let i = 0; i < pws.length; i++) {
          const pe = pws[i];
          if (pe.is_cross_floor || pe.source_floor !== -1) continue;
          const sp = pe.source_pos, dp = pe.dest_pos;
          if (!sp || !dp) continue;
          if (distToSegmentSq(x, z, sp.x, sp.z, dp.x, dp.z) < pathClearSq) return false;
        }
        // Protect Sports Plaza (65, -5), North Twin Courts (56, -56), South Retention Pond (-34, 98), Parking Zones
        if (Math.abs(x - 65) < 21 && Math.abs(z + 5) < 15) return false;
        if (Math.abs(x - 56) < 16 && Math.abs(z + 56) < 13) return false;
        if (Math.abs(x + 34) < 19 && Math.abs(z - 98) < 15) return false;
        if (Math.abs(x - 25) < 13 && Math.abs(z - 105) < 10) return false;
        if (Math.abs(x + 48) < 12 && Math.abs(z - 12) < 10) return false;
        return true;
      }

      function buildCampusEnvironmentInfra(outdoorGroup, stripeMat, mullionMat) {
        const dummy = new THREE.Object3D();

        // 1. Two-Tone Instanced Shrubs / Hedges along Clear Lawn Borders & Quad Gardens
        const shrubDarkCoords = [];
        const shrubLightCoords = [];
        for (let i = 0; i < 200; i++) {
          const a = i * 2.39996;
          const r = 46 + (i % 21) * 5.6;
          const sx = Math.cos(a) * r + 18;
          const sz = Math.sin(a) * r - 12;
          if (sx > -90 && sx < 168 && sz > -146 && sz < 136 && isClearForLandscaping(sx, sz, 2.8)) {
            if (i % 3 === 0) shrubLightCoords.push([sx, sz, 0.68 + (i % 3) * 0.14]);
            else shrubDarkCoords.push([sx, sz, 0.72 + (i % 4) * 0.14]);
          }
        }
        [
          [shrubDarkCoords, ARCH_MAT.shrubLeaf, isMobileViewport ? 42 : 70],
          [shrubLightCoords, ARCH_MAT.shrubLight, isMobileViewport ? 22 : 38]
        ].forEach(([coords, sMat, cap]) => {
          const lim = Math.min(cap, coords.length);
          if (lim > 0) {
            const inst = new THREE.InstancedMesh(SHARED_ARCH_GEO.shrubCluster, sMat, lim);
            for (let i = 0; i < lim; i++) {
              const [sx, sz, sc] = coords[i];
              dummy.position.set(sx, 0.52 * sc, sz);
              dummy.scale.set(sc * 1.18, sc * 0.76, sc * 1.18);
              dummy.rotation.set(0, i * 0.7, 0);
              dummy.updateMatrix();
              inst.setMatrixAt(i, dummy.matrix);
            }
            inst.instanceMatrix.needsUpdate = true;
            outdoorGroup.add(inst);
          }
        });

        // 2. Instanced Campus Streetlights along NH-948, Entrance Ave, FET Loop & Canteen Promenade
        const lampPts = [
          [11, 134], [29, 134], [13, 114], [29, 114], [15, 90], [31, 88],
          [38, 46], [52, 46], [70, 46], [52, 10], [78, 10],
          [-45, 45], [-45, 0], [-45, -45], [45, -45], [82, -45], [82, 5]
        ];
        if (lampPts.length > 0) {
          const polesInst = new THREE.InstancedMesh(SHARED_ARCH_GEO.poleTaper, ARCH_MAT.frameDark, lampPts.length);
          const headsInst = new THREE.InstancedMesh(SHARED_ARCH_GEO.lampHead, ARCH_MAT.streetLampGlow, lampPts.length);
          lampPts.forEach(([lx, lz], idx) => {
            dummy.position.set(lx, 3.1, lz);
            dummy.scale.set(1, 1, 1);
            dummy.rotation.set(0, 0, 0);
            dummy.updateMatrix();
            polesInst.setMatrixAt(idx, dummy.matrix);

            dummy.position.set(lx, 6.25, lz);
            dummy.updateMatrix();
            headsInst.setMatrixAt(idx, dummy.matrix);
          });
          polesInst.instanceMatrix.needsUpdate = true;
          headsInst.instanceMatrix.needsUpdate = true;
          outdoorGroup.add(polesInst, headsInst);
        }

        // 3. Crisp Parking Zones (Accessible Parking A & FET West Parking with kerb border & ADA bay)
        [[25, 105, 5, true], [-48, 12, 4, false]].forEach(([px, pz, bays, hasAdaBay]) => {
          const kerb = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.planterStone);
          kerb.scale.set(bays * 3.4 + 2.6, 0.08, 8.2);
          kerb.position.set(px, 0.02, pz);
          outdoorGroup.add(kerb);

          const pad = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.parkingPad);
          pad.scale.set(bays * 3.4 + 2.0, 0.09, 7.6);
          pad.position.set(px, 0.045, pz);
          pad.receiveShadow = true;
          outdoorGroup.add(pad);

          if (hasAdaBay) {
            const adaPad = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.parkingAdaBlue);
            adaPad.scale.set(3.0, 0.095, 5.2);
            adaPad.position.set(px - bays * 1.7 + 1.7, 0.05, pz);
            outdoorGroup.add(adaPad);
          }
          for (let b = 0; b <= bays; b++) {
            const bx = px - (bays * 1.7) + b * 3.4;
            const line = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, stripeMat);
            line.scale.set(0.14, 0.10, 5.4);
            line.position.set(bx, 0.055, pz);
            outdoorGroup.add(line);
          }
          const parkSign = createSignboardMesh('ACCESSIBLE PARKING', 4.4, 0.8, '#60A5FA', '#0F172A');
          parkSign.position.set(px, 2.3, pz - 4.2);
          outdoorGroup.add(parkSign);
        });

        // 4. Cricket Stadium Sightscreen & Playground Perimeter Seating
        const sightscreen = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, stripeMat);
        sightscreen.scale.set(11.0, 4.2, 0.55);
        sightscreen.position.set(30, 2.1, -121);
        outdoorGroup.add(sightscreen);

        // Two-part Park Benches in Shaded Plaza & Parkland Corners (strictly checked against pathways)
        [[24, 52, 0], [34, 52, 0], [50, 36, Math.PI], [-9, 44, 0], [9, 44, 0], [-22, 84, Math.PI * 0.25], [80, -18, -Math.PI * 0.5]].forEach(([bx, bz, rot]) => {
          if (!isClearForLandscaping(bx, bz, 1.2) && Math.hypot(bx, bz) < 42.5) return;
          const bSeat = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.tableMaple);
          bSeat.scale.set(2.2, 0.14, 0.68);
          bSeat.position.set(bx, 0.44, bz);
          bSeat.rotation.y = rot;
          const bBase = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
          bBase.scale.set(1.9, 0.36, 0.52);
          bBase.position.set(bx, 0.20, bz);
          bBase.rotation.y = rot;
          outdoorGroup.add(bSeat, bBase);
        });

        // Campus Directional Signposts at Major Junctions
        [
          [22, 130, 'MAIN GATE · NH-948'],
          [32, 46, 'QUAD · FET · CANTEEN ->'],
          [49, 26, '<- FET | CANTEEN ->']
        ].forEach(([sx, sz, lbl]) => {
          const post = new THREE.Mesh(SHARED_ARCH_GEO.unitBox, ARCH_MAT.frameDark);
          post.scale.set(0.18, 2.8, 0.18);
          post.position.set(sx, 1.4, sz);
          const board = createSignboardMesh(lbl, 5.2, 0.85, '#35D99A', '#07130F');
          board.position.set(sx, 2.95, sz);
          outdoorGroup.add(post, board);
        });
      }

      // -----------------------------------------------------------------------
      // LIGHTING PRESETS, CAMERA BOUNDS & RESOURCE DISPOSAL
      // -----------------------------------------------------------------------
      function applyLightingPreset(mode, ctx) {
        const presets = ARCH_SPEC.lighting_presets || {};
        const p = presets[mode] || presets.afternoon;
        if (!p || !ctx) return;
        activeLightingMode = mode;

        if (ctx.scene) {
          ctx.scene.background.set(p.bg);
          if (ctx.scene.fog) ctx.scene.fog.color.set(p.fog);
          ctx.scene.environment = proceduralEnvTex;
        }
        if (ctx.sunLight) {
          ctx.sunLight.position.set(p.sun_pos[0], p.sun_pos[1], p.sun_pos[2]);
          ctx.sunLight.color.set(p.sun_color);
          ctx.sunLight.intensity = p.sun_intensity;
        }
        if (ctx.hemiLight) {
          ctx.hemiLight.color.set(p.hemi_sky);
          ctx.hemiLight.groundColor.set(p.hemi_ground);
          ctx.hemiLight.intensity = p.hemi_intensity;
        }
        if (ctx.ambientLight) ctx.ambientLight.intensity = p.ambient_intensity;
        if (ctx.renderer) ctx.renderer.toneMappingExposure = p.exposure;
        ARCH_MAT.streetLampGlow.emissiveIntensity = p.lamp_emissive || 0.25;
        const winEm = p.window_emissive || 0.08;
        ARCH_MAT.windowGlassBlue.emissiveIntensity = winEm;
        ARCH_MAT.windowGlassNeutral.emissiveIntensity = winEm;
        ARCH_MAT.windowGlassGreen.emissiveIntensity = winEm;
        ARCH_MAT.doorGlass.emissiveIntensity = winEm;

        document.querySelectorAll('.lighting-preset-btn').forEach(btn => {
          btn.classList.toggle('active', btn.dataset.lighting === mode);
        });
      }

      function clampCameraBounds(camera, controls) {
        const cb = ARCH_SPEC.camera_bounds || { min_x: -145, max_x: 200, min_z: -190, max_z: 195, min_y: 2.2, max_y: 380 };
        camera.position.x = Math.max(cb.min_x, Math.min(cb.max_x, camera.position.x));
        camera.position.z = Math.max(cb.min_z, Math.min(cb.max_z, camera.position.z));
        camera.position.y = Math.max(cb.min_y, Math.min(cb.max_y, camera.position.y));
        if (controls && controls.target) {
          controls.target.x = Math.max(cb.min_x * 0.7, Math.min(cb.max_x * 0.7, controls.target.x));
          controls.target.z = Math.max(cb.min_z * 0.7, Math.min(cb.max_z * 0.7, controls.target.z));
          controls.target.y = Math.max(0.0, Math.min(75.0, controls.target.y));
        }
      }

      let perfFrameCount = 0;
      let perfAccumTime = 0;
      let perfFps = 60;
      function updatePerfTelemetry(delta, renderer) {
        perfFrameCount += 1;
        perfAccumTime += Math.max(0.001, delta);
        if (perfAccumTime >= 0.5 || !window.SCENE_PERF_METRICS) {
          perfFps = Math.round(perfFrameCount / perfAccumTime);
          perfFrameCount = 0;
          perfAccumTime = 0;
          const info = (renderer && renderer.info && renderer.info.render) ? renderer.info.render : {};
          window.SCENE_PERF_METRICS = {
            fps: perfFps,
            drawCalls: info.calls || 0,
            triangles: info.triangles || 0,
            animatedDoorsCount: animatedDoorsList.length,
            canteenCutaway: canteenCutawayActive,
            lightingMode: activeLightingMode,
            isMobileViewport: isMobileViewport
          };
          if (document.body) {
            document.body.dataset.scenePerf = JSON.stringify(window.SCENE_PERF_METRICS);
          }
        }
      }

      function disposeSceneResources(sceneObj, rendererObj) {
        try {
          phase18Disposables.geometries.forEach(g => g && g.dispose && g.dispose());
          phase18Disposables.materials.forEach(m => m && m.dispose && m.dispose());
          phase18Disposables.textures.forEach(t => t && t.dispose && t.dispose());
          if (sceneObj) {
            sceneObj.traverse(obj => {
              if (obj.geometry && obj.geometry.dispose) obj.geometry.dispose();
              if (obj.material) {
                const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
                mats.forEach(mm => mm && mm.dispose && mm.dispose());
              }
            });
          }
          if (rendererObj && rendererObj.dispose) rendererObj.dispose();
        } catch (err) {
          // Graceful shutdown on unload
        }
      }
"""
