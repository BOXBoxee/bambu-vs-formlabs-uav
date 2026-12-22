"""Unit tests for structural mechanics solver and Monte Carlo simulation."""

from src.materials_db import load_materials, load_uav_parts
from src.mechanics_solver import evaluate_cantilever_part, thermal_knockdown_factor
from src.monte_carlo import run_motor_mount_monte_carlo


def test_thermal_knockdown_monotonic():
    assert thermal_knockdown_factor(25.0, 57.0, 52.0) == 1.0
    mid = thermal_knockdown_factor(48.0, 57.0, 52.0)
    high = thermal_knockdown_factor(60.0, 57.0, 52.0)
    assert 0.25 <= high <= mid <= 1.0


def test_rigid_10k_deflects_less_than_tough_2000():
    _, mats = load_materials()
    parts = load_uav_parts()["parts"]
    motor = next(p for p in parts if p["id"] == "uav_motor_mount")
    by_id = {m["id"]: m for m in mats}
    r10k = evaluate_cantilever_part(by_id["formlabs_rigid_10k"], motor, ambient_wet=True)
    t2000 = evaluate_cantilever_part(by_id["formlabs_tough_2000"], motor, ambient_wet=True)
    assert r10k["deflection_mm"] < t2000["deflection_mm"]
    assert r10k["fos_bending"] > t2000["fos_bending"]


def test_monte_carlo_outputs_valid_probabilities():
    _, mats = load_materials()
    motor = next(p for p in load_uav_parts()["parts"] if p["id"] == "uav_motor_mount")
    mc = run_motor_mount_monte_carlo(mats, motor, n_trials=400, seed=7)
    assert len(mc) == 15  # 17 minus 2 elastomers
    for r in mc:
        assert 0.0 <= r["prob_mission_success_pct"] <= 100.0
        assert r["fos_p05"] <= r["fos_p50"] <= r["fos_p95"]
