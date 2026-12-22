"""Monte Carlo uncertainty propagation for UAV print reliability (TDS scatter + print-to-print Z-bond variance)."""

from __future__ import annotations

from typing import Any

import numpy as np

from .mechanics_solver import thermal_knockdown_factor


def run_motor_mount_monte_carlo(
    materials: list[dict[str, Any]],
    part: dict[str, Any],
    n_trials: int = 5000,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """
    Propagate:
      1. Published TDS modulus / strength scatter (±std)
      2. Process-specific print-to-print variability (FDM Z-layer scatter is larger: CV ~10%, SLA post-cure CV ~4.5%)
      3. Tropical humidity exposure variation (0% drybox to 100% equilibrated 75% RH)
      4. Aerodynamic/thrust gust load scatter (CV ~8%)
    """
    rng = np.random.default_rng(seed)

    length = float(part["beam_length_mm"])
    width = float(part["beam_width_mm"])
    thick = float(part["beam_thickness_mm"])
    load_nom = float(part["tip_load_n"])
    temp_nom = float(part["operating_temp_c"])
    req_fos = float(part["required_fos"])
    max_def = float(part["max_allowable_deflection_mm"])
    axis = str(part["dominant_stress_axis"]).upper()
    i_mm4 = width * (thick**3) / 12.0

    # Shared gust load and motor-soak temperature distributions across materials for paired comparison
    loads = np.clip(rng.normal(load_nom, 0.08 * load_nom, size=n_trials), 0.5 * load_nom, 1.5 * load_nom)
    temps = np.clip(rng.normal(temp_nom, 4.5, size=n_trials), 30.0, temp_nom + 22.0)

    results: list[dict[str, Any]] = []
    for mat in materials:
        # Exclude pure elastomers (TPU 95A / Flex 80A) from rigid motor-mount Monte Carlo stats
        if mat["family"] == "Elastomer":
            continue

        if axis == "Z":
            e_nom = float(mat["youngs_modulus_z_mpa"])
            sf_nom = float(mat["flex_strength_z_mpa"])
            e_cv = max(0.04, float(mat["youngs_modulus_xy_std_mpa"]) / float(mat["youngs_modulus_xy_mpa"]))
            proc_cv = 0.10 if mat["process"] == "FDM" else 0.045
        else:
            e_nom = float(mat["youngs_modulus_xy_mpa"])
            sf_nom = float(mat["flex_strength_xy_mpa"])
            e_cv = max(0.035, float(mat["youngs_modulus_xy_std_mpa"]) / float(mat["youngs_modulus_xy_mpa"]))
            proc_cv = 0.06 if mat["process"] == "FDM" else 0.04

        e_samples = np.clip(rng.normal(e_nom, e_nom * np.hypot(e_cv, proc_cv * 0.6), size=n_trials), 0.3 * e_nom, 1.6 * e_nom)
        s_samples = np.clip(rng.normal(sf_nom, sf_nom * np.hypot(0.055, proc_cv), size=n_trials), 0.25 * sf_nom, 1.6 * sf_nom)

        # Exposure fraction in Manila tropical humidity (uniformly distributed from dry-boxed 0.25 to fully humid 1.0)
        rh_exp = rng.uniform(0.25, 1.0, size=n_trials)
        wet_e = 1.0 - (float(mat["wet_modulus_loss_pct"]) / 100.0) * rh_exp
        wet_s = 1.0 - (float(mat["wet_strength_loss_pct"]) / 100.0) * rh_exp

        therm = np.array(
            [
                thermal_knockdown_factor(float(t), float(mat["hdt_045_c"]), float(mat["hdt_180_c"]))
                for t in temps
            ]
        )

        e_eff = e_samples * wet_e * therm
        s_eff = s_samples * wet_s * therm
        sigma = (loads * length) * (thick / 2.0) / i_mm4
        deflection = (loads * length**3) / (3.0 * e_eff * i_mm4)
        fos = s_eff / sigma

        p_fos = float(np.mean(fos >= req_fos)) * 100.0
        p_def = float(np.mean(deflection <= max_def)) * 100.0
        p_both = float(np.mean((fos >= req_fos) & (deflection <= max_def))) * 100.0

        results.append(
            {
                "material_id": mat["id"],
                "material_name": mat["name"],
                "brand": mat["brand"],
                "process": mat["process"],
                "color_hex": mat["color_hex"],
                "n_trials": n_trials,
                "fos_mean": round(float(np.mean(fos)), 2),
                "fos_std": round(float(np.std(fos)), 2),
                "fos_p05": round(float(np.percentile(fos, 5)), 2),
                "fos_p50": round(float(np.percentile(fos, 50)), 2),
                "fos_p95": round(float(np.percentile(fos, 95)), 2),
                "deflection_mean_mm": round(float(np.mean(deflection)), 4),
                "deflection_p95_mm": round(float(np.percentile(deflection, 95)), 4),
                "prob_pass_fos_pct": round(p_fos, 1),
                "prob_pass_deflection_pct": round(p_def, 1),
                "prob_mission_success_pct": round(p_both, 1),
                "sample_histogram_fos": np.round(np.percentile(fos, np.linspace(1, 99, 25)), 2).tolist(),
            }
        )

    results.sort(key=lambda r: (r["prob_mission_success_pct"], r["fos_p05"]), reverse=True)
    return results
