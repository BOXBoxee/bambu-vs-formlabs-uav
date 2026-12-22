"""Publication-grade aerospace charts (PNG + SVG) comparing Bambu Lab FDM vs Formlabs SLA."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Cohesive dark aerospace engineering palette (no purple-on-dark clichés!)
BG = "#0c1118"
PANEL = "#121a24"
GRID = "#223041"
TEXT = "#e8eef5"
MUTED = "#8da2b8"
BAMBU_COLOR = "#10b981"     # Emerald/teal — Bambu Lab signature
BAMBU_LIGHT = "#38bdf8"     # Sky cyan accent for FDM composites
FORMLABS_COLOR = "#f97316"  # Industrial amber-orange — Formlabs signature
FORMLABS_DARK = "#ef4444"   # Crimson accent for high-temp / Rigid 10K


def _style_ax(ax: plt.Axes, title: str = "", xlabel: str = "", ylabel: str = "") -> None:
    ax.set_facecolor(PANEL)
    ax.grid(True, color=GRID, linewidth=0.7, alpha=0.85, linestyle="--")
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color("#2e4056")
        spine.set_linewidth(0.9)
    ax.tick_params(colors=MUTED, labelsize=9)
    if title:
        ax.set_title(title, color=TEXT, fontsize=12, fontweight="bold", pad=12, loc="left")
    if xlabel:
        ax.set_xlabel(xlabel, color=TEXT, fontsize=10, labelpad=8)
    if ylabel:
        ax.set_ylabel(ylabel, color=TEXT, fontsize=10, labelpad=8)


def _save(fig: plt.Figure, out_dir: Path, name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    png = out_dir / f"{name}.png"
    svg = out_dir / f"{name}.svg"
    fig.savefig(png, dpi=180, facecolor=BG, bbox_inches="tight", pad_inches=0.28)
    fig.savefig(svg, facecolor=BG, bbox_inches="tight", pad_inches=0.28)
    plt.close(fig)
    return png


def plot_ashby_specific_stiffness(materials: list[dict[str, Any]], out_dir: Path) -> Path:
    """01: Ashby Chart — Young's Modulus vs Density (with constant E/rho & E^(1/2)/rho guide lines)."""
    fig, ax = plt.subplots(figsize=(10.5, 6.6), facecolor=BG)
    _style_ax(
        ax,
        title="01  |  Ashby Chart: Stiffness vs. Density (UAV Weight Efficiency)",
        xlabel="Bulk Density ρ  (g/cm³)   ← Lighter Airframe",
        ylabel="Tensile Modulus E_XY  (MPa, log scale)   ↑ Stiffer Structure",
    )

    rho_line = np.linspace(1.0, 1.76, 100)
    for m_idx, lbl in [(2.0, "E/ρ = 2 GPa/(g/cm³)"), (4.0, "E/ρ = 4"), (7.5, "E/ρ = 7.5")]:
        ax.plot(rho_line, m_idx * 1000.0 * rho_line, color="#334861", linewidth=1.0, linestyle=":")
        ax.text(1.73, m_idx * 1000.0 * 1.73, lbl, color=MUTED, fontsize=7.5, va="bottom", ha="right")

    # Exclude elastomers on linear-log rigid structural chart; note them in footer
    rigid = [m for m in materials if m["family"] != "Elastomer"]
    for m in rigid:
        is_fdm = m["process"] == "FDM"
        c = BAMBU_COLOR if is_fdm else FORMLABS_COLOR
        marker = "o" if is_fdm else "D"
        size = 65 + 1.15 * float(m["tensile_strength_xy_mpa"])
        ax.scatter(
            m["density_g_cm3"],
            m["youngs_modulus_xy_mpa"],
            s=size,
            color=c,
            marker=marker,
            alpha=0.92,
            edgecolors="#ffffff",
            linewidths=0.9,
            zorder=4,
        )
        # Explicit non-overlapping label positions (dx_data, y_mult, ha)
        offsets = {
            "bambu_ppa_cf": (0.015, 1.00, "left"),
            "formlabs_rigid_10k": (-0.015, 1.00, "right"),
            "bambu_pet_cf": (0.014, 1.12, "left"),
            "bambu_pa6_cf": (0.008, 1.16, "left"),
            "bambu_paht_cf": (0.010, 1.14, "left"),
            "formlabs_rigid_4000": (0.015, 1.02, "left"),
            "bambu_pla_cf": (0.015, 0.98, "left"),
            "bambu_petg_cf": (0.015, 0.92, "left"),
            "bambu_abs_gf": (-0.003, 0.80, "left"),
            "formlabs_high_temp": (0.014, 1.06, "left"),
            "formlabs_grey_v5": (-0.016, 0.92, "right"),
            "bambu_pla_basic": (0.014, 0.92, "left"),
            "formlabs_tough_2000": (0.014, 0.97, "left"),
            "formlabs_tough_1500": (0.014, 0.98, "left"),
            "formlabs_durable": (0.014, 1.00, "left"),
        }
        dx, dy, ha = offsets.get(m["id"], (0.012, 1.04, "left"))
        # Fine tune specific crowded cluster
        if m["id"] == "bambu_pa6_cf":
            tx, ty, ha = 1.09, 5150, "left"
        elif m["id"] == "bambu_paht_cf":
            tx, ty, ha = 1.16, 3300, "center"
        elif m["id"] == "bambu_pla_cf":
            tx, ty, ha = 1.33, 4150, "left"
        elif m["id"] == "bambu_petg_cf":
            tx, ty, ha = 1.33, 3350, "left"
        elif m["id"] == "formlabs_rigid_4000":
            tx, ty, ha = 1.36, 4800, "left"
        elif m["id"] == "formlabs_high_temp":
            tx, ty, ha = 1.24, 2980, "left"
        elif m["id"] == "formlabs_grey_v5":
            tx, ty, ha = 1.15, 2460, "right"
        elif m["id"] == "bambu_abs_gf":
            tx, ty, ha = 1.04, 3580, "left"
        elif m["id"] == "bambu_pla_basic":
            tx, ty, ha = 1.28, 2220, "left"
        elif m["id"] == "bambu_pet_cf":
            tx, ty, ha = 1.26, 5600, "center"
        else:
            tx, ty = m["density_g_cm3"] + dx, m["youngs_modulus_xy_mpa"] * dy

        ax.annotate(
            f"{m['name']} ({m['youngs_modulus_xy_mpa']/1000:.1f} GPa)",
            (m["density_g_cm3"], m["youngs_modulus_xy_mpa"]),
            xytext=(tx, ty),
            color=TEXT,
            fontsize=7.8,
            ha=ha,
            va="center",
            arrowprops={"arrowstyle": "-", "color": "#465e79", "lw": 0.7, "shrinkA": 2, "shrinkB": 5},
        )

    ax.set_yscale("log")
    ax.set_xlim(1.03, 1.75)
    ax.set_ylim(750, 14500)

    fdm_h = plt.Line2D([], [], marker="o", color="w", markerfacecolor=BAMBU_COLOR, markersize=9, linestyle="None", label="Bambu Lab (FDM — Anisotropic XY)")
    sla_h = plt.Line2D([], [], marker="D", color="w", markerfacecolor=FORMLABS_COLOR, markersize=8.5, linestyle="None", label="Formlabs (SLA — Isotropic)")
    leg = ax.legend(handles=[fdm_h, sla_h], loc="lower right", facecolor="#0f1720", edgecolor="#2e4056", fontsize=9)
    for t in leg.get_texts():
        t.set_color(TEXT)
    fig.text(0.01, -0.01, "Bubble area ∝ Ultimate Tensile Strength (MPa). Elastomers omitted from rigid scale: TPU 95A HF (9.8 MPa), Flexible 80A V2 (6.5 MPa).", color=MUTED, fontsize=8)
    return _save(fig, out_dir, "01_ashby_specific_stiffness")


def plot_anisotropy_xy_vs_z(materials: list[dict[str, Any]], out_dir: Path) -> Path:
    """02: FDM Inter-Layer Z Penalty vs SLA Isotropy (Tensile Strength XY vs Z)."""
    rigid = [m for m in materials if m["family"] != "Elastomer"]
    rigid = sorted(rigid, key=lambda m: m["z_strength_retention_pct"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 6.4), facecolor=BG, gridspec_kw={"width_ratios": [1.55, 1.0]})
    y = np.arange(len(rigid))
    h = 0.36
    names = [f"{m['brand'].split()[0]} {m['name']}" for m in rigid]

    _style_ax(ax1, title="02A  |  In-Plane (XY) vs. Inter-Layer (Z) Strength", xlabel="Ultimate Tensile Strength  (MPa)")
    ax1.barh(y + h / 2, [m["tensile_strength_xy_mpa"] for m in rigid], height=h, color="#38bdf8", label="XY (In-Plane)")
    ax1.barh(
        y - h / 2,
        [m["tensile_strength_z_mpa"] for m in rigid],
        height=h,
        color=[BAMBU_COLOR if m["process"] == "FDM" else FORMLABS_COLOR for m in rigid],
        label="Z (Build Axis — Green: FDM, Orange: SLA)",
    )
    ax1.set_yticks(y)
    ax1.set_yticklabels(names, color=TEXT, fontsize=8.5)
    leg = ax1.legend(loc="lower right", facecolor="#0f1720", edgecolor="#2e4056", fontsize=8.2)
    for t in leg.get_texts():
        t.set_color(TEXT)

    _style_ax(ax2, title="02B  |  Z-Strength Retention (%)", xlabel="Z / XY Tensile Ratio  (%)")
    ret = [m["z_strength_retention_pct"] for m in rigid]
    cols = [BAMBU_COLOR if m["process"] == "FDM" else FORMLABS_COLOR for m in rigid]
    bars = ax2.barh(y, ret, height=0.58, color=cols, alpha=0.92)
    ax2.axvline(90, color="#94a3b8", linestyle="--", linewidth=1.0)
    ax2.text(90.5, 0.3, "Isotropic\n~90%+", color=MUTED, fontsize=7.5)
    for bar, val in zip(bars, ret):
        ax2.text(val + 1.2, bar.get_y() + bar.get_height() / 2, f"{val:.0f}%", va="center", color=TEXT, fontsize=8.0)
    ax2.set_yticks(y)
    ax2.set_yticklabels([])
    ax2.set_xlim(0, 112)

    fig.suptitle("Why Z-Axis Load Direction Changes Everything in UAV Structural Design", color=TEXT, fontsize=13.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    return _save(fig, out_dir, "02_anisotropy_xy_vs_z")


def plot_shore_hardness_and_toughness(materials: list[dict[str, Any]], out_dir: Path) -> Path:
    """03: Surface Shore Hardness (D-equiv) vs Elongation at Break (Brittleness)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 6.0), facecolor=BG)

    ordered = sorted(materials, key=lambda m: m["shore_normalized_d_equiv"])
    y = np.arange(len(ordered))
    _style_ax(ax1, title="03A  |  Shore Hardness Comparison (D-Equivalent)", xlabel="Shore D Hardness (ASTM D2240 / Est. Equiv.)")
    cols = [BAMBU_COLOR if m["process"] == "FDM" else FORMLABS_COLOR for m in ordered]
    bars = ax1.barh(y, [m["shore_normalized_d_equiv"] for m in ordered], color=cols, height=0.64)
    ax1.set_yticks(y)
    ax1.set_yticklabels([f"{m['brand'].split()[0]} {m['name']}" for m in ordered], color=TEXT, fontsize=8.3)
    for bar, m in zip(bars, ordered):
        raw_lbl = f"{m['shore_hardness']}{m['shore_scale']}"
        ax1.text(bar.get_width() + 1.0, bar.get_y() + bar.get_height() / 2, raw_lbl, va="center", color=TEXT, fontsize=7.8)
    ax1.set_xlim(0, 104)

    _style_ax(
        ax2,
        title="03B  |  Stiffness vs. Ductility (Crash Survivability)",
        xlabel="Elongation at Break  (%, log scale)   → Tougher / Less Brittle",
        ylabel="Tensile Modulus E_XY  (MPa, log scale)",
    )
    for m in materials:
        c = BAMBU_COLOR if m["process"] == "FDM" else FORMLABS_COLOR
        mk = "o" if m["process"] == "FDM" else "D"
        ax2.scatter(m["elongation_xy_pct"], m["youngs_modulus_xy_mpa"], s=95, color=c, marker=mk, edgecolors="#ffffff", linewidths=0.8, zorder=4)
        ax2.annotate(m["name"], (m["elongation_xy_pct"], m["youngs_modulus_xy_mpa"]), xytext=(5, 3), textcoords="offset points", color=TEXT, fontsize=7.4)
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.axvspan(0.7, 3.0, color="#ef4444", alpha=0.08, label="Brittle Shatter Zone (<3%)")
    ax2.set_xlim(0.7, 1100)
    ax2.set_ylim(4, 16000)
    leg = ax2.legend(loc="lower left", facecolor="#0f1720", edgecolor="#2e4056", fontsize=8.2)
    for t in leg.get_texts():
        t.set_color(TEXT)

    plt.tight_layout()
    return _save(fig, out_dir, "03_shore_hardness_and_toughness")


def plot_humidity_thermal_knockdown(materials: list[dict[str, Any]], out_dir: Path) -> Path:
    """04: Philippines Tropical Humidity (~75% RH) Stiffness Loss & Heat Deflection Temp (HDT)."""
    rigid = [m for m in materials if m["family"] != "Elastomer"]
    rigid = sorted(rigid, key=lambda m: m["hdt_045_c"], reverse=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.8), facecolor=BG)
    x = np.arange(len(rigid))
    w = 0.38
    _style_ax(ax1, title="04A  |  Dry vs. Manila Wet-State (75% RH) Stiffness", ylabel="Flexural Modulus  (MPa)")
    ax1.bar(x - w / 2, [m["flex_modulus_xy_mpa"] for m in rigid], width=w, color="#38bdf8", label="Dry / As-Printed")
    ax1.bar(
        x + w / 2,
        [m["flex_modulus_xy_mpa"] * (1 - m["wet_modulus_loss_pct"] / 100.0) for m in rigid],
        width=w,
        color="#f59e0b",
        label="Equilibrated Humid (75% RH)",
    )
    ax1.set_xticks(x)
    ax1.set_xticklabels([m["name"] for m in rigid], rotation=38, ha="right", color=TEXT, fontsize=8.0)
    for idx, m in enumerate(rigid):
        if m["wet_modulus_loss_pct"] >= 10:
            ax1.text(idx, m["flex_modulus_xy_mpa"] + 240, f"-{m['wet_modulus_loss_pct']:.0f}%", color="#fbbf24", ha="center", fontsize=8.0, fontweight="bold")
    leg = ax1.legend(facecolor="#0f1720", edgecolor="#2e4056", fontsize=8.5)
    for t in leg.get_texts():
        t.set_color(TEXT)

    _style_ax(ax2, title="04B  |  Thermal Envelope: HDT @ 0.45 MPa vs. 1.8 MPa", ylabel="Heat Deflection Temp  (°C)")
    ax2.bar(x - w / 2, [m["hdt_045_c"] for m in rigid], width=w, color=[BAMBU_COLOR if m["process"] == "FDM" else FORMLABS_COLOR for m in rigid], label="HDT @ 0.45 MPa")
    ax2.bar(x + w / 2, [m["hdt_180_c"] for m in rigid], width=w, color="#64748b", label="HDT @ 1.80 MPa")
    ax2.axhline(65, color="#ef4444", linestyle="--", linewidth=1.3, zorder=5)
    ax2.text(
        len(rigid) - 0.55,
        82,
        "Motor soak / PH car trunk (~65°C)",
        color="#fecaca",
        ha="right",
        fontsize=7.9,
        bbox={"boxstyle": "round,pad=0.28", "facecolor": "#1a1114", "edgecolor": "#ef4444", "lw": 0.8},
        zorder=6,
    )
    ax2.set_xticks(x)
    ax2.set_xticklabels([m["name"] for m in rigid], rotation=38, ha="right", color=TEXT, fontsize=8.0)
    leg2 = ax2.legend(facecolor="#0f1720", edgecolor="#2e4056", fontsize=8.5)
    for t in leg2.get_texts():
        t.set_color(TEXT)

    plt.tight_layout()
    return _save(fig, out_dir, "04_humidity_thermal_knockdown")


def plot_mcda_radar(crit_scores: dict[str, dict[str, float]], materials: list[dict[str, Any]], out_dir: Path) -> Path:
    """05: 7-Axis Radar Comparison of Top Engineering Contenders."""
    picks = [
        ("bambu_ppa_cf", "Bambu PPA-CF", "#84cc16"),
        ("bambu_pet_cf", "Bambu PET-CF", "#10b981"),
        ("bambu_petg_cf", "Bambu PETG-CF", "#38bdf8"),
        ("formlabs_rigid_10k", "Formlabs Rigid 10K", "#ef4444"),
        ("formlabs_tough_2000", "Formlabs Tough 2000 V2", "#f97316"),
    ]
    axes_keys = [
        "specific_stiffness",
        "z_isotropy",
        "hardness_wear",
        "thermal_humidity",
        "printability",
        "accessibility_cost",
        "surface_precision",
    ]
    axes_labels = [
        "Specific\nStiffness",
        "Z-Axis\nIsotropy",
        "Shore\nHardness",
        "Heat & PH\nHumidity",
        "Printability\n& Workflow",
        "PH Access\n& Cost",
        "Surface Ra\n& Precision",
    ]
    angles = np.linspace(0, 2 * np.pi, len(axes_keys), endpoint=False).tolist()
    angles += angles[:1]

    fig = plt.figure(figsize=(9.5, 7.6), facecolor=BG)
    ax = fig.add_subplot(111, polar=True)
    ax.set_facecolor(PANEL)
    ax.spines["polar"].set_color("#2e4056")
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(axes_labels, color=TEXT, fontsize=9.2, fontweight="bold")
    ax.set_ylim(0, 10.5)
    ax.set_yticks([2, 4, 6, 8, 10])
    ax.set_yticklabels(["2", "4", "6", "8", "10"], color=MUTED, fontsize=7.5)

    for mid, label, color in picks:
        vals = [crit_scores[mid][k] for k in axes_keys]
        vals += vals[:1]
        ax.plot(angles, vals, color=color, linewidth=2.2, label=label)
        ax.fill(angles, vals, color=color, alpha=0.10)

    ax.set_title("05  |  Multi-Criteria UAV Engineering Fingerprint (0–10 Normalized)", color=TEXT, fontsize=12.5, fontweight="bold", pad=22)
    leg = ax.legend(loc="upper right", bbox_to_anchor=(1.32, 1.08), facecolor="#0f1720", edgecolor="#2e4056", fontsize=9)
    for t in leg.get_texts():
        t.set_color(TEXT)
    return _save(fig, out_dir, "05_uav_mcda_radar_matrix")


def plot_monte_carlo_fos(mc_results: list[dict[str, Any]], required_fos: float, out_dir: Path) -> Path:
    """06: 5,000-Trial Monte Carlo Motor-Mount Factor of Safety (5th–95th percentile intervals)."""
    ordered = sorted(mc_results, key=lambda r: r["fos_p50"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 6.2), facecolor=BG, gridspec_kw={"width_ratios": [1.45, 1.0]})

    y = np.arange(len(ordered))
    _style_ax(ax1, title="06A  |  Motor-Mount FOS Uncertainty (5th / Median / 95th)", xlabel="Factor of Safety (Z-Axis Bending + 68°C Soak + Gusts)")
    for i, r in enumerate(ordered):
        c = BAMBU_COLOR if r["process"] == "FDM" else FORMLABS_COLOR
        ax1.plot([r["fos_p05"], r["fos_p95"]], [i, i], color=c, linewidth=3.8, alpha=0.75, solid_capstyle="round")
        ax1.scatter(r["fos_p50"], i, color="#ffffff", s=48, zorder=5, edgecolors=c, linewidths=1.8)
    ax1.axvline(required_fos, color="#ef4444", linestyle="--", linewidth=1.4, label=f"Required FOS = {required_fos:.1f}")
    ax1.set_yticks(y)
    ax1.set_yticklabels([f"{r['brand'].split()[0]} {r['material_name']}" for r in ordered], color=TEXT, fontsize=8.4)
    leg = ax1.legend(loc="lower right", facecolor="#0f1720", edgecolor="#2e4056", fontsize=8.5)
    for t in leg.get_texts():
        t.set_color(TEXT)

    _style_ax(ax2, title="06B  |  Mission Reliability P(Pass FOS & Defl.)", xlabel="Probability of Passing  (%)")
    probs = [r["prob_mission_success_pct"] for r in ordered]
    cols = [BAMBU_COLOR if r["process"] == "FDM" else FORMLABS_COLOR for r in ordered]
    bars = ax2.barh(y, probs, height=0.60, color=cols, alpha=0.92)
    for bar, val in zip(bars, probs):
        ax2.text(min(val + 1.5, 102), bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", color=TEXT, fontsize=8.0)
    ax2.set_yticks(y)
    ax2.set_yticklabels([])
    ax2.set_xlim(0, 114)

    plt.tight_layout()
    return _save(fig, out_dir, "06_monte_carlo_motor_mount_fos")


def plot_tco_and_accessibility(printers: dict[str, Any], materials: list[dict[str, Any]], out_dir: Path) -> Path:
    """07: 3-Year Total Cost of Ownership (USD / PHP) & Printability vs. Accessibility Matrix."""
    usd_to_php = float(printers["currency_usd_to_php"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 5.8), facecolor=BG)

    _style_ax(ax1, title="07A  |  3-Year Lab TCO vs. Volume (Philippines Landed)", xlabel="Total Engineering Parts Printed (kg/year)", ylabel="3-Year Total Cost  (PHP, Thousands)")
    kg_yr = np.linspace(1, 18, 40)
    for p in printers["printers"]:
        if p["id"] == "bambu_p1s_combo":
            mat_usd, lbl, col, ls = 38.0, "Bambu P1S Combo (PETG-CF/PAHT)", "#38bdf8", "-"
        elif p["id"] == "bambu_x1c_combo":
            mat_usd, lbl, col, ls = 54.0, "Bambu X1C/P2S (PET-CF/PA-CF)", BAMBU_COLOR, "-"
        elif p["id"] == "formlabs_form4_basic":
            mat_usd, lbl, col, ls = 290.0, "Formlabs Form 4 Basic (Tough/Rigid)", FORMLABS_COLOR, "--"
        else:
            mat_usd, lbl, col, ls = 310.0, "Formlabs Form 4 Complete", FORMLABS_DARK, "--"

        capex = p["capex_usd"] + p["post_processing_hardware_usd"]
        opex_3yr = 3.0 * (p["annual_consumables_wear_usd"] + kg_yr * mat_usd * (1.0 + p["waste_factor_pct"] / 100.0))
        php_k = (capex + opex_3yr) * usd_to_php / 1000.0
        ax1.plot(kg_yr, php_k, label=lbl, color=col, linewidth=2.3, linestyle=ls)

    leg = ax1.legend(loc="upper left", facecolor="#0f1720", edgecolor="#2e4056", fontsize=7.8)
    for t in leg.get_texts():
        t.set_color(TEXT)

    _style_ax(
        ax2,
        title="07B  |  Printability vs. Philippines Accessibility",
        xlabel="PH Accessibility & Supply Score (1–10)   → Easier to Source",
        ylabel="Workflow Printability Score (1–10)   → Fewer Failures / Post-Proc",
    )
    for m in materials:
        c = BAMBU_COLOR if m["process"] == "FDM" else FORMLABS_COLOR
        mk = "o" if m["process"] == "FDM" else "D"
        ax2.scatter(m["accessibility_score"], m["printability_score"], s=95, color=c, marker=mk, edgecolors="#ffffff", linewidths=0.85, zorder=4)
        ax2.annotate(m["name"], (m["accessibility_score"], m["printability_score"]), xytext=(6, 3), textcoords="offset points", color=TEXT, fontsize=7.5)
    ax2.set_xlim(1.6, 10.6)
    ax2.set_ylim(4.5, 10.4)
    ax2.axhline(7.0, color="#334861", linestyle=":")
    ax2.axvline(6.0, color="#334861", linestyle=":")
    ax2.text(9.8, 4.75, "Student Sweet Spot\n(High Access)", color=MUTED, fontsize=7.6, ha="right")

    plt.tight_layout()
    return _save(fig, out_dir, "07_tco_cost_and_accessibility_ph")


def generate_all_plots(
    materials: list[dict[str, Any]],
    printers: dict[str, Any],
    crit_scores: dict[str, dict[str, float]],
    mc_results: list[dict[str, Any]],
    required_fos: float,
    out_dir: Path,
) -> list[Path]:
    return [
        plot_ashby_specific_stiffness(materials, out_dir),
        plot_anisotropy_xy_vs_z(materials, out_dir),
        plot_shore_hardness_and_toughness(materials, out_dir),
        plot_humidity_thermal_knockdown(materials, out_dir),
        plot_mcda_radar(crit_scores, materials, out_dir),
        plot_monte_carlo_fos(mc_results, required_fos, out_dir),
        plot_tco_and_accessibility(printers, materials, out_dir),
    ]
