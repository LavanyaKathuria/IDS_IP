"""Generate all figures for the IDS project report (vector PDF, print/light mode).

Real numbers only:
  * IP layer per-class F1  -> reports/flat_portagnostic_per_class.csv
  * WiFi layer numbers     -> measured in this project's cross-source experiments.
Palette = validated light categorical + status tiers (dataviz skill).

    python report/make_figures.py     -> writes report/figures/*.pdf
"""
import os
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIG = os.path.join(HERE, "figures")
os.makedirs(FIG, exist_ok=True)

# ---- palette (dataviz validated light) ----
BLUE, AQUA, YELLOW, GREEN = "#2a78d6", "#1baf7a", "#eda100", "#008300"
VIOLET, RED, MAGENTA, ORANGE = "#4a3aa7", "#e34948", "#e87ba4", "#eb6834"
GOOD, WARN, CRIT = "#0ca30c", "#eda100", "#d03b3b"          # status tiers
INK, MUTED, GRID = "#0b0b0b", "#898781", "#e1e0d9"

mpl.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 10, "axes.titlesize": 11, "axes.labelsize": 10,
    "axes.edgecolor": MUTED, "axes.linewidth": 0.8,
    "xtick.color": INK, "ytick.color": INK, "text.color": INK,
    "axes.titlecolor": INK, "axes.labelcolor": INK,
    "figure.dpi": 150, "savefig.bbox": "tight", "savefig.pad_inches": 0.03,
})


def _clean(ax, grid_axis="y"):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)


def tier_color(f1):
    return GOOD if f1 >= 0.90 else (WARN if f1 >= 0.60 else CRIT)


def save(fig, name):
    fig.savefig(os.path.join(FIG, name))
    plt.close(fig)
    print("wrote", name)


# ============ FIG 1 — IP per-class F1 (25 classes, tiered) ============
def fig_ip_perclass():
    d = pd.read_csv(os.path.join(ROOT, "reports/flat_portagnostic_per_class.csv"),
                    index_col=0).sort_values("f1-score")
    colors = [tier_color(v) for v in d["f1-score"]]
    fig, ax = plt.subplots(figsize=(6.4, 7.0))
    y = np.arange(len(d))
    ax.barh(y, d["f1-score"], color=colors, height=0.72, zorder=3)
    ax.set_yticks(y); ax.set_yticklabels(d.index, fontsize=8)
    ax.set_xlim(0, 1.0); ax.set_xlabel("held-out F1-score")
    for i, v in enumerate(d["f1-score"]):
        ax.text(v + 0.012, i, f"{v:.2f}", va="center", fontsize=7.5, color=INK)
    _clean(ax, "x")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=GOOD, label="strong (F1 ≥ 0.90)"),
                       Patch(color=WARN, label="moderate (0.60–0.90)"),
                       Patch(color=CRIT, label="weak (< 0.60) — needs payload/DPI")],
              loc="lower right", frameon=False, fontsize=8)
    ax.set_title("IP layer — per-class F1 (flat port-agnostic DecisionTree, 25 classes)")
    save(fig, "ip_perclass_f1.pdf")


# ============ FIG 2 — LightGBM multiclass collapse vs DecisionTree ============
def fig_ip_modelsel():
    gran = ["binary", "8-class", "34-class"]
    lgbm = [0.99, 0.98, 0.25]
    dtree = [0.97, 0.87, 0.881]   # DecisionTree macro-F1 on published dialect
    x = np.arange(len(gran)); w = 0.38
    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    ax.bar(x - w/2, lgbm, w, label="LightGBM", color=RED, zorder=3)
    ax.bar(x + w/2, dtree, w, label="DecisionTree", color=BLUE, zorder=3)
    for xi, v in zip(x - w/2, lgbm):
        ax.text(xi, v + 0.015, f"{v:.2f}", ha="center", fontsize=8)
    for xi, v in zip(x + w/2, dtree):
        ax.text(xi, v + 0.015, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(gran)
    ax.set_ylim(0, 1.08); ax.set_ylabel("macro-F1")
    ax.legend(frameon=False, fontsize=8)
    _clean(ax)
    ax.set_title("LightGBM collapses at 34-class; DecisionTree is stable")
    save(fig, "ip_model_selection.pdf")


# ============ FIG 3 — WiFi headline: cross-source Deauth full vs lean ============
def fig_wifi_crosssource():
    fig, ax = plt.subplots(figsize=(4.6, 3.3))
    bars = ["full 22 features", "lean 16 features\n(deployed)"]
    vals = [0.00, 0.93]
    cols = [CRIT, GOOD]
    x = np.arange(2)
    ax.bar(x, vals, 0.55, color=cols, zorder=3)
    for xi, v in zip(x, vals):
        ax.text(xi, v + 0.02, f"{v:.2f}", ha="center", fontsize=10, fontweight="bold")
    ax.set_xticks(x); ax.set_xticklabels(bars)
    ax.set_ylim(0, 1.0); ax.set_ylabel("Deauth cross-source F1")
    _clean(ax)
    ax.set_title("WiFi — cross-source transfer (train AWID → test office)")
    save(fig, "wifi_crosssource.pdf")


# ============ FIG 4 — WiFi full vs lean per class (held-out) ============
def fig_wifi_full_vs_lean():
    cls = ["Disas", "Evil_Twin", "Benign", "(Re)Assoc", "Deauth", "RogueAP"]
    full = [0.993, 0.933, 0.986, 0.865, 0.900, 0.386]
    lean = [0.989, 0.926, 0.982, 0.869, 0.881, 0.237]
    x = np.arange(len(cls)); w = 0.38
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.bar(x - w/2, full, w, label="full 22", color=BLUE, zorder=3)
    ax.bar(x + w/2, lean, w, label="lean 16 (deployed)", color=AQUA, zorder=3)
    ax.set_xticks(x); ax.set_xticklabels(cls, fontsize=8.5)
    ax.set_ylim(0, 1.06); ax.set_ylabel("cross-chunk held-out F1")
    ax.legend(frameon=False, fontsize=8)
    _clean(ax)
    ax.set_title("WiFi — full vs lean feature set (only RogueAP regresses)")
    save(fig, "wifi_full_vs_lean.pdf")


# ============ FIG 5 — WiFi feature-engineering probe (cross-source) ============
def fig_wifi_featureeng():
    sets = ["lean16\n(baseline)", "+mgmt_frac", "+frac_top_da", "+reason_any", "+all 5"]
    vals = [0.933, 0.933, 0.910, 0.836, 0.584]
    x = np.arange(len(sets))
    cols = [GOOD] + [BLUE]*4
    fig, ax = plt.subplots(figsize=(6.0, 3.3))
    ax.bar(x, vals, 0.6, color=cols, zorder=3)
    for xi, v in zip(x, vals):
        ax.text(xi, v + 0.015, f"{v:.2f}", ha="center", fontsize=8.5)
    ax.axhline(0.933, color=MUTED, ls="--", lw=0.8, zorder=2)
    ax.set_xticks(x); ax.set_xticklabels(sets, fontsize=8.5)
    ax.set_ylim(0, 1.0); ax.set_ylabel("Deauth cross-source F1")
    _clean(ax)
    ax.set_title("Adding engineered features hurts transfer — lean is optimal")
    save(fig, "wifi_featureeng.pdf")


# ============ FIG 6 — WiFi per-class scorecard (lean 16, tiered) ============
def fig_wifi_scorecard():
    cls = ["Disas", "Benign", "Evil_Twin", "Deauth", "(Re)Assoc", "RogueAP"]
    f1 = [0.989, 0.982, 0.926, 0.881, 0.869, 0.237]
    colors = [tier_color(v) for v in f1]
    x = np.arange(len(cls))
    fig, ax = plt.subplots(figsize=(6.0, 3.3))
    ax.bar(x, f1, 0.6, color=colors, zorder=3)
    for xi, v in zip(x, f1):
        ax.text(xi, v + 0.015, f"{v:.2f}", ha="center", fontsize=8.5)
    ax.set_xticks(x); ax.set_xticklabels(cls, fontsize=8.5)
    ax.set_ylim(0, 1.06); ax.set_ylabel("held-out F1 (lean 16)")
    _clean(ax)
    ax.set_title("WiFi layer — per-class held-out scorecard")
    save(fig, "wifi_scorecard.pdf")


# ============ FIG 7 — AWID attack-frame counts (class imbalance) ============
def fig_awid_counts():
    cls = ["Evil_Twin", "Disas", "Deauth", "(Re)Assoc", "RogueAP"]
    n = [104827, 75131, 38942, 5502, 1310]
    x = np.arange(len(cls))
    fig, ax = plt.subplots(figsize=(5.6, 3.2))
    ax.bar(x, n, 0.6, color=BLUE, zorder=3)
    for xi, v in zip(x, n):
        ax.text(xi, v*1.05, f"{v:,}", ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(cls, fontsize=8.5)
    ax.set_yscale("log"); ax.set_ylim(500, 300000)
    ax.set_ylabel("attack frames (AWID3, log scale)")
    _clean(ax)
    ax.set_title("AWID3 management-frame attack counts (balanced to 6k windows/class)")
    save(fig, "awid_counts.pdf")


# ==== FIG 8 — WiFi cross-source detection per SELF-CAPTURED deauth pcap ====
def fig_wifi_selfcapture():
    # train AWID-only (lean16) -> test each of Lavanya's own office deauth captures
    cap = [f"Cap {i}" for i in range(1, 12)]
    rate = [95.1, 93.8, 90.6, 89.9, 89.8, 89.0, 87.9, 87.5, 78.9, 72.3, 70.8]
    y = np.arange(len(cap))
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.barh(y, rate, color=GOOD, height=0.7, zorder=3)
    ax.set_yticks(y); ax.set_yticklabels(cap, fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 100); ax.set_xlabel("deauth windows detected (%)")
    for i, v in enumerate(rate):
        ax.text(v + 1, i, f"{v:.0f}%", va="center", fontsize=8)
    ax.axvline(87.4, color=MUTED, ls="--", lw=0.9, zorder=2)
    ax.text(87.4, len(cap)-0.3, " overall 87.4%", fontsize=8, color=INK)
    _clean(ax, "x")
    ax.set_title("Cross-source on self-captured deauth pcaps (AWID-trained)")
    save(fig, "wifi_selfcapture.pdf")


# ==== FIG 9 — BLE algorithm comparison (held-out, different sessions) ====
def fig_ble_algo():
    algo = ["DecisionTree", "XGBoost", "RandomForest\n(deployed)", "LogisticReg"]
    f1 = [0.9675, 0.9742, 0.9815, 0.9891]
    cols = [BLUE, BLUE, AQUA, BLUE]
    x = np.arange(len(algo))
    fig, ax = plt.subplots(figsize=(5.6, 3.3))
    ax.bar(x, f1, 0.6, color=cols, zorder=3)
    for xi, v in zip(x, f1):
        ax.text(xi, v + 0.001, f"{v:.3f}", ha="center", fontsize=8.5)
    ax.set_xticks(x); ax.set_xticklabels(algo, fontsize=8.5)
    ax.set_ylim(0.94, 1.0); ax.set_ylabel("held-out F1 (different sessions)")
    _clean(ax)
    ax.set_title("BLE — algorithm comparison (RandomForest deployed)")
    save(fig, "ble_algo.pdf")


# ==== FIG 10 — BLE benign vs attack packet rate, with dos1 marked ====
def fig_ble_pps():
    names = ["benign\n(train)", "benign\n(test)", "dos1\n(self-cap)",
             "attack\nspam1", "attack\n100ms", "attack\nspam2", "attack\n20ms"]
    pps = [22.0, 58.1, 38.6, 70.8, 91.8, 89.4, 183.2]
    cols = [GOOD, GOOD, WARN, ORANGE, ORANGE, ORANGE, ORANGE]
    x = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.bar(x, pps, 0.62, color=cols, zorder=3)
    for xi, v in zip(x, pps):
        ax.text(xi, v + 2, f"{v:.0f}", ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8)
    ax.set_ylabel("mean packets/second")
    _clean(ax)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=GOOD, label="benign"),
                       Patch(color=ORANGE, label="training attacks"),
                       Patch(color=WARN, label="dos1 (self-captured)")],
              loc="upper left", frameon=False, fontsize=8)
    ax.set_title("BLE flood signal: dos1 is a lighter flood than training attacks")
    save(fig, "ble_pps.pdf")


if __name__ == "__main__":
    fig_ip_perclass()
    fig_ip_modelsel()
    fig_wifi_crosssource()
    fig_wifi_full_vs_lean()
    fig_wifi_featureeng()
    fig_wifi_scorecard()
    fig_awid_counts()
    fig_wifi_selfcapture()
    fig_ble_algo()
    fig_ble_pps()
    print("\nall figures ->", FIG)
