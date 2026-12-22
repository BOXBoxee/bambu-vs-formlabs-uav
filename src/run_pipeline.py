"""End-to-end build pipeline: validates TDS data, runs FEA/beam + Monte Carlo + MCDA, builds STLs, plots & web bundle."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .geometry_3d import export_all_stls
from .materials_db import DATA_DIR, ROOT_DIR, export_materials_csv, load_materials, load_printers, load_uav_parts
from .mechanics_solver import evaluate_all_benchmarks
from .monte_carlo import run_motor_mount_monte_carlo
from .plots import generate_all_plots
from .scoring import score_mission_profiles


def _write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [k for k in rows[0].keys() if not isinstance(rows[0][k], (list, dict))]
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fieldnames})


def main() -> None:
    print("[1/6] Loading and validating material datasheets...")
    meta, materials = load_materials()
    printers = load_printers()
    parts_cfg = load_uav_parts()
    parts = parts_cfg["parts"]
    mission_profiles = parts_cfg["mission_profiles"]
    usd_to_php = float(meta["usd_to_php"])

    export_materials_csv(materials)

    print("[2/6] Solving structural benchmarks (wet/PH tropical ambient)...")
    computed_dir = DATA_DIR / "computed"
    computed_dir.mkdir(parents=True, exist_ok=True)
    benchmarks_wet = evaluate_all_benchmarks(materials, parts, ambient_wet=True, usd_to_php=usd_to_php)
    benchmarks_dry = evaluate_all_benchmarks(materials, parts, ambient_wet=False, usd_to_php=usd_to_php)
    _write_csv(benchmarks_wet, computed_dir / "structural_benchmarks.csv")

    print("[3/6] Running 5,000-trial Monte Carlo motor-mount reliability study...")
    motor_part = next(p for p in parts if p["id"] == "uav_motor_mount")
    mc_results = run_motor_mount_monte_carlo(materials, motor_part, n_trials=5000, seed=42)
    _write_csv(mc_results, computed_dir / "monte_carlo_summary.csv")

    print("[4/6] Computing 7-axis MCDA weighted scores across 5 UAV missions...")
    crit_scores, mcda_rows = score_mission_profiles(materials, mission_profiles)
    _write_csv(mcda_rows, computed_dir / "weighted_scores.csv")

    print("[5/6] Generating watertight binary STL models...")
    stl_stats = export_all_stls(ROOT_DIR / "models" / "stl")
    stl_summary = {k: {kk: vv for kk, vv in v.items() if kk != "web_mesh"} for k, v in stl_stats.items()}
    print("       Generated STLs:", json.dumps(stl_summary, indent=2))

    print("[6/6] Rendering 7 publication-grade figures (PNG + SVG)...")
    plot_paths = generate_all_plots(
        materials=materials,
        printers=printers,
        crit_scores=crit_scores,
        mc_results=mc_results,
        required_fos=float(motor_part["required_fos"]),
        out_dir=ROOT_DIR / "figures",
    )
    print(f"       Saved {len(plot_paths)} figures to figures/")

    # Build consolidated JSON & zero-CORS web data bundle
    web_meshes = {k: v["web_mesh"] for k, v in stl_stats.items()}
    full_payload = {
        "metadata": meta,
        "materials": materials,
        "printers": printers,
        "parts": parts,
        "mission_profiles": mission_profiles,
        "criterion_scores": crit_scores,
        "mcda_rankings": mcda_rows,
        "benchmarks_wet": benchmarks_wet,
        "benchmarks_dry": benchmarks_dry,
        "monte_carlo_motor_mount": mc_results,
        "stl_stats": stl_summary,
    }
    with (computed_dir / "full_report_data.json").open("w", encoding="utf-8") as fh:
        json.dump(full_payload, fh, indent=2)

    web_dir = ROOT_DIR / "web"
    web_dir.mkdir(parents=True, exist_ok=True)
    web_bundle = dict(full_payload)
    web_bundle["meshes"] = web_meshes
    with (web_dir / "data.js").open("w", encoding="utf-8") as fh:
        fh.write("window.AERO_DATA = ")
        json.dump(web_bundle, fh, separators=(",", ":"))
        fh.write(";\n")

    print("\nPipeline complete! Summary top-5 overall UAV scores:")
    for r in mcda_rows[:5]:
        print(f"  - {r['brand']} {r['material_name']:14s} ({r['process']}) -> {r['overall_uav_score']:.2f}/10")


if __name__ == "__main__":
    main()
