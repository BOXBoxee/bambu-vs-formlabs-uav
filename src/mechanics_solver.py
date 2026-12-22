"""Structural mechanics solver for UAV parts (Euler-Bernoulli bending, buckling, thermal & moisture knockdown)."""

from __future__ import annotations

import math
from typing import Any


def thermal_knockdown_factor(operating_temp_c: float, hdt_045_c: float, hdt_180_c: float) -> float:
    """
    Smooth engineering derating factor for polymer modulus/strength as operating
    temperature approaches HDT. Stays ~1.0 below 0.65 * HDT@1.8MPa and drops
    steeply above HDT@1.8MPa toward 0.25 at HDT@0.45MPa.
    """
    t_onset = max(25.0, 0.70 * hdt_180_c)
    if operating_temp_c <= t_onset:
        return 1.0
    t_ref = max(t_onset + 8.0, hdt_045_c)
    if operating_temp_c >= t_ref:
        return 0.25
    frac = (operating_temp_c - t_onset) / (t_ref - t_onset)
    # Smooth cubic drop from 1.0 -> 0.25
    return max(0.25, 1.0 - 0.75 * (3 * frac**2 - 2 * frac**3))


def effective_properties(
    mat: dict[str, Any],
    axis: str = "XY",
    ambient_wet: bool = True,
    operating_temp_c: float = 25.0,
) -> dict[str, float]:
    """Return effective E (MPa) and allowable strength (MPa) accounting for axis, moisture, and temperature."""
    axis_u = axis.upper()
    if axis_u == "Z":
        e_base = float(mat["youngs_modulus_z_mpa"])
        s_base = float(mat["tensile_strength_z_mpa"])
        sf_base = float(mat["flex_strength_z_mpa"])
    else:
        e_base = float(mat["youngs_modulus_xy_mpa"])
        s_base = float(mat["tensile_strength_xy_mpa"])
        sf_base = float(mat["flex_strength_xy_mpa"])

    wet_e = 1.0 - float(mat["wet_modulus_loss_pct"]) / 100.0 if ambient_wet else 1.0
    wet_s = 1.0 - float(mat["wet_strength_loss_pct"]) / 100.0 if ambient_wet else 1.0
    therm = thermal_knockdown_factor(
        operating_temp_c, float(mat["hdt_045_c"]), float(mat["hdt_180_c"])
    )

    return {
        "e_eff_mpa": e_base * wet_e * therm,
        "tensile_eff_mpa": s_base * wet_s * therm,
        "flex_eff_mpa": sf_base * wet_s * therm,
        "wet_e_factor": wet_e,
        "wet_s_factor": wet_s,
        "thermal_factor": therm,
    }


def evaluate_cantilever_part(
    mat: dict[str, Any],
    part: dict[str, Any],
    ambient_wet: bool = True,
    usd_to_php: float = 58.0,
) -> dict[str, Any]:
    """
    Evaluate a rectangular equivalent cantilever section for a UAV benchmark component:
      delta = F * L^3 / (3 * E * I)
      sigma_max = M * c / I = 6 * F * L / (b * t^2)
      P_cr = pi^2 * E * I / (4 * L^2)   (fixed-free Euler buckling capacity)
    """
    length = float(part["beam_length_mm"])
    width = float(part["beam_width_mm"])
    thick = float(part["beam_thickness_mm"])
    load_n = float(part["tip_load_n"])
    temp_c = float(part["operating_temp_c"])
    axis = str(part["dominant_stress_axis"])
    vol_cm3 = float(part["solid_volume_cm3"])

    props = effective_properties(mat, axis=axis, ambient_wet=ambient_wet, operating_temp_c=temp_c)
    e_eff = props["e_eff_mpa"]          # N/mm^2
    sf_eff = props["flex_eff_mpa"]      # N/mm^2

    i_mm4 = width * (thick**3) / 12.0
    moment_n_mm = load_n * length
    sigma_max_mpa = moment_n_mm * (thick / 2.0) / i_mm4
    deflection_mm = (load_n * length**3) / (3.0 * e_eff * i_mm4)
    p_cr_n = (math.pi**2 * e_eff * i_mm4) / (4.0 * length**2)
    fos_bending = sf_eff / sigma_max_mpa if sigma_max_mpa > 0 else float("inf")
    buckling_margin = p_cr_n / load_n if load_n > 0 else float("inf")

    # Mass & cost estimation (includes support waste: 8% FDM, 18% SLA)
    waste_mult = 1.08 if mat["process"] == "FDM" else 1.18
    mass_g = vol_cm3 * float(mat["density_g_cm3"])
    raw_mass_with_waste_g = mass_g * waste_mult
    material_cost_usd_ph = (raw_mass_with_waste_g / 1000.0) * float(mat["ph_usd_per_kg"])
    material_cost_php_ph = material_cost_usd_ph * usd_to_php

    # Print time + hands-on post-processing time
    print_time_min = (vol_cm3 / max(1.0, float(mat["volumetric_rate_cm3_hr"]))) * 60.0
    total_turnaround_min = print_time_min + float(mat["post_cure_minutes"]) + (
        5.0 if mat["process"] == "FDM" else 15.0
    )

    passes_deflection = deflection_mm <= float(part["max_allowable_deflection_mm"])
    passes_fos = fos_bending >= float(part["required_fos"])
    passes_thermal = float(mat["hdt_045_c"]) >= temp_c + 10.0

    # Equal-stiffness minimum thickness ratio relative to reference E=5000 MPa
    t_eq_ratio = (5000.0 / e_eff) ** (1.0 / 3.0)
    mass_equal_stiffness_g = mass_g * t_eq_ratio

    return {
        "part_id": part["id"],
        "part_name": part["name"],
        "material_id": mat["id"],
        "material_name": mat["name"],
        "brand": mat["brand"],
        "process": mat["process"],
        "axis": axis,
        "operating_temp_c": temp_c,
        "ambient_wet": ambient_wet,
        "e_eff_mpa": round(e_eff, 1),
        "flex_strength_eff_mpa": round(sf_eff, 1),
        "thermal_factor": round(props["thermal_factor"], 3),
        "wet_e_factor": round(props["wet_e_factor"], 3),
        "applied_stress_mpa": round(sigma_max_mpa, 2),
        "deflection_mm": round(deflection_mm, 4),
        "max_allowable_deflection_mm": float(part["max_allowable_deflection_mm"]),
        "euler_buckling_n": round(p_cr_n, 1),
        "buckling_margin": round(buckling_margin, 2),
        "fos_bending": round(fos_bending, 2),
        "required_fos": float(part["required_fos"]),
        "mass_g": round(mass_g, 2),
        "mass_equal_stiffness_g": round(mass_equal_stiffness_g, 2),
        "material_cost_usd_ph": round(material_cost_usd_ph, 3),
        "material_cost_php_ph": round(material_cost_php_ph, 2),
        "print_time_min": round(print_time_min, 1),
        "total_turnaround_min": round(total_turnaround_min, 1),
        "passes_deflection": passes_deflection,
        "passes_fos": passes_fos,
        "passes_thermal": passes_thermal,
        "passes_all": bool(passes_deflection and passes_fos and passes_thermal),
    }


def evaluate_all_benchmarks(
    materials: list[dict[str, Any]],
    parts: list[dict[str, Any]],
    ambient_wet: bool = True,
    usd_to_php: float = 58.0,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for part in parts:
        for mat in materials:
            # Skip elastomers from structural bending pass/fail table rows or evaluate clearly
            rows.append(
                evaluate_cantilever_part(mat, part, ambient_wet=ambient_wet, usd_to_php=usd_to_php)
            )
    return rows
