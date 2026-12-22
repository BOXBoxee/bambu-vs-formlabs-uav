"""Multi-Criteria Decision Analysis (MCDA) scoring across UAV mission profiles."""

from __future__ import annotations

from typing import Any


def _minmax(values: list[float], invert: bool = False) -> list[float]:
    vmin, vmax = min(values), max(values)
    span = vmax - vmin
    if span <= 1e-12:
        return [5.0 for _ in values]
    out = []
    for v in values:
        norm = (v - vmin) / span
        if invert:
            norm = 1.0 - norm
        out.append(round(norm * 10.0, 2))
    return out


def compute_criterion_scores(materials: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Compute normalized 0–10 criterion scores for every material across 7 engineering axes."""
    spec_stiff_wet = [float(m["specific_stiffness_wet_mpa_per_g_cm3"]) for m in materials]
    isotropy = [float(m["isotropy_index"]) for m in materials]
    hardness = [float(m["shore_normalized_d_equiv"]) for m in materials]
    # Combined thermal (HDT @ 0.45 MPa capped at 240°C) and moisture stability (100 - wet modulus loss)
    therm_wet_raw = [
        0.55 * min(float(m["hdt_045_c"]) / 240.0, 1.0)
        + 0.45 * max(0.0, 1.0 - float(m["wet_modulus_loss_pct"]) / 40.0)
        for m in materials
    ]
    # Printability blends ease score and post-processing penalty
    print_raw = [float(m["printability_score"]) for m in materials]
    # Accessibility & cost blends local PH stock, accessibility score, and log(1/PH_cost)
    import math

    access_cost_raw = [
        0.45 * float(m["accessibility_score"])
        + 0.25 * float(m["ph_local_stock_score"])
        + 0.30 * (10.0 * max(0.0, (math.log(600.0) - math.log(max(15.0, float(m["ph_usd_per_kg"])))) / math.log(600.0 / 15.0)))
        for m in materials
    ]
    # Surface precision combines Ra roughness (lower is better) and dimensional tolerance (lower is better)
    surf_raw = [
        0.55 * float(m["surface_roughness_ra_um"]) + 45.0 * float(m["dimensional_tolerance_mm"])
        for m in materials
    ]

    s_stiff = _minmax(spec_stiff_wet)
    s_iso = _minmax(isotropy)
    s_hard = _minmax(hardness)
    s_tw = _minmax(therm_wet_raw)
    s_print = _minmax(print_raw)
    s_acc = _minmax(access_cost_raw)
    s_surf = _minmax(surf_raw, invert=True)

    scores: dict[str, dict[str, float]] = {}
    for i, m in enumerate(materials):
        scores[m["id"]] = {
            "specific_stiffness": s_stiff[i],
            "z_isotropy": s_iso[i],
            "hardness_wear": s_hard[i],
            "thermal_humidity": s_tw[i],
            "printability": s_print[i],
            "accessibility_cost": s_acc[i],
            "surface_precision": s_surf[i],
        }
    return scores


def score_mission_profiles(
    materials: list[dict[str, Any]],
    mission_profiles: dict[str, Any],
) -> tuple[dict[str, dict[str, float]], list[dict[str, Any]]]:
    crit_scores = compute_criterion_scores(materials)
    rows: list[dict[str, Any]] = []

    for mat in materials:
        cs = crit_scores[mat["id"]]
        row: dict[str, Any] = {
            "material_id": mat["id"],
            "material_name": mat["name"],
            "brand": mat["brand"],
            "process": mat["process"],
            "family": mat["family"],
            **cs,
        }
        profile_totals = []
        for pid, pinfo in mission_profiles.items():
            w = pinfo["weights"]
            total = sum(cs[k] * float(wk) for k, wk in w.items())
            row[f"score_{pid}"] = round(total, 2)
            profile_totals.append(total)
        row["overall_uav_score"] = round(sum(profile_totals) / len(profile_totals), 2)
        rows.append(row)

    rows.sort(key=lambda r: r["overall_uav_score"], reverse=True)
    return crit_scores, rows
