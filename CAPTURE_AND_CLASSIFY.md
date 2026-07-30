# Simulate Attacks, Capture, and Classify

This guide shows how to test the model two ways:

1. **Live** — the model listens to the network and labels attacks the moment they happen.
2. **Pcap file** — you record traffic to a file first, then classify the file.

Everything here is for the network (IP) model. (Wi-Fi capturing lives in `Wifi_Model/`.)

---

## What you need

- **Two computers on the same network:**
  - **Victim/sensor** — the machine running the model (this repo). Example IP: `192.168.0.100`.
  - **Attacker** — a second machine that generates the attack. Needs `hping3` and `nmap`:
    ```bash
    sudo apt install -y hping3 nmap
    ```
- On the victim, capturing needs `tcpdump`:
  ```bash
  sudo apt install -y tcpdump
  ```
- **Important:** the model can only label an attack if the machine capturing actually
  receives the attack traffic. So **capture on the victim itself**, or on a switch
  **mirror/SPAN port** that copies the victim's traffic to your sensor. A normal switch
  port only shows this machine's own traffic and broadcasts, so an attack aimed at
  another device would be missed.

**Quick 30-second check** (run on the sensor while an attack is running):
```bash
sudo tcpdump -i eth0 "dst host 192.168.0.100" -c 20
```
If packets stream in, the sensor sees the attack. If nothing shows, fix the placement.

---

## Attack commands (one per class)

Replace `192.168.0.100` with your victim's IP. On the victim, start the capture first;
on the attacker, run the attack for about 20–30 seconds; then press `Ctrl+C` on both.

| Attack class | On the ATTACKER computer | On the VICTIM computer (capture) |
|---|---|---|
| `SYN_Flood` | `sudo hping3 --flood -S -p 53 192.168.0.100` | `sudo tcpdump -i eth0 "dst host 192.168.0.100" -w data/self_captured_pcaps/syn.pcap` |
| `UDP_Flood` | `sudo hping3 --flood --udp -p 53 -d 300 192.168.0.100` | `sudo tcpdump -i eth0 "dst host 192.168.0.100" -w data/self_captured_pcaps/udp.pcap` |
| `TCP_Flood` | `sudo hping3 --flood -A -p 80 192.168.0.100` | `sudo tcpdump -i eth0 "dst host 192.168.0.100" -w data/self_captured_pcaps/tcp.pcap` |
| `DDoS-PSHACK_Flood` | `sudo hping3 --flood -PA -p 80 192.168.0.100` | `sudo tcpdump -i eth0 "dst host 192.168.0.100" -w data/self_captured_pcaps/pshack.pcap` |
| `DDoS-RSTFINFlood` | `sudo hping3 --flood -RF -p 80 192.168.0.100` | `sudo tcpdump -i eth0 "dst host 192.168.0.100" -w data/self_captured_pcaps/rstfin.pcap` |
| `DDoS-ICMP_Flood` | `sudo hping3 --flood --icmp 192.168.0.100` | `sudo tcpdump -i eth0 "dst host 192.168.0.100" -w data/self_captured_pcaps/icmp.pcap` |
| `DDoS-Fragmentation` | `sudo hping3 --flood -A -f -d 400 -p 80 192.168.0.100` | `sudo tcpdump -i eth0 "dst host 192.168.0.100" -w data/self_captured_pcaps/frag.pcap` |
| `Recon-Scanning` | `sudo nmap -sS -Pn -T4 -p- 192.168.0.100` | `sudo tcpdump -i eth0 "dst host 192.168.0.100" -w data/self_captured_pcaps/scan.pcap` |

Notes:
- The port doesn't matter — the model is port-agnostic (a SYN flood on any port is still a SYN flood).
- For UDP, capture a mix of small and large packets (`-d 100`, `-d 500`) for a fuller test.
- Web attacks (SQLi, XSS, etc.) can't be faked with `hping3`/`nmap` — they need real
  payloads, and the model only reads flow statistics, so they aren't simulated here.

---

## Way 1 — Live detection (real-time)

The model listens on the interface, chops traffic into short windows, classifies each
one as it arrives, and writes any attack to `alerts.csv` immediately. This is how it
behaves on a real network.

**On the sensor/victim:**
```bash
# 1. start listening (Ctrl+C to stop). sudo is needed to capture.
sudo python3 controller/ids_runner.py --iface eth0 --alerts alerts.csv

# 2. (optional) open the live dashboard in another terminal:
IDS_ALERTS=alerts.csv streamlit run view/dashboard.py
#    → open http://localhost:8501   (or http://<sensor-ip>:8501 from another machine)
```

**On the attacker:** run any attack command from the table above.

**What you see:** as the attack traffic arrives, the runner classifies it right away and
prints lines like:
```
12:30:41 alerts: {'SYN_Flood': 30}
12:30:51 alerts: {'SYN_Flood': 30}
```
and the dashboard flips to an **under-attack** banner showing the attack type, a
live count, and a timeline. When the attack stops, new alerts stop.

---

## Way 2 — Capture a pcap file, then classify it

**Step 1 — record** (on the victim; start this first):
```bash
sudo tcpdump -i eth0 "dst host 192.168.0.100" -w data/self_captured_pcaps/myattack.pcap
```
**Step 2 — attack** from the attacker (table above) for ~20–30s, then `Ctrl+C` both.

**Step 3 — classify the file:**
```bash
# quick label (shows the top classes and their share):
python controller/classify_pcap.py data/self_captured_pcaps/myattack.pcap

# or run it through the full pipeline, which also writes alerts.csv:
python controller/ids_runner.py --replay data/self_captured_pcaps/myattack.pcap --alerts alerts.csv

# classify a whole folder of pcaps at once:
python controller/ids_runner.py --replay data/self_captured_pcaps/ --alerts alerts.csv
```
Expect the attack class on most windows (e.g. a SYN flood → `SYN_Flood ~99%`). If it
comes back mostly `BenignTraffic`, the capture didn't actually contain the attack —
recheck the placement (see the 30-second check above).

---

## Paths at a glance

| Thing | Path |
|---|---|
| Your captured pcaps | `data/self_captured_pcaps/` |
| Training pcaps (CICIoT2023) | `data/training_pcaps/` |
| Classify one pcap / a folder | `controller/classify_pcap.py`, `controller/ids_runner.py` |
| Live listener | `controller/ids_runner.py --iface eth0` |
| Dashboard | `view/dashboard.py` |
| Alerts file (read by the dashboard) | `alerts.csv` |

---

## (Optional) add a capture to training

To teach the model on one of your own captures, add a line to
`data/self_captured_pcaps/train_manifest.csv`:
```csv
file,label
myattack.pcap,SYN_Flood
```
then retrain (it re-balances per class automatically):
```bash
python model/training/train.py
```
