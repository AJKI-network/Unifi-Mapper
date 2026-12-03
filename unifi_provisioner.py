"""
UniFi Stack Provisioner / Cloner.
Applies a source UniFi controller's raw configuration (VLANs/networks, switch port profiles,
WiFi SSIDs, firewall/traffic rules, and per-device port_overrides) onto a second target
UniFi OS Console, automatically remapping controller-specific object IDs and device MACs.
"""

from __future__ import annotations

import copy
import logging
from typing import Any, Dict, List, Optional, Set, Tuple

from unifi_client import UniFiClient

logger = logging.getLogger("unifi_mapper")

DEFAULT_SYNC_SECTIONS = (
    "networks",
    "port_profiles",
    "wlans",
    "firewall_rules",
    "traffic_rules",
    "port_overrides",
)

# Controller-owned or read-only metadata keys stripped before POST/PUT
READONLY_KEYS = {
    "_id",
    "id",
    "site_id",
    "attr_hidden_id",
    "attr_no_delete",
    "attr_no_edit",
    "is_nat",
    "setting_preference",
}

# Known UniFi hardware capability & limit profiles for switches, routers/gateways, APs, and misc gear
HARDWARE_CAPABILITY_PROFILES: Dict[str, Dict[str, Any]] = {
    # Routers / Gateways
    "UDMPRO": {"role": "gateway", "ports": 11, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 3500, "max_vlans": 255, "label": "UDM-Pro"},
    "UDMPROMAX": {"role": "gateway", "ports": 11, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 5000, "max_vlans": 255, "label": "UDM-Pro-Max"},
    "UDMSE": {"role": "gateway", "ports": 11, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 180, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 3500, "max_vlans": 255, "label": "UDM-SE"},
    "UDM": {"role": "gateway", "ports": 5, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "ids_ips_mbps": 850, "max_vlans": 64, "label": "UDM (Base)"},
    "UDR": {"role": "gateway", "ports": 5, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 32, "sfp_plus": False, "wifi": True, "ids_ips_mbps": 700, "max_vlans": 64, "label": "UniFi Dream Router"},
    "UDW": {"role": "gateway", "ports": 18, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 420, "sfp_plus": True, "wifi": True, "ids_ips_mbps": 3500, "max_vlans": 255, "label": "UniFi Dream Wall"},
    "UCGULTRA": {"role": "gateway", "ports": 5, "max_speed_mbps": 2500, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": False, "ids_ips_mbps": 1000, "max_vlans": 64, "label": "UCG-Ultra"},
    "UCGMAX": {"role": "gateway", "ports": 5, "max_speed_mbps": 2500, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": False, "ids_ips_mbps": 1500, "max_vlans": 64, "label": "UCG-Max"},
    "UCGFIBER": {"role": "gateway", "ports": 7, "max_speed_mbps": 10000, "lan_max_mbps": 2500, "poe": True, "poe_budget_w": 30, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 5000, "max_vlans": 255, "label": "UCG-Fiber"},
    "UX": {"role": "gateway", "ports": 2, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "ids_ips_mbps": 1000, "max_vlans": 64, "label": "UniFi Express"},
    "UXGPRO": {"role": "gateway", "ports": 4, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 3500, "max_vlans": 255, "label": "UXG-Pro"},
    "UXGMAX": {"role": "gateway", "ports": 5, "max_speed_mbps": 2500, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": False, "ids_ips_mbps": 1500, "max_vlans": 64, "label": "UXG-Max"},
    "UXGLITE": {"role": "gateway", "ports": 2, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": False, "ids_ips_mbps": 1000, "max_vlans": 64, "label": "UXG-Lite"},
    "UXGENT": {"role": "gateway", "ports": 4, "max_speed_mbps": 25000, "lan_max_mbps": 25000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 12500, "max_vlans": 255, "label": "UXG-Enterprise"},
    "EFG": {"role": "gateway", "ports": 6, "max_speed_mbps": 25000, "lan_max_mbps": 25000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 12500, "max_vlans": 255, "label": "Enterprise Fortress Gateway (EFG)"},
    "USG": {"role": "gateway", "ports": 3, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": False, "ids_ips_mbps": 85, "max_vlans": 64, "label": "USG-3P"},
    "USGPRO4": {"role": "gateway", "ports": 4, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": False, "ids_ips_mbps": 250, "max_vlans": 64, "label": "USG-Pro-4"},
    # Switches
    "USWFLEXMINI": {"role": "switch", "ports": 5, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "max_vlans": 64, "label": "USW-Flex-Mini"},
    "USWFLEXMINI25G": {"role": "switch", "ports": 5, "max_speed_mbps": 2500, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "max_vlans": 64, "label": "USW-Flex-Mini-2.5G"},
    "USWFLEX": {"role": "switch", "ports": 5, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 46, "sfp_plus": False, "max_vlans": 64, "label": "USW-Flex"},
    "USWFLEX25G8P": {"role": "switch", "ports": 9, "max_speed_mbps": 10000, "lan_max_mbps": 2500, "poe": True, "poe_budget_w": 196, "sfp_plus": True, "max_vlans": 64, "label": "USW-Flex-2.5G-8-PoE"},
    "USWULTRA": {"role": "switch", "ports": 8, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 202, "sfp_plus": False, "max_vlans": 64, "label": "USW-Ultra"},
    "USWLITE8P": {"role": "switch", "ports": 8, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 52, "sfp_plus": False, "max_vlans": 64, "label": "USW-Lite-8-PoE"},
    "USWLITE16P": {"role": "switch", "ports": 16, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 45, "sfp_plus": False, "max_vlans": 64, "label": "USW-Lite-16-PoE"},
    "US8P60": {"role": "switch", "ports": 8, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 42, "sfp_plus": False, "max_vlans": 64, "label": "US-8-60W"},
    "USW16P": {"role": "switch", "ports": 18, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 42, "sfp_plus": False, "max_vlans": 64, "label": "USW-16-PoE"},
    "USW24": {"role": "switch", "ports": 26, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "max_vlans": 64, "label": "USW-24"},
    "USW24P": {"role": "switch", "ports": 26, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 95, "sfp_plus": False, "max_vlans": 64, "label": "USW-24-PoE"},
    "USW48": {"role": "switch", "ports": 52, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "max_vlans": 64, "label": "USW-48"},
    "USW48P": {"role": "switch", "ports": 52, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 195, "sfp_plus": False, "max_vlans": 64, "label": "USW-48-PoE"},
    "USWPRO8P": {"role": "switch", "ports": 10, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 120, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-8-PoE"},
    "USWPRO24": {"role": "switch", "ports": 26, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-24"},
    "USL24P": {"role": "switch", "ports": 26, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 400, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-24-PoE"},
    "USL48P": {"role": "switch", "ports": 52, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 600, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-48-PoE"},
    "USWPROMAX16": {"role": "switch", "ports": 18, "max_speed_mbps": 10000, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-Max-16"},
    "USWPROMAX16P": {"role": "switch", "ports": 18, "max_speed_mbps": 10000, "lan_max_mbps": 2500, "poe": True, "poe_budget_w": 180, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-Max-16-PoE"},
    "USWPROMAX24": {"role": "switch", "ports": 26, "max_speed_mbps": 10000, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-Max-24"},
    "USWPROMAX24P": {"role": "switch", "ports": 26, "max_speed_mbps": 10000, "lan_max_mbps": 2500, "poe": True, "poe_budget_w": 400, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-Max-24-PoE"},
    "USWPROMAX48P": {"role": "switch", "ports": 52, "max_speed_mbps": 10000, "lan_max_mbps": 2500, "poe": True, "poe_budget_w": 720, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-Max-48-PoE"},
    "USL8LP": {"role": "switch", "ports": 10, "max_speed_mbps": 10000, "lan_max_mbps": 2500, "poe": True, "poe_budget_w": 120, "sfp_plus": True, "max_vlans": 255, "label": "USW-Enterprise-8-PoE"},
    "USWENT24P": {"role": "switch", "ports": 26, "max_speed_mbps": 10000, "lan_max_mbps": 2500, "poe": True, "poe_budget_w": 400, "sfp_plus": True, "max_vlans": 255, "label": "USW-Enterprise-24-PoE"},
    "USWENT48P": {"role": "switch", "ports": 52, "max_speed_mbps": 25000, "lan_max_mbps": 2500, "poe": True, "poe_budget_w": 720, "sfp_plus": True, "max_vlans": 255, "label": "USW-Enterprise-48-PoE"},
    "USWAGG": {"role": "switch", "ports": 8, "max_speed_mbps": 10000, "lan_max_mbps": 10000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "max_vlans": 255, "label": "USW-Aggregation"},
    "USWPROAGG": {"role": "switch", "ports": 32, "max_speed_mbps": 25000, "lan_max_mbps": 10000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "max_vlans": 255, "label": "USW-Pro-Aggregation"},
    "USWENTXG24": {"role": "switch", "ports": 26, "max_speed_mbps": 25000, "lan_max_mbps": 10000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "max_vlans": 255, "label": "USW-EnterpriseXG-24"},
    # Access Points
    "U7PRO": {"role": "ap", "ports": 1, "max_speed_mbps": 2500, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U7-Pro"},
    "U7PROMAX": {"role": "ap", "ports": 1, "max_speed_mbps": 2500, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U7-Pro-Max"},
    "U7PROWALL": {"role": "ap", "ports": 1, "max_speed_mbps": 2500, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U7-Pro-Wall"},
    "U7OUTDOOR": {"role": "ap", "ports": 1, "max_speed_mbps": 2500, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U7-Outdoor"},
    "U6ENT": {"role": "ap", "ports": 1, "max_speed_mbps": 2500, "lan_max_mbps": 2500, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U6-Enterprise"},
    "U6ENTIW": {"role": "ap", "ports": 5, "max_speed_mbps": 2500, "lan_max_mbps": 2500, "poe": True, "poe_budget_w": 15, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U6-Enterprise-IW"},
    "U6PRO": {"role": "ap", "ports": 1, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U6-Pro"},
    "U6LR": {"role": "ap", "ports": 1, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U6-LR"},
    "U6LITE": {"role": "ap", "ports": 1, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U6-Lite"},
    "U6PLUS": {"role": "ap", "ports": 1, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U6+"},
    "U6MESH": {"role": "ap", "ports": 1, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U6-Mesh"},
    "U6IW": {"role": "ap", "ports": 5, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": True, "poe_budget_w": 15, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "U6-In-Wall"},
    "UAPACPRO": {"role": "ap", "ports": 2, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "UAP-AC-Pro"},
    "UAPACLITE": {"role": "ap", "ports": 1, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": True, "max_vlans": 64, "label": "UAP-AC-Lite"},
    # Misc / Shadow Gateways / NVR / Power
    "SHADOWUDMPRO": {"role": "gateway", "ports": 11, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 3500, "max_vlans": 255, "label": "Shadow Gateway (UDM-Pro HA)"},
    "SHADOWUDMPROMAX": {"role": "gateway", "ports": 11, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 5000, "max_vlans": 255, "label": "Shadow Gateway (UDM-Pro-Max HA)"},
    "SHADOWEFG": {"role": "gateway", "ports": 6, "max_speed_mbps": 25000, "lan_max_mbps": 25000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "ids_ips_mbps": 12500, "max_vlans": 255, "label": "Shadow Gateway (EFG HA)"},
    "ULTEPRO": {"role": "misc", "ports": 2, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": False, "max_vlans": 64, "label": "U-LTE-Pro Cellular Failover"},
    "UNVR": {"role": "misc", "ports": 2, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "max_vlans": 64, "label": "UniFi NVR (UNVR)"},
    "UNVRPRO": {"role": "misc", "ports": 2, "max_speed_mbps": 10000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": True, "wifi": False, "max_vlans": 64, "label": "UniFi NVR Pro (UNVR-Pro)"},
    "UCKG2P": {"role": "misc", "ports": 1, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": False, "max_vlans": 64, "label": "Cloud Key Gen2+"},
    "USPRPS": {"role": "misc", "ports": 1, "max_speed_mbps": 1000, "lan_max_mbps": 1000, "poe": False, "poe_budget_w": 0, "sfp_plus": False, "wifi": False, "max_vlans": 64, "label": "USP-RPS Redundant Power"},
}


def _infer_device_capabilities(dev: Dict[str, Any]) -> Dict[str, Any]:
    """Infers port count, hardware speed limits, PoE, SFP+, and role from model table or live port_table."""
    model = (dev.get("model") or "").upper().replace("-", "")
    prof = HARDWARE_CAPABILITY_PROFILES.get(model, {})
    port_table = dev.get("port_table") or []
    port_count = len(port_table) if port_table else prof.get("ports", 0)

    has_poe = prof.get("poe")
    if has_poe is None:
        has_poe = any(p.get("port_poe") or p.get("poe_enable") or p.get("poe_mode") for p in port_table)

    has_sfp = prof.get("sfp_plus")
    if has_sfp is None:
        has_sfp = any(
            "sfp" in str(p.get("media", "")).lower() or (p.get("max_speed") or 0) >= 10000
            for p in port_table
        )

    table_max_speed = max((int(p.get("max_speed") or p.get("speed") or 0) for p in port_table), default=0)
    max_speed_mbps = int(prof.get("max_speed_mbps") or table_max_speed or (10000 if has_sfp else 1000))

    role = prof.get("role") or dev.get("type") or "device"
    if model.startswith(("UDM", "UCG", "UXG", "USG", "UDW", "UX")):
        role = "gateway"
    elif model.startswith(("U6", "U7", "UAP")):
        role = "ap"
    elif dev.get("type") in ("udm", "ugw", "uxg"):
        role = "gateway"
    elif dev.get("type") == "usw":
        role = "switch"
    elif dev.get("type") == "uap":
        role = "ap"

    return {
        "model": model or "UNKNOWN",
        "label": prof.get("label") or dev.get("model") or "Unknown",
        "role": role,
        "ports": port_count,
        "max_speed_mbps": max_speed_mbps,
        "lan_max_mbps": int(prof.get("lan_max_mbps") or max_speed_mbps),
        "poe": bool(has_poe),
        "poe_budget_w": int(prof.get("poe_budget_w") or 0),
        "sfp_plus": bool(has_sfp),
        "ids_ips_mbps": int(prof.get("ids_ips_mbps") or 0),
        "max_vlans": int(prof.get("max_vlans") or 64),
    }


def _strip_readonly(obj: Dict[str, Any], extra_strip: Optional[Set[str]] = None) -> Dict[str, Any]:
    """Returns a deep copy of obj without controller-owned metadata keys."""
    skip = READONLY_KEYS | (extra_strip or set())
    return {k: copy.deepcopy(v) for k, v in obj.items() if k not in skip}


def _remap_id(value: Any, id_map: Dict[str, str]) -> Any:
    """Remaps a single ID string if present in id_map."""
    if isinstance(value, str) and value in id_map:
        return id_map[value]
    return value


def _remap_id_list(values: Any, id_map: Dict[str, str]) -> Any:
    """Remaps a list of ID strings using id_map."""
    if not isinstance(values, list):
        return values
    return [_remap_id(v, id_map) for v in values]


class StackProvisioner:
    """
    Synchronizes configuration from a source UniFi raw dataset onto a target UniFi controller.
    Supports --dry-run simulation against a live target or an offline target JSON snapshot.
    """

    def __init__(
        self,
        source_raw: Dict[str, Any],
        target_client: Optional[UniFiClient] = None,
        target_raw: Optional[Dict[str, Any]] = None,
        device_map: Optional[Dict[str, str]] = None,
        dry_run: bool = False,
        include_sections: Optional[Set[str]] = None,
    ) -> None:
        self.source = source_raw
        self.target_client = target_client
        self.target_raw = target_raw
        self.device_map = {k.lower(): v.lower() for k, v in (device_map or {}).items()}
        self.dry_run = dry_run
        self.sections = include_sections if include_sections is not None else set(DEFAULT_SYNC_SECTIONS)

        if not self.dry_run and self.target_client is None:
            raise ValueError("target_client is required when dry_run is False.")

        self.id_map: Dict[str, Dict[str, str]] = {
            "networks": {},
            "port_profiles": {},
            "wlans": {},
        }
        self.report: Dict[str, Any] = {
            "dry_run": self.dry_run,
            "source_host": self.source.get("host", "unknown"),
            "source_site": self.source.get("site", "default"),
            "target_host": (
                self.target_client.host
                if self.target_client
                else (self.target_raw or {}).get("host", "offline-target")
            ),
            "target_site": (
                self.target_client.site
                if self.target_client
                else (self.target_raw or {}).get("site", "default")
            ),
            "sections": {},
            "device_matches": [],
            "warnings": [],
            "errors": [],
        }

    def sync(self) -> Dict[str, Any]:
        """Executes the ordered provisioning pipeline and returns a structured SyncReport."""
        target = self.target_raw
        if target is None:
            assert self.target_client is not None
            logger.info("Fetching current configuration from target %s...", self.target_client.host)
            target = self.target_client.fetch_all()

        compat = check_compatibility(self.source, target, device_map=self.device_map)
        self.report["compatibility"] = compat
        for w in compat.get("warnings", []):
            if w not in self.report["warnings"]:
                self.report["warnings"].append(w)

        if "networks" in self.sections:
            self._sync_networks(target.get("networks", []))
        else:
            self._seed_network_id_map(target.get("networks", []))

        if "port_profiles" in self.sections:
            self._sync_port_profiles(target.get("port_profiles", []))
        else:
            self._seed_profile_id_map(target.get("port_profiles", []))

        if "wlans" in self.sections:
            self._sync_wlans(target.get("wlans", []))

        if "firewall_rules" in self.sections:
            self._sync_firewall_rules(target.get("firewall_rules", []))

        if "traffic_rules" in self.sections:
            self._sync_traffic_rules(target.get("traffic_rules", []))

        if "port_overrides" in self.sections:
            self._sync_port_overrides(target.get("devices", []))

        return self.report

    def _init_section_stats(self, name: str) -> Dict[str, Any]:
        stats: Dict[str, Any] = {"created": [], "updated": [], "skipped": []}
        self.report["sections"][name] = stats
        return stats

    def _seed_network_id_map(self, target_networks: List[Dict[str, Any]]) -> None:
        """Populates network ID mapping when networks section is skipped."""
        by_vlan, by_name = self._index_target_networks(target_networks)
        for src in self.source.get("networks", []):
            src_id = src.get("_id")
            if not src_id:
                continue
            match = self._find_target_network(src, by_vlan, by_name)
            if match and match.get("_id"):
                self.id_map["networks"][src_id] = match["_id"]

    def _seed_profile_id_map(self, target_profiles: List[Dict[str, Any]]) -> None:
        """Populates port profile ID mapping when port_profiles section is skipped."""
        by_name = {p.get("name", "").lower(): p for p in target_profiles if p.get("name")}
        for src in self.source.get("port_profiles", []):
            src_id = src.get("_id")
            name = src.get("name", "").lower()
            if src_id and name in by_name and by_name[name].get("_id"):
                self.id_map["port_profiles"][src_id] = by_name[name]["_id"]

    @staticmethod
    def _index_target_networks(
        target_networks: List[Dict[str, Any]],
    ) -> Tuple[Dict[int, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        by_vlan: Dict[int, Dict[str, Any]] = {}
        by_name: Dict[str, Dict[str, Any]] = {}
        for net in target_networks:
            vlan_raw = net.get("vlan")
            if vlan_raw is not None and str(vlan_raw).isdigit():
                by_vlan[int(vlan_raw)] = net
            elif not net.get("vlan_enabled", False) and net.get("purpose") == "corporate":
                by_vlan.setdefault(1, net)
            if net.get("name"):
                by_name[net["name"].lower()] = net
        return by_vlan, by_name

    @staticmethod
    def _find_target_network(
        src: Dict[str, Any],
        by_vlan: Dict[int, Dict[str, Any]],
        by_name: Dict[str, Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        vlan_raw = src.get("vlan")
        if vlan_raw is not None and str(vlan_raw).isdigit():
            vid = int(vlan_raw)
            if vid in by_vlan:
                return by_vlan[vid]
        elif not src.get("vlan_enabled", False) and 1 in by_vlan:
            return by_vlan[1]
        name = src.get("name", "").lower()
        return by_name.get(name)

    def _sync_networks(self, target_networks: List[Dict[str, Any]]) -> None:
        stats = self._init_section_stats("networks")
        by_vlan, by_name = self._index_target_networks(target_networks)

        for src in self.source.get("networks", []):
            src_id = src.get("_id", "")
            name = src.get("name", f"VLAN {src.get('vlan', '?')}")
            payload = _strip_readonly(src)
            existing = self._find_target_network(src, by_vlan, by_name)

            try:
                if existing and existing.get("_id"):
                    target_id = existing["_id"]
                    if not self.dry_run:
                        assert self.target_client is not None
                        self.target_client.update_network(target_id, payload)
                    if src_id:
                        self.id_map["networks"][src_id] = target_id
                    stats["updated"].append(name)
                else:
                    if self.dry_run:
                        new_id = f"dry_run_net_{src.get('vlan', name)}"
                    else:
                        assert self.target_client is not None
                        created = self.target_client.create_network(payload)
                        new_id = created.get("_id", "")
                    if src_id and new_id:
                        self.id_map["networks"][src_id] = new_id
                    stats["created"].append(name)
            except Exception as exc:
                self.report["errors"].append(f"Network '{name}': {exc}")

    def _sync_port_profiles(self, target_profiles: List[Dict[str, Any]]) -> None:
        stats = self._init_section_stats("port_profiles")
        by_name = {p.get("name", "").lower(): p for p in target_profiles if p.get("name")}
        net_map = self.id_map["networks"]

        for src in self.source.get("port_profiles", []):
            src_id = src.get("_id", "")
            name = src.get("name", "Unnamed Profile")
            payload = _strip_readonly(src)

            for key in ("native_networkconf_id", "voice_networkconf_id"):
                if payload.get(key):
                    payload[key] = _remap_id(payload[key], net_map)
            for key in ("tagged_networkconf_ids", "excluded_networkconf_ids"):
                if key in payload:
                    payload[key] = _remap_id_list(payload[key], net_map)

            existing = by_name.get(name.lower())
            try:
                if existing and existing.get("_id"):
                    target_id = existing["_id"]
                    if not self.dry_run:
                        assert self.target_client is not None
                        self.target_client.update_port_profile(target_id, payload)
                    if src_id:
                        self.id_map["port_profiles"][src_id] = target_id
                    stats["updated"].append(name)
                else:
                    if self.dry_run:
                        new_id = f"dry_run_prof_{name}"
                    else:
                        assert self.target_client is not None
                        created = self.target_client.create_port_profile(payload)
                        new_id = created.get("_id", "")
                    if src_id and new_id:
                        self.id_map["port_profiles"][src_id] = new_id
                    stats["created"].append(name)
            except Exception as exc:
                self.report["errors"].append(f"Port profile '{name}': {exc}")

    def _sync_wlans(self, target_wlans: List[Dict[str, Any]]) -> None:
        stats = self._init_section_stats("wlans")
        by_name = {w.get("name", "").lower(): w for w in target_wlans if w.get("name")}
        net_map = self.id_map["networks"]

        for src in self.source.get("wlans", []):
            name = src.get("name", "Unnamed SSID")
            # Strip ap_group_ids / usergroup_id since those IDs are controller-specific
            payload = _strip_readonly(src, extra_strip={"ap_group_ids", "usergroup_id", "wlan_band"})
            if payload.get("networkconf_id"):
                payload["networkconf_id"] = _remap_id(payload["networkconf_id"], net_map)

            existing = by_name.get(name.lower())
            try:
                if existing and existing.get("_id"):
                    target_id = existing["_id"]
                    if existing.get("ap_group_ids"):
                        payload["ap_group_ids"] = existing["ap_group_ids"]
                    if not self.dry_run:
                        assert self.target_client is not None
                        self.target_client.update_wlan(target_id, payload)
                    stats["updated"].append(name)
                else:
                    if not payload.get("x_passphrase") and payload.get("security") not in (None, "open"):
                        self.report["warnings"].append(
                            f"WLAN '{name}': passphrase not present in source export; "
                            "target creation may require x_passphrase if security != open."
                        )
                    if not self.dry_run:
                        assert self.target_client is not None
                        self.target_client.create_wlan(payload)
                    stats["created"].append(name)
            except Exception as exc:
                self.report["errors"].append(f"WLAN '{name}': {exc}")

    def _sync_firewall_rules(self, target_rules: List[Dict[str, Any]]) -> None:
        stats = self._init_section_stats("firewall_rules")
        by_name = {r.get("name", "").lower(): r for r in target_rules if r.get("name")}
        net_map = self.id_map["networks"]

        for src in self.source.get("firewall_rules", []):
            name = src.get("name", f"Rule {src.get('rule_index', '?')}")
            payload = _strip_readonly(src)
            for key in ("src_networkconf_id", "dst_networkconf_id"):
                if payload.get(key):
                    payload[key] = _remap_id(payload[key], net_map)

            existing = by_name.get(name.lower())
            try:
                if existing and existing.get("_id"):
                    if not self.dry_run:
                        assert self.target_client is not None
                        self.target_client.update_firewall_rule(existing["_id"], payload)
                    stats["updated"].append(name)
                else:
                    if not self.dry_run:
                        assert self.target_client is not None
                        self.target_client.create_firewall_rule(payload)
                    stats["created"].append(name)
            except Exception as exc:
                self.report["errors"].append(f"Firewall rule '{name}': {exc}")

    def _sync_traffic_rules(self, target_rules: List[Dict[str, Any]]) -> None:
        stats = self._init_section_stats("traffic_rules")
        by_desc = {
            (r.get("description") or r.get("name") or "").lower(): r
            for r in target_rules
            if (r.get("description") or r.get("name"))
        }
        net_map = self.id_map["networks"]

        for src in self.source.get("traffic_rules", []):
            label = src.get("description") or src.get("name") or "Traffic Rule"
            payload = _strip_readonly(src)
            if isinstance(payload.get("network_ids"), list):
                payload["network_ids"] = _remap_id_list(payload["network_ids"], net_map)

            existing = by_desc.get(label.lower())
            try:
                if existing and existing.get("_id"):
                    if not self.dry_run:
                        assert self.target_client is not None
                        self.target_client.update_traffic_rule(existing["_id"], payload)
                    stats["updated"].append(label)
                else:
                    if not self.dry_run:
                        assert self.target_client is not None
                        self.target_client.create_traffic_rule(payload)
                    stats["created"].append(label)
            except Exception as exc:
                self.report["errors"].append(f"Traffic rule '{label}': {exc}")

    def _match_target_device(
        self,
        src_dev: Dict[str, Any],
        target_devices: List[Dict[str, Any]],
        src_model_counts: Dict[str, int],
        tgt_model_counts: Dict[str, int],
    ) -> Tuple[Optional[Dict[str, Any]], str]:
        """Matches a source device to a target device via explicit map, name, or unique model."""
        src_mac = (src_dev.get("mac") or "").lower()
        src_name = (src_dev.get("name") or "").lower()
        src_model = (src_dev.get("model") or "").upper()

        tgt_by_mac = {(d.get("mac") or "").lower(): d for d in target_devices if d.get("mac")}
        tgt_by_name = {(d.get("name") or "").lower(): d for d in target_devices if d.get("name")}

        # 1. Explicit device_map (MAC or name)
        mapped_key = self.device_map.get(src_mac) or self.device_map.get(src_name)
        if mapped_key:
            if mapped_key in tgt_by_mac:
                return tgt_by_mac[mapped_key], "device_map(mac)"
            if mapped_key in tgt_by_name:
                return tgt_by_name[mapped_key], "device_map(name)"

        # 2. Exact name match
        if src_name and src_name in tgt_by_name:
            return tgt_by_name[src_name], "exact_name"

        # 3. Unique model match (1-to-1)
        if src_model and src_model_counts.get(src_model) == 1 and tgt_model_counts.get(src_model) == 1:
            for d in target_devices:
                if (d.get("model") or "").upper() == src_model:
                    return d, "unique_model"

        return None, "unmatched"

    def _sync_port_overrides(self, target_devices: List[Dict[str, Any]]) -> None:
        stats = self._init_section_stats("port_overrides")
        net_map = self.id_map["networks"]
        prof_map = self.id_map["port_profiles"]

        src_devices = self.source.get("devices", [])
        src_model_counts: Dict[str, int] = {}
        for d in src_devices:
            m = (d.get("model") or "").upper()
            if m:
                src_model_counts[m] = src_model_counts.get(m, 0) + 1

        tgt_model_counts: Dict[str, int] = {}
        for d in target_devices:
            m = (d.get("model") or "").upper()
            if m:
                tgt_model_counts[m] = tgt_model_counts.get(m, 0) + 1

        for src_dev in src_devices:
            overrides = src_dev.get("port_overrides") or []
            if not overrides and src_dev.get("port_table"):
                override_keys = (
                    "port_idx",
                    "name",
                    "portconf_id",
                    "native_networkconf_id",
                    "voice_networkconf_id",
                    "tagged_vlan_mgmt",
                    "tagged_networkconf_ids",
                    "excluded_networkconf_ids",
                    "op_mode",
                    "poe_mode",
                    "forward",
                    "isolation",
                )
                for p in src_dev["port_table"]:
                    if any(
                        k in p
                        for k in (
                            "portconf_id",
                            "native_networkconf_id",
                            "tagged_vlan_mgmt",
                            "tagged_networkconf_ids",
                            "excluded_networkconf_ids",
                        )
                    ) or p.get("enable") is False:
                        ov = {k: p[k] for k in override_keys if k in p}
                        if p.get("enable") is False:
                            ov["op_mode"] = "disabled"
                        overrides.append(ov)

            if not overrides:
                continue

            src_label = src_dev.get("name") or src_dev.get("mac") or "Unknown Device"
            tgt_dev, match_reason = self._match_target_device(
                src_dev, target_devices, src_model_counts, tgt_model_counts
            )
            if not tgt_dev or not tgt_dev.get("_id"):
                stats["skipped"].append(src_label)
                self.report["warnings"].append(
                    f"Device '{src_label}' ({src_dev.get('model', '?')}): no matching target device "
                    "found for port_overrides (use --device-map to map MACs/names)."
                )
                continue

            tgt_label = tgt_dev.get("name") or tgt_dev.get("mac") or tgt_dev["_id"]
            sc = _infer_device_capabilities(src_dev)
            tc = _infer_device_capabilities(tgt_dev)
            if sc["role"] != tc["role"]:
                stats["skipped"].append(src_label)
                self.report["errors"].append(
                    f"Blocked incompatible hardware mapping: '{src_label}' ({sc['role']}) "
                    f"cannot be applied to '{tgt_label}' ({tc['role']})."
                )
                continue

            filtered_overrides: List[Dict[str, Any]] = []
            for ov in overrides:
                pidx = int(ov.get("port_idx") or 0)
                if tc["ports"] > 0 and pidx > tc["ports"]:
                    self.report["warnings"].append(
                        f"Skipped port #{pidx} on '{tgt_label}' ({tc['label']}): exceeds hardware port limit ({tc['ports']})."
                    )
                    continue
                if ov.get("poe_mode") not in (None, "", "off") and not tc["poe"]:
                    ov = {**ov, "poe_mode": "off"}
                    self.report["warnings"].append(
                        f"Stripped PoE on port #{pidx} for '{tgt_label}' ({tc['label']}): target does not support PoE."
                    )
                filtered_overrides.append(ov)

            self.report["device_matches"].append(
                {
                    "source": src_label,
                    "target": tgt_label,
                    "method": match_reason,
                    "ports": len(filtered_overrides),
                }
            )

            remapped_overrides: List[Dict[str, Any]] = []
            for ov in filtered_overrides:
                ov_copy = copy.deepcopy(ov)
                if ov_copy.get("portconf_id"):
                    ov_copy["portconf_id"] = _remap_id(ov_copy["portconf_id"], prof_map)
                if ov_copy.get("native_networkconf_id"):
                    ov_copy["native_networkconf_id"] = _remap_id(ov_copy["native_networkconf_id"], net_map)
                if ov_copy.get("voice_networkconf_id"):
                    ov_copy["voice_networkconf_id"] = _remap_id(ov_copy["voice_networkconf_id"], net_map)
                if "tagged_networkconf_ids" in ov_copy:
                    ov_copy["tagged_networkconf_ids"] = _remap_id_list(
                        ov_copy["tagged_networkconf_ids"], net_map
                    )
                if "excluded_networkconf_ids" in ov_copy:
                    ov_copy["excluded_networkconf_ids"] = _remap_id_list(
                        ov_copy["excluded_networkconf_ids"], net_map
                    )
                remapped_overrides.append(ov_copy)

            try:
                if not self.dry_run:
                    assert self.target_client is not None
                    self.target_client.update_device(
                        tgt_dev["_id"], {"port_overrides": remapped_overrides}
                    )
                stats["updated"].append(f"{src_label} -> {tgt_label} ({len(remapped_overrides)} ports)")
            except Exception as exc:
                self.report["errors"].append(f"Device '{tgt_label}' port_overrides: {exc}")


def print_sync_report(report: Dict[str, Any]) -> None:
    """Prints a human-readable summary of a StackProvisioner sync run."""
    mode = "DRY-RUN PREVIEW" if report.get("dry_run") else "LIVE PROVISIONING"
    print("\n" + "=" * 78)
    print(f" UniFi Stack Provisioner [{mode}]")
    print(f" Source: {report['source_site']} @ {report['source_host']}")
    print(f" Target: {report['target_site']} @ {report['target_host']}")
    print("=" * 78)
    for section, stats in report.get("sections", {}).items():
        c = len(stats.get("created", []))
        u = len(stats.get("updated", []))
        s = len(stats.get("skipped", []))
        print(f" {section:<18} | Created: {c:<4} | Updated: {u:<4} | Skipped: {s:<4}")
    if report.get("device_matches"):
        print("-" * 78)
        print(" Device Port-Override Mappings:")
        for m in report["device_matches"]:
            print(f"  - {m['source']} -> {m['target']} [{m['method']}, {m['ports']} port(s)]")
    if report.get("warnings"):
        print("-" * 78)
        print(" Warnings:")
        for w in report["warnings"]:
            print(f"  ! {w}")
    if report.get("errors"):
        print("-" * 78)
        print(" Errors:")
        for e in report["errors"]:
            print(f"  x {e}")
    print("=" * 78 + "\n")


def _network_id_to_vlan_map(networks: List[Dict[str, Any]]) -> Dict[str, int]:
    """Maps controller network _id -> integer VLAN ID."""
    mapping: Dict[str, int] = {}
    for net in networks:
        nid = net.get("_id")
        if not nid:
            continue
        vlan_raw = net.get("vlan")
        if vlan_raw is not None and str(vlan_raw).isdigit():
            mapping[nid] = int(vlan_raw)
        elif not net.get("vlan_enabled", False) and net.get("purpose") == "corporate":
            mapping[nid] = 1
    return mapping


def export_config_template(raw_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Exports existing VLANs and switch port profiles from raw controller data into a
    clean, human-editable template using VLAN IDs (instead of controller-specific _ids).
    """
    networks = raw_data.get("networks", [])
    profiles = raw_data.get("port_profiles", [])
    id_to_vlan = _network_id_to_vlan_map(networks)

    vlans_out: List[Dict[str, Any]] = []
    for net in networks:
        vid = id_to_vlan.get(net.get("_id", ""))
        if vid is None and net.get("purpose") == "wan":
            continue
        entry: Dict[str, Any] = {
            "vlan": vid if vid is not None else net.get("vlan", 1),
            "name": net.get("name", "Unnamed"),
            "purpose": net.get("purpose", "corporate"),
            "ip_subnet": net.get("ip_subnet", ""),
            "dhcpd_enabled": bool(net.get("dhcpd_enabled", False)),
        }
        for opt_key in (
            "dhcpd_start",
            "dhcpd_stop",
            "domain_name",
            "igmp_snooping",
            "network_isolation_enabled",
            "internet_access_enabled",
        ):
            if opt_key in net:
                entry[opt_key] = net[opt_key]
        vlans_out.append(entry)

    profiles_out: List[Dict[str, Any]] = []
    for prof in profiles:
        p_entry: Dict[str, Any] = {
            "name": prof.get("name", "Unnamed Profile"),
            "forward": prof.get("forward", "customize"),
        }
        if prof.get("native_networkconf_id") in id_to_vlan:
            p_entry["native_vlan"] = id_to_vlan[prof["native_networkconf_id"]]
        if prof.get("voice_networkconf_id") in id_to_vlan:
            p_entry["voice_vlan"] = id_to_vlan[prof["voice_networkconf_id"]]
        if prof.get("tagged_vlan_mgmt"):
            p_entry["tagged_vlan_mgmt"] = prof["tagged_vlan_mgmt"]
        if prof.get("tagged_networkconf_ids"):
            p_entry["tagged_vlans"] = [
                id_to_vlan[i] for i in prof["tagged_networkconf_ids"] if i in id_to_vlan
            ]
        if prof.get("excluded_networkconf_ids"):
            p_entry["excluded_vlans"] = [
                id_to_vlan[i] for i in prof["excluded_networkconf_ids"] if i in id_to_vlan
            ]
        for opt_key in ("poe_mode", "op_mode", "isolation", "stormctrl_bcast_enabled"):
            if opt_key in prof:
                p_entry[opt_key] = prof[opt_key]
        profiles_out.append(p_entry)

    return {
        "source_host": raw_data.get("host", "unknown"),
        "source_site": raw_data.get("site", "default"),
        "vlans": vlans_out,
        "port_profiles": profiles_out,
    }


def generate_starter_template() -> Dict[str, Any]:
    """Returns a starter preconfiguration template for VLANs and switch port profiles."""
    return {
        "vlans": [
            {
                "vlan": 10,
                "name": "Corporate LAN",
                "purpose": "corporate",
                "ip_subnet": "10.10.10.1/24",
                "dhcpd_enabled": True,
                "dhcpd_start": "10.10.10.50",
                "dhcpd_stop": "10.10.10.240",
                "domain_name": "corp.lan",
            },
            {
                "vlan": 30,
                "name": "IoT & Smart Home",
                "purpose": "corporate",
                "ip_subnet": "10.10.30.1/24",
                "dhcpd_enabled": True,
                "dhcpd_start": "10.10.30.50",
                "dhcpd_stop": "10.10.30.250",
                "network_isolation_enabled": True,
            },
        ],
        "port_profiles": [
            {
                "name": "Corporate Access Port",
                "forward": "customize",
                "native_vlan": 10,
                "tagged_vlan_mgmt": "block_all",
                "poe_mode": "auto",
            },
            {
                "name": "AP Trunk (Mgmt + Corp + IoT)",
                "forward": "customize",
                "native_vlan": 1,
                "tagged_vlan_mgmt": "custom",
                "tagged_vlans": [10, 30],
                "poe_mode": "auto",
            },
        ],
    }


def build_raw_from_template(
    template: Dict[str, Any],
    existing_raw: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Converts a declarative preconfiguration template (with human-friendly VLAN IDs/names)
    into a normalized raw dataset suitable for StackProvisioner.
    Any VLANs referenced by port profiles that are not in template['vlans'] are resolved
    against existing_raw['networks'] if available.
    """
    existing_nets = (existing_raw or {}).get("networks", [])
    vlan_to_synth_id: Dict[int, str] = {}
    name_to_synth_id: Dict[str, str] = {}

    networks_out: List[Dict[str, Any]] = []
    # Seed lookup from existing controller networks first (in case a profile references VLAN 1, etc.)
    for net in existing_nets:
        nid = net.get("_id")
        if not nid:
            continue
        vlan_raw = net.get("vlan")
        vid = int(vlan_raw) if (vlan_raw is not None and str(vlan_raw).isdigit()) else (
            1 if (not net.get("vlan_enabled", False) and net.get("purpose") == "corporate") else None
        )
        if vid is not None:
            vlan_to_synth_id[vid] = nid
        if net.get("name"):
            name_to_synth_id[net["name"].lower()] = nid

    for idx, v in enumerate(template.get("vlans", [])):
        vid = int(v.get("vlan", 1))
        name = v.get("name", f"VLAN {vid}")
        synth_id = vlan_to_synth_id.get(vid) or f"tpl_net_{vid}_{idx}"
        net_obj: Dict[str, Any] = {
            "_id": synth_id,
            "name": name,
            "purpose": v.get("purpose", "corporate"),
            "vlan_enabled": vid != 1,
            "vlan": vid,
        }
        for key, val in v.items():
            if key not in ("vlan", "name", "purpose"):
                net_obj[key] = val
        networks_out.append(net_obj)
        vlan_to_synth_id[vid] = synth_id
        name_to_synth_id[name.lower()] = synth_id

    def _resolve_vlan_ref(ref: Any) -> Optional[str]:
        if isinstance(ref, int) or (isinstance(ref, str) and ref.isdigit()):
            return vlan_to_synth_id.get(int(ref))
        if isinstance(ref, str):
            return name_to_synth_id.get(ref.lower())
        return None

    profiles_out: List[Dict[str, Any]] = []
    for idx, p in enumerate(template.get("port_profiles", [])):
        p_obj: Dict[str, Any] = {
            "_id": f"tpl_prof_{idx}",
            "name": p.get("name", f"Profile {idx + 1}"),
            "forward": p.get("forward", "customize"),
        }
        if "native_vlan" in p:
            nid = _resolve_vlan_ref(p["native_vlan"])
            if nid:
                p_obj["native_networkconf_id"] = nid
        if "voice_vlan" in p:
            vid_ref = _resolve_vlan_ref(p["voice_vlan"])
            if vid_ref:
                p_obj["voice_networkconf_id"] = vid_ref
        if "tagged_vlans" in p:
            p_obj["tagged_networkconf_ids"] = [
                nid for ref in p["tagged_vlans"] if (nid := _resolve_vlan_ref(ref)) is not None
            ]
        if "excluded_vlans" in p:
            p_obj["excluded_networkconf_ids"] = [
                nid for ref in p["excluded_vlans"] if (nid := _resolve_vlan_ref(ref)) is not None
            ]
        for key, val in p.items():
            if key not in (
                "name",
                "forward",
                "native_vlan",
                "voice_vlan",
                "tagged_vlans",
                "excluded_vlans",
            ):
                p_obj[key] = val
        profiles_out.append(p_obj)

    return {
        "host": template.get("source_host", "preconfig-template"),
        "site": template.get("source_site", "default"),
        "networks": networks_out,
        "port_profiles": profiles_out,
        "wlans": [],
        "firewall_rules": [],
        "traffic_rules": [],
        "devices": [],
    }


def print_vlans_table(raw_data: Dict[str, Any]) -> None:
    """Prints a formatted table of existing VLANs / networks from raw controller data."""
    networks = raw_data.get("networks", [])
    id_to_vlan = _network_id_to_vlan_map(networks)
    print("\n" + "=" * 92)
    print(f" Existing VLANs / Networks — Site: {raw_data.get('site', 'default')} ({raw_data.get('host', 'unknown')})")
    print("=" * 92)
    print(f" {'VLAN':<6} {'Name':<26} {'Subnet':<19} {'Purpose':<11} {'DHCP':<6} {'Isolated':<9} {'Controller _id'}")
    print("-" * 92)
    for net in networks:
        vid = id_to_vlan.get(net.get("_id", ""), net.get("vlan", "-"))
        name = str(net.get("name", ""))[:25]
        subnet = str(net.get("ip_subnet", "-"))[:18]
        purpose = str(net.get("purpose", "-"))[:10]
        dhcp = "Yes" if net.get("dhcpd_enabled") else "No"
        isolated = "Yes" if net.get("network_isolation_enabled") else "No"
        nid = str(net.get("_id", "-"))
        print(f" {str(vid):<6} {name:<26} {subnet:<19} {purpose:<11} {dhcp:<6} {isolated:<9} {nid}")
    print("=" * 92 + "\n")


def print_port_profiles_table(raw_data: Dict[str, Any]) -> None:
    """Prints a formatted table of existing switch port profiles with resolved VLAN IDs."""
    networks = raw_data.get("networks", [])
    profiles = raw_data.get("port_profiles", [])
    id_to_vlan = _network_id_to_vlan_map(networks)

    def _fmt_vids(ids: Any) -> str:
        if not isinstance(ids, list) or not ids:
            return "-"
        return ",".join(str(id_to_vlan.get(i, i)) for i in ids)

    print("\n" + "=" * 98)
    print(f" Existing Switch Port Profiles — Site: {raw_data.get('site', 'default')} ({raw_data.get('host', 'unknown')})")
    print("=" * 98)
    print(f" {'Name':<32} {'Forward':<11} {'Native':<8} {'Tagged':<16} {'Excluded':<16} {'Controller _id'}")
    print("-" * 98)
    for prof in profiles:
        name = str(prof.get("name", ""))[:31]
        fwd = str(prof.get("forward", "-"))[:10]
        nat_id = prof.get("native_networkconf_id", "")
        native = str(id_to_vlan.get(nat_id, nat_id or "-"))[:7]
        tagged = _fmt_vids(prof.get("tagged_networkconf_ids"))[:15]
        excluded = _fmt_vids(prof.get("excluded_networkconf_ids"))[:15]
        pid = str(prof.get("_id", "-"))
        print(f" {name:<32} {fwd:<11} {native:<8} {tagged:<16} {excluded:<16} {pid}")
    print("=" * 98 + "\n")


def check_compatibility(
    source_raw: Dict[str, Any],
    target_raw: Dict[str, Any],
    device_map: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Performs a pre-flight hardware & controller compatibility check between a source stack
    and a target controller/hardware stack (gateways, Cloud Keys, switches, APs, PoE, port counts).
    """
    src_devices = source_raw.get("devices", [])
    tgt_devices = target_raw.get("devices", [])
    norm_map = {k.lower(): v.lower() for k, v in (device_map or {}).items()}

    checks: List[Dict[str, str]] = []
    warnings: List[str] = []
    blocking_issues: List[str] = []
    device_comparisons: List[Dict[str, Any]] = []

    # 1. Gateway / Controller Role Comparison
    src_gw = next((d for d in src_devices if _infer_device_capabilities(d)["role"] == "gateway"), None)
    tgt_gw = next((d for d in tgt_devices if _infer_device_capabilities(d)["role"] == "gateway"), None)

    if src_gw and not tgt_gw:
        msg = (
            f"Source has gateway '{src_gw.get('name', src_gw.get('model', 'Gateway'))}' "
            f"({src_gw.get('model', '?')}), but target has no adopted gateway "
            "(e.g. standalone Cloud Key / Network Server). Logical VLANs, profiles, SSIDs, and "
            "rules will transfer, but gateway port_overrides will be skipped."
        )
        warnings.append(msg)
        checks.append({"name": "Gateway / Controller Parity", "status": "warning", "detail": msg})
    elif src_gw and tgt_gw:
        sc = _infer_device_capabilities(src_gw)
        tc = _infer_device_capabilities(tgt_gw)
        if sc["model"] != tc["model"]:
            msg = (
                f"Cross-model gateway migration: {sc['label']} ({sc['ports']} ports) -> "
                f"{tc['label']} ({tc['ports']} ports). Logical configs are compatible; "
                "verify gateway port_overrides or map ports manually."
            )
            warnings.append(msg)
            checks.append({"name": "Gateway / Controller Parity", "status": "warning", "detail": msg})
        else:
            checks.append({
                "name": "Gateway / Controller Parity",
                "status": "ok",
                "detail": f"Matching gateway model: {tc['label']}",
            })
    else:
        checks.append({
            "name": "Gateway / Controller Parity",
            "status": "ok",
            "detail": "Logical network/VLAN configuration is controller-agnostic.",
        })

    # 2. Per-Device Port Count, PoE & SFP+ Comparison
    src_model_counts: Dict[str, int] = {}
    for d in src_devices:
        m = (d.get("model") or "").upper()
        if m:
            src_model_counts[m] = src_model_counts.get(m, 0) + 1
    tgt_model_counts: Dict[str, int] = {}
    for d in tgt_devices:
        m = (d.get("model") or "").upper()
        if m:
            tgt_model_counts[m] = tgt_model_counts.get(m, 0) + 1

    tgt_by_mac = {(d.get("mac") or "").lower(): d for d in tgt_devices if d.get("mac")}
    tgt_by_name = {(d.get("name") or "").lower(): d for d in tgt_devices if d.get("name")}

    for src_dev in src_devices:
        src_name = src_dev.get("name") or src_dev.get("mac") or "Unknown"
        src_mac = (src_dev.get("mac") or "").lower()
        src_model = (src_dev.get("model") or "").upper()
        mapped_key = norm_map.get(src_mac) or norm_map.get(src_name.lower())

        tgt_dev = None
        if mapped_key:
            tgt_dev = tgt_by_mac.get(mapped_key) or tgt_by_name.get(mapped_key)
        elif src_name.lower() in tgt_by_name:
            tgt_dev = tgt_by_name[src_name.lower()]
        elif src_model and src_model_counts.get(src_model) == 1 and tgt_model_counts.get(src_model) == 1:
            tgt_dev = next((d for d in tgt_devices if (d.get("model") or "").upper() == src_model), None)

        if not tgt_dev:
            continue

        sc = _infer_device_capabilities(src_dev)
        tc = _infer_device_capabilities(tgt_dev)
        overrides = src_dev.get("port_overrides") or src_dev.get("port_table") or []
        max_port_idx = max((int(p.get("port_idx") or 0) for p in overrides), default=0)
        uses_poe = any(
            p.get("poe_mode") not in (None, "", "off")
            for p in overrides
        )

        dev_status = "ok"
        notes: List[str] = []
        if sc["role"] != tc["role"]:
            dev_status = "error"
            note = (
                f"Incompatible hardware role: '{src_name}' ({sc['label']}, {sc['role']}) "
                f"cannot be mapped onto '{tgt_dev.get('name', '?')}' ({tc['label']}, {tc['role']})."
            )
            notes.append(note)
            blocking_issues.append(note)

        if tc["ports"] > 0 and max_port_idx > tc["ports"]:
            dev_status = "warning" if dev_status != "error" else "error"
            note = (
                f"Source '{src_name}' ({sc['label']}) references port #{max_port_idx}, "
                f"but target '{tgt_dev.get('name', '?')}' ({tc['label']}) only has {tc['ports']} ports."
            )
            notes.append(note)
            warnings.append(note)

        max_req_speed = max((int(p.get("speed") or 0) for p in overrides), default=0)
        if tc["max_speed_mbps"] > 0 and max_req_speed > tc["max_speed_mbps"]:
            dev_status = "error"
            note = (
                f"Speed limit exceeded: '{src_name}' uses {max_req_speed} Mbps, "
                f"exceeding '{tgt_dev.get('name', '?')}' ({tc['label']}) hardware limit of {tc['max_speed_mbps']} Mbps."
            )
            notes.append(note)
            blocking_issues.append(note)

        if uses_poe and not tc["poe"]:
            dev_status = "warning" if dev_status != "error" else "error"
            note = (
                f"Source '{src_name}' uses PoE port settings, but target '{tgt_dev.get('name', '?')}' "
                f"({tc['label']}) does not support PoE."
            )
            notes.append(note)
            warnings.append(note)

        if sc["sfp_plus"] and not tc["sfp_plus"]:
            dev_status = "warning" if dev_status != "error" else "error"
            note = (
                f"Source '{src_name}' ({sc['label']}) has SFP+ 10G ports, while target "
                f"'{tgt_dev.get('name', '?')}' ({tc['label']}) lacks SFP+ ports."
            )
            notes.append(note)
            warnings.append(note)

        device_comparisons.append({
            "source_name": src_name,
            "source_model": sc["label"],
            "source_ports": sc["ports"],
            "target_name": tgt_dev.get("name") or tgt_dev.get("mac") or "?",
            "target_model": tc["label"],
            "target_ports": tc["ports"],
            "status": dev_status,
            "notes": notes,
        })

    # 3. Feature & API Parity Checks
    if source_raw.get("traffic_rules"):
        checks.append({
            "name": "v2 Traffic Rules",
            "status": "info",
            "detail": (
                f"Source has {len(source_raw['traffic_rules'])} v2 traffic rule(s). "
                "Requires UniFi Network 7.3+ / UniFi OS on target (older Gen1 Cloud Keys may reject v2 rules)."
            ),
        })

    non_open_wlans = [
        w for w in source_raw.get("wlans", [])
        if w.get("security") not in (None, "open") and not w.get("x_passphrase")
    ]
    if non_open_wlans:
        msg = (
            f"{len(non_open_wlans)} protected WLAN(s) lack 'x_passphrase' in the source export; "
            "new SSID creation on target may require supplying WiFi passphrases."
        )
        warnings.append(msg)
        checks.append({"name": "WLAN Passphrases", "status": "warning", "detail": msg})

    # 4. Multi-WAN Capacity Check
    src_isps = (source_raw.get("wan_config") or {}).get("isps") or []
    tgt_max_isps = int((target_raw.get("wan_config") or {}).get("max_supported_isps") or 8)
    if len(src_isps) > tgt_max_isps:
        msg = f"Source defines {len(src_isps)} WAN ISPs, exceeding target capacity ({tgt_max_isps})."
        blocking_issues.append(msg)
        checks.append({"name": "Multi-WAN Capacity", "status": "error", "detail": msg})

    overall = "incompatible" if blocking_issues else ("compatible_with_warnings" if warnings else "compatible")
    return {
        "compatible": len(blocking_issues) == 0,
        "status": overall,
        "checks": checks,
        "device_comparisons": device_comparisons,
        "warnings": warnings,
        "blocking_issues": blocking_issues,
    }


def print_compatibility_report(compat: Dict[str, Any]) -> None:
    """Prints a human-readable hardware & controller compatibility report."""
    status_label = {
        "compatible": "COMPATIBLE",
        "compatible_with_warnings": "COMPATIBLE (WITH WARNINGS)",
        "incompatible": "INCOMPATIBLE",
    }.get(compat.get("status", ""), "UNKNOWN")

    print("\n" + "=" * 78)
    print(f" Hardware & Controller Compatibility Check [{status_label}]")
    print("=" * 78)
    for chk in compat.get("checks", []):
        tag = {"ok": "OK", "warning": "WARN", "info": "INFO", "error": "ERR"}.get(chk["status"], "INFO")
        print(f" [{tag:<4}] {chk['name']}: {chk['detail']}")
    if compat.get("device_comparisons"):
        print("-" * 78)
        print(" Matched Hardware Comparisons:")
        for dc in compat["device_comparisons"]:
            print(
                f"  - {dc['source_name']} ({dc['source_model']}, {dc['source_ports']}p) -> "
                f"{dc['target_name']} ({dc['target_model']}, {dc['target_ports']}p) [{dc['status'].upper()}]"
            )
            for n in dc.get("notes", []):
                print(f"      ! {n}")
    if compat.get("blocking_issues"):
        print("-" * 78)
        print(" Blocking Issues:")
        for b in compat["blocking_issues"]:
            print(f"  x {b}")
    print("=" * 78 + "\n")
