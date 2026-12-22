# Material Datasheet & Pricing Sources

Every primary value in [`materials.json`](materials.json) and [`printers.json`](printers.json) is anchored to manufacturer Technical Data Sheets (TDS) or published reseller/catalog snapshots retrieved on **2026-12-22**.

## Bambu Lab FDM Filaments

| Material | Primary Reference | Key Test Standards |
| :--- | :--- | :--- |
| PLA Basic | Bambu Lab US Store / TDS v3.0 | ISO 527, ISO 178, ISO 75 (0.45 MPa), ISO 1183 |
| PLA-CF | Bambu Lab TDS / FilamentDB | ISO 527, ISO 178, ISO 75 |
| PETG-CF | Bambu Lab TDS / Comparison Tables | ISO 527, ISO 178, ISO 75 |
| ABS-GF | Bambu Lab EU Store & TDS PDF | ISO 527 (XY 3160 ± 170 MPa), ISO 178 (XY 2860 ± 130 MPa), ISO 1183 (1.08 g/cm³), ISO 75 (99 °C @ 0.45 MPa) |
| PET-CF | Bambu Lab Wiki TDS PDF & 3D Printing Info | ISO 527 (XY 4730 ± 260 / Z 2160 ± 170 MPa), ISO 178 (5320 ± 270 MPa), ISO 1183 (1.29 g/cm³), ISO 75 (205 °C @ 0.45 MPa, 182 °C @ 1.8 MPa) |
| PA6-CF | Bambu Lab TDS (via CzechPrint3D / Bambu US Store) | ISO 527 (XY 4430 ± 310 / Z 2170 ± 230 MPa), ISO 178 (Dry 5460 / Wet 3560 MPa, -34.8%), ISO 1183 (1.09 g/cm³), 2.35% water absorption |
| PAHT-CF (PA12-CF) | Bambu Lab US Store / TDS v2 | ISO 178 (Dry 4230 ± 210 / Wet 3640 MPa, -13.9%), ISO 75 (194 °C @ 0.45 MPa), 0.88% water absorption |
| PPA-CF | Bambu Lab US Store & TDS | ISO 178 (Dry 9860 ± 480 / Wet 9620 MPa, -2.4%), Tensile 168 ± 4 MPa, HDT 227 °C @ 0.45 MPa, ISO 1183 (1.25 g/cm³) |
| TPU 95A HF | Bambu Lab EU Store TDS | Shore 95A, ρ 1.22 g/cm³, Tensile 27.3 ± 0.8 MPa, E 9.8 MPa, Elongation > 650% |

## Formlabs SLA/MSLA Resins (Form 4 Generation)

| Material | Primary Reference | Key Test Standards |
| :--- | :--- | :--- |
| Grey Resin V5 | Formlabs Form 4 Materials Guide / Center 3D Print | UTS 62 MPa, E_t 2675 MPa, E_flex 2750 MPa, Flexural 103 MPa, Elongation 13%, HDT 71 °C @ 0.45 MPa |
| Tough 1500 V2 | Formlabs TDS & Protolabs | Shore 76D (ASTM D2240), Bulk ρ 1.12 g/mL (ASTM D792-20), V2 Elongation 155%, UTS 34 MPa |
| Tough 2000 V2 | Formlabs Form 4 Materials & Materials Library TDS | UTS 46 MPa, E_t 2200 MPa, Elongation 79% (V2), HDT 70 °C @ 0.45 MPa (V2) |
| Rigid 4000 | Formlabs Rigid 4000 / Prototype Projects | E_t 4100 MPa, UTS 69 MPa, Elongation 5.3%, Flexural Modulus 3.4 GPa (glass-filled) |
| Rigid 10K | Formlabs Strongest Materials Guide / 3DDevice | E_t 10,000 MPa, UTS 88 MPa, Elongation 1.0%, Shore 89D, HDT 238 °C @ 0.45 MPa / 92 °C @ 1.8 MPa |
| High Temp V2 | Formlabs Materials Library / Prototype Projects | UTS 49 MPa, Flexural 97 MPa, Elongation 2.3%, HDT 238 °C @ 0.45 MPa / 101 °C @ 1.8 MPa |
| Durable V2.1 | Formlabs Materials Guide / Prototype Projects | UTS 28 MPa, Elongation 55%, polyethylene-like impact behavior |
| Flexible 80A V2 | Formlabs Compare Materials | Shore 80A elastomeric urethane-like resin |

## Pricing & Philippines Accessibility Basis

- **Bambu Lab Printers:** P1S AMS Combo ~$479 USD; X1-Carbon / P2S engineering setup ~$1,199 USD reference; filament retail prices from Bambu Lab US Store / InnoAddi (`$19.99–$149.99/kg`). Local Philippine distribution via authorized sellers/Shopee/MakerLab/etc. (~3–7 days).
- **Formlabs Printers:** Form 4 Basic Package `$2,625 USD` + Wash/Cure; Form 4 Complete Package `$5,749 USD` (Formlabs official comparison page). Resin retail prices `$79–$335/L` (MatterHackers / Dynamism / Engitype). Typically imported through regional AP distributors (2–4+ week lead time, ~1.42–1.55× landed multiplier including freight, customs, and hazmat resin surcharges).
- **Tropical Climate Knockdown:** Manila typical ambient humidity averages ~75–85% RH, directly penalizing hygroscopic nylons (`PA6-CF`: -34.8% stiffness when wet; `PAHT-CF`: -13.9%) compared to low-absorption `PET-CF` (-1.5%), `PPA-CF` (-2.4%), and cured SLA resins (-1–4.5%).
- **Derived / Estimated Fields:** Every row in `materials.json` explicitly lists any field that is an engineering proxy (e.g., Shore D hardness for FDM filaments where Bambu TDS omits ASTM D2240, or SLA isotropic Z retention of 94–97%).
