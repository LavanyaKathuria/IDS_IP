# Lightweight Network-Flow IDS for IoT (Model A)

A lightweight, **port-agnostic** intrusion-detection model that classifies each
window of network traffic as **benign or one of 24 attack types**, built to run
live on a **Raspberry Pi 4**. It reads only flow-level statistics (rates, sizes,
flag counts, timing) — no payloads — so it is fast and privacy-preserving.

```
pcap / live NIC  ──►  extractor (46 raw features)  ──►  feature engineering (62 behavioural)
                 ──►  DecisionTree (25 classes)  ──►  label  ──►  alerts.csv  ──►  dashboard
```

> This is the **network-flow (IP) layer** of a multi-layer IoT IDS. The Wi-Fi
> (802.11) and Bluetooth-LE layers live in `Wifi_Model/` and `ble-main/` with
> their own docs and are independent of this model.

**Tech stack:**
`Python 3.11` · `scikit-learn 1.8.0` · `pandas` · `numpy` · `dpkt` · `Streamlit` ·
`CICIoT2023` · `DecisionTree` · `Raspberry Pi 4`

---

## Table of Contents
1. [Overview](#overview) · 2. [Dataset](#dataset) · 3. [Attack Classes](#attack-classes) ·
4. [Features](#features) · 5. [Model & Implementation](#model--implementation) ·
6. [Results](#results) · 7. [Folder Structure](#folder-structure) ·
8. [Files & Their Purpose](#files--their-purpose) · 9. [Setup](#setup) ·
10. [Usage](#usage) · 11. [Deployment on the Pi](#deployment-on-the-pi) ·
12. [Honest Limitations](#honest-limitations)

---

## Overview

IoT networks are attacked at the network layer by floods, denial-of-service,
reconnaissance scans and spoofing, all of which show up as statistical anomalies
in traffic flows. This model detects them from **flow features alone**.

The defining design choice is that it is **port-agnostic**: the 11 port-identity
features (`HTTP`, `DNS`, `SSH`, …) are deliberately **dropped** so the model judges
*behaviour*, not the port. A SYN flood aimed at port 31337 is still detected as a
SYN flood — the model never learns the spurious "port 80 ⇒ HTTP attack" shortcut.

It is a single-stage, flat classifier (no anomaly gate): every window gets a direct
label. The model is a 2.1 MB DecisionTree that classifies a window in microseconds.

---

## Dataset

| Source | Role | Notes |
|---|---|---|
| **CICIoT2023** (Canadian Institute for Cybersecurity) | training | ~46.7M labelled flow records, 34 attack classes + benign, from real IoT-device captures. Merged to **25 classes** for deployment. |
| **Own self-captured pcaps** (`data/self_captured_pcaps/`) | augmentation + testing | Real floods/scans generated on a controlled LAN with `hping3` / `nmap`, captured on the victim. Used for **cross-source validation**. |

Training features are produced by **this project's own extractor** from the raw
pcaps (`data/training_pcaps/`), not the published CSVs — this guarantees the exact
same feature code runs at train time and at serve time (no train/serve skew).

---

## Attack Classes

**25 classes** = `BenignTraffic` + 24 attacks. The original 34 CICIoT2023 classes
are reduced by three principled merges (flow-indistinguishable classes that trigger
the same operator response):

- DoS and DDoS floods of the same protocol → one flood class (`UDP_Flood`, `SYN_Flood`, `TCP_Flood`, `HTTP_Flood`)
- the 3 reconnaissance scans → `Recon-Scanning`
- the 3 fragmentation types → `DDoS-Fragmentation`

| Group | Classes |
|---|---|
| Floods | `UDP_Flood` `SYN_Flood` `TCP_Flood` `HTTP_Flood` `DDoS-PSHACK_Flood` `DDoS-RSTFINFlood` `DDoS-ICMP_Flood` |
| Mirai | `Mirai-greeth_flood` `Mirai-greip_flood` `Mirai-udpplain` |
| Fragmentation | `DDoS-Fragmentation` |
| Recon | `Recon-Scanning` `Recon-HostDiscovery` `VulnerabilityScan` |
| Spoofing / MITM | `MITM-ArpSpoofing` `DNS_Spoofing` |
| Slow / brute | `DDoS-SlowLoris` `DictionaryBruteForce` |
| Web / app-layer | `SqlInjection` `XSS` `CommandInjection` `BrowserHijacking` `Backdoor_Malware` `Uploading_Attack` |
| Benign | `BenignTraffic` |

---

## Features

Each row is a **10-packet window** summarised into **62 behavioural features**:

`46 raw` (from the extractor) `+ 27 engineered` `− 11 port-identity` `= 62`

| Feature group | Examples |
|---|---|
| Flow timing / rate | `flow_duration`, `Rate`, `Srate`, `Drate`, `IAT` |
| TCP flags | `syn_flag_number`, `rst_flag_number`, flag counts |
| Transport protocol | `TCP`, `UDP`, `ICMP`, `ARP` |
| Packet size stats | header length, min/max/avg/std sizes |
| Directional stats | `Magnitude`, `Radius`, `Covariance`, `Variance` |
| Engineered ratios | flag ratios, rate-per-byte, size dispersion, log-rate |

**Dropped (port-identity, on purpose):** `HTTP HTTPS DNS Telnet SMTP SSH IRC DHCP`
and 3 derived (`l7_proto_count`, `tcp_no_l7`, `udp_no_l7`). Raw MAC/IP identifiers
are also excluded — only network-agnostic behavioural signals remain.

---

## Model & Implementation

| Property | Value |
|---|---|
| Algorithm | `DecisionTreeClassifier` (`max_depth=35`, `min_samples_leaf=5`, `class_weight="balanced"`) |
| Inputs → outputs | 62 features → 25 classes |
| Tree size | depth 35, 34,297 nodes |
| Model file | **2.1 MB** (budget: ≤10 MB) |
| Latency | microseconds/flow batched; a few ms for a single flow |
| Preprocessing | feature engineering + `inf/NaN → 0`; no scaler (tree is scale-invariant) |
| Serialisation | `joblib`, **scikit-learn pinned to 1.8.0** (the `.joblib` must unpickle on the Pi) |

**Why a DecisionTree:** it is tiny, interpretable, microsecond-fast, and *stable*
across class granularities. A gradient-boosting library (LightGBM) collapsed at
34-class multiclass (macro-F1 ≈ 0.25) while the tree stayed stable; an MLP was
marginally better in-distribution but less robust on out-of-distribution attack
pcaps.

**Pipeline (at inference):** `pcap → pcap_to_features (46) → feature_engineering (→62)
→ fast_transform.build_matrix (select/order) → DecisionTree.predict → label_encoder`.
Wrapped by the `FlatIDS` class in `model/predictor.py`.

---

## Results

All numbers are measured; in-sample is never reported as held-out.

**Held-out (20% random split of the CICIoT2023 flows, 257,447 windows):**

| Metric | Value |
|---|---|
| Accuracy | **0.94** |
| Macro-F1 | **0.724** |
| Weighted-F1 | **0.942** |

Per-class F1 falls into three honest tiers:

| Tier | F1 | Classes |
|---|---|---|
| 🟢 Strong | 0.94 – 1.00 | all floods, Mirai, fragmentation, ARP-spoofing |
| 🟡 Moderate | 0.61 – 0.83 | recon/host-discovery, SlowLoris, DNS-spoofing, vuln-scan, benign |
| 🔴 Weak | 0.13 – 0.45 | web / app-layer attacks (SQLi, XSS, CmdInj, backdoor, upload) |

**Cross-capture (leave-one-session-out — the trustworthy generalisation test):**
the six flood families generalise at **99–100%** on independent capture sessions;
Mirai and the non-flood DDoS subtypes near 1.0. This is the reliable core.

**Self-captured attacks (independent `hping3`/`nmap` captures, never seen in training):**

| Attack | Predicted | Share |
|---|---|---|
| SYN flood → **port 31337** | `SYN_Flood` | 99.4% |
| UDP flood | `UDP_Flood` | 99.5% |
| TCP flood | `TCP_Flood` | 99.9% |
| PSH-ACK flood | `DDoS-PSHACK_Flood` | 99.9% |
| RST-FIN flood | `DDoS-RSTFINFlood` | 99.9% |
| ICMP flood | `DDoS-ICMP_Flood` | 100.0% |
| ACK / ICMP fragmentation | `DDoS-Fragmentation` | 97.5–98.6% |
| Reconnaissance scan | `Recon-Scanning` | 99.8% |

The non-standard-port SYN flood (31337 → 99.4%) is direct proof the port-agnostic
design works.

Full per-class table: [`reports/flat_portagnostic_per_class.csv`](reports/flat_portagnostic_per_class.csv).

---

## Folder Structure

```
model/                    # MODEL — domain logic, ML, trained artifacts
├── config.py             #   features, class merges, paths
├── features/             #   pcap → feature row
│   ├── pcap_to_features.py
│   ├── feature_engineering.py
│   └── fast_transform.py
├── predictor.py          #   FlatIDS: load model + classify
├── training/             #   produces the model (off-Pi)
│   ├── extract_features.py
│   └── train.py
└── artifacts/            #   the deployed model (2.1 MB) — tracked in git
view/
└── dashboard.py          # VIEW — Streamlit live-alert dashboard
controller/
├── ids_runner.py         # CONTROLLER — live + replay pipeline
└── classify_pcap.py      #   one-shot CLI: label a pcap
data/                     # datasets (git-ignored)
├── training_pcaps/       #   CICIoT2023 pcaps → train
├── self_captured_pcaps/  #   own hping3/nmap pcaps → test
└── features/             #   extracted per-class CSVs
reports/                  # metrics (per-class F1)
docs/                     # detailed documentation
report/                   # formal project report (LaTeX)
requirements.txt · README.md · .gitignore
```

---

## Files & Their Purpose

| File | Purpose |
|---|---|
| `model/config.py` | Central config: raw/engineered feature lists, `PORT_FEATURES`, class-merge maps, all paths. |
| `model/features/pcap_to_features.py` | Parses a pcap (or live capture) into the raw 46 CICIoT2023 flow features using `dpkt`. |
| `model/features/feature_engineering.py` | Adds the 27 engineered features (ratios, log-transforms, dispersion). |
| `model/features/fast_transform.py` | `build_matrix()` — selects and orders the exact 62 columns the model expects (train==serve). |
| `model/predictor.py` | **`FlatIDS`** — loads the model + encoder + feature list and classifies windows. The runtime entry class. |
| `model/training/extract_features.py` | Batch-extracts every training pcap → one per-class CSV in `data/features/` (with dedup cache). |
| `model/training/train.py` | Trains the DecisionTree, applies class merges + own-capture augmentation, saves artifacts + metrics. |
| `model/artifacts/flat_dtree_portagnostic.joblib` | The trained DecisionTree (the model). |
| `model/artifacts/label_encoder_flat.joblib` | Maps class numbers ↔ names (25 classes). |
| `model/artifacts/feature_list_behavioral.json` | The ordered 62-feature input contract. |
| `model/artifacts/DEPLOYMENT_manifest.json` | Human-readable spec of what to deploy and how. |
| `view/dashboard.py` | Streamlit dashboard: reads `alerts.csv`, shows secure/under-attack banner, breakdown, timeline. |
| `controller/ids_runner.py` | The runner: live (`tcpdump` rotation) or `--replay` on a pcap; classifies and appends to `alerts.csv`. |
| `controller/classify_pcap.py` | One-shot CLI to label a single pcap or a folder of pcaps. |
| `reports/flat_portagnostic_per_class.csv` | Held-out per-class precision/recall/F1. |

---

## Setup

```bash
pip install -r requirements.txt      # scikit-learn is PINNED to 1.8.0 (must match the saved model)
```

The Pi needs only the runtime + capture deps (and optionally Streamlit); the
training deps are for the dev/training box.

---

## Usage

```bash
# classify a single pcap (one-off label):
python controller/classify_pcap.py data/self_captured_pcaps/syn_high31337.pcap

# offline replay through the full runner (writes alerts.csv):
python controller/ids_runner.py --replay data/self_captured_pcaps/ --alerts alerts.csv

# live capture on the Pi (tcpdump → extract → classify → alerts):
sudo python3 controller/ids_runner.py --iface eth0 --alerts alerts.csv

# dashboard (on the Pi or a monitor machine):
IDS_ALERTS=alerts.csv streamlit run view/dashboard.py

# retrain from scratch (dev box):
python model/training/extract_features.py     # training_pcaps → data/features/*.csv
python model/training/train.py                # → model/artifacts/ + reports/
```

---

## Deployment on the Pi

Copy the `model/` package and `controller/ids_runner.py` to the Pi, then
`pip install -r requirements.txt`. Minimal runtime set:

```
model/config.py
model/features/{pcap_to_features,feature_engineering,fast_transform}.py
model/predictor.py
model/artifacts/{flat_dtree_portagnostic.joblib, label_encoder_flat.joblib, feature_list_behavioral.json}
controller/ids_runner.py
```

**Capture placement is the #1 real-world factor:** the sensor must actually see
the attack traffic — run it on the victim or on a SPAN/mirror port. See
[`docs/DEPLOYMENT_GUIDE.md`](docs/DEPLOYMENT_GUIDE.md) and
[`docs/CAPTURE_AND_CLASSIFY.md`](docs/CAPTURE_AND_CLASSIFY.md).

---

## Honest Limitations

- **Web / application-layer attacks** (SQLi, XSS, CmdInjection, etc.) are weakly
  detectable (F1 0.13–0.45) — their signal lives in the payload, invisible to flow
  features. Fixing this needs deep packet inspection, not more tuning.
- **Benign is network-specific** — a supervised benign class generalises to only
  ~14% across networks, so treat benign predictions on a new network with care.
- **The held-out 0.94 / 0.724** is a random split of the same captures; the numbers
  you should trust for the real world are the **cross-capture floods (99–100%)** and
  the **self-captured validation** above.
- **SlowLoris / some recon subtypes** are confused with their near-twins — a single
  10-packet window can't separate them.

---

_Detailed docs in [`docs/`](docs/); the formal project report is in [`report/`](report/)._
