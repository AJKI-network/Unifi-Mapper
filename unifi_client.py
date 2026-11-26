"""
UniFi OS Console API Client & Demo Data Generator.
Supports both API Key (X-API-KEY) and Local Admin Username/Password authentication.
Uses Python's built-in `urllib.request` & `http.cookiejar` (or `requests` if installed)
so it runs out-of-the-box with zero external dependencies required.
"""

from __future__ import annotations

import http.cookiejar
import json
import logging
import ssl
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

logger = logging.getLogger("unifi_mapper")


class UniFiAuthError(Exception):
    """Raised when authentication with the UniFi controller fails."""


class UniFiClient:
    """
    Client for interacting with UniFi OS Console (UDM / UDM Pro / UCG / Cloud Key Gen2+)
    and fallback support for legacy controllers if needed.
    """

    def __init__(
        self,
        host: str,
        site: str = "default",
        api_key: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        verify_ssl: bool = False,
        timeout: int = 20,
    ) -> None:
        self.host = host.rstrip("/")
        if not self.host.startswith(("http://", "https://")):
            self.host = f"https://{self.host}"
        self.site = site
        self.api_key = api_key
        self.username = username
        self.password = password
        self.verify_ssl = verify_ssl
        self.timeout = timeout
        self.is_unifi_os = True

        self.cookie_jar = http.cookiejar.CookieJar()
        self.ssl_context = ssl.create_default_context()
        if not self.verify_ssl:
            self.ssl_context.check_hostname = False
            self.ssl_context.verify_mode = ssl.CERT_NONE

        self.opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=self.ssl_context),
            urllib.request.HTTPCookieProcessor(self.cookie_jar),
        )

        self.headers: Dict[str, str] = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "UniFi-VLAN-Layer-Mapper/1.0",
        }
        if self.api_key:
            self.headers["X-API-KEY"] = self.api_key

    def _raw_http(
        self,
        method: str,
        url: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> tuple[int, Dict[str, str], str]:
        data_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data_bytes, method=method)
        for k, v in self.headers.items():
            req.add_header(k, v)

        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                status = resp.getcode()
                resp_headers = {k.lower(): v for k, v in resp.info().items()}
                body = resp.read().decode("utf-8", errors="replace")
                return status, resp_headers, body
        except urllib.error.HTTPError as err:
            resp_headers = {k.lower(): v for k, v in err.headers.items()} if err.headers else {}
            body = err.read().decode("utf-8", errors="replace") if err.fp else ""
            return err.code, resp_headers, body

    def authenticate(self) -> None:
        """
        Authenticates with the UniFi OS Console using either API Key or Username/Password.
        Also resolves the actual internal site name if needed.
        """
        self._detect_controller_type()

        if self.api_key:
            logger.info("Authenticating via X-API-KEY header...")
            sites = self.get_sites()
            self._resolve_site_name(sites)
            logger.info("Successfully authenticated with API Key (site: %s).", self.site)
            return

        if not self.username or not self.password:
            raise UniFiAuthError(
                "Either an API key (--api-key / UNIFI_API_KEY) or username and password "
                "(--username & --password / UNIFI_USERNAME & UNIFI_PASSWORD) must be provided."
            )

        login_endpoint = "/api/auth/login" if self.is_unifi_os else "/api/login"
        url = f"{self.host}{login_endpoint}"
        payload = {
            "username": self.username,
            "password": self.password,
            "rememberMe": False,
        }

        logger.info("Logging in to %s as '%s'...", url, self.username)
        status, resp_headers, body = self._raw_http("POST", url, payload)
        if status == 404 and self.is_unifi_os:
            self.is_unifi_os = False
            url = f"{self.host}/api/login"
            status, resp_headers, body = self._raw_http("POST", url, payload)

        if status not in (200, 204):
            raise UniFiAuthError(
                f"Login failed (HTTP {status}): {body[:300]}"
            )

        csrf_token = resp_headers.get("x-csrf-token")
        if csrf_token:
            self.headers["X-CSRF-Token"] = csrf_token

        sites = self.get_sites()
        self._resolve_site_name(sites)
        logger.info("Successfully logged in via session cookie (site: %s).", self.site)

    def _detect_controller_type(self) -> None:
        """Probes root headers to see if it's a UniFi OS Console."""
        try:
            _, resp_headers, _ = self._raw_http("GET", self.host)
            if "x-csrf-token" in resp_headers:
                self.is_unifi_os = True
        except Exception as exc:
            logger.debug("Controller probe warning: %s", exc)

    def _api_prefix(self) -> str:
        return "/proxy/network" if self.is_unifi_os else ""

    def _request(self, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Any:
        url = f"{self.host}{self._api_prefix()}{path}"
        status, _, body = self._raw_http(method, url, payload)

        # Fallback if /proxy/network returns 404 on a non-UniFi-OS controller
        if status == 404 and self.is_unifi_os and path.startswith("/api/"):
            alt_url = f"{self.host}{path}"
            alt_status, _, alt_body = self._raw_http(method, alt_url, payload)
            if alt_status == 200:
                self.is_unifi_os = False
                status, body = alt_status, alt_body

        if status in (401, 403):
            raise UniFiAuthError(
                f"Unauthorized accessing {path} (HTTP {status}). "
                "Verify your API key or admin credentials."
            )

        if status >= 400:
            raise RuntimeError(f"UniFi API error HTTP {status} on {path}: {body[:250]}")

        data = json.loads(body) if body else {}
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        return data

    def get_sites(self) -> List[Dict[str, Any]]:
        """Fetches all sites visible to the authenticated user/API key."""
        try:
            res = self._request("GET", "/api/self/sites")
            return res if isinstance(res, list) else []
        except Exception as exc:
            logger.debug("Could not list /api/self/sites: %s", exc)
            return []

    def _resolve_site_name(self, sites: List[Dict[str, Any]]) -> None:
        """Matches site name, description, or internal ID."""
        if not sites:
            return
        available_names = [s.get("name") for s in sites if s.get("name")]
        if self.site in available_names:
            return
        for s in sites:
            if s.get("desc", "").lower() == self.site.lower() or s.get("_id") == self.site:
                resolved = s.get("name", self.site)
                logger.info("Resolved site '%s' -> internal name '%s'", self.site, resolved)
                self.site = resolved
                return

    def get_networks(self) -> List[Dict[str, Any]]:
        """Fetches all VLAN / network configurations (rest/networkconf)."""
        res = self._request("GET", f"/api/s/{self.site}/rest/networkconf")
        return res if isinstance(res, list) else []

    def get_port_profiles(self) -> List[Dict[str, Any]]:
        """Fetches switch port profiles (rest/portconf)."""
        try:
            res = self._request("GET", f"/api/s/{self.site}/rest/portconf")
            return res if isinstance(res, list) else []
        except Exception as exc:
            logger.warning("Could not fetch port profiles (portconf): %s", exc)
            return []

    def get_devices(self) -> List[Dict[str, Any]]:
        """Fetches all adopted UniFi infrastructure devices (stat/device)."""
        res = self._request("GET", f"/api/s/{self.site}/stat/device")
        return res if isinstance(res, list) else []

    def get_active_clients(self) -> List[Dict[str, Any]]:
        """Fetches currently active wired and wireless clients (stat/sta)."""
        try:
            res = self._request("GET", f"/api/s/{self.site}/stat/sta")
            return res if isinstance(res, list) else []
        except Exception as exc:
            logger.warning("Could not fetch active clients (stat/sta): %s", exc)
            return []

    def get_known_clients(self) -> List[Dict[str, Any]]:
        """Fetches all known/historical client MACs seen on the site (stat/alluser)."""
        try:
            res = self._request("GET", f"/api/s/{self.site}/stat/alluser")
            return res if isinstance(res, list) else []
        except Exception as exc:
            logger.debug("Could not fetch known clients (stat/alluser): %s", exc)
            return []

    def get_wlans(self) -> List[Dict[str, Any]]:
        """Fetches WiFi SSID configurations and their VLAN/network mappings (rest/wlanconf)."""
        try:
            res = self._request("GET", f"/api/s/{self.site}/rest/wlanconf")
            return res if isinstance(res, list) else []
        except Exception as exc:
            logger.warning("Could not fetch WLANs (rest/wlanconf): %s", exc)
            return []

    def get_firewall_rules(self) -> List[Dict[str, Any]]:
        """Fetches user/custom firewall rules if available."""
        try:
            res = self._request("GET", f"/api/s/{self.site}/rest/firewallrule")
            return res if isinstance(res, list) else []
        except Exception:
            return []

    def get_traffic_rules(self) -> List[Dict[str, Any]]:
        """Fetches v2 traffic rules (inter-VLAN blocks, ACLs) if available."""
        try:
            res = self._request("GET", f"/v2/api/site/{self.site}/trafficrules")
            return res if isinstance(res, list) else []
        except Exception:
            return []

    def fetch_all(self) -> Dict[str, Any]:
        """Fetches the full dataset required to build the topology & VLAN map."""
        return {
            "site": self.site,
            "host": self.host,
            "networks": self.get_networks(),
            "port_profiles": self.get_port_profiles(),
            "devices": self.get_devices(),
            "clients": self.get_active_clients(),
            "known_clients": self.get_known_clients(),
            "wlans": self.get_wlans(),
            "firewall_rules": self.get_firewall_rules(),
            "traffic_rules": self.get_traffic_rules(),
        }

    # --- Write / Provisioning Methods ---

    def _unwrap_first(self, res: Any) -> Dict[str, Any]:
        if isinstance(res, list) and res:
            return res[0] if isinstance(res[0], dict) else {}
        return res if isinstance(res, dict) else {}

    def create_network(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Creates a VLAN / network configuration (rest/networkconf)."""
        res = self._request("POST", f"/api/s/{self.site}/rest/networkconf", payload)
        return self._unwrap_first(res)

    def update_network(self, network_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Updates an existing VLAN / network configuration (rest/networkconf/{id})."""
        res = self._request("PUT", f"/api/s/{self.site}/rest/networkconf/{network_id}", payload)
        return self._unwrap_first(res)

    def create_port_profile(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Creates a switch port profile (rest/portconf)."""
        res = self._request("POST", f"/api/s/{self.site}/rest/portconf", payload)
        return self._unwrap_first(res)

    def update_port_profile(self, profile_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Updates an existing switch port profile (rest/portconf/{id})."""
        res = self._request("PUT", f"/api/s/{self.site}/rest/portconf/{profile_id}", payload)
        return self._unwrap_first(res)

    def create_wlan(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Creates a WiFi SSID configuration (rest/wlanconf)."""
        res = self._request("POST", f"/api/s/{self.site}/rest/wlanconf", payload)
        return self._unwrap_first(res)

    def update_wlan(self, wlan_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Updates an existing WiFi SSID configuration (rest/wlanconf/{id})."""
        res = self._request("PUT", f"/api/s/{self.site}/rest/wlanconf/{wlan_id}", payload)
        return self._unwrap_first(res)

    def create_firewall_rule(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Creates a firewall rule (rest/firewallrule)."""
        res = self._request("POST", f"/api/s/{self.site}/rest/firewallrule", payload)
        return self._unwrap_first(res)

    def update_firewall_rule(self, rule_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Updates an existing firewall rule (rest/firewallrule/{id})."""
        res = self._request("PUT", f"/api/s/{self.site}/rest/firewallrule/{rule_id}", payload)
        return self._unwrap_first(res)

    def create_traffic_rule(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Creates a v2 traffic rule (trafficrules)."""
        res = self._request("POST", f"/v2/api/site/{self.site}/trafficrules", payload)
        return self._unwrap_first(res)

    def update_traffic_rule(self, rule_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Updates an existing v2 traffic rule (trafficrules/{id})."""
        res = self._request("PUT", f"/v2/api/site/{self.site}/trafficrules/{rule_id}", payload)
        return self._unwrap_first(res)

    def update_device(self, device_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Updates a device configuration, e.g. port_overrides (rest/device/{id})."""
        res = self._request("PUT", f"/api/s/{self.site}/rest/device/{device_id}", payload)
        return self._unwrap_first(res)


def generate_demo_raw_data() -> Dict[str, Any]:
    """
    Generates realistic UniFi OS Console raw API data representing an enterprise/prosumer
    UDM-Pro + 24-PoE Switch + Enterprise 8-PoE + U6-Pro/U6-Enterprise AP topology,
    complete with native VLANs, trunk ports, custom tagged VLAN lists, blocked VLANs
    (restricted by switch port profile or explicit exclusion), and disabled ports.
    """
    networks = [
        {
            "_id": "net_default_1",
            "name": "Default (Mgmt)",
            "purpose": "corporate",
            "vlan_enabled": False,
            "vlan": 1,
            "ip_subnet": "192.168.1.1/24",
            "dhcpd_enabled": True,
            "dhcpd_start": "192.168.1.100",
            "dhcpd_stop": "192.168.1.254",
            "domain_name": "mgmt.lan",
            "igmp_snooping": True,
        },
        {
            "_id": "net_corp_10",
            "name": "Corporate LAN",
            "purpose": "corporate",
            "vlan_enabled": True,
            "vlan": 10,
            "ip_subnet": "10.10.10.1/24",
            "dhcpd_enabled": True,
            "dhcpd_start": "10.10.10.50",
            "dhcpd_stop": "10.10.10.240",
            "domain_name": "corp.lan",
            "igmp_snooping": True,
        },
        {
            "_id": "net_servers_20",
            "name": "Servers & Lab",
            "purpose": "corporate",
            "vlan_enabled": True,
            "vlan": 20,
            "ip_subnet": "10.10.20.1/24",
            "dhcpd_enabled": True,
            "dhcpd_start": "10.10.20.100",
            "dhcpd_stop": "10.10.20.200",
            "domain_name": "srv.lan",
            "igmp_snooping": True,
        },
        {
            "_id": "net_iot_30",
            "name": "IoT & Smart Home",
            "purpose": "corporate",
            "vlan_enabled": True,
            "vlan": 30,
            "ip_subnet": "10.10.30.1/24",
            "dhcpd_enabled": True,
            "dhcpd_start": "10.10.30.50",
            "dhcpd_stop": "10.10.30.250",
            "domain_name": "iot.lan",
            "network_isolation_enabled": True,
        },
        {
            "_id": "net_sec_40",
            "name": "Security Cameras (Protect)",
            "purpose": "corporate",
            "vlan_enabled": True,
            "vlan": 40,
            "ip_subnet": "10.10.40.1/24",
            "dhcpd_enabled": True,
            "dhcpd_start": "10.10.40.50",
            "dhcpd_stop": "10.10.40.200",
            "domain_name": "cam.lan",
            "network_isolation_enabled": True,
        },
        {
            "_id": "net_guest_99",
            "name": "Guest Network",
            "purpose": "guest",
            "vlan_enabled": True,
            "vlan": 99,
            "ip_subnet": "172.16.99.1/24",
            "dhcpd_enabled": True,
            "dhcpd_start": "172.16.99.50",
            "dhcpd_stop": "172.16.99.250",
            "domain_name": "guest.lan",
            "network_isolation_enabled": True,
        },
    ]

    port_profiles = [
        {
            "_id": "prof_all",
            "name": "All (Full Trunk)",
            "forward": "all",
            "native_networkconf_id": "net_default_1",
        },
        {
            "_id": "prof_ap_trunk",
            "name": "WiFi AP Trunk (Blocks Cameras & Servers)",
            "forward": "customize",
            "native_networkconf_id": "net_default_1",
            "tagged_vlan_mgmt": "custom",
            "excluded_networkconf_ids": ["net_servers_20", "net_sec_40"],
        },
        {
            "_id": "prof_hypervisor_trunk",
            "name": "Proxmox Hypervisor Trunk (Mgmt + Corp + Servers)",
            "forward": "customize",
            "native_networkconf_id": "net_servers_20",
            "voice_networkconf_id": "",
            "excluded_networkconf_ids": ["net_iot_30", "net_sec_40", "net_guest_99"],
        },
        {
            "_id": "prof_access_corp",
            "name": "Corporate Access Only (VLAN 10)",
            "forward": "native",
            "native_networkconf_id": "net_corp_10",
            "tagged_vlan_mgmt": "block_all",
        },
        {
            "_id": "prof_access_cam",
            "name": "Camera Access Only (VLAN 40)",
            "forward": "native",
            "native_networkconf_id": "net_sec_40",
            "tagged_vlan_mgmt": "block_all",
        },
    ]

    wlans = [
        {
            "_id": "wlan_corp",
            "name": "UniFi-Corp",
            "enabled": True,
            "networkconf_id": "net_corp_10",
            "security": "wpapsk",
            "wpa3_support": True,
        },
        {
            "_id": "wlan_iot",
            "name": "UniFi-IoT-2.4G",
            "enabled": True,
            "networkconf_id": "net_iot_30",
            "security": "wpapsk",
            "l2_isolation": True,
        },
        {
            "_id": "wlan_guest",
            "name": "UniFi-Guest",
            "enabled": True,
            "networkconf_id": "net_guest_99",
            "security": "wpapsk",
            "is_guest": True,
        },
    ]

    devices = [
        {
            "_id": "dev_udm_pro",
            "mac": "f4:92:bf:10:00:01",
            "name": "UDM-Pro-Core",
            "model": "UDMPRO",
            "type": "udm",
            "ip": "192.168.1.1",
            "version": "4.0.21",
            "state": 1,
            "uptime": 2419200,
            "port_table": [
                {
                    "port_idx": 1,
                    "name": "Port 1 - Pi-hole DNS",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 1000,
                    "media": "Cat6 RJ45 (1000BASE-T)",
                    "throughput_mbps": 45,
                    "full_duplex": True,
                    "native_networkconf_id": "net_servers_20",
                    "tagged_vlan_mgmt": "block_all",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 2,
                    "name": "Port 2 - UPS Mgmt Card",
                    "enable": True,
                    "up": True,
                    "speed": 100,
                    "max_speed": 1000,
                    "media": "Cat5e RJ45 (100BASE-TX)",
                    "throughput_mbps": 5,
                    "full_duplex": True,
                    "native_networkconf_id": "net_default_1",
                    "tagged_vlan_mgmt": "block_all",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 7,
                    "name": "Port 7 - WAN3 (U-LTE-Pro 5G Failover)",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 1000,
                    "media": "5G/LTE Cellular PoE WAN3",
                    "throughput_mbps": 5,
                    "full_duplex": True,
                    "is_uplink": True,
                },
                {
                    "port_idx": 8,
                    "name": "Port 8 - WAN4 (Starlink Business DR)",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 1000,
                    "media": "LEO Satellite Dish RJ45 WAN4",
                    "throughput_mbps": 2,
                    "full_duplex": True,
                    "is_uplink": True,
                },
                {
                    "port_idx": 9,
                    "name": "Port 9 - WAN1 Primary (AT&T Fiber 2.5G)",
                    "enable": True,
                    "up": True,
                    "speed": 2500,
                    "max_speed": 2500,
                    "media": "Cat6A RJ45 WAN (2.5GBASE-T)",
                    "throughput_mbps": 680,
                    "full_duplex": True,
                    "is_uplink": True,
                },
                {
                    "port_idx": 10,
                    "name": "SFP+ 10 - WAN2 Secondary (Comcast Business 1G)",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 10000,
                    "media": "SFP+ WAN2 (DOCSIS 3.1 Coax)",
                    "is_sfp": True,
                    "throughput_mbps": 45,
                    "full_duplex": True,
                    "is_uplink": True,
                },
                {
                    "port_idx": 11,
                    "name": "SFP+ 11 - Downlink to USW-Pro-24-PoE",
                    "enable": True,
                    "up": True,
                    "speed": 10000,
                    "max_speed": 10000,
                    "media": "SFP+ DAC Twinax (10G)",
                    "is_sfp": True,
                    "throughput_mbps": 2150,
                    "full_duplex": True,
                    "portconf_id": "prof_all",
                    "native_networkconf_id": "net_default_1",
                    "tagged_vlan_mgmt": "auto",
                    "stp_state": "forwarding",
                },
            ],
        },
        {
            "_id": "dev_usw_pro_24",
            "mac": "f4:92:bf:20:00:01",
            "name": "USW-Pro-24-PoE-Rack",
            "model": "USL24P",
            "type": "usw",
            "ip": "192.168.1.2",
            "version": "7.1.26",
            "state": 1,
            "uptime": 2418900,
            "uplink": {
                "uplink_mac": "f4:92:bf:10:00:01",
                "uplink_remote_port": 11,
                "port_idx": 25,
                "speed": 10000,
                "max_speed": 10000,
                "media": "SFP+ DAC Twinax (10G)",
                "throughput_mbps": 2150,
                "type": "wire",
            },
            "port_table": [
                {
                    "port_idx": 1,
                    "name": "Proxmox-Node-01 (Trunk)",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 1000,
                    "media": "Cat6 RJ45 Copper (1000BASE-T)",
                    "throughput_mbps": 920,
                    "full_duplex": True,
                    "portconf_id": "prof_hypervisor_trunk",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 2,
                    "name": "Synology-NAS-RS1221",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 1000,
                    "media": "Cat6 RJ45 Copper (1000BASE-T)",
                    "throughput_mbps": 840,
                    "full_duplex": True,
                    "native_networkconf_id": "net_servers_20",
                    "tagged_vlan_mgmt": "custom",
                    "excluded_networkconf_ids": [
                        "net_default_1",
                        "net_iot_30",
                        "net_sec_40",
                        "net_guest_99",
                    ],
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 5,
                    "name": "Exec-Workstation-MacStudio",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 1000,
                    "media": "Cat6 RJ45 Copper (1000BASE-T)",
                    "throughput_mbps": 310,
                    "full_duplex": True,
                    "portconf_id": "prof_access_corp",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 8,
                    "name": "Philips-Hue & Lutron-Bridge",
                    "enable": True,
                    "up": True,
                    "speed": 100,
                    "max_speed": 1000,
                    "media": "Cat5e RJ45 (100BASE-TX)",
                    "throughput_mbps": 12,
                    "full_duplex": True,
                    "native_networkconf_id": "net_iot_30",
                    "tagged_vlan_mgmt": "block_all",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 12,
                    "name": "G5-Pro-Front-Driveway",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 1000,
                    "media": "Cat6 PoE+ RJ45 (1000BASE-T)",
                    "throughput_mbps": 35,
                    "full_duplex": True,
                    "poe_enable": True,
                    "poe_power": "8.40",
                    "portconf_id": "prof_access_cam",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 13,
                    "name": "G5-Bullet-Backyard",
                    "enable": True,
                    "up": True,
                    "speed": 100,
                    "max_speed": 1000,
                    "media": "Cat5e PoE RJ45 (100BASE-TX)",
                    "throughput_mbps": 22,
                    "full_duplex": True,
                    "poe_enable": True,
                    "poe_power": "4.10",
                    "portconf_id": "prof_access_cam",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 18,
                    "name": "Conference-Room-Walljack (Disabled)",
                    "enable": False,
                    "up": False,
                    "speed": 0,
                    "max_speed": 1000,
                    "media": "Cat6 RJ45 Copper",
                    "throughput_mbps": 0,
                    "native_networkconf_id": "net_guest_99",
                    "tagged_vlan_mgmt": "block_all",
                    "stp_state": "disabled",
                },
                {
                    "port_idx": 22,
                    "name": "Uplink to U6-Pro-MainFloor",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 1000,
                    "media": "Cat6 PoE+ RJ45 (1000BASE-T)",
                    "throughput_mbps": 420,
                    "full_duplex": True,
                    "poe_enable": True,
                    "poe_power": "9.80",
                    "portconf_id": "prof_ap_trunk",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 24,
                    "name": "Downlink to USW-Enterprise-8-Office",
                    "enable": True,
                    "up": True,
                    "speed": 2500,
                    "max_speed": 10000,
                    "media": "Cat6A RJ45 (2.5GBASE-T)",
                    "throughput_mbps": 1950,
                    "full_duplex": True,
                    "native_networkconf_id": "net_default_1",
                    "tagged_vlan_mgmt": "custom",
                    "excluded_networkconf_ids": ["net_sec_40"],
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 25,
                    "name": "SFP+ 25 - Uplink to UDM-Pro-Core",
                    "enable": True,
                    "up": True,
                    "speed": 10000,
                    "max_speed": 10000,
                    "media": "SFP+ DAC Twinax (10G)",
                    "is_sfp": True,
                    "throughput_mbps": 2150,
                    "full_duplex": True,
                    "portconf_id": "prof_all",
                    "stp_state": "forwarding",
                },
            ],
        },
        {
            "_id": "dev_usw_ent_8",
            "mac": "f4:92:bf:20:00:02",
            "name": "USW-Enterprise-8-Office",
            "model": "USL8LP",
            "type": "usw",
            "ip": "192.168.1.3",
            "version": "7.1.26",
            "state": 1,
            "uptime": 1824000,
            "uplink": {
                "uplink_mac": "f4:92:bf:20:00:01",
                "uplink_remote_port": 24,
                "port_idx": 9,
                "speed": 2500,
                "max_speed": 10000,
                "media": "Cat6A RJ45 (2.5GBASE-T on 10G SFP+ Cage)",
                "throughput_mbps": 1950,
                "type": "wire",
            },
            "port_table": [
                {
                    "port_idx": 1,
                    "name": "Dev-Workstation-Linux",
                    "enable": True,
                    "up": True,
                    "speed": 2500,
                    "max_speed": 2500,
                    "media": "Cat6A RJ45 (2.5GBASE-T)",
                    "throughput_mbps": 1120,
                    "full_duplex": True,
                    "native_networkconf_id": "net_corp_10",
                    "tagged_vlan_mgmt": "custom",
                    "excluded_networkconf_ids": [
                        "net_default_1",
                        "net_iot_30",
                        "net_sec_40",
                        "net_guest_99",
                    ],
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 2,
                    "name": "Office-LaserJet-Printer",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 2500,
                    "media": "Cat6 RJ45 (1000BASE-T)",
                    "throughput_mbps": 15,
                    "full_duplex": True,
                    "native_networkconf_id": "net_iot_30",
                    "tagged_vlan_mgmt": "block_all",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 3,
                    "name": "Guest-Kiosk-Terminal",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 2500,
                    "media": "Cat6 RJ45 (1000BASE-T)",
                    "throughput_mbps": 40,
                    "full_duplex": True,
                    "native_networkconf_id": "net_guest_99",
                    "tagged_vlan_mgmt": "block_all",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 8,
                    "name": "Uplink to U6-Enterprise-Office",
                    "enable": True,
                    "up": True,
                    "speed": 2500,
                    "max_speed": 2500,
                    "media": "Cat6A PoE+ RJ45 (2.5GBASE-T)",
                    "throughput_mbps": 820,
                    "full_duplex": True,
                    "poe_enable": True,
                    "poe_power": "13.20",
                    "portconf_id": "prof_ap_trunk",
                    "stp_state": "forwarding",
                },
                {
                    "port_idx": 9,
                    "name": "SFP+ 9 - Uplink to USW-Pro-24-PoE",
                    "enable": True,
                    "up": True,
                    "speed": 2500,
                    "max_speed": 10000,
                    "media": "Cat6A RJ45 SFP+ Transceiver (2.5G)",
                    "is_sfp": True,
                    "throughput_mbps": 1950,
                    "full_duplex": True,
                    "native_networkconf_id": "net_default_1",
                    "tagged_vlan_mgmt": "custom",
                    "excluded_networkconf_ids": ["net_sec_40"],
                    "stp_state": "forwarding",
                },
            ],
        },
        {
            "_id": "dev_u6_pro_1",
            "mac": "f4:92:bf:30:00:01",
            "name": "U6-Pro-MainFloor",
            "model": "U6PRO",
            "type": "uap",
            "ip": "192.168.1.11",
            "version": "6.6.77",
            "state": 1,
            "uptime": 1510000,
            "uplink": {
                "uplink_mac": "f4:92:bf:20:00:01",
                "uplink_remote_port": 22,
                "port_idx": 1,
                "speed": 1000,
                "max_speed": 1000,
                "media": "Cat6 PoE+ RJ45 (1000BASE-T)",
                "throughput_mbps": 420,
                "type": "wire",
            },
            "port_table": [
                {
                    "port_idx": 1,
                    "name": "GbE Uplink",
                    "enable": True,
                    "up": True,
                    "speed": 1000,
                    "max_speed": 1000,
                    "media": "Cat6 PoE+ RJ45 (1000BASE-T)",
                    "throughput_mbps": 420,
                    "full_duplex": True,
                    "portconf_id": "prof_ap_trunk",
                }
            ],
            "vap_table": [
                {"essid": "UniFi-Corp", "vlan": 10, "num_sta": 4, "radio": "ng"},
                {"essid": "UniFi-IoT-2.4G", "vlan": 30, "num_sta": 6, "radio": "ng"},
                {"essid": "UniFi-Guest", "vlan": 99, "num_sta": 2, "radio": "na"},
            ],
        },
        {
            "_id": "dev_u6_ent_2",
            "mac": "f4:92:bf:30:00:02",
            "name": "U6-Enterprise-Office",
            "model": "U6ENT",
            "type": "uap",
            "ip": "192.168.1.12",
            "version": "6.6.77",
            "state": 1,
            "uptime": 1509500,
            "uplink": {
                "uplink_mac": "f4:92:bf:20:00:02",
                "uplink_remote_port": 8,
                "port_idx": 1,
                "speed": 2500,
                "max_speed": 2500,
                "media": "Cat6A PoE+ RJ45 (2.5GBASE-T)",
                "throughput_mbps": 820,
                "type": "wire",
            },
            "port_table": [
                {
                    "port_idx": 1,
                    "name": "2.5GbE Uplink",
                    "enable": True,
                    "up": True,
                    "speed": 2500,
                    "max_speed": 2500,
                    "media": "Cat6A PoE+ RJ45 (2.5GBASE-T)",
                    "throughput_mbps": 820,
                    "full_duplex": True,
                    "portconf_id": "prof_ap_trunk",
                }
            ],
            "vap_table": [
                {"essid": "UniFi-Corp", "vlan": 10, "num_sta": 5, "radio": "6e"},
                {"essid": "UniFi-IoT-2.4G", "vlan": 30, "num_sta": 2, "radio": "ng"},
                {"essid": "UniFi-Guest", "vlan": 99, "num_sta": 1, "radio": "na"},
            ],
        },
    ]

    clients = [
        {
            "mac": "00:11:32:aa:bb:01",
            "hostname": "pihole-dns-01",
            "name": "Pi-hole Primary DNS",
            "ip": "10.10.20.2",
            "vlan": 20,
            "network": "Servers & Lab",
            "is_wired": True,
            "sw_mac": "f4:92:bf:10:00:01",
            "sw_port": 1,
            "speed": 1000,
            "medium": "Cat6 RJ45 Copper (1000BASE-T)",
            "throughput_mbps": 45,
        },
        {
            "mac": "00:11:32:aa:bb:02",
            "hostname": "proxmox-ve-01",
            "name": "Proxmox Hypervisor 01",
            "ip": "10.10.20.10",
            "vlan": 20,
            "network": "Servers & Lab",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:01",
            "sw_port": 1,
            "speed": 1000,
            "medium": "Cat6 RJ45 Copper (1000BASE-T)",
            "throughput_mbps": 920,
            "node_type": "hypervisor",
            "hypervisor": "Proxmox VE 8.2",
            "vswitch": "vmbr0 (802.1Q VLAN-Aware Bridge)",
            "cpu_cores": 32,
            "ram_gb": 128,
        },
        {
            "mac": "52:54:00:20:01:01",
            "hostname": "k8s-cp-01",
            "name": "VM: k8s-cp-01 (Control Plane)",
            "ip": "10.10.20.21",
            "vlan": 20,
            "network": "Servers & Lab",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:01",
            "sw_port": 1,
            "speed": 10000,
            "medium": "VirtIO vSwitch Bridge (vmbr0)",
            "throughput_mbps": 280,
            "node_type": "k8s_control_plane",
            "vm_host_mac": "00:11:32:aa:bb:02",
            "vcpu": 4,
            "vram_gb": 16,
            "k8s_cluster": "prod-homelab-k8s",
            "k8s_role": "control-plane,etcd",
            "k8s_cni": "Cilium eBPF (BGP / VLAN-Native)",
            "k8s_pod_cidr": "10.244.0.0/16",
            "k8s_svc_cidr": "10.96.0.0/12",
            "k8s_vip": "10.10.20.50 (MetalLB L2 VIP)",
        },
        {
            "mac": "52:54:00:20:01:02",
            "hostname": "k8s-worker-01",
            "name": "VM: k8s-worker-01 (Ingress & Apps)",
            "ip": "10.10.20.22",
            "vlan": 20,
            "network": "Servers & Lab",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:01",
            "sw_port": 1,
            "speed": 10000,
            "medium": "VirtIO vSwitch Bridge (vmbr0)",
            "throughput_mbps": 680,
            "node_type": "k8s_worker",
            "vm_host_mac": "00:11:32:aa:bb:02",
            "vcpu": 8,
            "vram_gb": 32,
            "k8s_cluster": "prod-homelab-k8s",
            "k8s_role": "worker,ingress",
            "k8s_cni": "Cilium eBPF (BGP / VLAN-Native)",
            "k8s_pod_cidr": "10.244.1.0/24",
            "k8s_svc_cidr": "10.96.0.0/12",
            "k8s_vip": "10.10.10.200 (Corp Ingress LB)",
        },
        {
            "mac": "52:54:00:10:01:03",
            "hostname": "vm-gitlab-runner",
            "name": "VM: GitLab CI Runner",
            "ip": "10.10.10.85",
            "vlan": 10,
            "network": "Corporate LAN",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:01",
            "sw_port": 1,
            "speed": 10000,
            "medium": "VirtIO vSwitch Bridge (vmbr0)",
            "throughput_mbps": 460,
            "node_type": "vm",
            "vm_host_mac": "00:11:32:aa:bb:02",
            "vcpu": 4,
            "vram_gb": 8,
            "vm_os": "Ubuntu 24.04 LTS",
        },
        {
            "mac": "00:11:32:aa:bb:03",
            "hostname": "synology-rs1221",
            "name": "Synology RackStation NAS",
            "ip": "10.10.20.15",
            "vlan": 20,
            "network": "Servers & Lab",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:01",
            "sw_port": 2,
            "speed": 1000,
            "medium": "Cat6 RJ45 Copper (1000BASE-T)",
            "throughput_mbps": 840,
        },
        {
            "mac": "a8:51:ab:00:11:22",
            "hostname": "mac-studio-exec",
            "name": "Exec Mac Studio",
            "ip": "10.10.10.55",
            "vlan": 10,
            "network": "Corporate LAN",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:01",
            "sw_port": 5,
            "speed": 1000,
            "medium": "Cat6 RJ45 Copper (1000BASE-T)",
            "throughput_mbps": 310,
        },
        {
            "mac": "ec:b5:fa:01:02:03",
            "hostname": "philips-hue-bridge",
            "name": "Philips Hue Bridge",
            "ip": "10.10.30.61",
            "vlan": 30,
            "network": "IoT & Smart Home",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:01",
            "sw_port": 8,
            "speed": 100,
            "medium": "Cat5e RJ45 (100BASE-TX)",
            "throughput_mbps": 12,
        },
        {
            "mac": "74:83:c2:40:00:01",
            "hostname": "UVC-G5-Pro-Driveway",
            "name": "G5 Pro Driveway Camera",
            "ip": "10.10.40.101",
            "vlan": 40,
            "network": "Security Cameras (Protect)",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:01",
            "sw_port": 12,
            "speed": 1000,
            "medium": "Cat6 PoE+ RJ45 (1000BASE-T)",
            "throughput_mbps": 35,
        },
        {
            "mac": "74:83:c2:40:00:02",
            "hostname": "UVC-G5-Bullet-Backyard",
            "name": "G5 Bullet Backyard Camera",
            "ip": "10.10.40.102",
            "vlan": 40,
            "network": "Security Cameras (Protect)",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:01",
            "sw_port": 13,
            "speed": 100,
            "medium": "Cat5e PoE RJ45 (100BASE-TX)",
            "throughput_mbps": 22,
        },
        {
            "mac": "3c:22:fb:99:88:77",
            "hostname": "dev-workstation-linux",
            "name": "Linux Threadripper Dev",
            "ip": "10.10.10.70",
            "vlan": 10,
            "network": "Corporate LAN",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:02",
            "sw_port": 1,
            "speed": 2500,
            "medium": "Cat6A RJ45 (2.5GBASE-T)",
            "throughput_mbps": 1120,
        },
        {
            "mac": "ac:cc:8e:30:11:22",
            "hostname": "hp-laserjet-office",
            "name": "Office Color LaserJet",
            "ip": "10.10.30.88",
            "vlan": 30,
            "network": "IoT & Smart Home",
            "is_wired": True,
            "sw_mac": "f4:92:bf:20:00:02",
            "sw_port": 2,
            "speed": 1000,
            "medium": "Cat6 RJ45 Copper (1000BASE-T)",
            "throughput_mbps": 15,
        },
        {
            "mac": "bc:d0:74:12:34:56",
            "hostname": "macbook-pro-m3",
            "name": "Staff MacBook Pro 16",
            "ip": "10.10.10.112",
            "vlan": 10,
            "network": "Corporate LAN",
            "is_wired": False,
            "ap_mac": "f4:92:bf:30:00:02",
            "essid": "UniFi-Corp",
            "channel": 149,
            "signal": -54,
            "tx_rate": 2400000,
            "speed": 2400,
            "medium": "WiFi 6E 6GHz (160MHz OFDMA)",
            "throughput_mbps": 640,
        },
        {
            "mac": "44:65:0d:aa:bb:cc",
            "hostname": "ecobee-thermostat",
            "name": "Main Floor Ecobee Thermostat",
            "ip": "10.10.30.120",
            "vlan": 30,
            "network": "IoT & Smart Home",
            "is_wired": False,
            "ap_mac": "f4:92:bf:30:00:01",
            "essid": "UniFi-IoT-2.4G",
            "channel": 6,
            "signal": -61,
            "tx_rate": 144000,
            "speed": 144,
            "medium": "WiFi 4 2.4GHz (20MHz IoT)",
            "throughput_mbps": 8,
        },
        {
            "mac": "f2:18:98:77:66:55",
            "hostname": "visitor-iphone",
            "name": "Visitor iPhone 16",
            "ip": "172.16.99.84",
            "vlan": 99,
            "network": "Guest Network",
            "is_wired": False,
            "ap_mac": "f4:92:bf:30:00:01",
            "essid": "UniFi-Guest",
            "channel": 36,
            "signal": -58,
            "tx_rate": 1200000,
            "speed": 1200,
            "medium": "WiFi 6 5GHz (80MHz MIMO)",
            "throughput_mbps": 185,
        },
    ]

    traffic_rules = [
        {
            "_id": "tr_block_iot_to_corp",
            "description": "Block IoT & Cameras from RFC1918 Corporate & Servers",
            "enabled": True,
            "action": "BLOCK",
            "matching_target": "NETWORK",
            "source_vlans": [30, 40],
            "dest_vlans": [1, 10, 20],
        },
        {
            "_id": "tr_guest_isolation",
            "description": "Isolate Guest VLAN 99 from all internal VLANs",
            "enabled": True,
            "action": "BLOCK",
            "matching_target": "NETWORK",
            "source_vlans": [99],
            "dest_vlans": [1, 10, 20, 30, 40],
        },
    ]

    wan_config = {
        "max_supported_isps": 8,
        "gateway_mac": "f4:92:bf:10:00:01",
        "gateway_name": "UDM-Pro-Core",
        "active_failover_state": "normal",
        "failover_detection_target": "1.1.1.1 / 8.8.8.8 (Echo SLA)",
        "isps": [
            {
                "id": "isp_wan1",
                "wan_slot": "WAN1",
                "name": "AT&T Dedicated Fiber 2.5G",
                "provider": "AT&T Enterprise Fiber",
                "role": "primary",
                "policy_mode": "Primary Active (Weighted ECMP 85%)",
                "gateway_port": 9,
                "speed_down_mbps": 2500,
                "speed_up_mbps": 2500,
                "medium": "Single-Mode Fiber ONT → Cat6A 2.5G WAN1",
                "public_ip": "99.142.88.14",
                "latency_ms": 4,
                "loss_threshold_pct": 5,
                "metered": False,
                "status": "active",
                "allowed_vlans": [1, 10, 20, 30, 40, 99],
                "allowed_device_tiers": ["critical", "standard", "restricted"],
            },
            {
                "id": "isp_wan2",
                "wan_slot": "WAN2",
                "name": "Comcast Business DOCSIS 3.1",
                "provider": "Comcast Business Cable",
                "role": "failover_tier_1",
                "policy_mode": "Tier-1 Hot-Standby Failover (Blocks Guest & Cameras)",
                "gateway_port": 10,
                "speed_down_mbps": 1000,
                "speed_up_mbps": 150,
                "medium": "DOCSIS 3.1 Coax → SFP+ RJ45 WAN2",
                "public_ip": "73.210.41.190",
                "latency_ms": 14,
                "loss_threshold_pct": 5,
                "metered": False,
                "status": "standby",
                "allowed_vlans": [1, 10, 20, 30],
                "allowed_device_tiers": ["critical", "standard"],
            },
            {
                "id": "isp_wan3",
                "wan_slot": "WAN3",
                "name": "UniFi U-LTE-Pro / AT&T 5G",
                "provider": "AT&T 5G Cellular (Metered)",
                "role": "failover_tier_2",
                "policy_mode": "Tier-2 Metered LTE/5G Failover (Critical Devices Only)",
                "gateway_port": 7,
                "speed_down_mbps": 300,
                "speed_up_mbps": 50,
                "medium": "5G Sub-6 / LTE Cat18 PoE Failover (WAN3)",
                "public_ip": "166.137.12.88",
                "latency_ms": 38,
                "loss_threshold_pct": 10,
                "metered": True,
                "status": "standby",
                "allowed_vlans": [1, 10, 20],
                "allowed_device_tiers": ["critical"],
            },
            {
                "id": "isp_wan4",
                "wan_slot": "WAN4",
                "name": "Starlink Business LEO Dish",
                "provider": "SpaceX Starlink Priority",
                "role": "failover_tier_3",
                "policy_mode": "Tier-3 Disaster Recovery Satellite (Critical Ops Only)",
                "gateway_port": 8,
                "speed_down_mbps": 220,
                "speed_up_mbps": 25,
                "medium": "LEO Satellite Terminal → Cat6 RJ45 WAN4",
                "public_ip": "143.131.64.201",
                "latency_ms": 46,
                "loss_threshold_pct": 12,
                "metered": True,
                "status": "standby",
                "allowed_vlans": [1, 10, 20],
                "allowed_device_tiers": ["critical"],
            },
        ],
    }

    return {
        "site": "default",
        "host": "https://192.168.1.1 (Demo Dataset)",
        "networks": networks,
        "port_profiles": port_profiles,
        "devices": devices,
        "clients": clients,
        "wlans": wlans,
        "firewall_rules": [],
        "traffic_rules": traffic_rules,
        "wan_config": wan_config,
    }
