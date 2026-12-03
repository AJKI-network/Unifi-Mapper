"""
UniFi Network & VLAN Topology Analyzer.
Resolves every VLAN, switch port profile, per-port native/tagged/blocked VLAN state,
inter-device physical uplinks, and active wired/wireless clients.
"""

from __future__ import annotations

import ipaddress
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from unifi_provisioner import _infer_device_capabilities


VLAN_COLOR_PALETTE = [
    "#3b82f6",  # Blue (Default / Mgmt)
    "#10b981",  # Emerald (Corporate)
    "#8b5cf6",  # Violet (Servers)
    "#f59e0b",  # Amber (IoT)
    "#ef4444",  # Red (Security / Cameras)
    "#06b6d4",  # Cyan (Guest)
    "#ec4899",  # Pink
    "#84cc16",  # Lime
    "#f97316",  # Orange
    "#14b8a6",  # Teal
]


class TopologyAnalyzer:
    """
    Processes raw UniFi controller JSON datasets into a rich, structured graph
    with per-port VLAN permissions (native, tagged, blocked) and per-VLAN layer trees.
    """

    def __init__(self, raw_data: Dict[str, Any]) -> None:
        self.raw = raw_data
        self.networks_by_id: Dict[str, Dict[str, Any]] = {}
        self.networks_by_vlan: Dict[int, Dict[str, Any]] = {}
        self.port_profiles_by_id: Dict[str, Dict[str, Any]] = {}
        self.devices_by_mac: Dict[str, Dict[str, Any]] = {}
        self.wlans: List[Dict[str, Any]] = []

    def analyze(self) -> Dict[str, Any]:
        """Runs full analysis and returns the normalized topology dictionary."""
        self._index_networks()
        self._index_port_profiles()
        self._index_wlans()

        all_vlan_ids = sorted(self.networks_by_vlan.keys())
        devices_normalized = self._process_devices(all_vlan_ids)
        clients_normalized = self._process_clients(devices_normalized)
        links = self._build_links(devices_normalized, clients_normalized, all_vlan_ids)
        vlan_layers = self._build_vlan_layers(devices_normalized, clients_normalized, links)
        wan_config = self._process_wan_config(devices_normalized, all_vlan_ids)
        third_party_gear = self._detect_third_party_gear(devices_normalized, clients_normalized)
        mac_inventory = self._build_mac_inventory(devices_normalized, clients_normalized, third_party_gear)
        network_audit = self._build_network_audit(devices_normalized, clients_normalized, links)

        return {
            "metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "host": self.raw.get("host", "Unknown"),
                "site": self.raw.get("site", "default"),
                "total_vlans": len(self.networks_by_vlan),
                "total_devices": len(devices_normalized),
                "total_clients": len(clients_normalized),
                "total_links": len(links),
                "total_third_party": len(third_party_gear),
                "total_macs": len(mac_inventory),
                "audit_issues": len(network_audit),
                "max_supported_isps": wan_config["max_supported_isps"],
                "configured_isps": len(wan_config["isps"]),
            },
            "vlans": list(self.networks_by_vlan.values()),
            "port_profiles": list(self.port_profiles_by_id.values()),
            "wlans": self.wlans,
            "devices": devices_normalized,
            "clients": clients_normalized,
            "links": links,
            "vlan_layers": vlan_layers,
            "traffic_rules": self.raw.get("traffic_rules", []),
            "wan_config": wan_config,
            "third_party_gear": third_party_gear,
            "mac_inventory": mac_inventory,
            "network_audit": network_audit,
        }

    def _index_networks(self) -> None:
        raw_nets = self.raw.get("networks", [])
        # Sort by VLAN ID so colors are deterministic
        def _extract_vlan(net: Dict[str, Any]) -> int:
            if net.get("vlan_enabled") and net.get("vlan") is not None:
                try:
                    return int(net["vlan"])
                except (ValueError, TypeError):
                    pass
            if net.get("vlan") is not None:
                try:
                    return int(net["vlan"])
                except (ValueError, TypeError):
                    pass
            return 1

        sorted_nets = sorted(raw_nets, key=_extract_vlan)
        for idx, net in enumerate(sorted_nets):
            purpose = net.get("purpose", "corporate")
            if purpose in ("wan", "remote-user-vpn", "site-vpn"):
                continue

            net_id = net.get("_id") or f"net_{idx}"
            vlan_id = _extract_vlan(net)
            # Avoid overwriting VLAN 1 if multiple networks lack a tag
            if vlan_id in self.networks_by_vlan and net_id != self.networks_by_vlan[vlan_id]["id"]:
                # Assign synthetic or skip duplicate untagged
                continue

            color = VLAN_COLOR_PALETTE[idx % len(VLAN_COLOR_PALETTE)]
            normalized = {
                "id": net_id,
                "vlan_id": vlan_id,
                "name": net.get("name", f"VLAN {vlan_id}"),
                "purpose": purpose,
                "subnet": net.get("ip_subnet", "N/A"),
                "dhcp_enabled": bool(net.get("dhcpd_enabled", False)),
                "dhcp_range": (
                    f"{net.get('dhcpd_start', '')} - {net.get('dhcpd_stop', '')}"
                    if net.get("dhcpd_enabled") and net.get("dhcpd_start")
                    else "Disabled"
                ),
                "domain_name": net.get("domain_name", ""),
                "isolated": bool(
                    net.get("network_isolation_enabled")
                    or net.get("purpose") == "guest"
                ),
                "igmp_snooping": bool(net.get("igmp_snooping", False)),
                "color": color,
            }
            self.networks_by_id[net_id] = normalized
            self.networks_by_vlan[vlan_id] = normalized

        # Ensure Default VLAN 1 always exists
        if 1 not in self.networks_by_vlan:
            default_net = {
                "id": "net_default_1",
                "vlan_id": 1,
                "name": "Default (Untagged)",
                "purpose": "corporate",
                "subnet": "192.168.1.1/24",
                "dhcp_enabled": True,
                "dhcp_range": "Auto",
                "domain_name": "local",
                "isolated": False,
                "igmp_snooping": False,
                "color": VLAN_COLOR_PALETTE[0],
            }
            self.networks_by_id["net_default_1"] = default_net
            self.networks_by_vlan[1] = default_net

    def _index_port_profiles(self) -> None:
        for prof in self.raw.get("port_profiles", []):
            prof_id = prof.get("_id")
            if not prof_id:
                continue
            self.port_profiles_by_id[prof_id] = {
                "id": prof_id,
                "name": prof.get("name", "Custom Profile"),
                "forward": prof.get("forward", "all"),
                "native_networkconf_id": prof.get("native_networkconf_id"),
                "voice_networkconf_id": prof.get("voice_networkconf_id"),
                "tagged_vlan_mgmt": prof.get("tagged_vlan_mgmt"),
                "tagged_networkconf_ids": prof.get("tagged_networkconf_ids", []),
                "excluded_networkconf_ids": prof.get("excluded_networkconf_ids", []),
                "poe_mode": prof.get("poe_mode"),
                "op_mode": prof.get("op_mode", "switch"),
            }

    def _index_wlans(self) -> None:
        for wlan in self.raw.get("wlans", []):
            net_id = wlan.get("networkconf_id")
            net_obj = self.networks_by_id.get(net_id, {})
            vlan_id = net_obj.get("vlan_id", int(wlan.get("vlan", 1)) if wlan.get("vlan") else 1)
            self.wlans.append({
                "id": wlan.get("_id", wlan.get("name", "wlan")),
                "name": wlan.get("name", "SSID"),
                "enabled": bool(wlan.get("enabled", True)),
                "vlan_id": vlan_id,
                "vlan_name": net_obj.get("name", f"VLAN {vlan_id}"),
                "security": wlan.get("security", "wpapsk"),
                "is_guest": bool(wlan.get("is_guest", False) or wlan.get("l2_isolation", False)),
            })

    def _resolve_port_vlans(
        self,
        port: Dict[str, Any],
        port_overrides: Dict[int, Dict[str, Any]],
        all_vlan_ids: List[int],
    ) -> Dict[str, Any]:
        """
        Determines for a single switch/gateway/AP port:
        - mode: 'trunk_all', 'trunk_custom', 'access', 'disabled', or 'wan'
        - native_vlan: int | None
        - tagged_vlans: List[int]
        - allowed_vlans: List[int]
        - blocked_vlans: List[int]
        - block_reasons: Dict[int, str] explaining WHY each blocked VLAN is blocked
        """
        port_idx = port.get("port_idx")
        override = port_overrides.get(port_idx, {}) if port_idx is not None else {}

        # Merge port_table entry with any explicit port_overrides entry
        merged = {**port, **override}

        enabled = merged.get("enable", True)
        if merged.get("op_mode") == "disable" or enabled is False:
            return {
                "mode": "disabled",
                "profile_name": "Disabled",
                "native_vlan": None,
                "tagged_vlans": [],
                "allowed_vlans": [],
                "blocked_vlans": list(all_vlan_ids),
                "block_reasons": {
                    v: "Port is administratively disabled" for v in all_vlan_ids
                },
            }

        # Check if this is a WAN / internet uplink port on a gateway
        if merged.get("is_uplink") and merged.get("port_idx") in (8, 9, 10) and "WAN" in merged.get("name", "").upper():
            return {
                "mode": "wan",
                "profile_name": "WAN Uplink",
                "native_vlan": None,
                "tagged_vlans": [],
                "allowed_vlans": [],
                "blocked_vlans": [],
                "block_reasons": {},
            }

        prof_id = merged.get("portconf_id")
        profile = self.port_profiles_by_id.get(prof_id, {}) if prof_id else {}
        profile_name = profile.get("name", "Port Override / Default")

        # 1. Resolve Native (Untagged / PVID) Network ID
        native_net_id = (
            merged.get("native_networkconf_id")
            or profile.get("native_networkconf_id")
        )
        if native_net_id and native_net_id in self.networks_by_id:
            native_vlan: Optional[int] = self.networks_by_id[native_net_id]["vlan_id"]
        else:
            # Default to VLAN 1 unless explicitly set to None
            native_vlan = 1 if 1 in all_vlan_ids else (all_vlan_ids[0] if all_vlan_ids else None)

        # 2. Resolve Tagged & Blocked VLANs across UniFi 7.x, 8.x, and 9.x schemas
        tagged_mgmt = (
            merged.get("tagged_vlan_mgmt")
            or profile.get("tagged_vlan_mgmt")
        )
        forward_mode = (
            merged.get("forward")
            or profile.get("forward")
        )
        excluded_net_ids = (
            merged.get("excluded_networkconf_ids")
            if "excluded_networkconf_ids" in merged
            else profile.get("excluded_networkconf_ids", [])
        ) or []
        tagged_net_ids = (
            merged.get("tagged_networkconf_ids")
            if "tagged_networkconf_ids" in merged
            else profile.get("tagged_networkconf_ids", [])
        ) or []
        voice_net_id = (
            merged.get("voice_networkconf_id")
            or profile.get("voice_networkconf_id")
        )

        excluded_vlans: Set[int] = {
            self.networks_by_id[nid]["vlan_id"]
            for nid in excluded_net_ids
            if nid in self.networks_by_id
        }
        explicit_tagged_vlans: Set[int] = {
            self.networks_by_id[nid]["vlan_id"]
            for nid in tagged_net_ids
            if nid in self.networks_by_id
        }
        if voice_net_id and voice_net_id in self.networks_by_id:
            explicit_tagged_vlans.add(self.networks_by_id[voice_net_id]["vlan_id"])

        tagged_vlans: List[int] = []
        blocked_vlans: List[int] = []
        block_reasons: Dict[int, str] = {}
        mode = "trunk_all"

        if tagged_mgmt == "block_all" or forward_mode == "native":
            mode = "access"
            tagged_vlans = sorted(explicit_tagged_vlans - ({native_vlan} if native_vlan else set()))
            for v in all_vlan_ids:
                if v != native_vlan and v not in tagged_vlans:
                    blocked_vlans.append(v)
                    block_reasons[v] = (
                        f"Blocked by Access Port configuration ('Block All Tagged VLANs' / '{profile_name}')"
                    )
        elif tagged_mgmt == "custom" or forward_mode == "customize" or excluded_vlans or explicit_tagged_vlans:
            mode = "trunk_custom"
            if explicit_tagged_vlans and not excluded_vlans:
                # Whitelist style (legacy portconf tagged_networkconf_ids)
                for v in all_vlan_ids:
                    if v == native_vlan:
                        continue
                    if v in explicit_tagged_vlans:
                        tagged_vlans.append(v)
                    else:
                        blocked_vlans.append(v)
                        block_reasons[v] = (
                            f"Not in allowed tagged VLAN list on profile '{profile_name}'"
                        )
            else:
                # UniFi Network 8.x/9.x exclusion list style (excluded_networkconf_ids)
                for v in all_vlan_ids:
                    if v == native_vlan:
                        continue
                    if v in excluded_vlans:
                        blocked_vlans.append(v)
                        block_reasons[v] = (
                            f"Explicitly restricted/excluded on port or profile '{profile_name}'"
                        )
                    else:
                        tagged_vlans.append(v)
        else:
            # Default 'auto' / 'all' trunk
            mode = "trunk_all"
            tagged_vlans = [v for v in all_vlan_ids if v != native_vlan]

        allowed_vlans = sorted(
            ([native_vlan] if native_vlan is not None else []) + tagged_vlans
        )

        return {
            "mode": mode,
            "profile_name": profile_name,
            "native_vlan": native_vlan,
            "tagged_vlans": sorted(tagged_vlans),
            "allowed_vlans": allowed_vlans,
            "blocked_vlans": sorted(blocked_vlans),
            "block_reasons": block_reasons,
        }

    def _process_devices(self, all_vlan_ids: List[int]) -> List[Dict[str, Any]]:
        devices_out: List[Dict[str, Any]] = []
        for dev in self.raw.get("devices", []):
            mac = (dev.get("mac") or "").lower()
            dev_type = dev.get("type", "usw")
            role = "switch"
            if dev_type in ("udm", "ugw", "uxg"):
                role = "gateway"
            elif dev_type in ("uap",):
                role = "ap"

            overrides_map: Dict[int, Dict[str, Any]] = {}
            for ov in dev.get("port_overrides", []):
                pidx = ov.get("port_idx")
                if pidx is not None:
                    overrides_map[int(pidx)] = ov

            ports_out: List[Dict[str, Any]] = []
            device_allowed_vlans: Set[int] = set()
            device_blocked_vlans: Set[int] = set()

            for p in dev.get("port_table", []):
                pidx = p.get("port_idx")
                if pidx is None:
                    continue
                vlan_info = self._resolve_port_vlans(p, overrides_map, all_vlan_ids)
                device_allowed_vlans.update(vlan_info["allowed_vlans"])
                device_blocked_vlans.update(vlan_info["blocked_vlans"])

                speed_mbps = int(float(p.get("speed") or 0))
                max_speed_mbps = int(float(p.get("max_speed") or (10000 if p.get("is_sfp") or "SFP" in (p.get("name") or "").upper() else max(speed_mbps, 1000))))
                is_up = bool(p.get("up", False))
                if not is_up:
                    speed_label = "Down"
                elif speed_mbps >= 1000:
                    g = speed_mbps / 1000.0
                    speed_label = f"{int(g)}G" if g == int(g) else f"{g:.1f}G"
                elif speed_mbps > 0:
                    speed_label = f"{speed_mbps}M"
                else:
                    speed_label = "Up"
                raw_media = p.get("media") or ""
                if not raw_media or raw_media in ("GE", "FE", "SFP+", "2.5GE", "10GE"):
                    if p.get("is_sfp") or "SFP" in (p.get("name") or "").upper() or speed_mbps >= 10000:
                        raw_media = "SFP+ DAC / Fiber (10G)"
                    elif speed_mbps >= 2500:
                        raw_media = "Cat6A RJ45 (2.5GBASE-T)"
                    elif speed_mbps == 100:
                        raw_media = "Cat5e RJ45 (100BASE-TX)"
                    else:
                        raw_media = "Cat6 PoE+ RJ45 (1000BASE-T)" if p.get("poe_enable") else "Cat6 RJ45 Copper (1000BASE-T)"

                # Derive live throughput in Mbps from UniFi rx_bytes-r / tx_bytes-r or explicit throughput_mbps
                tp_mbps = p.get("throughput_mbps")
                if tp_mbps is None:
                    rx_r = float(p.get("rx_bytes-r", 0) or 0)
                    tx_r = float(p.get("tx_bytes-r", 0) or 0)
                    tp_mbps = round(((rx_r + tx_r) * 8.0) / 1_000_000.0, 1) if (rx_r or tx_r) else 0

                ports_out.append({
                    "port_idx": int(pidx),
                    "name": p.get("name") or f"Port {pidx}",
                    "enabled": bool(p.get("enable", True)),
                    "up": is_up,
                    "speed": speed_mbps,
                    "max_speed": max_speed_mbps,
                    "speed_label": speed_label,
                    "full_duplex": bool(p.get("full_duplex", True)),
                    "media": raw_media,
                    "throughput_mbps": tp_mbps,
                    "poe_enable": bool(p.get("poe_enable", False)),
                    "poe_power": float(p.get("poe_power", 0.0)) if p.get("poe_power") else 0.0,
                    "stp_state": p.get("stp_state", "forwarding"),
                    "mode": vlan_info["mode"],
                    "profile_name": vlan_info["profile_name"],
                    "native_vlan": vlan_info["native_vlan"],
                    "tagged_vlans": vlan_info["tagged_vlans"],
                    "allowed_vlans": vlan_info["allowed_vlans"],
                    "blocked_vlans": vlan_info["blocked_vlans"],
                    "block_reasons": vlan_info["block_reasons"],
                    "connected_items": [],
                })

            # Also inspect AP VAPs (wireless SSIDs broadcasted by this AP)
            vaps_out: List[Dict[str, Any]] = []
            for vap in dev.get("vap_table", []):
                essid = vap.get("essid")
                vlan_id = int(vap.get("vlan", 1)) if vap.get("vlan") else 1
                # Cross-reference with wlans if vlan wasn't on vap entry
                for w in self.wlans:
                    if w["name"] == essid:
                        vlan_id = w["vlan_id"]
                        break
                device_allowed_vlans.add(vlan_id)
                vaps_out.append({
                    "essid": essid,
                    "vlan_id": vlan_id,
                    "num_sta": vap.get("num_sta", 0),
                    "radio": vap.get("radio", ""),
                })

            hw_caps = _infer_device_capabilities(dev)
            norm_dev = {
                "id": dev.get("_id", mac),
                "mac": mac,
                "name": dev.get("name") or dev.get("model") or mac,
                "model": dev.get("model", "UniFi"),
                "type": dev_type,
                "hardware_limits": hw_caps,
                "role": role,
                "ip": dev.get("ip", "N/A"),
                "version": dev.get("version", ""),
                "online": dev.get("state", 1) == 1,
                "uplink": dev.get("uplink", {}),
                "ports": sorted(ports_out, key=lambda x: x["port_idx"]),
                "vaps": vaps_out,
                "active_vlans": sorted(device_allowed_vlans),
                "ports_with_blocks": sum(1 for pt in ports_out if pt["blocked_vlans"]),
                "failover_tier": dev.get("failover_tier", "critical"),
            }
            self.devices_by_mac[mac] = norm_dev
            devices_out.append(norm_dev)

        return devices_out

    def _process_clients(self, devices: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        clients_out: List[Dict[str, Any]] = []
        dev_port_lookup: Dict[Tuple[str, int], Dict[str, Any]] = {}
        for d in devices:
            for p in d["ports"]:
                dev_port_lookup[(d["mac"], p["port_idx"])] = p

        for idx, cl in enumerate(self.raw.get("clients", [])):
            mac = (cl.get("mac") or f"client_{idx}").lower()
            is_wired = bool(cl.get("is_wired", True))
            vlan_id = cl.get("vlan")
            if vlan_id is not None:
                try:
                    vlan_id = int(vlan_id)
                except (ValueError, TypeError):
                    vlan_id = 1
            else:
                # Infer from connected switch port native VLAN or network name
                sw_mac = (cl.get("sw_mac") or "").lower()
                sw_port = cl.get("sw_port")
                port_obj = dev_port_lookup.get((sw_mac, int(sw_port))) if sw_port else None
                vlan_id = (port_obj.get("native_vlan") if port_obj else 1) or 1

            net_info = self.networks_by_vlan.get(vlan_id, {})
            parent_mac = (
                (cl.get("sw_mac") if is_wired else cl.get("ap_mac"))
                or cl.get("sw_mac")
                or ""
            ).lower()
            parent_port = int(cl["sw_port"]) if is_wired and cl.get("sw_port") is not None else None

            client_name = (
                cl.get("name")
                or cl.get("hostname")
                or cl.get("ip")
                or mac
            )

            p_obj = dev_port_lookup.get((parent_mac, parent_port)) if is_wired and parent_mac and parent_port is not None else None
            if p_obj is not None and not cl.get("vm_host_mac"):
                p_obj["connected_items"].append({
                    "type": "client",
                    "name": client_name,
                    "ip": cl.get("ip", "N/A"),
                    "vlan_id": vlan_id,
                })

            cl_speed = cl.get("speed")
            if cl_speed is None:
                if cl.get("vm_host_mac"):
                    cl_speed = 10000
                elif not is_wired:
                    tx_r = int(cl.get("tx_rate", 0) or 0)
                    cl_speed = int(tx_r / 1000) if tx_r > 5000 else (tx_r or 866)
                elif p_obj is not None:
                    cl_speed = p_obj.get("speed", 1000)
                else:
                    cl_speed = 1000

            cl_medium = cl.get("medium") or ""
            if not cl_medium:
                if cl.get("vm_host_mac"):
                    cl_medium = "VirtIO vSwitch Bridge (vmbr0)"
                elif not is_wired:
                    ch = int(cl.get("channel", 0) or 0)
                    cl_medium = (
                        "WiFi 6E 6GHz (160MHz OFDMA)"
                        if ch > 140 and cl_speed >= 1500
                        else ("WiFi 6 5GHz (80MHz MIMO)" if ch >= 36 else "WiFi 4 2.4GHz (20MHz IoT)")
                    )
                elif p_obj is not None:
                    cl_medium = p_obj.get("media", "Cat6 RJ45 Copper (1000BASE-T)")
                else:
                    cl_medium = "Cat6 RJ45 Copper (1000BASE-T)"

            cl_tp = cl.get("throughput_mbps")
            if cl_tp is None:
                rx_r = float(cl.get("rx_bytes-r", 0) or 0)
                tx_r = float(cl.get("tx_bytes-r", 0) or 0)
                cl_tp = round(((rx_r + tx_r) * 8.0) / 1_000_000.0, 1) if (rx_r or tx_r) else (p_obj.get("throughput_mbps", 25) if p_obj else 25)

            failover_tier = cl.get("failover_tier")
            if not failover_tier:
                n_type = cl.get("node_type", "endpoint")
                if (
                    n_type in ("hypervisor", "k8s_control_plane")
                    or vlan_id == 1
                    or "dns" in client_name.lower()
                    or "synology" in client_name.lower()
                    or "exec" in client_name.lower()
                    or "threadripper" in client_name.lower()
                ):
                    failover_tier = "critical"
                elif vlan_id in (40, 99) or "camera" in client_name.lower() or "hue" in client_name.lower() or "visitor" in client_name.lower():
                    failover_tier = "restricted"
                else:
                    failover_tier = "standard"

            clients_out.append({
                "id": f"client_{mac}",
                "mac": mac,
                "name": client_name,
                "hostname": cl.get("hostname", ""),
                "ip": cl.get("ip", "N/A"),
                "vlan_id": vlan_id,
                "vlan_name": net_info.get("name", f"VLAN {vlan_id}"),
                "vlan_color": net_info.get("color", "#64748b"),
                "is_wired": is_wired,
                "parent_mac": parent_mac,
                "parent_port": parent_port,
                "essid": cl.get("essid", ""),
                "signal": cl.get("signal"),
                "speed": int(cl_speed or 1000),
                "medium": cl_medium,
                "throughput_mbps": float(cl_tp or 0),
                "failover_tier": failover_tier,
                "node_type": cl.get("node_type", "endpoint"),
                "hypervisor": cl.get("hypervisor", ""),
                "vswitch": cl.get("vswitch", ""),
                "cpu_cores": cl.get("cpu_cores"),
                "ram_gb": cl.get("ram_gb"),
                "vm_host_mac": (cl.get("vm_host_mac") or "").lower(),
                "vcpu": cl.get("vcpu"),
                "vram_gb": cl.get("vram_gb"),
                "vm_os": cl.get("vm_os", ""),
                "k8s_cluster": cl.get("k8s_cluster", ""),
                "k8s_role": cl.get("k8s_role", ""),
                "k8s_cni": cl.get("k8s_cni", ""),
                "k8s_pod_cidr": cl.get("k8s_pod_cidr", ""),
                "k8s_svc_cidr": cl.get("k8s_svc_cidr", ""),
                "k8s_vip": cl.get("k8s_vip", ""),
            })

        return clients_out

    def _process_wan_config(
        self,
        devices: List[Dict[str, Any]],
        all_vlan_ids: List[int],
    ) -> Dict[str, Any]:
        """
        Normalizes Multi-WAN / ISP configuration, including Max Supported ISPs (up to 8 WANs),
        failover policies, SLA thresholds, and per-VLAN / per-device failover Internet access rules.
        """
        raw_wan = self.raw.get("wan_config") or {}
        gw_dev = next((d for d in devices if d["role"] == "gateway"), devices[0] if devices else None)
        gw_mac = raw_wan.get("gateway_mac") or (gw_dev["mac"] if gw_dev else "")
        gw_name = raw_wan.get("gateway_name") or (gw_dev["name"] if gw_dev else "UniFi Gateway")
        max_supported = int(raw_wan.get("max_supported_isps") or 8)

        isps = raw_wan.get("isps")
        if not isps:
            isps = [
                {
                    "id": "isp_wan1",
                    "wan_slot": "WAN1",
                    "name": "Primary Fiber ISP",
                    "provider": "Tier-1 Fiber Carrier",
                    "role": "primary",
                    "policy_mode": "Primary Active (All VLANs & Devices)",
                    "gateway_port": 9,
                    "speed_down_mbps": 2500,
                    "speed_up_mbps": 2500,
                    "medium": "Single-Mode Fiber ONT → 2.5G WAN1",
                    "public_ip": "99.142.88.14",
                    "latency_ms": 4,
                    "loss_threshold_pct": 5,
                    "metered": False,
                    "status": "active",
                    "allowed_vlans": list(all_vlan_ids),
                    "allowed_device_tiers": ["critical", "standard", "restricted"],
                },
            ]

        norm_isps: List[Dict[str, Any]] = []
        for idx, isp in enumerate(isps):
            wan_id = isp.get("wan_id") or isp.get("wan_slot") or f"WAN{idx + 1}"
            pol = isp.get("failover_policy") or isp.get("policy_mode") or (
                "Primary Active" if idx == 0 else f"Failover Tier {idx}"
            )
            norm_isps.append({
                **isp,
                "id": isp.get("id") or f"isp_{wan_id.lower()}",
                "wan_id": wan_id,
                "wan_slot": wan_id,
                "priority": int(isp.get("priority") or (idx + 1)),
                "gateway_mac": (isp.get("gateway_mac") or gw_mac or "").lower(),
                "failover_policy": pol,
                "policy_mode": pol,
                "sla_latency_threshold_ms": int(isp.get("sla_latency_threshold_ms") or (180 if isp.get("metered") else 95)),
                "sla_packet_loss_pct": float(isp.get("sla_packet_loss_pct") or isp.get("loss_threshold_pct") or 5.0),
                "allowed_vlans": sorted(int(v) for v in isp.get("allowed_vlans", all_vlan_ids)),
                "allowed_device_tiers": list(isp.get("allowed_device_tiers") or ["critical", "standard"]),
            })

        return {
            "max_supported_isps": max_supported,
            "gateway_mac": gw_mac,
            "gateway_name": gw_name,
            "active_failover_state": raw_wan.get("active_failover_state", "normal"),
            "failover_detection_target": raw_wan.get("failover_detection_target", "1.1.1.1 / 8.8.8.8 (Echo SLA)"),
            "isps": norm_isps,
        }

    def _build_links(
        self,
        devices: List[Dict[str, Any]],
        clients: List[Dict[str, Any]],
        all_vlan_ids: List[int],
    ) -> List[Dict[str, Any]]:
        """
        Builds physical and logical links between infrastructure devices (via uplink/LLDP)
        and between devices and clients, annotating each link with allowed & blocked VLANs,
        link speed, physical/virtual medium, and throughput bottleneck analysis.
        """
        links: List[Dict[str, Any]] = []
        seen_infra_pairs: Set[Tuple[str, str]] = set()

        dev_by_mac = {d["mac"]: d for d in devices}
        cl_by_mac = {c["mac"]: c for c in clients}

        for d in devices:
            uplink = d.get("uplink") or {}
            up_mac = (uplink.get("uplink_mac") or "").lower()
            if not up_mac or up_mac not in dev_by_mac:
                continue

            parent_dev = dev_by_mac[up_mac]
            parent_port_idx = uplink.get("uplink_remote_port")
            local_port_idx = uplink.get("port_idx")

            pair_key = tuple(sorted([d["mac"], up_mac]))
            if pair_key in seen_infra_pairs:
                continue
            seen_infra_pairs.add(pair_key)

            parent_port = next(
                (p for p in parent_dev["ports"] if p["port_idx"] == parent_port_idx),
                None,
            )
            local_port = next(
                (p for p in d["ports"] if p["port_idx"] == local_port_idx),
                None,
            )

            if parent_port is not None:
                parent_port["connected_items"].append({
                    "type": "device",
                    "name": d["name"],
                    "ip": d["ip"],
                    "remote_port": local_port_idx,
                })
            if local_port is not None:
                local_port["connected_items"].append({
                    "type": "device",
                    "name": parent_dev["name"],
                    "ip": parent_dev["ip"],
                    "remote_port": parent_port_idx,
                })

            # Effective allowed VLANs across the link = intersection of parent downlink port and child uplink port
            if parent_port and local_port:
                allowed = sorted(
                    set(parent_port["allowed_vlans"]).intersection(local_port["allowed_vlans"])
                )
                blocked = sorted(
                    set(parent_port["blocked_vlans"]).union(local_port["blocked_vlans"])
                )
                native_vlan = parent_port["native_vlan"]
                tagged_vlans = [v for v in allowed if v != native_vlan]
            elif parent_port:
                allowed = parent_port["allowed_vlans"]
                blocked = parent_port["blocked_vlans"]
                native_vlan = parent_port["native_vlan"]
                tagged_vlans = parent_port["tagged_vlans"]
            else:
                allowed = list(all_vlan_ids)
                blocked = []
                native_vlan = 1
                tagged_vlans = [v for v in all_vlan_ids if v != 1]

            is_wireless_mesh = (
                str(uplink.get("type") or "").lower() == "wireless"
                or (d["role"] == "ap" and parent_dev["role"] == "ap")
            )

            if is_wireless_mesh:
                tx_r = int(uplink.get("tx_rate") or 0)
                tx_mbps = int(tx_r / 1000) if tx_r > 5000 else tx_r
                speed_mbps = int(uplink.get("speed") or tx_mbps or 866)
                max_speed_mbps = speed_mbps
                medium = uplink.get("media") or "WiFi Wireless Mesh (AirLink)"
            else:
                speed_mbps = int(
                    uplink.get("speed")
                    or (parent_port["speed"] if parent_port else 1000)
                    or 1000
                )
                max_speed_mbps = int(
                    uplink.get("max_speed")
                    or max(
                        parent_port.get("max_speed", speed_mbps) if parent_port else speed_mbps,
                        local_port.get("max_speed", speed_mbps) if local_port else speed_mbps,
                    )
                )
                medium = (
                    uplink.get("media")
                    or (parent_port.get("media") if parent_port else None)
                    or ("SFP+ DAC / Fiber (10G)" if speed_mbps >= 10000 else "Cat6 RJ45 Copper")
                )
            tp_mbps = float(
                uplink.get("throughput_mbps")
                or (parent_port.get("throughput_mbps", 0) if parent_port else 0)
            )

            # Calculate downstream capacity feeding into child device `d`
            downstream_cap = sum(
                int(p.get("speed") or 0)
                for p in d["ports"]
                if p.get("up") and p["port_idx"] != local_port_idx
            )
            # For APs, sum active wireless clients' PHY rates
            if d["role"] == "ap":
                downstream_cap = sum(
                    int(c.get("speed") or 0)
                    for c in clients
                    if not c["is_wired"] and c.get("parent_mac") == d["mac"]
                )

            oversub = round(downstream_cap / speed_mbps, 2) if speed_mbps > 0 and downstream_cap > speed_mbps else 1.0
            util_pct = round((tp_mbps / speed_mbps) * 100.0, 1) if speed_mbps > 0 else 0.0

            is_bottleneck = False
            severity = "optimal"
            reasons: List[str] = []

            if util_pct >= 80.0:
                is_bottleneck = True
                severity = "critical"
                reasons.append(f"High link saturation ({util_pct}% of {speed_mbps} Mbps)")
            elif util_pct >= 65.0:
                is_bottleneck = True
                severity = "warning"
                reasons.append(f"Elevated throughput utilization ({util_pct}% of {speed_mbps} Mbps)")

            if oversub >= 2.2:
                is_bottleneck = True
                if severity != "critical" and oversub >= 3.0:
                    severity = "critical"
                elif severity == "optimal":
                    severity = "warning"
                reasons.append(
                    f"{oversub}:1 Uplink Oversubscription ({downstream_cap} Mbps active downstream → {speed_mbps} Mbps uplink)"
                )

            if not is_wireless_mesh and max_speed_mbps > speed_mbps:
                is_bottleneck = True
                if severity == "optimal":
                    severity = "warning"
                reasons.append(
                    f"Sub-optimal link speed: port capable of {max_speed_mbps} Mbps negotiated at {speed_mbps} Mbps ({medium})"
                )

            isolated_vlan_ids = sorted(
                vid for vid, net in self.networks_by_vlan.items() if net.get("isolated")
            )
            isolated_carried = sorted(v for v in allowed if v in isolated_vlan_ids)
            source_active_vlans = set(parent_dev.get("active_vlans", all_vlan_ids))
            truncated_vlans = sorted(v for v in source_active_vlans if v in blocked)
            truncated_isolated_vlans = sorted(v for v in truncated_vlans if v in isolated_vlan_ids)
            is_dedicated_isolated = (
                len(allowed) == 1 and allowed[0] in isolated_vlan_ids
            ) or bool(uplink.get("dedicated_isolated_vlan"))
            dedicated_vlan_id = (
                uplink.get("dedicated_isolated_vlan")
                or (allowed[0] if len(allowed) == 1 and allowed[0] in isolated_vlan_ids else None)
            )

            links.append({
                "id": f"link_{parent_dev['mac']}_{d['mac']}",
                "kind": "infrastructure",
                "is_wireless": is_wireless_mesh,
                "link_type": "wireless_mesh" if is_wireless_mesh else "wired",
                "source": parent_dev["mac"],
                "source_name": parent_dev["name"],
                "source_port": None if is_wireless_mesh else parent_port_idx,
                "source_port_name": "AirLink / Mesh" if is_wireless_mesh else (parent_port["name"] if parent_port else f"Port {parent_port_idx}"),
                "target": d["mac"],
                "target_name": d["name"],
                "target_port": None if is_wireless_mesh else local_port_idx,
                "target_port_name": "AirLink / Mesh" if is_wireless_mesh else (local_port["name"] if local_port else f"Port {local_port_idx}"),
                "speed": speed_mbps,
                "max_speed": max_speed_mbps,
                "medium": medium,
                "throughput_mbps": tp_mbps,
                "utilization_pct": util_pct,
                "downstream_capacity_mbps": downstream_cap,
                "oversubscription_ratio": oversub,
                "is_bottleneck": is_bottleneck,
                "bottleneck_severity": severity,
                "bottleneck_reason": " • ".join(reasons) if reasons else "Optimal link capacity & medium",
                "native_vlan": native_vlan,
                "tagged_vlans": tagged_vlans,
                "allowed_vlans": allowed,
                "blocked_vlans": blocked,
                "isolated_vlans_carried": isolated_carried,
                "truncated_vlans": truncated_vlans,
                "truncated_isolated_vlans": truncated_isolated_vlans,
                "is_dedicated_isolated_line": is_dedicated_isolated,
                "dedicated_isolated_vlan": dedicated_vlan_id,
            })

        # Add client, hypervisor, and VM/K8s links
        isolated_vlan_set = {
            vid for vid, net in self.networks_by_vlan.items() if net.get("isolated")
        }
        for cl in clients:
            vm_host_mac = cl.get("vm_host_mac")
            if vm_host_mac and vm_host_mac in cl_by_mac:
                host_cl = cl_by_mac[vm_host_mac]
                host_dev = dev_by_mac.get(host_cl.get("parent_mac", ""))
                host_port = (
                    next((p for p in host_dev["ports"] if p["port_idx"] == host_cl.get("parent_port")), None)
                    if host_dev
                    else None
                )
                cl_vlan = cl["vlan_id"]
                allowed = host_port["allowed_vlans"] if host_port else [cl_vlan]
                blocked = host_port["blocked_vlans"] if host_port else []
                v_speed = int(cl.get("speed") or 10000)
                v_tp = float(cl.get("throughput_mbps") or 250.0)
                phys_speed = int(host_port["speed"] if host_port else (host_cl.get("speed") or 1000))
                is_bn = v_speed > phys_speed and phys_speed <= 1000
                cl_is_isolated = cl_vlan in isolated_vlan_set
                links.append({
                    "id": f"link_vm_{host_cl['mac']}_{cl['mac']}",
                    "kind": "vm_guest_link",
                    "source": host_cl["id"],
                    "source_name": host_cl["name"],
                    "source_port": host_cl.get("parent_port"),
                    "source_port_name": host_cl.get("vswitch") or "vmbr0 (vSwitch)",
                    "target": cl["id"],
                    "target_name": cl["name"],
                    "target_port": None,
                    "target_port_name": "VirtIO vNIC",
                    "speed": v_speed,
                    "max_speed": v_speed,
                    "medium": cl.get("medium") or "VirtIO vSwitch Bridge (vmbr0)",
                    "throughput_mbps": v_tp,
                    "utilization_pct": round((v_tp / v_speed) * 100.0, 1) if v_speed > 0 else 0.0,
                    "downstream_capacity_mbps": v_speed,
                    "oversubscription_ratio": round(v_speed / phys_speed, 1) if phys_speed > 0 else 1.0,
                    "is_bottleneck": is_bn,
                    "bottleneck_severity": "warning" if is_bn else "optimal",
                    "bottleneck_reason": (
                        f"10G VirtIO vNIC constrained by Hypervisor's {phys_speed} Mbps physical switch trunk"
                        if is_bn
                        else "High-speed VirtIO vSwitch guest link"
                    ),
                    "native_vlan": host_port["native_vlan"] if host_port else cl_vlan,
                    "tagged_vlans": host_port["tagged_vlans"] if host_port else [],
                    "allowed_vlans": allowed,
                    "blocked_vlans": blocked,
                    "isolated_vlans_carried": [cl_vlan] if cl_is_isolated else [],
                    "truncated_vlans": sorted(blocked),
                    "truncated_isolated_vlans": sorted(v for v in blocked if v in isolated_vlan_set),
                    "is_dedicated_isolated_line": cl_is_isolated,
                    "dedicated_isolated_vlan": cl_vlan if cl_is_isolated else None,
                    "client_vlan": cl_vlan,
                    "vm_host_mac": vm_host_mac,
                })
                continue

            parent_mac = cl.get("parent_mac")
            if not parent_mac or parent_mac not in dev_by_mac:
                continue
            parent_dev = dev_by_mac[parent_mac]
            p_idx = cl.get("parent_port")
            parent_port = (
                next((p for p in parent_dev["ports"] if p["port_idx"] == p_idx), None)
                if p_idx is not None
                else None
            )

            cl_vlan = cl["vlan_id"]
            allowed = parent_port["allowed_vlans"] if parent_port else [cl_vlan]
            blocked = parent_port["blocked_vlans"] if parent_port else [v for v in all_vlan_ids if v != cl_vlan]

            speed_mbps = int(
                (parent_port["speed"] if parent_port and cl["is_wired"] else cl.get("speed"))
                or cl.get("speed")
                or 1000
            )
            max_speed_mbps = int(
                parent_port.get("max_speed", speed_mbps) if parent_port else speed_mbps
            )
            medium = (
                (parent_port.get("media") if parent_port and cl["is_wired"] else cl.get("medium"))
                or cl.get("medium")
                or "Cat6 RJ45 Copper"
            )
            tp_mbps = float(
                cl.get("throughput_mbps")
                or (parent_port.get("throughput_mbps", 0) if parent_port else 0)
            )

            # Check if this client is a Hypervisor with hosted VMs/K8s nodes
            hosted_vms = [v for v in clients if v.get("vm_host_mac") == cl["mac"]]
            if hosted_vms:
                vm_demand_tp = sum(float(v.get("throughput_mbps") or 0) for v in hosted_vms)
                tp_mbps = max(tp_mbps, vm_demand_tp)
                downstream_cap = sum(int(v.get("speed") or 10000) for v in hosted_vms)
            else:
                downstream_cap = speed_mbps

            oversub = round(downstream_cap / speed_mbps, 1) if speed_mbps > 0 and downstream_cap > speed_mbps else 1.0
            util_pct = round((tp_mbps / speed_mbps) * 100.0, 1) if speed_mbps > 0 else 0.0

            is_bottleneck = False
            severity = "optimal"
            reasons = []

            if hosted_vms and speed_mbps <= 1000:
                is_bottleneck = True
                severity = "critical"
                reasons.append(
                    f"Hypervisor Trunk Bottleneck: {len(hosted_vms)} VMs/K8s nodes ({int(tp_mbps)} Mbps active demand / {downstream_cap // 1000}G vSwitch) choke on 1GbE RJ45 trunk — upgrade to 10G SFP+ DAC"
                )
            elif util_pct >= 80.0:
                is_bottleneck = True
                severity = "critical" if util_pct >= 90.0 else "warning"
                reasons.append(f"High link utilization ({util_pct}% / {int(tp_mbps)} Mbps on {speed_mbps} Mbps {medium})")
            elif cl["is_wired"] and speed_mbps <= 100 and max_speed_mbps >= 1000:
                is_bottleneck = True
                severity = "warning"
                reasons.append(f"Fast Ethernet 100 Mbps speed limit on {max_speed_mbps} Mbps switch port ({medium})")

            cl_is_isolated = cl_vlan in isolated_vlan_set
            iso_carried = sorted(v for v in allowed if v in isolated_vlan_set)
            if cl_is_isolated and cl_vlan not in iso_carried:
                iso_carried.append(cl_vlan)
            src_active = set(parent_dev.get("active_vlans", all_vlan_ids))
            trunc_vlans = sorted(v for v in src_active if v in blocked)
            trunc_iso = sorted(v for v in trunc_vlans if v in isolated_vlan_set)
            is_ded_iso = cl_is_isolated and (not hosted_vms) and (len(allowed) == 1 or not cl["is_wired"])

            links.append({
                "id": f"link_{parent_mac}_{cl['mac']}",
                "kind": "wired_client" if cl["is_wired"] else "wireless_client",
                "source": parent_mac,
                "source_name": parent_dev["name"],
                "source_port": p_idx,
                "source_port_name": (
                    parent_port["name"]
                    if parent_port
                    else (f"WiFi ({cl['essid']})" if cl.get("essid") else "WiFi")
                ),
                "target": cl["id"],
                "target_name": cl["name"],
                "target_port": None,
                "target_port_name": "NIC" if cl["is_wired"] else f"SSID: {cl.get('essid', 'WiFi')}",
                "speed": speed_mbps,
                "max_speed": max_speed_mbps,
                "medium": medium,
                "throughput_mbps": tp_mbps,
                "utilization_pct": util_pct,
                "downstream_capacity_mbps": downstream_cap,
                "oversubscription_ratio": oversub,
                "is_bottleneck": is_bottleneck,
                "bottleneck_severity": severity,
                "bottleneck_reason": " • ".join(reasons) if reasons else "Optimal endpoint link speed & medium",
                "native_vlan": parent_port["native_vlan"] if parent_port else cl_vlan,
                "tagged_vlans": parent_port["tagged_vlans"] if parent_port else [],
                "allowed_vlans": allowed,
                "blocked_vlans": blocked,
                "isolated_vlans_carried": iso_carried,
                "truncated_vlans": trunc_vlans,
                "truncated_isolated_vlans": trunc_iso,
                "is_dedicated_isolated_line": is_ded_iso,
                "dedicated_isolated_vlan": cl_vlan if is_ded_iso else None,
                "client_vlan": cl_vlan,
                "vm_host_mac": "",
            })

        return links

    def _build_vlan_layers(
        self,
        devices: List[Dict[str, Any]],
        clients: List[Dict[str, Any]],
        links: List[Dict[str, Any]],
    ) -> Dict[int, Dict[str, Any]]:
        """
        Precomputes per-VLAN layer statistics so each VLAN layer in the visual map
        immediately shows:
        - Which ports carry this VLAN natively (untagged)
        - Which ports carry this VLAN tagged
        - Which ports explicitly BLOCK this VLAN
        - Which links allow or block this VLAN
        - Which clients live on this VLAN
        """
        layers: Dict[int, Dict[str, Any]] = {}
        for vlan_id, net in self.networks_by_vlan.items():
            native_ports: List[Dict[str, Any]] = []
            tagged_ports: List[Dict[str, Any]] = []
            blocked_ports: List[Dict[str, Any]] = []

            for dev in devices:
                for p in dev["ports"]:
                    if p["mode"] == "wan":
                        continue
                    entry = {
                        "device_mac": dev["mac"],
                        "device_name": dev["name"],
                        "port_idx": p["port_idx"],
                        "port_name": p["name"],
                        "profile_name": p["profile_name"],
                        "up": p["up"],
                    }
                    if p["native_vlan"] == vlan_id:
                        native_ports.append(entry)
                    elif vlan_id in p["tagged_vlans"]:
                        tagged_ports.append(entry)
                    elif vlan_id in p["blocked_vlans"]:
                        blocked_ports.append({
                            **entry,
                            "reason": p["block_reasons"].get(vlan_id, "Restricted on port"),
                        })

            vlan_clients = [c for c in clients if c["vlan_id"] == vlan_id]
            allowed_links = [l["id"] for l in links if vlan_id in l["allowed_vlans"]]
            blocked_links = [l["id"] for l in links if vlan_id in l["blocked_vlans"]]

            layers[vlan_id] = {
                "vlan_id": vlan_id,
                "name": net["name"],
                "subnet": net["subnet"],
                "color": net["color"],
                "isolated": net["isolated"],
                "native_port_count": len(native_ports),
                "tagged_port_count": len(tagged_ports),
                "blocked_port_count": len(blocked_ports),
                "client_count": len(vlan_clients),
                "native_ports": native_ports,
                "tagged_ports": tagged_ports,
                "blocked_ports": blocked_ports,
                "allowed_link_ids": allowed_links,
                "blocked_link_ids": blocked_links,
            }

        return layers

    def _detect_third_party_gear(
        self,
        devices: List[Dict[str, Any]],
        clients: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Passively detects non-Ubiquiti networking gear from UniFi controller telemetry:
        1. LLDP neighbors (lldp_table) on UniFi switches/gateways whose chassis MAC is not a UniFi device.
        2. Active clients whose OUI/hostname matches known networking hardware vendors.
        3. Multi-MAC switch ports (>= 2 wired clients sharing one UniFi port -> inferred unmanaged/3rd-party switch).
        """
        NETWORK_VENDOR_KEYWORDS = (
            "cisco", "aruba", "hewlett", "hpe", "netgear", "tp-link", "tplink",
            "mikrotik", "juniper", "fortinet", "palo alto", "sophos", "sonicwall",
            "netgate", "pfsense", "opnsense", "meraki", "ruckus", "cambium",
            "brocade", "arista", "d-link", "zyxel", "trendnet", "engenius", "watchguard",
        )

        unifi_macs = {d["mac"].lower() for d in devices if d.get("mac")}
        dev_by_mac = {d["mac"].lower(): d for d in devices if d.get("mac")}
        detected: List[Dict[str, Any]] = []
        seen_keys: Set[str] = set()
        lldp_ports: Set[Tuple[str, int]] = set()

        # 1. LLDP Neighbors from raw UniFi device telemetry
        for raw_dev in self.raw.get("devices", []):
            dev_mac = (raw_dev.get("mac") or "").lower()
            dev_norm = dev_by_mac.get(dev_mac, {})
            dev_name = dev_norm.get("name") or raw_dev.get("name") or dev_mac
            for nbr in raw_dev.get("lldp_table") or []:
                chassis = (nbr.get("chassis_id") or "").lower()
                if chassis and chassis in unifi_macs:
                    continue
                port_idx = nbr.get("local_port_idx")
                key = f"lldp:{chassis or nbr.get('local_port_name', '')}:{dev_mac}:{port_idx}"
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                if port_idx is not None:
                    lldp_ports.add((dev_mac, int(port_idx)))
                port_obj = next(
                    (p for p in dev_norm.get("ports", []) if p.get("port_idx") == port_idx),
                    {},
                )
                detected.append({
                    "id": f"tp_lldp_{len(detected) + 1}",
                    "name": nbr.get("system_name") or chassis or "LLDP Neighbor",
                    "vendor": nbr.get("system_desc") or "3rd-Party (LLDP)",
                    "mac": chassis,
                    "ip": nbr.get("mgmt_ip") or "",
                    "detection_method": "lldp",
                    "uplink_device_mac": dev_mac,
                    "uplink_device_name": dev_name,
                    "uplink_port": port_idx,
                    "remote_port": nbr.get("port_id") or nbr.get("port_desc") or "",
                    "native_vlan": port_obj.get("native_vlan"),
                    "tagged_vlans": port_obj.get("tagged_vlans", []),
                    "downstream_count": 1,
                    "notes": "Detected via LLDP; internal config requires direct SNMP/SSH/API access.",
                })

        # 2. Networking Vendor OUI Match in Active Clients
        for cl in clients:
            oui = (cl.get("oui") or "").lower()
            cname = (cl.get("name") or "").lower()
            if any(k in oui or k in cname for k in NETWORK_VENDOR_KEYWORDS):
                mac = (cl.get("mac") or "").lower()
                up_mac = (cl.get("parent_mac") or cl.get("uplink_device_mac") or "").lower()
                up_port = cl.get("parent_port") if cl.get("parent_port") is not None else cl.get("uplink_port")
                if up_port is not None and (up_mac, int(up_port)) in lldp_ports:
                    continue
                key = f"oui:{mac}"
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                up_dev_name = (dev_by_mac.get(up_mac, {}).get("name") or cl.get("uplink_device_name") or up_mac)
                detected.append({
                    "id": f"tp_oui_{len(detected) + 1}",
                    "name": cl.get("name") or mac,
                    "vendor": cl.get("oui") or "3rd-Party Networking Vendor",
                    "mac": mac,
                    "ip": cl.get("ip") or "",
                    "detection_method": "oui_vendor",
                    "uplink_device_mac": up_mac,
                    "uplink_device_name": up_dev_name,
                    "uplink_port": up_port,
                    "remote_port": "",
                    "native_vlan": cl.get("vlan_id"),
                    "tagged_vlans": [],
                    "downstream_count": 1,
                    "notes": "Matched networking hardware vendor OUI; internal config not visible to UniFi.",
                })

        # 3. Multi-MAC Switch Port Heuristic (>= 2 wired clients on one UniFi port)
        port_clients: Dict[Tuple[str, int], List[Dict[str, Any]]] = {}
        for cl in clients:
            if not cl.get("is_wired"):
                continue
            up_mac = (cl.get("parent_mac") or cl.get("uplink_device_mac") or "").lower()
            up_port = cl.get("parent_port") if cl.get("parent_port") is not None else cl.get("uplink_port")
            if not up_mac or up_port is None:
                continue
            port_clients.setdefault((up_mac, int(up_port)), []).append(cl)

        VIRTUAL_KEYWORDS = (
            "vmware", "proxmox", "qemu", "kvm", "virtualbox", "hyper-v", "xen",
            "citrix", "esxi", "bhyve", "docker", "libvirt", "virtio", "nutanix",
            "vswitch", "vmbr", "hypervisor",
        )
        VIRTUAL_OUI_PREFIXES = (
            "00:0c:29", "00:50:56", "00:05:69",  # VMware
            "52:54:00",                          # QEMU / KVM / Proxmox
            "00:15:5d",                          # Microsoft Hyper-V
            "08:00:27",                          # VirtualBox
            "00:16:3e",                          # Xen
        )

        for (up_mac, up_port), cl_list in port_clients.items():
            if len(cl_list) < 2 or (up_mac, up_port) in lldp_ports:
                continue
            dev_norm = dev_by_mac.get(up_mac, {})
            port_obj = next(
                (p for p in dev_norm.get("ports", []) if p.get("port_idx") == up_port),
                {},
            )
            # Skip if this port is already a known UniFi-to-UniFi uplink
            if port_obj.get("is_uplink"):
                continue

            port_name_lower = (port_obj.get("name") or "").lower()
            is_virtual = any(k in port_name_lower for k in VIRTUAL_KEYWORDS) or any(
                bool(c.get("vm_host_mac"))
                or any(k in (c.get("oui") or "").lower() or k in (c.get("name") or "").lower() for k in VIRTUAL_KEYWORDS)
                or (c.get("mac") or "").lower().startswith(VIRTUAL_OUI_PREFIXES)
                for c in cl_list
            )
            switch_type = "virtual_switch" if is_virtual else "unmanaged_switch"
            if port_obj:
                port_obj["multi_device_type"] = switch_type
                port_obj["multi_device_count"] = len(cl_list)

            dev_name = dev_norm.get("name") or up_mac
            label_prefix = "Virtual Switch (vSwitch)" if is_virtual else "Unmanaged Switch"
            detected.append({
                "id": f"tp_multimac_{len(detected) + 1}",
                "name": f"{label_prefix} on {dev_name} Port {up_port}",
                "vendor": "Virtual Switch / Hypervisor (vSwitch)" if is_virtual else "Unmanaged Switch",
                "switch_type": switch_type,
                "mac": "",
                "ip": "",
                "detection_method": f"multi_mac_{switch_type}",
                "uplink_device_mac": up_mac,
                "uplink_device_name": dev_name,
                "uplink_port": up_port,
                "remote_port": "",
                "native_vlan": port_obj.get("native_vlan"),
                "tagged_vlans": port_obj.get("tagged_vlans", []),
                "downstream_count": len(cl_list),
                "notes": (
                    f"{len(cl_list)} wired MACs share this UniFi port (classified as {label_prefix})."
                ),
            })

        return detected

    def _build_mac_inventory(
        self,
        devices: List[Dict[str, Any]],
        clients: List[Dict[str, Any]],
        third_party_gear: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Aggregates every unique MAC address observed across the network:
        - Adopted UniFi infrastructure devices (gateways, switches, APs)
        - Active wired & wireless clients (stat/sta)
        - Known/historical clients (stat/alluser)
        - Detected 3rd-party networking gear (LLDP / OUI)
        """
        entries_by_mac: Dict[str, Dict[str, Any]] = {}

        def _fmt_ts(ts: Any) -> str:
            if not ts:
                return ""
            try:
                return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat()
            except Exception:
                return str(ts)

        for d in devices:
            mac = (d.get("mac") or "").lower().strip()
            if not mac:
                continue
            entries_by_mac[mac] = {
                "mac": mac,
                "category": "unifi_device",
                "name": d.get("name") or mac,
                "ip": d.get("ip") or "",
                "vendor": f"Ubiquiti ({d.get('model', 'UniFi')})",
                "vlan_id": 1,
                "vlan_name": (self.networks_by_vlan.get(1) or {}).get("name", "Default"),
                "uplink": d.get("uplink_device_name") or (d.get("role") or "").upper(),
                "status": "online" if d.get("state") == 1 else "offline",
                "last_seen": "",
            }

        for cl in clients:
            mac = (cl.get("mac") or "").lower().strip()
            if not mac or mac in entries_by_mac:
                continue
            entries_by_mac[mac] = {
                "mac": mac,
                "category": "client_active",
                "name": cl.get("name") or cl.get("hostname") or mac,
                "ip": cl.get("ip") or "",
                "vendor": cl.get("oui") or "",
                "vlan_id": cl.get("vlan_id"),
                "vlan_name": cl.get("vlan_name") or "",
                "uplink": (
                    f"{cl.get('uplink_device_name', '')} Port {cl.get('parent_port')}"
                    if cl.get("is_wired") and cl.get("parent_port") is not None
                    else (cl.get("essid") or cl.get("uplink_device_name") or "")
                ).strip(),
                "status": "online",
                "last_seen": _fmt_ts(cl.get("last_seen")),
            }

        for g in third_party_gear:
            mac = (g.get("mac") or "").lower().strip()
            if not mac:
                continue
            if mac in entries_by_mac:
                entries_by_mac[mac]["category"] = "third_party_gear"
                if g.get("vendor"):
                    entries_by_mac[mac]["vendor"] = g["vendor"]
                continue
            entries_by_mac[mac] = {
                "mac": mac,
                "category": "third_party_gear",
                "name": g.get("name") or mac,
                "ip": g.get("ip") or "",
                "vendor": g.get("vendor") or "3rd-Party",
                "vlan_id": g.get("native_vlan"),
                "vlan_name": "",
                "uplink": f"{g.get('uplink_device_name', '')} Port {g.get('uplink_port', '?')}".strip(),
                "status": "detected",
                "last_seen": "",
            }

        for kc in self.raw.get("known_clients", []):
            mac = (kc.get("mac") or "").lower().strip()
            if not mac or mac in entries_by_mac:
                continue
            entries_by_mac[mac] = {
                "mac": mac,
                "category": "client_known",
                "name": kc.get("name") or kc.get("hostname") or mac,
                "ip": kc.get("last_ip") or kc.get("fixed_ip") or "",
                "vendor": kc.get("oui") or "",
                "vlan_id": None,
                "vlan_name": kc.get("network") or "",
                "uplink": kc.get("essid") or "",
                "status": "offline",
                "last_seen": _fmt_ts(kc.get("last_seen")),
            }

        return sorted(entries_by_mac.values(), key=lambda x: (x["category"], x["mac"]))

    def _build_network_audit(
        self,
        devices: List[Dict[str, Any]],
        clients: List[Dict[str, Any]],
        links: List[Dict[str, Any]],
    ) -> List[Dict[str, str]]:
        """
        Runs automated network administration & preparation checks:
        - Overlapping VLAN CIDR subnets
        - Duplicate IP addresses across devices & clients
        - Static IPs colliding with a VLAN's DHCP pool range
        - Isolated VLANs missing inter-VLAN firewall/traffic rules
        - Link bottlenecks / sub-optimal negotiated speeds
        """
        findings: List[Dict[str, str]] = []

        # 1. Subnet / CIDR Overlap Check
        parsed_nets: List[Tuple[int, str, ipaddress.IPv4Network]] = []
        for vid, v in self.networks_by_vlan.items():
            sub = (v.get("subnet") or "").strip()
            if not sub or sub == "N/A":
                continue
            try:
                net = ipaddress.ip_network(sub, strict=False)
                if isinstance(net, ipaddress.IPv4Network):
                    parsed_nets.append((vid, v.get("name", f"VLAN {vid}"), net))
            except ValueError:
                findings.append({
                    "severity": "warning",
                    "category": "IPAM / Subnet",
                    "title": f"Invalid CIDR on VLAN {vid} ({v.get('name', '')})",
                    "detail": f"Subnet '{sub}' could not be parsed as a valid IPv4 CIDR.",
                })

        for i in range(len(parsed_nets)):
            v1, n1, net1 = parsed_nets[i]
            for j in range(i + 1, len(parsed_nets)):
                v2, n2, net2 = parsed_nets[j]
                if net1.overlaps(net2):
                    findings.append({
                        "severity": "error",
                        "category": "Subnet Overlap",
                        "title": f"VLAN {v1} ({n1}) overlaps VLAN {v2} ({n2})",
                        "detail": f"{net1} overlaps with {net2}.",
                    })

        # 2. Duplicate IP Address Check
        ip_owners: Dict[str, List[str]] = {}
        for d in devices:
            ip = (d.get("ip") or "").strip()
            if ip and ip not in ("N/A", "0.0.0.0"):
                ip_owners.setdefault(ip, []).append(f"Device: {d.get('name', d.get('mac', '?'))}")
        for c in clients:
            ip = (c.get("ip") or "").strip()
            if ip and ip not in ("N/A", "0.0.0.0"):
                ip_owners.setdefault(ip, []).append(f"Client: {c.get('name', c.get('mac', '?'))}")
        for ip, owners in ip_owners.items():
            if len(owners) > 1:
                findings.append({
                    "severity": "error",
                    "category": "IP Conflict",
                    "title": f"Duplicate IP {ip}",
                    "detail": f"Shared by {len(owners)} hosts: {', '.join(owners[:5])}.",
                })

        # 3. DHCP Pool vs Static/Infra IP Collision Check
        raw_clients_by_mac = {
            (rc.get("mac") or "").lower(): rc
            for rc in self.raw.get("clients", [])
            if rc.get("mac")
        }
        for vid, v in self.networks_by_vlan.items():
            if not v.get("dhcp_enabled"):
                continue
            dhcp_range = (v.get("dhcp_range") or "").strip()
            if " - " in dhcp_range:
                start_s, stop_s = [p.strip() for p in dhcp_range.split(" - ", 1)]
            else:
                start_s = (v.get("dhcp_start") or "").strip()
                stop_s = (v.get("dhcp_stop") or "").strip()
            try:
                start_ip = ipaddress.IPv4Address(start_s)
                stop_ip = ipaddress.IPv4Address(stop_s)
            except ValueError:
                continue
            for c in clients:
                if c.get("vlan_id") != vid:
                    continue
                rc = raw_clients_by_mac.get((c.get("mac") or "").lower(), {})
                if c.get("use_fixedip") or c.get("fixed_ip") or rc.get("use_fixedip") or rc.get("fixed_ip"):
                    try:
                        cip = ipaddress.IPv4Address((c.get("ip") or "").strip())
                        if start_ip <= cip <= stop_ip:
                            findings.append({
                                "severity": "warning",
                                "category": "DHCP Collision",
                                "title": f"Fixed IP {cip} inside VLAN {vid} DHCP pool",
                                "detail": f"Host '{c.get('name', '?')}' uses fixed IP inside {start_ip}-{stop_ip}.",
                            })
                    except ValueError:
                        pass

        # 4. Isolated VLANs without Firewall / Traffic Rules
        has_rules = bool(self.raw.get("firewall_rules") or self.raw.get("traffic_rules"))
        for vid, v in self.networks_by_vlan.items():
            if v.get("isolated") and not has_rules:
                findings.append({
                    "severity": "warning",
                    "category": "Security / ACL",
                    "title": f"Isolated VLAN {vid} ({v.get('name', '')}) has no ACL rules",
                    "detail": "No firewall_rules or traffic_rules found to enforce inter-VLAN isolation.",
                })

        # 5. Link Bottlenecks
        for lnk in links:
            if lnk.get("is_bottleneck"):
                findings.append({
                    "severity": "warning" if lnk.get("bottleneck_severity") != "critical" else "error",
                    "category": "Link Performance",
                    "title": f"{lnk.get('source_name', '?')} -> {lnk.get('target_name', '?')}",
                    "detail": "; ".join(lnk.get("bottleneck_reasons") or ["Link bottleneck detected"]),
                })

        return findings
