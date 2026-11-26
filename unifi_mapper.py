#!/usr/bin/env python3
"""
UniFi Network & VLAN Layer Mapper CLI + Built-in Live Web Server.
Integrates with the Ubiquiti UniFi OS Console API (via API Key or Local Admin Username/Password)
to discover all VLANs, switch port profiles, allowed/blocked VLANs per port, physical uplinks,
wireless SSIDs, and active clients, and generates an interactive multi-layer HTML visual map.
"""

from __future__ import annotations

import argparse
import csv
import hmac
import json
import logging
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
try:
    from http.server import ThreadingHTTPServer
except ImportError:  # pragma: no cover
    ThreadingHTTPServer = HTTPServer  # type: ignore[misc, assignment]
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from unifi_client import UniFiAuthError, UniFiClient, generate_demo_raw_data
from unifi_provisioner import (
    DEFAULT_SYNC_SECTIONS,
    StackProvisioner,
    build_raw_from_template,
    check_compatibility,
    export_config_template,
    generate_starter_template,
    print_compatibility_report,
    print_port_profiles_table,
    print_sync_report,
    print_vlans_table,
)
from topology_analyzer import TopologyAnalyzer
from html_renderer import render_html_map


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Map out a Ubiquiti UniFi network with per-port blocked VLAN analysis and interactive VLAN layers."
    )
    parser.add_argument(
        "--host",
        default=os.getenv("UNIFI_HOST", ""),
        help="UniFi OS Console URL or IP (e.g. https://192.168.1.1). Or set UNIFI_HOST.",
    )
    parser.add_argument(
        "--site",
        default=os.getenv("UNIFI_SITE", "default"),
        help="UniFi site name or description (default: 'default'). Or set UNIFI_SITE.",
    )
    parser.add_argument(
        "--api-key",
        default=os.getenv("UNIFI_API_KEY", ""),
        help="UniFi OS API Key (sent via X-API-KEY header). Or set UNIFI_API_KEY.",
    )
    parser.add_argument(
        "--username",
        default=os.getenv("UNIFI_USERNAME", ""),
        help="Local admin username (if not using an API key). Or set UNIFI_USERNAME.",
    )
    parser.add_argument(
        "--password",
        default=os.getenv("UNIFI_PASSWORD", ""),
        help="Local admin password (if not using an API key). Or set UNIFI_PASSWORD.",
    )
    parser.add_argument(
        "--verify-ssl",
        action="store_true",
        default=os.getenv("UNIFI_VERIFY_SSL", "false").lower() in ("1", "true", "yes"),
        help="Verify SSL certificates (disabled by default for self-signed UniFi certs).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Generate the interactive map using realistic built-in UniFi OS sample data (no live controller needed).",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start a local web server so the in-browser 'Login' and 'API Key' buttons can connect live to your UniFi OS Console.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("UNIFI_PORT", "8765")),
        help="Local web server port when using --serve (default: 8765).",
    )
    parser.add_argument(
        "--bind",
        default=os.getenv("UNIFI_BIND_HOST", "127.0.0.1"),
        help="Bind address for --serve (default: 127.0.0.1; use 0.0.0.0 in Docker).",
    )
    parser.add_argument(
        "--server-token",
        default=os.getenv("UNIFI_SERVER_TOKEN", ""),
        help="Optional bearer/header token required by /api/* endpoints when using --serve.",
    )
    parser.add_argument(
        "--from-json",
        metavar="FILE",
        help="Load raw UniFi controller dataset from a previously exported JSON file.",
    )
    parser.add_argument(
        "--export-raw",
        metavar="FILE",
        help="Save the raw UniFi API responses to a JSON file for offline inspection.",
    )
    parser.add_argument(
        "--export-topology",
        metavar="FILE",
        help="Save the analyzed topology & per-port VLAN permissions to a JSON file.",
    )
    parser.add_argument(
        "--target-host",
        default=os.getenv("UNIFI_TARGET_HOST", ""),
        help="Target UniFi OS Console URL/IP to provision from the source config.",
    )
    parser.add_argument(
        "--target-site",
        default=os.getenv("UNIFI_TARGET_SITE", "default"),
        help="Target UniFi site name or description (default: 'default').",
    )
    parser.add_argument(
        "--target-api-key",
        default=os.getenv("UNIFI_TARGET_API_KEY", ""),
        help="Target UniFi OS API Key (or set UNIFI_TARGET_API_KEY).",
    )
    parser.add_argument(
        "--target-username",
        default=os.getenv("UNIFI_TARGET_USERNAME", ""),
        help="Target local admin username (or set UNIFI_TARGET_USERNAME).",
    )
    parser.add_argument(
        "--target-password",
        default=os.getenv("UNIFI_TARGET_PASSWORD", ""),
        help="Target local admin password (or set UNIFI_TARGET_PASSWORD).",
    )
    parser.add_argument(
        "--target-verify-ssl",
        action="store_true",
        default=os.getenv("UNIFI_TARGET_VERIFY_SSL", "false").lower() in ("1", "true", "yes"),
        help="Verify SSL certificates on the target controller.",
    )
    parser.add_argument(
        "--target-json",
        metavar="FILE",
        help="Optional target raw UniFi JSON file for offline --dry-run simulation.",
    )
    parser.add_argument(
        "--device-map",
        metavar="FILE",
        help="Optional JSON file mapping source device MACs/names to target device MACs/names.",
    )
    parser.add_argument(
        "--sync-sections",
        default=",".join(DEFAULT_SYNC_SECTIONS),
        help=(
            "Comma-separated sections to sync to target "
            f"(default: {','.join(DEFAULT_SYNC_SECTIONS)})."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview stack provisioning changes without writing to the target controller.",
    )
    parser.add_argument(
        "--check-compatibility",
        action="store_true",
        help="Run a hardware & controller compatibility check between source and target without writing.",
    )
    parser.add_argument(
        "--export-sync-report",
        metavar="FILE",
        help="Save the stack provisioning SyncReport to a JSON file.",
    )
    parser.add_argument(
        "--list-vlans",
        action="store_true",
        help="Read and print existing VLANs / networks from the controller or JSON/demo source.",
    )
    parser.add_argument(
        "--list-port-profiles",
        action="store_true",
        help="Read and print existing switch port profiles from the controller or JSON/demo source.",
    )
    parser.add_argument(
        "--export-template",
        metavar="FILE",
        help="Export existing VLANs and port profiles into an editable preconfiguration JSON template.",
    )
    parser.add_argument(
        "--init-template",
        metavar="FILE",
        help="Generate a starter preconfiguration JSON template for VLANs and port profiles.",
    )
    parser.add_argument(
        "--apply-config",
        metavar="FILE",
        help="Apply a preconfiguration JSON template (VLANs & port profiles) to --target-host or --host.",
    )
    parser.add_argument(
        "--list-macs",
        action="store_true",
        help="Log and print all unique MAC addresses discovered across the network.",
    )
    parser.add_argument(
        "--export-macs",
        metavar="FILE",
        help="Save all discovered network MAC addresses to a .csv or .json log file.",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="unifi_network_map.html",
        help="Output path for the interactive HTML visual map (default: unifi_network_map.html).",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Automatically open the generated HTML map in your default web browser.",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose debug logging.",
    )
    return parser.parse_args()


def print_terminal_summary(topology: dict) -> None:
    meta = topology["metadata"]
    wan_cfg = topology.get("wan_config", {})
    isps = wan_cfg.get("isps", [])
    max_isps = wan_cfg.get("max_supported_isps", meta.get("max_supported_isps", 8))
    print("\n" + "=" * 78)
    print(f" UniFi Network & VLAN Layer Map Summary — Site: {meta['site']} ({meta['host']})")
    print("=" * 78)
    print(
        f" VLAN Layers: {meta['total_vlans']} | "
        f"Infra Devices: {meta['total_devices']} | "
        f"Active Clients: {meta['total_clients']} | "
        f"Unique MACs: {meta.get('total_macs', 0)} | "
        f"Links: {meta['total_links']} | "
        f"ISPs: {len(isps)}/{max_isps} Max"
    )
    print("-" * 78)
    print(f" {'VLAN':<8} {'Name':<28} {'Subnet':<18} {'Native':<8} {'Tagged':<8} {'Blocked':<8}")
    print("-" * 78)
    for vlan in topology["vlans"]:
        vid = vlan["vlan_id"]
        layer = topology["vlan_layers"].get(vid) or topology["vlan_layers"].get(str(vid), {})
        print(
            f" VLAN {vid:<3} {vlan['name'][:27]:<28} {vlan['subnet']:<18} "
            f"{layer.get('native_port_count', 0):<8} "
            f"{layer.get('tagged_port_count', 0):<8} "
            f"{layer.get('blocked_port_count', 0):<8}"
        )
    if isps:
        print("-" * 78)
        print(f" Multi-WAN Uplinks & Failover Policies ({len(isps)} / {max_isps} Max Supported ISPs):")
        for isp in isps:
            vlans_str = ",".join(f"V{v}" for v in isp.get("allowed_vlans", []))
            tiers_str = "+".join(isp.get("allowed_device_tiers", []))
            print(
                f"  - {isp['wan_id']:<5} {isp['name'][:28]:<29} "
                f"{isp.get('speed_down_mbps', 0)}/{isp.get('speed_up_mbps', 0)}M | "
                f"Allow: {vlans_str} ({tiers_str})"
            )
    tp_gear = topology.get("third_party_gear", [])
    if tp_gear:
        print("-" * 78)
        print(f" Detected Non-Ubiquiti Networking Gear ({len(tp_gear)}):")
        for g in tp_gear:
            print(
                f"  - {g['name'][:26]:<27} [{g['detection_method']}] "
                f"on {g.get('uplink_device_name', '?')} Port {g.get('uplink_port', '?')} "
                f"({g.get('vendor', '')})"
            )
    print("=" * 78 + "\n")


def _empty_raw_data() -> Dict[str, Any]:
    """Returns an empty UniFi raw dataset when starting without --demo or a live host."""
    return {
        "site": "default",
        "host": "Not Connected",
        "networks": [],
        "port_profiles": [],
        "devices": [],
        "clients": [],
        "wlans": [],
        "firewall_rules": [],
        "traffic_rules": [],
    }


MAX_HTTP_BODY_BYTES = 10 * 1024 * 1024  # 10 MB cap to prevent Content-Length DoS


def _validate_controller_url(url: str) -> str:
    """Validates that a controller URL uses http/https and has a hostname."""
    cleaned = url.strip()
    if not cleaned:
        return ""
    if "://" in cleaned and not cleaned.startswith(("http://", "https://")):
        raise ValueError("Invalid controller URL: only http:// and https:// schemes are allowed.")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Invalid controller URL: must use http:// or https:// with a valid host.")
    return cleaned.rstrip("/")


def run_live_server(
    html_path: Path,
    port: int,
    auto_open: bool,
    initial_raw_data: Dict[str, Any] | None = None,
    bind_host: str = "127.0.0.1",
    default_verify_ssl: bool = False,
    server_token: str = "",
) -> None:
    logger = logging.getLogger("unifi_mapper")
    if bind_host == "0.0.0.0" and not server_token:
        logger.warning(
            "Binding to 0.0.0.0 without --server-token / UNIFI_SERVER_TOKEN exposes /api/* to the network."
        )
    server_state: Dict[str, Any] = {
        "raw_data": initial_raw_data if initial_raw_data is not None else _empty_raw_data()
    }

    class MapRequestHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: Any) -> None:
            resp_bytes = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(resp_bytes)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(resp_bytes)

        def _is_authorized(self) -> bool:
            # 1. Optional shared token check
            if server_token:
                hdr_tok = self.headers.get("X-Server-Token", "")
                auth_hdr = self.headers.get("Authorization", "")
                if auth_hdr.startswith("Bearer "):
                    hdr_tok = auth_hdr[7:].strip()
                if not hmac.compare_digest(hdr_tok, server_token):
                    self._send_json(401, {"error": "Unauthorized: invalid or missing server token."})
                    return False
            # 2. Same-origin CSRF check when Origin header is present
            origin = self.headers.get("Origin")
            host_hdr = self.headers.get("Host", "")
            if origin and host_hdr:
                orig_host = urlparse(origin).netloc.lower()
                if orig_host and orig_host != host_hdr.lower():
                    self._send_json(403, {"error": "Forbidden: cross-origin request blocked."})
                    return False
            return True

        def _read_json_body(self) -> Dict[str, Any]:
            raw_len = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_len)
            except ValueError as exc:
                raise ValueError("Invalid Content-Length header.") from exc
            if length < 0 or length > MAX_HTTP_BODY_BYTES:
                raise ValueError(f"Request body too large or invalid (max {MAX_HTTP_BODY_BYTES} bytes).")
            body = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else ""
            data = json.loads(body) if body else {}
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object.")
            return data

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html", f"/{html_path.name}"):
                content = html_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(content)
            elif self.path == "/api/template":
                if not self._is_authorized():
                    return
                self._send_json(200, export_config_template(server_state["raw_data"]))
            elif self.path == "/api/starter-template":
                if not self._is_authorized():
                    return
                self._send_json(200, generate_starter_template())
            else:
                self.send_error(404, "Not Found")

        def do_POST(self) -> None:
            if not self._is_authorized():
                return
            if self.path == "/api/connect":
                try:
                    data = self._read_json_body()
                    host = _validate_controller_url(data.get("host", ""))
                    if not host:
                        raise ValueError("Controller host URL is required.")
                    site = data.get("site", "default").strip() or "default"
                    auth_type = data.get("auth_type", "login")
                    api_key = data.get("api_key", "").strip() if auth_type == "apikey" else None
                    username = data.get("username", "").strip() if auth_type == "login" else None
                    password = data.get("password", "") if auth_type == "login" else None

                    client = UniFiClient(
                        host=host,
                        site=site,
                        api_key=api_key,
                        username=username,
                        password=password,
                        verify_ssl=bool(data.get("verify_ssl", default_verify_ssl)),
                    )
                    client.authenticate()
                    raw_data = client.fetch_all()
                    server_state["raw_data"] = raw_data
                    topology = TopologyAnalyzer(raw_data).analyze()

                    # Also update the static HTML file on disk with the newly fetched topology
                    render_html_map(topology, str(html_path))

                    self._send_json(200, topology)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
            elif self.path == "/api/sync":
                try:
                    data = self._read_json_body()
                    target_host = _validate_controller_url(data.get("target_host", ""))
                    target_site = data.get("target_site", "default").strip() or "default"
                    auth_type = data.get("auth_type", "login")
                    api_key = data.get("api_key", "").strip() if auth_type == "apikey" else None
                    username = data.get("username", "").strip() if auth_type == "login" else None
                    password = data.get("password", "") if auth_type == "login" else None
                    dry_run = bool(data.get("dry_run", True))
                    sections_raw = data.get("sections")
                    sections = set(sections_raw) if isinstance(sections_raw, list) else None
                    device_map = data.get("device_map") if isinstance(data.get("device_map"), dict) else None
                    template = data.get("template")

                    target_client = None
                    target_raw = None
                    if target_host:
                        target_client = UniFiClient(
                            host=target_host,
                            site=target_site,
                            api_key=api_key,
                            username=username,
                            password=password,
                            verify_ssl=bool(data.get("verify_ssl", False)),
                        )
                        target_client.authenticate()
                        target_raw = target_client.fetch_all()
                    elif dry_run:
                        # Offline dry-run simulation against current in-memory stack data
                        target_raw = server_state["raw_data"]
                    else:
                        raise ValueError("Target UniFi OS Console URL is required for live provisioning.")

                    if isinstance(template, dict):
                        source_raw = build_raw_from_template(template, existing_raw=target_raw)
                        sections = {"networks", "port_profiles"}
                    else:
                        source_raw = data.get("source_raw") or server_state["raw_data"]

                    provisioner = StackProvisioner(
                        source_raw=source_raw,
                        target_client=target_client,
                        target_raw=target_raw,
                        device_map=device_map,
                        dry_run=dry_run,
                        include_sections=sections,
                    )
                    report = provisioner.sync()
                    self._send_json(200, report)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
            elif self.path == "/api/check-compatibility":
                try:
                    data = self._read_json_body()
                    target_host = _validate_controller_url(data.get("target_host", ""))
                    target_site = data.get("target_site", "default").strip() or "default"
                    auth_type = data.get("auth_type", "login")
                    api_key = data.get("api_key", "").strip() if auth_type == "apikey" else None
                    username = data.get("username", "").strip() if auth_type == "login" else None
                    password = data.get("password", "") if auth_type == "login" else None
                    device_map = data.get("device_map") if isinstance(data.get("device_map"), dict) else None
                    template = data.get("template")

                    if target_host:
                        target_client = UniFiClient(
                            host=target_host,
                            site=target_site,
                            api_key=api_key,
                            username=username,
                            password=password,
                            verify_ssl=bool(data.get("verify_ssl", False)),
                        )
                        target_client.authenticate()
                        target_raw = target_client.fetch_all()
                    else:
                        target_raw = server_state["raw_data"]

                    if isinstance(template, dict):
                        source_raw = build_raw_from_template(template, existing_raw=target_raw)
                    else:
                        source_raw = data.get("source_raw") or server_state["raw_data"]

                    compat = check_compatibility(source_raw, target_raw, device_map=device_map)
                    self._send_json(200, compat)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
            else:
                self.send_error(404, "Not Found")

        def log_message(self, fmt: str, *args: Any) -> None:
            logger.debug(fmt, *args)

    url = f"http://{bind_host}:{port}"
    server = ThreadingHTTPServer((bind_host, port), MapRequestHandler)
    logger.info("Live UniFi VLAN Map UI running at %s (Press Ctrl+C to stop)", url)
    if auto_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down server.")
        server.server_close()


def main() -> int:
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )
    logger = logging.getLogger("unifi_mapper")

    if args.init_template:
        tpl = generate_starter_template()
        Path(args.init_template).write_text(json.dumps(tpl, indent=2), encoding="utf-8")
        logger.info("Starter VLAN & port-profile template written to %s", args.init_template)
        return 0

    if args.apply_config:
        with open(args.apply_config, "r", encoding="utf-8") as f:
            template = json.load(f)

        tgt_host = args.target_host or args.host
        tgt_site = args.target_site if args.target_host else args.site
        tgt_api_key = args.target_api_key or ("" if args.target_host else args.api_key)
        tgt_user = args.target_username or ("" if args.target_host else args.username)
        tgt_pass = args.target_password or ("" if args.target_host else args.password)
        tgt_verify = args.target_verify_ssl if args.target_host else args.verify_ssl

        target_raw = None
        target_client = None

        if args.target_json:
            with open(args.target_json, "r", encoding="utf-8") as f:
                target_raw = json.load(f)
            if not args.dry_run and not tgt_host:
                logger.warning("--target-json without --host/--target-host implies --dry-run; enabling dry-run.")
                args.dry_run = True
        elif args.demo and not tgt_host:
            target_raw = generate_demo_raw_data()
            if not args.dry_run:
                logger.warning("--demo without --host/--target-host implies --dry-run; enabling dry-run.")
                args.dry_run = True

        if tgt_host:
            target_client = UniFiClient(
                host=tgt_host,
                site=tgt_site,
                api_key=tgt_api_key or None,
                username=tgt_user or None,
                password=tgt_pass or None,
                verify_ssl=tgt_verify,
            )
            try:
                target_client.authenticate()
                if target_raw is None:
                    target_raw = target_client.fetch_all()
            except UniFiAuthError as exc:
                logger.error("Authentication error: %s", exc)
                return 2
            except Exception as exc:
                logger.error("Failed to connect to UniFi OS Console: %s", exc)
                return 3

        if target_raw is None:
            logger.error(
                "No target specified for --apply-config. Pass --target-host / --host, "
                "or use --target-json / --demo with --dry-run."
            )
            return 1

        source_from_tpl = build_raw_from_template(template, existing_raw=target_raw)
        provisioner = StackProvisioner(
            source_raw=source_from_tpl,
            target_client=target_client,
            target_raw=target_raw,
            dry_run=args.dry_run,
            include_sections={"networks", "port_profiles"},
        )
        sync_report = provisioner.sync()
        print_sync_report(sync_report)
        if args.export_sync_report:
            Path(args.export_sync_report).write_text(
                json.dumps(sync_report, indent=2), encoding="utf-8"
            )
        return 4 if sync_report.get("errors") else 0

    if args.demo:
        logger.info("Generating realistic UniFi OS Console demo topology...")
        raw_data = generate_demo_raw_data()
    elif args.serve and not args.host and not args.from_json:
        logger.info("Starting with an empty topology (connect via Login / API Key or pass --demo to load sample data).")
        raw_data = _empty_raw_data()
    elif args.from_json:
        logger.info("Loading raw UniFi dataset from %s...", args.from_json)
        with open(args.from_json, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
    else:
        if not args.host:
            logger.error(
                "No UniFi host specified. Pass --host https://<unifi-ip> (or set UNIFI_HOST in .env), "
                "or run with --demo / --serve."
            )
            return 1

        client = UniFiClient(
            host=args.host,
            site=args.site,
            api_key=args.api_key or None,
            username=args.username or None,
            password=args.password or None,
            verify_ssl=args.verify_ssl,
        )
        try:
            client.authenticate()
            raw_data = client.fetch_all()
        except UniFiAuthError as exc:
            logger.error("Authentication error: %s", exc)
            return 2
        except Exception as exc:
            logger.error("Failed to fetch data from UniFi OS Console: %s", exc)
            return 3

    if args.export_raw:
        Path(args.export_raw).write_text(json.dumps(raw_data, indent=2), encoding="utf-8")
        logger.info("Saved raw API data to %s", args.export_raw)

    if args.list_vlans:
        print_vlans_table(raw_data)
    if args.list_port_profiles:
        print_port_profiles_table(raw_data)
    if args.export_template:
        tpl = export_config_template(raw_data)
        Path(args.export_template).write_text(json.dumps(tpl, indent=2), encoding="utf-8")
        logger.info("Exported VLAN & port-profile template to %s", args.export_template)

    if (args.list_vlans or args.list_port_profiles or args.export_template) and not (
        args.open or args.serve or args.target_host or args.target_json or args.export_topology
    ):
        return 0

    analyzer = TopologyAnalyzer(raw_data)
    topology = analyzer.analyze()

    if args.export_topology:
        Path(args.export_topology).write_text(json.dumps(topology, indent=2), encoding="utf-8")
        logger.info("Saved analyzed topology data to %s", args.export_topology)

    if args.list_macs:
        macs = topology.get("mac_inventory", [])
        print("\n" + "=" * 98)
        print(f" Network MAC Address Inventory ({len(macs)} Unique MACs) — Site: {topology['metadata']['site']}")
        print("=" * 98)
        print(f" {'MAC Address':<19} {'Category':<17} {'Name':<24} {'IP Address':<16} {'Status':<9} {'Uplink / SSID'}")
        print("-" * 98)
        for m in macs:
            print(
                f" {m['mac']:<19} {m['category']:<17} {str(m['name'])[:23]:<24} "
                f"{str(m.get('ip') or '-')[:15]:<16} {m['status']:<9} {str(m.get('uplink') or '-')[:22]}"
            )
        print("=" * 98 + "\n")

    if args.export_macs:
        macs = topology.get("mac_inventory", [])
        mac_out = Path(args.export_macs)
        if mac_out.suffix.lower() == ".csv":
            with mac_out.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=["mac", "category", "name", "ip", "vendor", "vlan_id", "vlan_name", "uplink", "status", "last_seen"],
                )
                writer.writeheader()
                writer.writerows(macs)
        else:
            mac_out.write_text(json.dumps(macs, indent=2), encoding="utf-8")
        logger.info("Logged %d unique MAC addresses to %s", len(macs), mac_out)

    output_path = Path(args.output).resolve()
    render_html_map(topology, str(output_path))
    print_terminal_summary(topology)
    logger.info("Interactive HTML VLAN map written to: %s", output_path)

    if args.target_host or args.target_json:
        device_map: Dict[str, str] = {}
        if args.device_map:
            with open(args.device_map, "r", encoding="utf-8") as f:
                device_map = json.load(f)

        sections = {s.strip() for s in args.sync_sections.split(",") if s.strip()}
        target_raw = None
        target_client = None

        if args.target_json:
            logger.info("Loading target UniFi dataset from %s...", args.target_json)
            with open(args.target_json, "r", encoding="utf-8") as f:
                target_raw = json.load(f)
            if not args.dry_run and not args.target_host:
                logger.warning("--target-json without --target-host implies --dry-run; enabling dry-run.")
                args.dry_run = True

        if args.target_host:
            target_client = UniFiClient(
                host=args.target_host,
                site=args.target_site,
                api_key=args.target_api_key or None,
                username=args.target_username or None,
                password=args.target_password or None,
                verify_ssl=args.target_verify_ssl,
            )
            try:
                target_client.authenticate()
            except UniFiAuthError as exc:
                logger.error("Target controller authentication error: %s", exc)
                return 2
            except Exception as exc:
                logger.error("Failed to connect to target UniFi OS Console: %s", exc)
                return 3

        if args.check_compatibility:
            if target_raw is None and target_client is not None:
                target_raw = target_client.fetch_all()
            compat = check_compatibility(raw_data, target_raw or _empty_raw_data(), device_map=device_map)
            print_compatibility_report(compat)
            if args.export_sync_report:
                Path(args.export_sync_report).write_text(
                    json.dumps(compat, indent=2), encoding="utf-8"
                )
            return 0 if compat.get("compatible", True) else 4

        provisioner = StackProvisioner(
            source_raw=raw_data,
            target_client=target_client,
            target_raw=target_raw,
            device_map=device_map,
            dry_run=args.dry_run,
            include_sections=sections,
        )
        sync_report = provisioner.sync()
        if sync_report.get("compatibility"):
            print_compatibility_report(sync_report["compatibility"])
        print_sync_report(sync_report)
        if args.export_sync_report:
            Path(args.export_sync_report).write_text(
                json.dumps(sync_report, indent=2), encoding="utf-8"
            )
            logger.info("Saved stack sync report to %s", args.export_sync_report)
        if sync_report.get("errors"):
            return 4

    if args.serve:
        run_live_server(
            output_path,
            args.port,
            args.open,
            initial_raw_data=raw_data,
            bind_host=args.bind,
            default_verify_ssl=args.verify_ssl,
            server_token=args.server_token,
        )
    elif args.open:
        webbrowser.open(f"file://{output_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
