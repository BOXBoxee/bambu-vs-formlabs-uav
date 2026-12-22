"""Material database loader, validator, and Ashby derived-metric calculator."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"


def load_materials_raw(path: Path | None = None) -> dict[str, Any]:
    target = path or (DATA_DIR / "materials.json")
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_printers(path: Path | None = None) -> dict[str, Any]:
    target = path or (DATA_DIR / "printers.json")
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_uav_parts(path: Path | None = None) -> dict[str, Any]:
    target = path or (DATA_DIR / "uav_parts.json")
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def enrich_material(mat: dict[str, Any], usd_to_php: float = 58.0) -> dict[str, Any]:
    """Compute derived aerospace & cost metrics for a single material entry."""
    m = dict(mat)
    rho = float(m["density_g_cm3"])  # g/cm3 == Mg/m3
    rho_kg_m3 = rho * 1000.0
    e_xy_mpa = float(m["youngs_modulus_xy_mpa"])
    e_z_mpa = float(m["youngs_modulus_z_mpa"])
    ef_xy_mpa = float(m["flex_modulus_xy_mpa"])
    s_xy_mpa = float(m["tensile_strength_xy_mpa"])
    s_z_mpa = float(m["tensile_strength_z_mpa"])
    sf_xy_mpa = float(m["flex_strength_xy_mpa"])
    price_usd = float(m["price_usd_per_kg_or_l"])

    # Formlabs resin is sold by liter (kg = L * density); filament is sold by kg.
    if m["process"] == "SLA":
        usd_per_kg = price_usd / rho
    else:
        usd_per_kg = price_usd

    ph_usd_per_kg = usd_per_kg * float(m["ph_shipping_multiplier"])
    ph_php_per_kg = ph_usd_per_kg * usd_to_php
    ph_php_per_cm3 = ph_php_per_kg * (rho / 1000.0)

    # Wet (tropical Manila ~75% RH equilibrated) effective properties
    wet_e_factor = 1.0 - float(m["wet_modulus_loss_pct"]) / 100.0
    wet_s_factor = 1.0 - float(m["wet_strength_loss_pct"]) / 100.0
    e_xy_wet = e_xy_mpa * wet_e_factor
    e_z_wet = e_z_mpa * wet_e_factor
    s_xy_wet = s_xy_mpa * wet_s_factor
    s_z_wet = s_z_mpa * wet_s_factor

    # Ashby material indices (MPa & g/cm3 units preserved consistently)
    specific_stiffness = e_xy_mpa / rho                # MN·m/kg == GPa / (g/cm3) * 1000
    specific_stiffness_wet = e_xy_wet / rho
    specific_strength = s_xy_mpa / rho                 # kN·m/kg
    beam_stiffness_index = (e_xy_mpa ** 0.5) / rho     # Ashby M1 = E^(1/2) / rho (minimum mass beam)
    plate_stiffness_index = (ef_xy_mpa ** (1 / 3)) / rho  # Ashby M2 = E^(1/3) / rho (wing skin/plate)
    stiffness_per_usd = e_xy_mpa / usd_per_kg          # MPa per ($/kg)
    stiffness_per_usd_ph = e_xy_wet / ph_usd_per_kg

    # Isotropy ratios (Z / XY)
    z_modulus_retention = e_z_mpa / e_xy_mpa if e_xy_mpa > 0 else 1.0
    z_strength_retention = s_z_mpa / s_xy_mpa if s_xy_mpa > 0 else 1.0

    # Specific modulus in SI units (MN·m/kg) = (E_Pa / rho_kg_m3) / 1e6 = E_MPa / (rho * 1000)
    m.update(
        {
            "density_kg_m3": round(rho_kg_m3, 1),
            "usd_per_kg": round(usd_per_kg, 2),
            "ph_usd_per_kg": round(ph_usd_per_kg, 2),
            "ph_php_per_kg": round(ph_php_per_kg, 0),
            "ph_php_per_cm3": round(ph_php_per_cm3, 2),
            "youngs_modulus_xy_wet_mpa": round(e_xy_wet, 1),
            "youngs_modulus_z_wet_mpa": round(e_z_wet, 1),
            "tensile_strength_xy_wet_mpa": round(s_xy_wet, 1),
            "tensile_strength_z_wet_mpa": round(s_z_wet, 1),
            "specific_stiffness_mpa_per_g_cm3": round(specific_stiffness, 1),
            "specific_stiffness_wet_mpa_per_g_cm3": round(specific_stiffness_wet, 1),
            "specific_modulus_knm_per_kg": round(specific_stiffness, 1),
            "specific_strength_knm_per_kg": round(specific_strength, 1),
            "ashby_beam_index": round(beam_stiffness_index, 2),
            "ashby_plate_index": round(plate_stiffness_index, 2),
            "stiffness_per_usd": round(stiffness_per_usd, 2),
            "stiffness_per_usd_ph_wet": round(stiffness_per_usd_ph, 2),
            "z_modulus_retention_pct": round(z_modulus_retention * 100.0, 1),
            "z_strength_retention_pct": round(z_strength_retention * 100.0, 1),
            "isotropy_index": round(0.5 * (z_modulus_retention + z_strength_retention) * 100.0, 1),
            "flex_to_tensile_ratio": round(sf_xy_mpa / s_xy_mpa, 2) if s_xy_mpa > 0 else 0.0,
        }
    )
    return m


def load_materials(path: Path | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    raw = load_materials_raw(path)
    usd_to_php = float(raw["metadata"]["usd_to_php"])
    enriched = [enrich_material(m, usd_to_php=usd_to_php) for m in raw["materials"]]
    validate_materials(enriched)
    return raw["metadata"], enriched


def validate_materials(materials: list[dict[str, Any]]) -> None:
    seen_ids: set[str] = set()
    for m in materials:
        mid = m["id"]
        if mid in seen_ids:
            raise ValueError(f"Duplicate material id: {mid}")
        seen_ids.add(mid)
        if m["density_g_cm3"] <= 0:
            raise ValueError(f"Non-positive density for {mid}")
        if m["youngs_modulus_xy_mpa"] <= 0 or m["youngs_modulus_z_mpa"] <= 0:
            raise ValueError(f"Non-positive modulus for {mid}")
        if m["tensile_strength_xy_mpa"] <= 0 or m["tensile_strength_z_mpa"] <= 0:
            raise ValueError(f"Non-positive tensile strength for {mid}")
        if m["process"] not in {"FDM", "SLA"}:
            raise ValueError(f"Invalid process {m['process']} for {mid}")
        if m["shore_scale"] not in {"A", "D"}:
            raise ValueError(f"Invalid Shore scale {m['shore_scale']} for {mid}")


def export_materials_csv(materials: list[dict[str, Any]], out_path: Path | None = None) -> Path:
    target = out_path or (DATA_DIR / "materials.csv")
    fields = [
        "id",
        "name",
        "brand",
        "process",
        "family",
        "tier",
        "density_g_cm3",
        "youngs_modulus_xy_mpa",
        "youngs_modulus_xy_std_mpa",
        "youngs_modulus_z_mpa",
        "youngs_modulus_xy_wet_mpa",
        "flex_modulus_xy_mpa",
        "tensile_strength_xy_mpa",
        "tensile_strength_xy_std_mpa",
        "tensile_strength_z_mpa",
        "flex_strength_xy_mpa",
        "flex_strength_z_mpa",
        "elongation_xy_pct",
        "impact_xy_kj_m2",
        "impact_z_kj_m2",
        "hdt_045_c",
        "hdt_180_c",
        "shore_scale",
        "shore_hardness",
        "shore_normalized_d_equiv",
        "water_absorption_pct",
        "wet_modulus_loss_pct",
        "wet_strength_loss_pct",
        "z_modulus_retention_pct",
        "z_strength_retention_pct",
        "specific_stiffness_mpa_per_g_cm3",
        "specific_strength_knm_per_kg",
        "ashby_beam_index",
        "ashby_plate_index",
        "dimensional_tolerance_mm",
        "surface_roughness_ra_um",
        "volumetric_rate_cm3_hr",
        "post_cure_minutes",
        "voc_hazard_score",
        "usd_per_kg",
        "ph_usd_per_kg",
        "ph_php_per_kg",
        "stiffness_per_usd",
        "printability_score",
        "accessibility_score",
        "ph_local_stock_score",
    ]
    with target.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for m in materials:
            writer.writerow(m)
    return target
