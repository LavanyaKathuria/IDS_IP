# Deployment Guide — Running the IDS on a Raspberry Pi (live)

Set up the network-flow model on a Raspberry Pi 4 so it listens to live traffic and
raises alerts. The deployed model is a single DecisionTree — no calibration step, it
runs as-is.

```
            ┌──────────────────── Raspberry Pi 4 ────────────────────┐
 network →  │  tcpdump  →  extract features  →  FlatIDS classify      │  → alerts.csv
 (mirror)   │  (capture)   (62 behavioural)     (Benign + 24 attacks) │
            └────────────────────────────────────────────────────────┘
                                                                          │
                    Monitor / laptop:  Streamlit dashboard  ◄─────────────┘
```

---

## 1. Initial environment setup

Do this once on the Pi. Use **Raspberry Pi OS 64-bit**, and Python **3.11** if
possible (match the training machine).

```bash
# system packages: pip + the live-capture tool
sudo apt update
sudo apt install -y python3-pip tcpdump

# python dependencies (from this repo's requirements.txt)
pip3 install --user -r requirements.txt
```

- `tcpdump` is a system tool (installed with `apt`), not a Python package — the live
  runner calls it to capture traffic.
- **`scikit-learn` is pinned to 1.8.0** in `requirements.txt`. Keep the pin — the saved
  model file was created with 1.8.0 and may not load on a different version.
- `streamlit` (in requirements) is only needed if you run the dashboard; it can run on
  the Pi or on a separate laptop.

No code changes are needed on the Pi; the same files run on the dev box and the Pi.

---

## 2. Get the project onto the Pi

**Simplest: put the whole repo on the Pi.** The datasets and pcaps are git-ignored, so
a clone brings only the code + the 2.1 MB model + docs (a few MB). The unused folders
just sit there; nothing runs them.

```bash
# A) if the repo is on GitHub — clone it onto the Pi:
git clone <your-repo-url> ids && cd ids

# B) if it is only on your dev box — copy the folder over the network:
scp -r /path/to/ModelA pi@<pi-ip>:/home/pi/ids
```

Then install the dependencies (Section 1) and you are ready to run (Section 4).

<details>
<summary><b>Optional:</b> only want the minimum that runs (a stripped-down copy)?</summary>

If you are not using git and want the smallest possible set of files, copy just these,
keeping the folder layout:

```
model/
├── config.py
├── features/{pcap_to_features,feature_engineering,fast_transform}.py
├── predictor.py
└── artifacts/{flat_dtree_portagnostic.joblib, label_encoder_flat.joblib, feature_list_behavioral.json}
controller/ids_runner.py
view/dashboard.py          ← only if you run the dashboard on the Pi
requirements.txt
```
You do **not** need the datasets, the pcaps, `data/`, or the training code
(`model/training/`) — those are for training only.
</details>

---

## 3. How the Pi sees the traffic (pick one)

- **Switch mirror / SPAN port (recommended):** mirror the IoT network to the Pi's
  `eth0`. The Pi sees all IoT traffic and can't break the network. Put `eth0` in
  promiscuous mode: `sudo ip link set eth0 promisc on`.
- **Inline (gateway / Wi-Fi access point):** the Pi routes the IoT devices, so it sees
  everything — but if the Pi goes down, the network goes down.
- **Single host:** watch the Pi's own interface — fine for a demo.

The model classifies each 10-packet window by what is in it, so the sensor must
actually receive the attack traffic (see the capture note in
[`CAPTURE_AND_CLASSIFY.md`](CAPTURE_AND_CLASSIFY.md)).

Two things worth knowing about real traffic:

- **A window does not have to be pure attack — a minority of victim replies is fine.**
  The CICIoT2023 training pcaps themselves are not one-directional: on a checked flood
  capture ~4% of packets were the victim's replies (ACK/RST/…) and ~8% of the 10-packet
  windows held at least one reply, yet all were labelled as the flood. So the model was
  trained to still call a window an attack when a few replies or background packets are
  mixed in — you do **not** need to stop devices from replying in production.
- **What matters is that the attack is the *majority* of each window, which real floods
  are by volume.** A genuine flood out-paces the victim's replies, so windows stay
  attack-dominant on their own. Detection only degrades when replies/background become
  the majority of a window — a low-rate or mis-placed capture problem — so deploy on a
  mirror/SPAN port (to see the full attack) and rely on volume, rather than trying to
  suppress replies.

---

## 4. Run it live

```bash
# start listening on eth0 (sudo: capturing needs raw sockets)
sudo python3 controller/ids_runner.py --iface eth0 --alerts alerts.csv
```
The runner records short pcaps with tcpdump, classifies each one, and appends any
attack to `alerts.csv` (`ts,label,source`). It prints a line whenever it detects
something. Options: `--rotate` (seconds per pcap, default 10), `--keep`, `--cap-dir`,
`--alerts`.

To test the exact same pipeline without live traffic, replay a pcap:
```bash
python3 controller/ids_runner.py --replay some_capture.pcap --alerts alerts.csv
```

---

## 5. Start on boot (systemd, optional)

Create `/etc/systemd/system/ids.service`:
```ini
[Unit]
Description=Network-flow IDS
After=network-online.target

[Service]
WorkingDirectory=/home/pi/ids
ExecStart=/usr/bin/python3 /home/pi/ids/controller/ids_runner.py --iface eth0 --alerts /home/pi/ids/alerts.csv
Restart=always
User=root

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl enable --now ids.service
journalctl -u ids -f          # watch its output
```

---

## 6. View alerts (dashboard)

The runner writes `alerts.csv`; the dashboard shows it live (banner, counts by attack
type, timeline, recent alerts).
```bash
IDS_ALERTS=alerts.csv streamlit run view/dashboard.py
# to view from another machine on the LAN (dashboard running on the Pi):
IDS_ALERTS=alerts.csv streamlit run view/dashboard.py --server.address 0.0.0.0
#   → http://<pi-ip>:8501
```
Settings: `IDS_ALERTS` (path to the alerts file), `IDS_REFRESH` (seconds between
refreshes, default 3). If the dashboard runs on a different machine, copy `alerts.csv`
across (scp/NFS/Samba).

---

## 7. Quick check that it works

```bash
python3 controller/classify_pcap.py some_attack.pcap
```
Floods and Mirai should come back ~99% flagged and correctly labelled; benign traffic
should come back mostly `BenignTraffic`.

---

## Honest limits

- **Strong and validated:** SYN/UDP/TCP/PSH-ACK/RST-FIN/ICMP floods (on any port),
  Mirai, ARP spoofing, fragmentation.
- **Weak — don't rely on alone:** web attacks (SQLi/XSS/backdoor/etc.) and brute force
  — their signal is in the payload, which flow features can't see.
- **Benign on a new network:** the benign class may over-flag unfamiliar devices; it
  is network-specific.

See the full write-up in [`../report/`](../report/).
