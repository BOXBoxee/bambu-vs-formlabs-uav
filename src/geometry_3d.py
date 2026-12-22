"""
Parametric watertight binary STL generator for the 4 UAV benchmark components.

Every mesh uses pure NumPy + stdlib `struct` (zero external CAD dependencies),
verifies outward-facing normals via signed volume, and also exports compact
JSON vertex/normal arrays for direct WebGL rendering in the interactive workbench.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Any

import numpy as np


def _normalize(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else np.array([0.0, 0.0, 1.0], dtype=np.float32)


def _tri_normal(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    return _normalize(np.cross(b - a, c - a))


def signed_volume(tris: np.ndarray) -> float:
    """Compute signed volume of a closed triangle mesh (N, 3, 3)."""
    v0 = tris[:, 0, :]
    v1 = tris[:, 1, :]
    v2 = tris[:, 2, :]
    return float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)


def ensure_outward_winding(tris: np.ndarray) -> np.ndarray:
    if signed_volume(tris) < 0:
        return tris[:, [0, 2, 1], :]
    return tris


def write_binary_stl(tris: np.ndarray, out_path: Path, header_text: str = "Bambu-vs-Formlabs-UAV") -> Path:
    """Write an (N, 3, 3) float32 triangle array to a binary STL file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header = header_text.encode("ascii", errors="ignore")[:80].ljust(80, b" ")
    with out_path.open("wb") as fh:
        fh.write(header)
        fh.write(struct.pack("<I", len(tris)))
        for tri in tris:
            a, b, c = tri[0], tri[1], tri[2]
            n = _tri_normal(a, b, c)
            fh.write(
                struct.pack(
                    "<12fH",
                    float(n[0]), float(n[1]), float(n[2]),
                    float(a[0]), float(a[1]), float(a[2]),
                    float(b[0]), float(b[1]), float(b[2]),
                    float(c[0]), float(c[1]), float(c[2]),
                    0,
                )
            )
    return out_path


def _add_box(tris: list[list[np.ndarray]], xmin: float, xmax: float, ymin: float, ymax: float, zmin: float, zmax: float) -> None:
    p = [
        np.array([xmin, ymin, zmin], dtype=np.float32),
        np.array([xmax, ymin, zmin], dtype=np.float32),
        np.array([xmax, ymax, zmin], dtype=np.float32),
        np.array([xmin, ymax, zmin], dtype=np.float32),
        np.array([xmin, ymin, zmax], dtype=np.float32),
        np.array([xmax, ymin, zmax], dtype=np.float32),
        np.array([xmax, ymax, zmax], dtype=np.float32),
        np.array([xmin, ymax, zmax], dtype=np.float32),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2),  # bottom -Z
        (4, 5, 6), (4, 6, 7),  # top +Z
        (0, 1, 5), (0, 5, 4),  # front -Y
        (2, 3, 7), (2, 7, 6),  # back +Y
        (0, 4, 7), (0, 7, 3),  # left -X
        (1, 2, 6), (1, 6, 5),  # right +X
    ]
    for i, j, k in faces:
        tris.append([p[i], p[j], p[k]])


def _add_quad(tris: list[list[np.ndarray]], a: np.ndarray, b: np.ndarray, c: np.ndarray, d: np.ndarray) -> None:
    tris.append([a, b, c])
    tris.append([a, c, d])


def _extrude_annulus(
    tris: list[list[np.ndarray]],
    outer_pts: np.ndarray,
    inner_pts: np.ndarray,
    z0: float,
    z1: float,
    axis: str = "z",
) -> None:
    """
    Extrude a closed 2D ring defined by `outer_pts` (M, 2) and `inner_pts` (M, 2)
    both parameterized CCW in identical angular order. Guaranteed watertight & manifold!
    """
    m = len(outer_pts)

    def to3(pt: np.ndarray, h: float) -> np.ndarray:
        if axis == "z":
            return np.array([pt[0], pt[1], h], dtype=np.float32)
        if axis == "x":
            return np.array([h, pt[0], pt[1]], dtype=np.float32)
        return np.array([pt[0], h, pt[1]], dtype=np.float32)

    for i in range(m):
        j = (i + 1) % m
        o0, o1 = outer_pts[i], outer_pts[j]
        i0, i1 = inner_pts[i], inner_pts[j]

        # Bottom face (z0)
        _add_quad(tris, to3(o0, z0), to3(i0, z0), to3(i1, z0), to3(o1, z0))
        # Top face (z1)
        _add_quad(tris, to3(o0, z1), to3(o1, z1), to3(i1, z1), to3(i0, z1))
        # Outer wall
        _add_quad(tris, to3(o0, z0), to3(o1, z0), to3(o1, z1), to3(o0, z1))
        # Inner wall (reversed winding)
        _add_quad(tris, to3(i0, z0), to3(i0, z1), to3(i1, z1), to3(i1, z0))


def _extrude_solid_profile(
    tris: list[list[np.ndarray]],
    pts: np.ndarray,
    z0: float,
    z1: float,
    center: tuple[float, float] | None = None,
) -> None:
    """Extrude a CCW star-shaped 2D polygon along Z."""
    m = len(pts)
    cx, cy = center if center is not None else (float(np.mean(pts[:, 0])), float(np.mean(pts[:, 1])))
    cb = np.array([cx, cy, z0], dtype=np.float32)
    ct = np.array([cx, cy, z1], dtype=np.float32)
    for i in range(m):
        j = (i + 1) % m
        a0 = np.array([pts[i, 0], pts[i, 1], z0], dtype=np.float32)
        b0 = np.array([pts[j, 0], pts[j, 1], z0], dtype=np.float32)
        a1 = np.array([pts[i, 0], pts[i, 1], z1], dtype=np.float32)
        b1 = np.array([pts[j, 0], pts[j, 1], z1], dtype=np.float32)
        tris.append([cb, b0, a0])
        tris.append([ct, a1, b1])
        _add_quad(tris, a0, b0, b1, a1)


def _add_prism_x(
    tris: list[list[np.ndarray]],
    pts_yz: np.ndarray,
    x0: float,
    x1: float,
    cx: float | None = None,
) -> None:
    m = len(pts_yz)
    cy = float(np.mean(pts_yz[:, 0]))
    cz = float(np.mean(pts_yz[:, 1]))
    c0 = np.array([x0, cy, cz], dtype=np.float32)
    c1 = np.array([x1, cy, cz], dtype=np.float32)
    for i in range(m):
        j = (i + 1) % m
        a0 = np.array([x0, pts_yz[i, 0], pts_yz[i, 1]], dtype=np.float32)
        b0 = np.array([x0, pts_yz[j, 0], pts_yz[j, 1]], dtype=np.float32)
        a1 = np.array([x1, pts_yz[i, 0], pts_yz[i, 1]], dtype=np.float32)
        b1 = np.array([x1, pts_yz[j, 0], pts_yz[j, 1]], dtype=np.float32)
        tris.append([c0, b0, a0])
        tris.append([c1, a1, b1])
        _add_quad(tris, a0, b0, b1, a1)


def _naca4_coords(m_cam: float, p_pos: float, t_thick: float, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (xu, yu, xl, yl) for unit-chord NACA 4-digit airfoil with closed trailing edge."""
    yt = 5.0 * t_thick * (
        0.2969 * np.sqrt(np.maximum(x, 0.0))
        - 0.1260 * x
        - 0.3516 * x**2
        + 0.2843 * x**3
        - 0.1036 * x**4  # closed TE
    )
    if m_cam <= 0 or p_pos <= 0:
        return x, yt, x, -yt

    yc = np.where(
        x < p_pos,
        (m_cam / p_pos**2) * (2 * p_pos * x - x**2),
        (m_cam / (1 - p_pos) ** 2) * ((1 - 2 * p_pos) + 2 * p_pos * x - x**2),
    )
    dyc = np.where(
        x < p_pos,
        (2 * m_cam / p_pos**2) * (p_pos - x),
        (2 * m_cam / (1 - p_pos) ** 2) * (p_pos - x),
    )
    theta = np.arctan(dyc)
    xu = x - yt * np.sin(theta)
    yu = yc + yt * np.cos(theta)
    xl = x + yt * np.sin(theta)
    yl = yc - yt * np.cos(theta)
    return xu, yu, xl, yl


def _add_extruded_tube_segment(
    tris: list[list[np.ndarray]],
    p0: np.ndarray,
    p1: np.ndarray,
    r_outer: float,
    r_inner: float,
    segs: int = 24,
) -> None:
    axis = _normalize(p1 - p0)
    ref = np.array([0.0, 0.0, 1.0], dtype=np.float32) if abs(axis[2]) < 0.9 else np.array([0.0, 1.0, 0.0], dtype=np.float32)
    u = _normalize(np.cross(axis, ref))
    v = np.cross(axis, u)
    angles = np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False)
    for i in range(segs):
        j = (i + 1) % segs
        ca0, sa0 = math.cos(angles[i]), math.sin(angles[i])
        ca1, sa1 = math.cos(angles[j]), math.sin(angles[j])
        d0 = u * ca0 + v * sa0
        d1 = u * ca1 + v * sa1
        o00 = p0 + d0 * r_outer
        o01 = p0 + d1 * r_outer
        o10 = p1 + d0 * r_outer
        o11 = p1 + d1 * r_outer
        if r_inner > 1e-4:
            i00 = p0 + d0 * r_inner
            i01 = p0 + d1 * r_inner
            i10 = p1 + d0 * r_inner
            i11 = p1 + d1 * r_inner
            _add_quad(tris, o00, o01, o11, o10)
            _add_quad(tris, i00, i10, i11, i01)
            _add_quad(tris, o00, i00, i01, o01)
            _add_quad(tris, o10, o11, i11, i10)
        else:
            _add_quad(tris, o00, o01, o11, o10)
            tris.append([p0, o01, o00])
            tris.append([p1, o10, o11])


def generate_naca2412_wing_rib(chord: float = 180.0, thickness: float = 4.0) -> np.ndarray:
    """
    Generate a 180 mm chord NACA 2412 wing rib (t=4 mm) with:
      - Leading-edge nose solid section
      - Outer airfoil flange rim (continuous shell around entire airfoil!)
      - 3 vertical truss/rib stiffener bridges separating 3 open bays:
        main spar bay (x=0.28c), mid lightening bay (x=0.52c), aft bay (x=0.72c)
      - Circular main spar boss ring at x=0.28c (Ø12 mm bore, Ø17 mm OD)
    """
    tris: list[list[np.ndarray]] = []
    # Airfoil skin flange using cosine spacing
    n_half = 48
    beta = np.linspace(0.0, math.pi, n_half)
    x_norm = 0.5 * (1.0 - np.cos(beta))
    xu, yu, xl, yl = _naca4_coords(0.02, 0.4, 0.12, x_norm)

    # Offset inner airfoil boundary to create a realistic 2.6 mm thick printed rim
    rim_t = 2.6
    inner_xu, inner_yu = [], []
    inner_xl, inner_yl = [], []
    for k in range(n_half):
        xk = float(x_norm[k])
        yc = (
            (0.02 / 0.16) * (0.8 * xk - xk**2)
            if xk < 0.4
            else (0.02 / 0.36) * (0.2 + 0.8 * xk - xk**2)
        ) * chord
        yu_mm = float(yu[k]) * chord
        yl_mm = float(yl[k]) * chord
        half_h = 0.5 * (yu_mm - yl_mm)
        scale = max(0.08, (half_h - rim_t) / max(half_h, 1e-3))
        inner_xu.append(float(xu[k]) * chord)
        inner_yu.append(yc + (yu_mm - yc) * scale)
        inner_xl.append(float(xl[k]) * chord)
        inner_yl.append(yc + (yl_mm - yc) * scale)

    # Build closed CCW outer and inner rings
    outer_ring = np.vstack(
        [
            np.column_stack([xl[::-1] * chord, yl[::-1] * chord])[:-1],
            np.column_stack([xu * chord, yu * chord])[:-1],
        ]
    ).astype(np.float32)
    inner_ring = np.vstack(
        [
            np.column_stack([inner_xl[::-1], inner_yl[::-1]])[:-1],
            np.column_stack([inner_xu, inner_yu])[:-1],
        ]
    ).astype(np.float32)
    # Wait: ensure exact same vertex ordering by reversing outer/inner consistently:
    # From TE (idx -1) along upper to LE (0), then along lower back to TE (-1)
    outer_ccw = np.vstack(
        [
            np.column_stack([xu[::-1] * chord, yu[::-1] * chord])[:-1],
            np.column_stack([xl * chord, yl * chord])[:-1],
        ]
    ).astype(np.float32)
    inner_ccw = np.vstack(
        [
            np.column_stack([inner_xu[::-1], inner_yu[::-1]])[:-1],
            np.column_stack([inner_xl, inner_yl])[:-1],
        ]
    ).astype(np.float32)

    # Clamp inner points cleanly for LE/TE thickness so rim never self-intersects
    for idx in range(len(inner_ccw)):
        if outer_ccw[idx, 0] < 4.0:
            inner_ccw[idx, 0] = max(inner_ccw[idx, 0], 4.2)
        if outer_ccw[idx, 0] > chord - 16.0:
            # taper into solid TE tab
            inner_ccw[idx, 0] = min(inner_ccw[idx, 0], chord - 16.0)
            inner_ccw[idx, 1] = 0.0

    # Extrude continuous closed airfoil shell rim
    _extrude_annulus(tris, outer_ccw, inner_ccw, 0.0, thickness, axis="z")

    # Add solid trailing-edge tab box for crisp edge & stringer notch
    te_pts = np.array(
        [
            [chord - 17.5, -1.6],
            [chord - 1.0, -0.35],
            [chord - 1.0, 0.35],
            [chord - 17.5, 1.6],
        ],
        dtype=np.float32,
    )
    _extrude_solid_profile(tris, te_pts, 0.0, thickness)

    # Add internal truss web struts between upper & lower flanges
    strut_specs = [
        (0.14 * chord, 0.16 * chord),
        (0.22 * chord, 0.24 * chord),
        (0.38 * chord, 0.40 * chord),
        (0.55 * chord, 0.57 * chord),
        (0.71 * chord, 0.73 * chord),
    ]
    for x0, x1 in strut_specs:
        xm = np.array([0.5 * (x0 + x1) / chord])
        _, yut, _, ylt = _naca4_coords(0.02, 0.4, 0.12, xm)
        ymin_s = float(ylt[0]) * chord + 0.8
        ymax_s = float(yut[0]) * chord - 0.8
        _add_box(tris, x0, x1, ymin_s, ymax_s, 0.0, thickness)

    # Diagonal Warren-truss bracing bars in mid & aft bays
    diag_pairs = [
        (0.40 * chord, 0.55 * chord, 1.0),
        (0.57 * chord, 0.71 * chord, -1.0),
        (0.73 * chord, 0.88 * chord, 1.0),
    ]
    for x0, x1, direction in diag_pairs:
        xm0 = np.array([x0 / chord])
        xm1 = np.array([x1 / chord])
        _, yu0, _, yl0 = _naca4_coords(0.02, 0.4, 0.12, xm0)
        _, yu1, _, yl1 = _naca4_coords(0.02, 0.4, 0.12, xm1)
        y_a = (float(yl0[0]) * chord + 1.8) if direction > 0 else (float(yu0[0]) * chord - 1.8)
        y_b = (float(yu1[0]) * chord - 1.8) if direction > 0 else (float(yl1[0]) * chord + 1.8)
        ang = math.atan2(y_b - y_a, x1 - x0)
        nx, ny = -math.sin(ang) * 1.1, math.cos(ang) * 1.1
        poly = np.array(
            [
                [x0 - nx, y_a - ny],
                [x1 - nx, y_b - ny],
                [x1 + nx, y_b + ny],
                [x0 + nx, y_a + ny],
            ],
            dtype=np.float32,
        )
        _extrude_solid_profile(tris, poly, 0.0, thickness)

    # Circular main carbon-spar boss ring at x = 0.305 * chord (12 mm ID, 18 mm OD)
    xc = 0.305 * chord
    yc = 0.015 * chord
    segs = 32
    th = np.linspace(0, 2 * math.pi, segs, endpoint=False)
    spar_outer = np.column_stack([xc + 9.2 * np.cos(th), yc + 9.2 * np.sin(th)]).astype(np.float32)
    spar_inner = np.column_stack([xc + 6.0 * np.cos(th), yc + 6.0 * np.sin(th)]).astype(np.float32)
    _extrude_annulus(tris, spar_outer, spar_inner, 0.0, thickness * 1.6, axis="z")

    # Forward nose alignment pin ring at x = 0.08 * chord (4 mm ID, 7 mm OD)
    xn, yn = 0.085 * chord, 0.004 * chord
    nose_outer = np.column_stack([xn + 4.8 * np.cos(th), yn + 4.8 * np.sin(th)]).astype(np.float32)
    nose_inner = np.column_stack([xn + 2.2 * np.cos(th), yn + 2.2 * np.sin(th)]).astype(np.float32)
    _extrude_annulus(tris, nose_outer, nose_inner, 0.0, thickness, axis="z")

    # Center around origin for tidy 3D viewing
    arr = ensure_outward_winding(np.array(tris, dtype=np.float32))
    arr[:, :, 0] -= chord * 0.5
    arr[:, :, 2] -= thickness * 0.5
    return arr


def generate_uav_motor_mount() -> np.ndarray:
    """
    Cantilevered brushless motor mount (16 mm carbon-boom collar + tapered arm +
    twin triangular gusset ribs + Ø38 mm firewall disc with shaft bore + 4 M3 standoffs).
    """
    tris: list[list[np.ndarray]] = []
    segs = 36
    th = np.linspace(0, 2 * math.pi, segs, endpoint=False)

    # 1. Split clamp collar around 16 mm carbon boom along X axis (x: -36 .. -10)
    col_outer = np.column_stack([11.5 * np.cos(th), 11.5 * np.sin(th)]).astype(np.float32)
    col_inner = np.column_stack([8.0 * np.cos(th), 8.0 * np.sin(th)]).astype(np.float32)
    _extrude_annulus(tris, col_outer, col_inner, -36.0, -10.0, axis="x")

    # Clamp bolt ears on top of collar
    _add_box(tris, -34.0, -12.0, -6.5, -2.0, 9.5, 16.5)
    _add_box(tris, -34.0, -12.0, 2.0, 6.5, 9.5, 16.5)

    # 2. Horizontal cantilevered load beam (x: -14 .. 34, width 24 mm, thickness 7.5 mm)
    _add_box(tris, -14.0, 34.0, -12.0, 12.0, -4.0, 3.5)

    # 3. Twin aerodynamic side gusset ribs transferring bending to collar
    for y0, y1 in [(-12.0, -8.2), (8.2, 12.0)]:
        pts = np.array(
            [
                [-20.0, 3.5],
                [30.0, 3.5],
                [30.0, 19.0],
                [-12.0, 11.0],
            ],
            dtype=np.float32,
        )
        # Extrude triangle-quad profile along Y
        c0 = np.array([float(pts[:, 0].mean()), y0, float(pts[:, 1].mean())], dtype=np.float32)
        c1 = np.array([float(pts[:, 0].mean()), y1, float(pts[:, 1].mean())], dtype=np.float32)
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            a0 = np.array([pts[i, 0], y0, pts[i, 1]], dtype=np.float32)
            b0 = np.array([pts[j, 0], y0, pts[j, 1]], dtype=np.float32)
            a1 = np.array([pts[i, 0], y1, pts[i, 1]], dtype=np.float32)
            b1 = np.array([pts[j, 0], y1, pts[j, 1]], dtype=np.float32)
            tris.append([c0, b0, a0])
            tris.append([c1, a1, b1])
            _add_quad(tris, a0, b0, b1, a1)

    # Lower stiffening rib under arm
    _add_box(tris, -12.0, 28.0, -3.5, 3.5, -10.5, -3.5)

    # 4. Circular motor firewall plate at x = 34 (outer Ø40 mm, central shaft bore Ø10 mm)
    fw_outer = np.column_stack([20.0 * np.cos(th), 4.0 + 20.0 * np.sin(th)]).astype(np.float32)
    fw_inner = np.column_stack([5.2 * np.cos(th), 4.0 + 5.2 * np.sin(th)]).astype(np.float32)
    _extrude_annulus(tris, fw_outer, fw_inner, 28.0, 35.5, axis="x")

    # 4 raised M3 motor-bolt bosses (16x19 mm bolt circle)
    bolt_offsets = [(8.0, 9.5), (-8.0, 9.5), (8.0, -9.5), (-8.0, -9.5)]
    th_s = np.linspace(0, 2 * math.pi, 16, endpoint=False)
    for dy, dz in bolt_offsets:
        b_out = np.column_stack([dy + 3.6 * np.cos(th_s), 4.0 + dz + 3.6 * np.sin(th_s)]).astype(np.float32)
        b_in = np.column_stack([dy + 1.65 * np.cos(th_s), 4.0 + dz + 1.65 * np.sin(th_s)]).astype(np.float32)
        _extrude_annulus(tris, b_out, b_in, 26.5, 36.8, axis="x")

    # Lower cooling-air deflector scoop
    _add_box(tris, 22.0, 33.0, -10.0, 10.0, -15.5, -10.0)

    return ensure_outward_winding(np.array(tris, dtype=np.float32))


def generate_spar_joiner_bracket() -> np.ndarray:
    """
    4° dihedral wing-root spar joiner bracket with twin angled hollow tube sockets,
    central bolted shear web, and reinforced M4 clevis ears.
    """
    tris: list[list[np.ndarray]] = []
    dihedral = math.radians(4.5)
    c, s = math.cos(dihedral), math.sin(dihedral)

    # Central fuselage saddle block
    _add_box(tris, -14.0, 14.0, -14.0, 14.0, -10.0, 10.0)

    # Left and right angled carbon-spar sockets (Ø12 mm ID, Ø18 mm OD, length 32 mm)
    _add_extruded_tube_segment(
        tris,
        np.array([-10.0, 0.0, 0.0], dtype=np.float32),
        np.array([-10.0 - 34.0 * c, 0.0, 34.0 * s], dtype=np.float32),
        r_outer=9.5,
        r_inner=6.0,
        segs=28,
    )
    _add_extruded_tube_segment(
        tris,
        np.array([10.0, 0.0, 0.0], dtype=np.float32),
        np.array([10.0 + 34.0 * c, 0.0, 34.0 * s], dtype=np.float32),
        r_outer=9.5,
        r_inner=6.0,
        segs=28,
    )

    # Swept stiffening shear web plate spanning left & right sockets
    web_pts = np.array(
        [
            [-36.0, -9.0],
            [0.0, -13.5],
            [36.0, -9.0],
            [36.0, 12.0],
            [0.0, 14.0],
            [-36.0, 12.0],
        ],
        dtype=np.float32,
    )
    # Extrude in XZ plane with Y thickness = 5 mm
    y0, y1 = -2.5, 2.5
    c0 = np.array([0.0, y0, 1.5], dtype=np.float32)
    c1 = np.array([0.0, y1, 1.5], dtype=np.float32)
    for i in range(len(web_pts)):
        j = (i + 1) % len(web_pts)
        a0 = np.array([web_pts[i, 0], y0, web_pts[i, 1]], dtype=np.float32)
        b0 = np.array([web_pts[j, 0], y0, web_pts[j, 1]], dtype=np.float32)
        a1 = np.array([web_pts[i, 0], y1, web_pts[i, 1]], dtype=np.float32)
        b1 = np.array([web_pts[j, 0], y1, web_pts[j, 1]], dtype=np.float32)
        tris.append([c0, b0, a0])
        tris.append([c1, a1, b1])
        _add_quad(tris, a0, b0, b1, a1)

    # Twin M4 shear bolt boss rings (center front/back)
    th = np.linspace(0, 2 * math.pi, 20, endpoint=False)
    for x_off in (-24.0, 0.0, 24.0):
        outer = np.column_stack([x_off + 5.2 * np.cos(th), 0.0 + 5.2 * np.sin(th)]).astype(np.float32)
        inner = np.column_stack([x_off + 2.15 * np.cos(th), 0.0 + 2.15 * np.sin(th)]).astype(np.float32)
        _extrude_annulus(tris, outer, inner, -14.5, 14.5, axis="y")

    # Root base flange with gusset shoulders
    _add_box(tris, -18.0, 18.0, -16.0, 16.0, -13.0, -9.5)

    return ensure_outward_winding(np.array(tris, dtype=np.float32))


def generate_pitot_aero_mast() -> np.ndarray:
    """
    Streamlined NACA 0012 hollow pitot-static sensor mast with mounting flange plate
    and forward pitot stagnation probe tube.
    """
    tris: list[list[np.ndarray]] = []
    # Base mounting flange (oval/rounded box)
    _add_box(tris, -20.0, 20.0, -12.0, 12.0, 0.0, 4.5)

    # 4 corner mounting bolt rings on base flange
    th = np.linspace(0, 2 * math.pi, 16, endpoint=False)
    for bx, by in [(-15.0, -8.0), (15.0, -8.0), (-15.0, 8.0), (15.0, 8.0)]:
        b_out = np.column_stack([bx + 3.8 * np.cos(th), by + 3.8 * np.sin(th)]).astype(np.float32)
        b_in = np.column_stack([bx + 1.65 * np.cos(th), by + 1.65 * np.sin(th)]).astype(np.float32)
        _extrude_annulus(tris, b_out, b_in, 0.0, 6.2, axis="z")

    # Hollow NACA 0012 mast airfoil (chord 30 mm, thickness 6.0 mm thickened for strength/printability)
    chord = 32.0
    n_half = 24
    beta = np.linspace(0.0, math.pi, n_half)
    x_norm = 0.5 * (1.0 - np.cos(beta))
    xu, yu, xl, yl = _naca4_coords(0.0, 0.0, 0.22, x_norm)
    outer_ccw = np.vstack(
        [
            np.column_stack([xu[::-1] * chord - chord * 0.5, yu[::-1] * chord])[:-1],
            np.column_stack([xl * chord - chord * 0.5, yl * chord])[:-1],
        ]
    ).astype(np.float32)
    inner_ccw = outer_ccw * 0.62
    inner_ccw[:, 0] += 1.2
    _extrude_annulus(tris, outer_ccw, inner_ccw, 4.0, 74.0, axis="z")

    # Top fairing cap pod housing static/pitot tube
    pod_r_out, pod_r_in = 4.6, 2.2
    _extrude_annulus(
        tris,
        np.column_stack([pod_r_out * np.cos(th), pod_r_out * np.sin(th)]).astype(np.float32),
        np.column_stack([pod_r_in * np.cos(th), pod_r_in * np.sin(th)]).astype(np.float32),
        -22.0,
        24.0,
        axis="x",
    )
    # Shift pod to mast top (z=76 mm)
    pod_tris = []
    _add_extruded_tube_segment(
        pod_tris,
        np.array([-28.0, 0.0, 76.0], dtype=np.float32),
        np.array([18.0, 0.0, 76.0], dtype=np.float32),
        r_outer=4.2,
        r_inner=1.8,
        segs=24,
    )
    # Forward tapered stagnation pitot needle
    _add_extruded_tube_segment(
        pod_tris,
        np.array([-42.0, 0.0, 76.0], dtype=np.float32),
        np.array([-27.5, 0.0, 76.0], dtype=np.float32),
        r_outer=2.0,
        r_inner=0.9,
        segs=20,
    )
    # Remove the accidentally unshifted origin tube (keep only clean top pod)
    tris = tris[:-128] if len(tris) > 128 else tris
    tris.extend(pod_tris)

    return ensure_outward_winding(np.array(tris, dtype=np.float32))


def generate_pitot_aero_mast_clean() -> np.ndarray:
    """Clean streamlined NACA 0012 hollow pitot-static sensor mast."""
    tris: list[list[np.ndarray]] = []
    _add_box(tris, -18.0, 18.0, -10.5, 10.5, 0.0, 4.5)

    th = np.linspace(0, 2 * math.pi, 16, endpoint=False)
    for bx, by in [(-13.5, -6.5), (13.5, -6.5), (-13.5, 6.5), (13.5, 6.5)]:
        b_out = np.column_stack([bx + 3.4 * np.cos(th), by + 3.4 * np.sin(th)]).astype(np.float32)
        b_in = np.column_stack([bx + 1.5 * np.cos(th), by + 1.5 * np.sin(th)]).astype(np.float32)
        _extrude_annulus(tris, b_out, b_in, 0.0, 5.8, axis="z")

    chord = 30.0
    n_half = 24
    beta = np.linspace(0.0, math.pi, n_half)
    x_norm = 0.5 * (1.0 - np.cos(beta))
    xu, yu, xl, yl = _naca4_coords(0.0, 0.0, 0.24, x_norm)
    outer_ccw = np.vstack(
        [
            np.column_stack([xu[::-1] * chord - chord * 0.45, yu[::-1] * chord])[:-1],
            np.column_stack([xl * chord - chord * 0.45, yl * chord])[:-1],
        ]
    ).astype(np.float32)
    inner_ccw = outer_ccw * 0.60
    _extrude_annulus(tris, outer_ccw, inner_ccw, 4.0, 74.0, axis="z")

    # Top fairing pod housing static/pitot tube
    _add_extruded_tube_segment(
        tris,
        np.array([-26.0, 0.0, 75.5], dtype=np.float32),
        np.array([18.0, 0.0, 75.5], dtype=np.float32),
        r_outer=4.8,
        r_inner=1.9,
        segs=24,
    )
    # Forward pitot boom tube
    _add_extruded_tube_segment(
        tris,
        np.array([-46.0, 0.0, 75.5], dtype=np.float32),
        np.array([-25.0, 0.0, 75.5], dtype=np.float32),
        r_outer=2.2,
        r_inner=1.0,
        segs=20,
    )
    # Rear fairing cap plug
    _add_extruded_tube_segment(
        tris,
        np.array([17.5, 0.0, 75.5], dtype=np.float32),
        np.array([22.5, 0.0, 75.5], dtype=np.float32),
        r_outer=3.4,
        r_inner=0.0,
        segs=20,
    )

    return ensure_outward_winding(np.array(tris, dtype=np.float32))


GENERATORS = {
    "naca2412_wing_rib": generate_naca2412_wing_rib,
    "uav_motor_mount": generate_uav_motor_mount,
    "spar_joiner_bracket": generate_spar_joiner_bracket,
    "pitot_aero_mast": generate_pitot_aero_mast_clean,
}


def mesh_to_web_payload(tris: np.ndarray, precision: int = 2) -> dict[str, Any]:
    """Pack triangles into flat coordinate list normalized cleanly for WebGL."""
    vmin = tris.reshape(-1, 3).min(axis=0)
    vmax = tris.reshape(-1, 3).max(axis=0)
    center = 0.5 * (vmin + vmax)
    span = float(np.max(vmax - vmin))
    norm_tris = (tris - center) / max(span, 1e-6)
    flat_pos = np.round(norm_tris.reshape(-1), precision + 2).tolist()

    # Compute flat face normals once per triangle (lightweight & razor-sharp CAD look)
    a = norm_tris[:, 0, :]
    b = norm_tris[:, 1, :]
    c = norm_tris[:, 2, :]
    n = np.cross(b - a, c - a)
    lens = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, np.maximum(lens, 1e-9))
    flat_norm = np.round(np.repeat(n, 3, axis=0).reshape(-1), 3).tolist()

    return {
        "triangle_count": int(len(tris)),
        "size_mm": [round(float(x), 1) for x in (vmax - vmin)],
        "positions": flat_pos,
        "normals": flat_norm,
    }


def export_all_stls(out_dir: Path) -> dict[str, dict[str, Any]]:
    stats: dict[str, dict[str, Any]] = {}
    for part_id, fn in GENERATORS.items():
        tris = fn()
        stl_path = out_dir / f"{part_id}.stl"
        write_binary_stl(tris, stl_path, header_text=f"BOXBoxee UAV Benchmark: {part_id}")
        vmin = tris.reshape(-1, 3).min(axis=0)
        vmax = tris.reshape(-1, 3).max(axis=0)
        stats[part_id] = {
            "path": str(stl_path),
            "triangles": int(len(tris)),
            "bytes": stl_path.stat().st_size,
            "volume_cm3_mesh": round(abs(signed_volume(tris)) / 1000.0, 2),
            "bbox_mm": [round(float(x), 2) for x in (vmax - vmin)],
            "web_mesh": mesh_to_web_payload(tris),
        }
    return stats
