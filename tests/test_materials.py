"""Unit tests for the material database, derived Ashby metrics, and CSV export."""

from pathlib import Path

from src.materials_db import export_materials_csv, load_materials


def test_materials_load_and_counts():
    meta, mats = load_materials()
    assert meta["usd_to_php"] > 0
    fdm = [m for m in mats if m["process"] == "FDM"]
    sla = [m for m in mats if m["process"] == "SLA"]
    assert len(fdm) == 9
    assert len(sla) == 8


def test_sla_is_more_isotropic_than_fdm():
    _, mats = load_materials()
    fdm_rigid = [m["z_strength_retention_pct"] for m in mats if m["process"] == "FDM" and m["family"] != "Elastomer"]
    sla_rigid = [m["z_strength_retention_pct"] for m in mats if m["process"] == "SLA" and m["family"] != "Elastomer"]
    assert sum(sla_rigid) / len(sla_rigid) > 90.0
    assert sum(fdm_rigid) / len(fdm_rigid) < 70.0


def test_ppa_cf_beats_rigid_10k_on_specific_stiffness():
    _, mats = load_materials()
    by_id = {m["id"]: m for m in mats}
    assert by_id["bambu_ppa_cf"]["specific_stiffness_mpa_per_g_cm3"] > by_id["formlabs_rigid_10k"]["specific_stiffness_mpa_per_g_cm3"]


def test_pa6_cf_tropical_humidity_knockdown():
    _, mats = load_materials()
    by_id = {m["id"]: m for m in mats}
    assert by_id["bambu_pa6_cf"]["wet_modulus_loss_pct"] > 30.0
    assert by_id["bambu_pet_cf"]["wet_modulus_loss_pct"] < 5.0


def test_export_materials_csv(tmp_path: Path):
    _, mats = load_materials()
    out = export_materials_csv(mats, out_path=tmp_path / "materials.csv")
    assert out.exists()
    lines = out.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 18  # header + 17 materials
