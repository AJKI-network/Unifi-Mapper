import tempfile
import unittest
from pathlib import Path

from html_renderer import render_html_map
from topology_analyzer import TopologyAnalyzer
from unifi_client import generate_demo_raw_data
from unifi_mapper import _validate_controller_url
from unifi_provisioner import (
    StackProvisioner,
    build_raw_from_template,
    check_compatibility,
    export_config_template,
    generate_starter_template,
)


class TestUniFiMapper(unittest.TestCase):
    def test_validate_controller_url(self) -> None:
        self.assertEqual(_validate_controller_url("192.168.1.1"), "https://192.168.1.1")
        self.assertEqual(_validate_controller_url("http://10.0.0.1/"), "http://10.0.0.1")
        with self.assertRaises(ValueError):
            _validate_controller_url("file:///etc/passwd")

    def test_topology_analyzer_demo_and_mac_inventory(self) -> None:
        raw = generate_demo_raw_data()
        topo = TopologyAnalyzer(raw).analyze()
        self.assertGreaterEqual(len(topo["vlans"]), 6)
        self.assertGreaterEqual(len(topo["devices"]), 5)
        self.assertGreaterEqual(len(topo["mac_inventory"]), 20)
        self.assertEqual(len(topo["wan_config"]["isps"]), 4)

    def test_default_primary_isp_only(self) -> None:
        raw = {
            "host": "https://192.168.1.1",
            "site": "default",
            "networks": [{"_id": "n1", "name": "Default", "purpose": "corporate", "vlan_enabled": False, "vlan": 1}],
            "port_profiles": [],
            "wlans": [],
            "devices": [],
            "clients": [],
        }
        topo = TopologyAnalyzer(raw).analyze()
        self.assertEqual(len(topo["wan_config"]["isps"]), 1)
        self.assertEqual(topo["wan_config"]["isps"][0]["wan_id"], "WAN1")

    def test_port_speeds_virtual_unmanaged_and_airlink(self) -> None:
        raw = {
            "host": "https://192.168.1.1",
            "site": "default",
            "networks": [{"_id": "n1", "name": "Default", "purpose": "corporate", "vlan_enabled": False, "vlan": 1}],
            "port_profiles": [],
            "wlans": [],
            "devices": [
                {
                    "mac": "f4:92:bf:10:00:01",
                    "name": "Core-Switch",
                    "model": "USL24P",
                    "type": "usw",
                    "port_table": [
                        {"port_idx": 1, "name": "Desk Port", "enable": True, "up": True, "speed": 1000},
                        {"port_idx": 2, "name": "Proxmox Trunk", "enable": True, "up": True, "speed": 10000, "is_sfp": True},
                        {"port_idx": 3, "name": "Unused", "enable": True, "up": False, "speed": 0},
                    ],
                },
                {
                    "mac": "f4:92:bf:20:00:01",
                    "name": "AP-Root",
                    "model": "U6PRO",
                    "type": "uap",
                    "port_table": [{"port_idx": 1, "name": "Port 1", "enable": True, "up": True, "speed": 1000}],
                },
                {
                    "mac": "f4:92:bf:20:00:02",
                    "name": "AP-Mesh",
                    "model": "U6PRO",
                    "type": "uap",
                    "uplink": {"uplink_mac": "f4:92:bf:20:00:01", "type": "wireless", "tx_rate": 1200000},
                    "port_table": [{"port_idx": 1, "name": "Port 1", "enable": True, "up": False, "speed": 0}],
                },
            ],
            "clients": [
                {"mac": "aa:11:22:33:44:01", "name": "PC-1", "oui": "Dell", "ip": "192.168.1.10", "is_wired": True, "sw_mac": "f4:92:bf:10:00:01", "sw_port": 1},
                {"mac": "aa:11:22:33:44:02", "name": "Printer-1", "oui": "Brother", "ip": "192.168.1.11", "is_wired": True, "sw_mac": "f4:92:bf:10:00:01", "sw_port": 1},
                {"mac": "52:54:00:11:22:01", "name": "vm-1", "oui": "QEMU", "ip": "192.168.1.20", "is_wired": True, "sw_mac": "f4:92:bf:10:00:01", "sw_port": 2},
                {"mac": "52:54:00:11:22:02", "name": "vm-2", "oui": "QEMU", "ip": "192.168.1.21", "is_wired": True, "sw_mac": "f4:92:bf:10:00:01", "sw_port": 2},
            ],
        }
        topo = TopologyAnalyzer(raw).analyze()
        ports = {p["port_idx"]: p for p in topo["devices"][0]["ports"]}
        self.assertEqual(ports[1]["speed_label"], "1G")
        self.assertEqual(ports[1]["multi_device_type"], "unmanaged_switch")
        self.assertEqual(ports[2]["speed_label"], "10G")
        self.assertEqual(ports[2]["multi_device_type"], "virtual_switch")
        self.assertEqual(ports[3]["speed_label"], "Down")

        mesh_links = [l for l in topo["links"] if l.get("link_type") == "wireless_mesh"]
        self.assertEqual(len(mesh_links), 1)
        self.assertEqual(mesh_links[0]["speed"], 1200)

    def test_network_audit_and_xss_escaping(self) -> None:
        raw = {
            "host": "https://192.168.1.1",
            "site": "default<script>alert(1)</script>",
            "networks": [
                {"_id": "n1", "name": "Corp", "purpose": "corporate", "vlan_enabled": True, "vlan": 10, "ip_subnet": "10.10.0.1/23", "dhcpd_enabled": True, "dhcpd_start": "10.10.0.50", "dhcpd_stop": "10.10.0.200"},
                {"_id": "n2", "name": "IoT", "purpose": "corporate", "vlan_enabled": True, "vlan": 20, "ip_subnet": "10.10.1.1/24", "network_isolation_enabled": True},
            ],
            "port_profiles": [],
            "wlans": [],
            "devices": [{"mac": "f4:92:bf:10:00:01", "name": "GW", "ip": "10.10.0.1", "model": "UDMPRO", "type": "udm", "port_table": [
                {"port_idx": 1, "name": "P1", "enable": True, "up": True, "native_networkconf_id": "n1"}
            ]}],
            "clients": [
                {"mac": "aa:00:00:00:00:01", "name": "</script><script>alert(1)</script>", "ip": "10.10.0.100", "is_wired": True, "sw_mac": "f4:92:bf:10:00:01", "sw_port": 1, "use_fixedip": True},
                {"mac": "aa:00:00:00:00:02", "name": "DupHost", "ip": "10.10.0.100", "is_wired": True, "sw_mac": "f4:92:bf:10:00:01", "sw_port": 1},
            ],
        }
        topo = TopologyAnalyzer(raw).analyze()
        cats = {a["category"] for a in topo["network_audit"]}
        self.assertTrue({"Subnet Overlap", "IP Conflict", "DHCP Collision", "Security / ACL"}.issubset(cats))

        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "map.html"
            render_html_map(topo, str(out))
            html_txt = out.read_text(encoding="utf-8")
            self.assertIn("function escapeHtml(val)", html_txt)
            self.assertIn("async function apiFetch(", html_txt)
            self.assertIn("renderDesignCenter", html_txt)
            self.assertIn("Cable_Schedule", html_txt)
            self.assertIn("BOM_Budget", html_txt)
            self.assertNotIn("<script>alert(1)</script>", html_txt)

    def test_provisioner_template_and_compatibility(self) -> None:
        src = generate_demo_raw_data()
        tpl = export_config_template(src)
        self.assertEqual(len(tpl["vlans"]), 6)
        self.assertEqual(len(tpl["port_profiles"]), 5)

        starter = generate_starter_template()
        built = build_raw_from_template(starter, existing_raw=src)
        prov = StackProvisioner(source_raw=built, target_raw=src, dry_run=True, include_sections={"networks", "port_profiles"})
        rep = prov.sync()
        self.assertEqual(rep["errors"], [])

        compat = check_compatibility(src, {"devices": [{"_id": "t1", "name": "Branch-UCG", "mac": "aa:bb:cc:00:00:01", "model": "UCGULTRA"}]}, device_map={"UDM-Pro-Core": "Branch-UCG"})
        self.assertEqual(compat["status"], "incompatible")
        self.assertTrue(any("only has 5 ports" in w for w in compat["warnings"]))
        self.assertTrue(any("hardware limit of 2500 Mbps" in b for b in compat["blocking_issues"]))

    def test_hardware_limits_and_incompatible_blocking(self) -> None:
        src = generate_demo_raw_data()
        topo = TopologyAnalyzer(src).analyze()
        gw = next(d for d in topo["devices"] if d["role"] == "gateway")
        ap = next(d for d in topo["devices"] if d["role"] == "ap")
        self.assertEqual(gw["hardware_limits"]["ids_ips_mbps"], 3500)
        self.assertEqual(ap["hardware_limits"]["max_speed_mbps"], 1000)

        # Mapping a switch onto an AP must be blocked as incompatible
        bad_compat = check_compatibility(
            src,
            {"devices": [{"_id": "ap1", "name": "Target-AP", "mac": "aa:bb:cc:00:00:09", "model": "U6PRO", "type": "uap"}]},
            device_map={"USW-Pro-24-PoE-Rack": "Target-AP"},
        )
        self.assertFalse(bad_compat["compatible"])
        self.assertEqual(bad_compat["status"], "incompatible")

        # StackProvisioner must refuse to apply switch overrides onto an AP
        prov = StackProvisioner(
            source_raw=src,
            target_raw={"networks": [], "port_profiles": [], "wlans": [], "firewall_rules": [], "traffic_rules": [], "devices": [{"_id": "ap1", "name": "Target-AP", "mac": "aa:bb:cc:00:00:09", "model": "U6PRO", "type": "uap"}]},
            device_map={"USW-Pro-24-PoE-Rack": "Target-AP"},
            dry_run=True,
            include_sections={"port_overrides"},
        )
        rep = prov.sync()
        self.assertTrue(any("Blocked incompatible hardware mapping" in e for e in rep["errors"]))


if __name__ == "__main__":
    unittest.main()
