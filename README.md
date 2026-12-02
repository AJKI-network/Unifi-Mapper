# UniFi Network & VLAN Layer Mapper

An interactive Python tool and local web application for mapping, documenting, pre-planning, and provisioning Ubiquiti UniFi networks. It connects to a UniFi OS Console (or standalone UniFi Network Server) via API Key or local admin credentials, analyzes VLANs, switch port profiles, per-port native/tagged/blocked VLAN permissions, physical uplinks, wireless SSIDs, active clients, and multi-WAN ISP policies, and renders a self-contained interactive HTML/SVG map.

---

## Features

- **Interactive Topology Map:** Draggable device, ISP, and client nodes with per-layer layout persistence, VLAN layer isolation, and WAN failover simulation.
- **Stacked VLAN Layers (3D Planes):** Visualizes each VLAN as an isolated plane showing participating devices and clients.
- **Port & Blocked VLAN Matrix:** Full per-port breakdown of native, tagged, and blocked VLANs across gateways, switches, and APs.
- **Pre-Planning Studio (IPAM & VLANs):** Design planned VLANs, IP addressing, hardware, and Multi-WAN ISP failover policies (starts with Primary ISP by default, with an **Edit** modal for speeds, IPs, medium, SLA thresholds, and metered status).
- **Config Export & Docs:** Spreadsheet-style review tables for Summary, VLANs, Devices, Port Matrix, WLANs, WAN ISPs, and Clients—with one-click export to **Excel Workbook (`.xls`)**, **Full/Section `.csv`**, **Copy for Sheets (TSV)**, and **Print / PDF**.
- **Export & Import VLANs:** Export current VLANs to JSON or import VLANs from a `.json` file (supports VLAN arrays, `{ "vlans": [...] }`, templates, or full planned blueprint JSONs).
- **Stack Cloning & Preconfiguration:** Clone networks, switch port profiles, WiFi SSIDs, firewall/traffic rules, and device `port_overrides` from one UniFi controller to another (with automatic `_id` remapping, `--device-map` support, and `--dry-run` previews)—available via both CLI and the **`Provision / Clone`** modal in the web UI.
- **Hardware & Controller Compatibility Checker:** Pre-flight checks when migrating between different UniFi controllers or hardware models (validates gateway/Cloud Key parity, per-device port counts, PoE support, SFP+ ports, v2 traffic rules, WLAN passphrases, and Multi-WAN capacity) via `--check-compatibility` or **`Check Compatibility`** in the **`Provision / Clone`** modal.
- **Approximate Network Capacity Calculator:** Interactive UniFi Console sizing calculator (`Capacity Calculator` tab) that estimates managed device load, client capacity & AP density, IDS/IPS throughput vs. WAN speed, UniFi Protect camera/NVR storage (TB), and PoE power budget (W), with one-click loading from the active map.
- **UniFi Design Center Studio (`Design Center` tab):**
  - **Floorplan & Coverage:** Upload a floorplan image, drag APs & cameras onto it, and visualize 2.4 / 5 / 6 GHz WiFi coverage rings and rotatable camera FOV cones.
  - **Rack Elevation Estimator:** Visual 19" rack layout (`1U`/`2U`) with total Rack Units (`U`) and recommended rack size.
  - **Bill of Materials (BOM) & Cable Schedule:** Summarizes device quantities, port usage, PoE draw vs. budget, and estimated cost (`BOM_Budget` sheet), plus a `Cable_Schedule` sheet in **Config Export & Docs**.
- **Passive Non-Ubiquiti Gear Detection:** Automatically detects third-party switches, routers, and APs via UniFi `lldp_table` neighbors, networking vendor OUIs (`Cisco`, `MikroTik`, `Netgear`, `Aruba`, `pfSense`, etc.), and multi-MAC switch ports (classifying **Virtual Switches / vSwitches** vs. **Unmanaged Switches**)—displayed in the terminal summary, Port & VLAN Inspector, Port Matrix, and `3rd_Party_Gear` spreadsheet export.
- **Network MAC Address Inventory & Logging:** Aggregates every unique MAC address across adopted UniFi devices, active clients (`stat/sta`), historical/known clients (`stat/alluser`), and 3rd-party gear—accessible via `--list-macs`, `--export-macs` (`.csv`/`.json`), and the `MAC_Address_Log` spreadsheet export.
- **Pre-Flight Network Audit & Conflict Checks:** Automatically detects overlapping VLAN CIDR subnets, duplicate IP conflicts, fixed IPs inside DHCP pool ranges, isolated VLANs missing firewall/traffic rules, and link bottlenecks (`Network_Audit` spreadsheet export).
- **Per-Port Link Speeds & AP AirLink Mesh:** Reads negotiated link speed (`10G`, `2.5G`, `1G`, `100M`, `Down`) and duplex for every UniFi port, and treats direct AP-to-AP uplinks as WiFi AirLink wireless mesh.
- **Collapsible Sidebars:** Both the **VLAN Layers** (left) and **Port & VLAN Inspector** (right) panels can be collapsed to side tabs to maximize canvas space.

---

## Project Structure

| File | Description |
| :--- | :--- |
| `unifi_mapper.py` | CLI entry point and built-in local HTTP server (`--serve`) with `/api/connect`, `/api/sync`, `/api/check-compatibility`, `/api/template`, and `/api/starter-template`. |
| `unifi_client.py` | UniFi OS / Network API client (auth via `X-API-KEY` or local admin + `X-CSRF-Token`), read/write endpoints, and `--demo` data generator. |
| `topology_analyzer.py` | Normalizes raw controller JSON into VLAN layers, per-port permissions, links, and Multi-WAN ISP policies. |
| `unifi_provisioner.py` | Ordered stack provisioner (`StackProvisioner`), ID remapper, device matcher, and VLAN/port-profile template utilities. |
| `html_renderer.py` | Generates the standalone interactive HTML/SVG/CSS/JS application. |
| `.env.example` | Sample environment variable configuration. |
| `requirements.txt` | Python dependencies (`requests`, `urllib3`, `python-dotenv`). |
| `Dockerfile` | Container image definition (`python:3.11-slim`, binds `0.0.0.0:8765`). |
| `docker-compose.yml` | Docker Compose service configuration for running the Web UI. |
| `.dockerignore` | Excludes local `.git`, `.env`, caches, and generated files from Docker builds. |

---

## Setup & Installation

You can run this tool either **directly with Python (no Docker required)** or **inside Docker**.

### Option A: Local Python Setup (Without Docker)

1. **Install Python dependencies:**
   ```bash
   python3 -m pip install -r requirements.txt
   ```
   *(Note: `unifi_client.py` uses Python's built-in `urllib.request` and `http.cookiejar`, so core functionality works even with minimal dependencies; `python-dotenv` is used for `.env` loading.)*

2. **Configure credentials (optional):**
   Copy `.env.example` to `.env` and fill in your controller details:
   ```bash
   cp .env.example .env
   ```
   ```env
   UNIFI_HOST=https://192.168.1.1
   UNIFI_SITE=default

   # Option 1: UniFi OS API Key
   UNIFI_API_KEY=

   # Option 2: Local Admin Credentials (recommended for write/provisioning operations)
   UNIFI_USERNAME=
   UNIFI_PASSWORD=

   UNIFI_VERIFY_SSL=false
   ```

3. **Run the Web UI locally:**
   ```bash
   python3 unifi_mapper.py --serve --open
   ```

### Option B: Docker Setup

1. **Build and run with Docker:**
   ```bash
   docker build -t unifi-mapper .
   docker run -d --name unifi-mapper -p 8765:8765 unifi-mapper
   ```
   *(Or pass `--env-file .env` if you configured a `.env` file.)*

2. **Or use Docker Compose:**
   ```bash
   docker compose up -d
   ```

3. **Open in your browser:** **http://127.0.0.1:8765**

   You can also pass any CLI flags directly to the container:
   ```bash
   docker run --rm unifi-mapper --demo --list-vlans --list-port-profiles
   ```

---

## Usage

### 1. Launch the Web UI (Live Server Mode)
Starts with an empty topology by default (no demo data loaded unless `--demo` is passed). Connect to a controller using **Login** or **API Key** in the top-right header:
```bash
python3 unifi_mapper.py --serve --open
```
To start on a custom port or pre-load demo data:
```bash
python3 unifi_mapper.py --serve --port 8765 --demo --open
```

### Docker
Run the web UI in a container (binds `0.0.0.0:8765` via `UNIFI_BIND_HOST=0.0.0.0`):

```bash
# Build and run with Docker
docker build -t unifi-mapper .
docker run -d --name unifi-mapper -p 8765:8765 unifi-mapper

# Or with Docker Compose
docker compose up -d
```

Then open **http://127.0.0.1:8765** in your browser. You can also pass any CLI flags directly to the container:
```bash
docker run --rm unifi-mapper --demo --list-vlans --list-port-profiles
```

### 2. Fetch & Map a Live Controller (CLI)
```bash
# Using Local Admin Credentials
python3 unifi_mapper.py --host https://192.168.1.1 --username admin --password 'YOUR_PASSWORD' --open

# Using an API Key
python3 unifi_mapper.py --host https://192.168.1.1 --api-key 'YOUR_API_KEY' --open
```

### 3. Read Existing VLANs & Switch Port Profiles
```bash
python3 unifi_mapper.py \
  --host https://192.168.1.1 --username admin --password 'YOUR_PASSWORD' \
  --list-vlans --list-port-profiles
```

### 4. Preconfigure & Apply VLANs and Port Profiles
Templates use human-friendly VLAN IDs or names (`native_vlan`, `tagged_vlans`, `excluded_vlans`) instead of controller-specific `_id`s:

```bash
# Export existing VLANs & port profiles into an editable template
python3 unifi_mapper.py \
  --host https://192.168.1.1 --username admin --password 'YOUR_PASSWORD' \
  --export-template stack_template.json

# Or generate a starter template from scratch
python3 unifi_mapper.py --init-template my_vlans_profiles.json

# Preview changes with --dry-run
python3 unifi_mapper.py \
  --apply-config my_vlans_profiles.json \
  --target-host https://192.168.50.1 --target-username admin --target-password 'TARGET_PASS' \
  --dry-run

# Apply live (omit --dry-run)
python3 unifi_mapper.py \
  --apply-config my_vlans_profiles.json \
  --target-host https://192.168.50.1 --target-username admin --target-password 'TARGET_PASS'
```

### 5. Check Compatibility & Clone One UniFi Stack to Another
Clones in dependency order: `networks` → `port_profiles` → `wlans` → `firewall_rules` → `traffic_rules` → `port_overrides` (and automatically runs a hardware/controller compatibility check).

```bash
# Run a pre-flight hardware & controller compatibility check without writing
python3 unifi_mapper.py \
  --from-json source_raw.json \
  --target-host https://192.168.50.1 --target-username admin --target-password 'TGT_PASS' \
  --device-map device_map.json \
  --check-compatibility

# Dry-run preview from live source to live target
python3 unifi_mapper.py \
  --host https://192.168.1.1 --username admin --password 'SRC_PASS' \
  --target-host https://192.168.50.1 --target-username admin --target-password 'TGT_PASS' \
  --dry-run

# Apply from an exported raw JSON with a device MAC/name mapping file
python3 unifi_mapper.py \
  --from-json source_raw.json \
  --target-host https://192.168.50.1 --target-username admin --target-password 'TGT_PASS' \
  --device-map device_map.json \
  --export-sync-report sync_report.json
```

Example `device_map.json`:
```json
{
  "UDM-Pro-Core": "Branch-UDM",
  "f4:92:bf:10:00:02": "aa:bb:cc:00:00:02"
}
```

### 6. Log All Network MAC Addresses & Export JSON/CSV
```bash
# Print all unique MAC addresses (active, historical, infra, 3rd-party) and export to CSV
python3 unifi_mapper.py \
  --host https://192.168.1.1 --username admin --password 'YOUR_PASSWORD' \
  --list-macs --export-macs mac_inventory.csv

# Export raw & analyzed topology JSON
python3 unifi_mapper.py \
  --host https://192.168.1.1 --username admin --password 'YOUR_PASSWORD' \
  --export-raw raw_dump.json \
  --export-topology analyzed_topology.json
```

---

## Security & Hardening Notes
- **Server Token for Network/Docker Exposure:** When running `--serve` on `0.0.0.0` (e.g. Docker), set `--server-token` (or `UNIFI_SERVER_TOKEN`) so `/api/*` endpoints require `X-Server-Token` or `Authorization: Bearer <token>`.
- **Browser CSRF & XSS Protections:** `--serve` enforces same-origin `Origin`/`Host` validation, bounds `Content-Length` to 10 MB, validates `http://`/`https://` controller URLs, and escapes embedded JSON/HTML strings.
- **TLS Verification:** Pass `--verify-ssl` when connecting to controllers with trusted certificates.

---

## Controller Compatibility & Notes

- **UniFi Consoles & Controllers:** Works with UniFi OS Consoles (UDM, UDM-Pro, UDM-SE, UDM-Pro-Max, UCG-Ultra, UCG-Max, UDW, UniFi Express, Cloud Key Gen2+) and standalone/legacy UniFi Network Servers.
- **Cross-Model Cloning:** Logical configs (VLANs, port profiles, SSIDs, firewall/traffic rules) transfer across different UniFi gateway/controller models. For `port_overrides`, only map devices with compatible physical port layouts (e.g., avoid cloning a 10-port UDM-Pro's `port_overrides` onto a 4-port UCG or a Cloud Key without a matching gateway).
- **Write Permissions:** For provisioning (`--apply-config` or cloning), local admin username/password login (which uses session cookies + `X-CSRF-Token`) is recommended, as some UniFi OS API keys are read-only depending on firmware version.
- **WiFi Passphrases:** UniFi controllers may redact `x_passphrase` on read; if creating new non-open SSIDs on a target controller, verify or supply passphrases as needed.
