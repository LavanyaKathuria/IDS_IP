# Project Report (LaTeX)

Industrial project report for the three-layer IDS (IP + Wi-Fi + BLE), formatted to match
the reference report (`report` class, Times, 1.5 spacing, dotted TOC, running header,
DRDO–SAG front matter).

## Files
- `main.tex` — the full report (title page → front matter → 12 chapters + appendix).
- `figures/*.pdf` — vector figures, all generated from **real** model numbers.
- `make_figures.py` — regenerates every figure (`python report/make_figures.py`).
- `figures/wifi_dashboard.png`, `figures/ble_dashboard.png` — **live screenshots** of the
  running Streamlit dashboards (`Wifi_Model/view/dashboard.py`,
  `ble-main/dashboard_ble.py`) driven by self-captured attacks; not produced by
  `make_figures.py`. To reproduce: run the dashboard on real alert data and screenshot it.

## Compile
Needs a LaTeX distribution (TeX Live / MiKTeX) or Overleaf. Run twice so the
table of contents, list of figures/tables and cross-references resolve:

```bash
pdflatex main.tex
pdflatex main.tex
```
Overleaf: upload `main.tex` and the `figures/` folder, set compiler to **pdfLaTeX**.

## Notes
- Every held-out / cross-source number is measured (IP per-class from
  `artifacts/reports/flat_portagnostic_per_class.csv`; Wi-Fi from the cross-source
  experiments in Chapter 8).
- Palette matches the figures (dataviz-validated light + status tiers).
- To edit the cover (name/roll/supervisor/dates) see the `titlepage` block at the
  top of `main.tex`.
