# Parametric UAV Benchmark STL Models

All 4 binary `.stl` files in `stl/` are generated parametrically by [`src/geometry_3d.py`](../src/geometry_3d.py) with watertight manifold topology and outward-facing normals (no external CAD software required to regenerate).

| File | Benchmark Role | Key Print Feature Tested | Bambu Lab FDM Setup | Formlabs Form 4 SLA Setup |
| :--- | :--- | :--- | :--- | :--- |
| `stl/naca2412_wing_rib.stl` | 180 mm chord NACA 2412 airfoil rib | Thin trailing edge, Ø12 mm carbon-spar boss, truss webs | Lay flat (XY load plane!), 0.20 mm layer, 4 walls, PETG-CF / PAHT-CF, 0.4 mm hardened nozzle | Slight 15° tilt, Tough 2000 V2 or Rigid 4000, 0.05 mm layer, light support density on bottom edge |
| `stl/uav_motor_mount.stl` | Cantilever 16 mm boom motor mount | Boom clamp, twin gussets, 16×19 mm M3 firewall, thermal soak | Side-print so bending runs along XY perimeters! 0.16 mm layer, 5–6 walls, PPA-CF / PET-CF / PAHT-CF | 30° tilt with drain clearance, Rigid 10K or High Temp V2, full thermal post-cure |
| `stl/spar_joiner_bracket.stl` | 4.5° dihedral spar joiner clevis | Twin angled Ø12 mm sockets, shear web, M4 lugs | Flat or 45° jig, 100% infill / 6 walls, PPA-CF / PA6-CF (sealed drybox!) | 25° tilt, Rigid 4000 / Tough 2000 V2, isotropic socket shear strength |
| `stl/pitot_aero_mast.stl` | Hollow NACA 0012 pitot-static mast | Internal pressure channel, thin airfoil surface Ra, probe boom | Vertical (Z) requires careful cooling & brim; higher Ra (~9 µm) needs sanding | **Best fit for SLA:** 20° tilt with flushable channel, Grey V5 / Rigid 4000, Ra ≈ 1.3 µm |
