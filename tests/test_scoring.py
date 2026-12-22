"""Unit tests for MCDA criterion normalization and mission scoring."""

from src.materials_db import load_materials, load_uav_parts
from src.scoring import score_mission_profiles


def test_mcda_scores_bounded_0_to_10():
    _, mats = load_materials()
    profiles = load_uav_parts()["mission_profiles"]
    crit, rows = score_mission_profiles(mats, profiles)
    assert len(rows) == len(mats)
    for m_scores in crit.values():
        for v in m_scores.values():
            assert 0.0 <= v <= 10.0
    for r in rows:
        assert 0.0 <= r["overall_uav_score"] <= 10.0


def test_fdm_wins_wing_rib_and_sla_wins_pitot_fairing():
    _, mats = load_materials()
    profiles = load_uav_parts()["mission_profiles"]
    _, rows = score_mission_profiles(mats, profiles)
    top_rib = max(rows, key=lambda r: r["score_wing_rib"])
    top_pitot = max(rows, key=lambda r: r["score_aero_fairing"])
    assert top_rib["process"] == "FDM"
    assert top_pitot["process"] == "SLA"
