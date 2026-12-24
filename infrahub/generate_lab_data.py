from pathlib import Path
from ipaddress import IPv6Address

import yaml


data_dir = Path(__file__).parent / "data"
data_dir.mkdir(exist_ok=True)

provider_asn = 65500

provider_devices = [
    ("p1", "Core P Router", "172.20.20.11/24", "10.0.0.11/32", "49.0001.0102.5500.0011.00", 11),
    ("p2", "Core P Router", "172.20.20.12/24", "10.0.0.12/32", "49.0001.0102.5500.0012.00", 12),
    ("p3", "Core P Router", "172.20.20.13/24", "10.0.0.13/32", "49.0001.0102.5500.0013.00", 13),
    ("p4", "Core P Router", "172.20.20.14/24", "10.0.0.14/32", "49.0001.0102.5500.0014.00", 14),
    ("pe1", "Provider Edge Router", "172.20.20.21/24", "10.0.0.21/32", "49.0001.0102.5500.0021.00", 21),
    ("pe2", "Provider Edge Router", "172.20.20.22/24", "10.0.0.22/32", "49.0001.0102.5500.0022.00", 22),
    ("pe3", "Provider Edge Router", "172.20.20.23/24", "10.0.0.23/32", "49.0001.0102.5500.0023.00", 23),
    ("pe4", "Provider Edge Router", "172.20.20.24/24", "10.0.0.24/32", "49.0001.0102.5500.0024.00", 24),
    ("rr1", "Route Reflector", "172.20.20.31/24", "10.0.0.31/32", "49.0001.0102.5500.0031.00", 31),
    ("rr2", "Route Reflector", "172.20.20.32/24", "10.0.0.32/32", "49.0001.0102.5500.0032.00", 32),
]

remote_asns = [
    (65501, "AS65501", "Customer AS 65501", ["10.2.1.0/24", "10.1.0.72/31", "3fff:10:2:1::/64", "3fff:10:1:12::/127"]),
    (65502, "AS65502", "Customer AS 65502", ["10.2.2.0/24", "10.1.0.74/31", "3fff:10:2:2::/64", "3fff:10:1:13::/127"]),
    (65503, "AS65503", "Customer AS 65503", ["10.2.3.0/24", "10.1.0.76/31", "3fff:10:2:3::/64", "3fff:10:1:14::/127"]),
    (65504, "AS65504", "Customer AS 65504", ["10.2.4.0/24", "10.1.0.78/31", "3fff:10:2:4::/64", "3fff:10:1:15::/127"]),
]

def ipv6_loopback(name):
    index = next(index for device, *_, index in provider_devices if device == name)
    return f"3fff:10:0:{index:x}::1/64"


def ipv6_link(block, number, endpoint):
    network = IPv6Address(f"3fff:10:{block}:{number:x}::")
    return f"{network + endpoint}/127"


def eos_interface(interface_name):
    if interface_name.startswith("eth"):
        return "Ethernet" + interface_name[3:]
    return interface_name

links = []
next_p2p = 0


def add_link(a_dev, a_if, b_dev, b_if, description):
    global next_p2p
    base = next_p2p * 4 + 1
    a_ip = f"10.1.0.{base}/30"
    b_ip = f"10.1.0.{base + 1}/30"
    next_p2p += 1
    links.append((a_dev, a_if, b_dev, b_if, a_ip, b_ip, description))


for a, b in [("p1", "p2"), ("p1", "p3"), ("p1", "p4"),
             ("p2", "p3"), ("p2", "p4"), ("p3", "p4")]:
    add_link(a, f"eth{ {'p1':0,'p2':1,'p3':2,'p4':3}[a] + 1 }", b,
             f"eth{ {'p1':0,'p2':1,'p3':2,'p4':3}[b] + 1 }",
             f"{a}-{b} core")

# Core full mesh endpoints are assigned explicitly to match containerlab.
links = []
next_p2p = 0
core_links = [
    ("p1", "eth1", "p2", "eth1"),
    ("p1", "eth2", "p3", "eth1"),
    ("p1", "eth3", "p4", "eth1"),
    ("p2", "eth2", "p3", "eth2"),
    ("p2", "eth3", "p4", "eth2"),
    ("p3", "eth3", "p4", "eth3"),
]
for a_dev, a_if, b_dev, b_if in core_links:
    add_link(a_dev, a_if, b_dev, b_if, f"{a_dev}-{b_dev} core")

pe_links = [
    ("p1", "eth4", "pe1", "eth1"), ("p2", "eth4", "pe1", "eth2"),
    ("p1", "eth5", "pe2", "eth1"), ("p2", "eth5", "pe2", "eth2"),
    ("p3", "eth4", "pe3", "eth1"), ("p4", "eth4", "pe3", "eth2"),
    ("p3", "eth5", "pe4", "eth1"), ("p4", "eth5", "pe4", "eth2"),
]
for a_dev, a_if, b_dev, b_if in pe_links:
    add_link(a_dev, a_if, b_dev, b_if, f"{a_dev}-{b_dev} edge")

rr_links = [
    ("rr1", "eth1", "p1", "eth6"), ("rr1", "eth2", "p3", "eth6"),
    ("rr2", "eth1", "p2", "eth6"), ("rr2", "eth2", "p4", "eth6"),
]
for a_dev, a_if, b_dev, b_if in rr_links:
    add_link(a_dev, a_if, b_dev, b_if, f"{a_dev}-{b_dev} reflector")

def dump_yaml(filename, kind, data):
    payload = {
        "apiVersion": "infrahub.app/v1",
        "kind": "Object",
        "spec": {"kind": kind, "data": data},
    }
    with open(data_dir / filename, "w") as output:
        yaml.safe_dump(payload, output, sort_keys=False)


dump_yaml("00_locations.yml", "LocationRegion", [
    {"name": "global"}
])
dump_yaml("00_locations_country.yml", "LocationCountry", [
    {"name": "Brazil", "parent": "global"}
])
dump_yaml("00_locations_metro.yml", "LocationMetro", [
    {"name": "sao-paulo", "parent": "Brazil"}
])
dump_yaml("00_site_and_vrf.yml", "LocationSite", [
    {"name": "sp-lab", "status": "active", "parent": "sao-paulo"}
])
dump_yaml("00_organization.yml", "OrganizationProvider", [
    {"name": "Arista SP Lab"}
])
dump_yaml("00a_manufacturer.yml", "OrganizationManufacturer", [
    {"name": "Arista", "description": "Arista Networks"}
])
dump_yaml("00c_platform.yml", "DcimPlatform", [
    {
        "name": "EOS",
        "description": "Arista EOS",
        "manufacturer": "Arista",
    }
])
dump_yaml("00b_device_types.yml", "DcimDeviceType", [
    {
        "name": "cEOS",
        "description": "Containerized EOS lab router",
        "part_number": "ceos:4.36.0F",
        "height": 1,
        "full_depth": False,
        "manufacturer": "Arista",
    }
])
dump_yaml("00b_vrf.yml", "IpamVRF", [
    {"name": "default", "description": "Global Underlay / Default VRF"}
])

dump_yaml("01_base_infra.yml", "DcimDevice", [
    {
        "name": name,
        "description": desc,
        "status": "active",
        "role": "core" if (name.startswith("p") and not name.startswith("pe")) or name.startswith("rr") else "edge",
        "location": "sp-lab",
        "device_type": "cEOS",
        "platform": "EOS",
    }
    for name, desc, *_ in provider_devices
])

dump_yaml("02_prefixes.yml", "IpamPrefix", [
    {"prefix": "172.20.20.0/24", "description": "Containerlab Management"},
    {"prefix": "10.0.0.0/24", "description": "AS65500 loopbacks"},
    {"prefix": "10.2.0.0/16", "description": "Customer LAN networks"},
    {"prefix": "10.1.0.0/16", "description": "AS65500 core, edge and CE P2P"},
    {"prefix": "3fff:10::/32", "description": "Lab IPv6 global unique prefixes"},
    {"prefix": "3fff:10:0::/48", "description": "AS65500 IPv6 loopbacks"},
    {"prefix": "3fff:10:1::/48", "description": "AS65500 IPv6 core and edge links"},
    {"prefix": "3fff:10:2::/48", "description": "Customer LAN IPv6 networks"},
    *[
        {"prefix": ipv6_link(2, number, 0), "description": desc}
        for number, (*_, desc) in enumerate(links, start=1)
    ],
    *[
        {"prefix": ipv6_link(1, 11 + number, 0), "description": f"pe{number} to AS{65500 + number}"}
        for number in range(1, 5)
    ],
    *[
        {"prefix": prefix, "description": f"Prefix received from AS{asn}", "role": "customer"}
        for asn, name, desc, prefixes in remote_asns
        for prefix in prefixes
    ],
])

phys_data = []
virt_data = []
for name, desc, mgmt, loopback, *rest in provider_devices:
    phys_data.append({"device": name, "name": "Management0", "role": "management", "status": "active", "mpls_enabled": False})
    interfaces = []
    for link_a, link_a_if, link_b, link_b_if, *_ in links:
        if link_a == name:
            interfaces = interfaces + [link_a_if]
        if link_b == name:
            interfaces = interfaces + [link_b_if]
    for intf in dict.fromkeys(interfaces):
        eos_intf = eos_interface(intf)
        role = "core" if (name.startswith("p") and not name.startswith("pe")) or name.startswith("rr") else "customer"
        phys_data.append({"device": name, "name": eos_intf, "role": role, "status": "active", "mpls_enabled": eos_intf.startswith("Ethernet")})
    virt_data.append({"device": name, "name": "Loopback0", "role": "core", "status": "active", "mpls_enabled": False})
for number in range(1, 5):
    phys_data.append({"device": f"pe{number}", "name": "Ethernet3", "role": "customer", "status": "active", "mpls_enabled": False})
    phys_data.append({"device": f"pe{number}", "name": "Ethernet4", "role": "customer", "status": "active", "mpls_enabled": False})

dump_yaml("03_interfaces_physical.yml", "InterfacePhysical", phys_data)
dump_yaml("04_interfaces_virtual.yml", "InterfaceVirtual", virt_data)

ip_data = []
for name, desc, mgmt, loopback, *rest in provider_devices:
    ip_data.append({"address": mgmt, "description": f"{name} Management0", "interface": [name, "Management0"]})
    ip_data.append({"address": loopback, "description": f"{name} Loopback0", "interface": [name, "Loopback0"]})
    ip_data.append({"address": ipv6_loopback(name), "description": f"{name} Loopback0 IPv6", "interface": [name, "Loopback0"]})
for number, (a_dev, a_if, b_dev, b_if, a_ip, b_ip, desc) in enumerate(links, start=1):
    ip_data.append({"address": a_ip, "description": desc, "interface": [a_dev, eos_interface(a_if)]})
    ip_data.append({"address": b_ip, "description": desc, "interface": [b_dev, eos_interface(b_if)]})
    ip_data.append({"address": ipv6_link(2, number, 0), "description": desc, "interface": [a_dev, eos_interface(a_if)]})
    ip_data.append({"address": ipv6_link(2, number, 1), "description": desc, "interface": [b_dev, eos_interface(b_if)]})
for number in range(1, 5):
    for endpoint in range(2):
        interface = {"interface": [f"pe{number}", "Ethernet3"]} if endpoint == 0 else {}
        ip_data.append({"address": f"10.1.0.{74 + (number - 1) * 4 - endpoint}/30", "description": f"pe{number} to AS{65500 + number}", **interface})
        ip_data.append({
            "address": f"3fff:10:1:{11 + number}::{1 if endpoint == 1 else 2}/64",
            "description": f"pe{number} to AS{65500 + number}",
            **interface,
        })
        ip_data.append({"address": ipv6_link(2, number, endpoint), "description": f"AS{65500 + number} to client{number}"})
    ip_data.append({"address": f"3fff:10:2:{number}::1/64", "description": f"AS{65500 + number} Loopback0 IPv6"})
dump_yaml("05_ip_addresses.yml", "IpamIPAddress", ip_data)

cable_data = []
for index, (a_dev, a_if, b_dev, b_if, *_rest) in enumerate(links, start=1):
    cable_data.append({
        "label": f"CBL-AS65500-{index:02d}",
        "status": "connected",
        "connected_endpoints": [[a_dev, eos_interface(a_if)], [b_dev, eos_interface(b_if)]],
    })
dump_yaml("06_cables.yml", "DcimCable", cable_data)

isis_data = []
for name, desc, mgmt, loopback, net, index in provider_devices:
    isis_data.append({
        "device": name, "vrf": "default", "status": "active",
        "instance_name": "CORE", "description": f"{name}-isis-core",
        "net": net, "is_type": "level-2", "metric_style": "wide",
        "router_id": ["default", loopback],
    })
dump_yaml("07_routing_isis.yml", "RoutingISIS", isis_data)

isis_intf_data = []
for name, desc, mgmt, loopback, net, index in provider_devices:
    isis_intf_data.append({
        "name": f"{name}-Loopback0-CORE",
        "isis": f"{name}-isis-core", "interface": [name, "Loopback0"],
        "network_type": "point-to-point", "circuit_type": "level-2",
        "metric": 0, "passive": True, "bfd": False,
    })
for a_dev, a_if, b_dev, b_if, *_rest in links:
    if a_dev.startswith("p") or a_dev.startswith("pe") or a_dev.startswith("rr"):
        isis_intf_data.append({
            "name": f"{a_dev}-{eos_interface(a_if)}-CORE",
            "isis": f"{a_dev}-isis-core", "interface": [a_dev, eos_interface(a_if)],
            "network_type": "point-to-point", "circuit_type": "level-2",
            "metric": 10, "passive": False, "bfd": True,
        })
    if b_dev.startswith("p") or b_dev.startswith("pe") or b_dev.startswith("rr"):
        isis_intf_data.append({
            "name": f"{b_dev}-{eos_interface(b_if)}-CORE",
            "isis": f"{b_dev}-isis-core", "interface": [b_dev, eos_interface(b_if)],
            "network_type": "point-to-point", "circuit_type": "level-2",
            "metric": 10, "passive": False, "bfd": True,
        })
dump_yaml("08_routing_isis_interfaces.yml", "RoutingISISInterface", isis_intf_data)

primary_data = []
for name, desc, mgmt, loopback, *rest in provider_devices:
    primary_data.append({
        "name": name,
        "location": "sp-lab",
        "primary_address": ["default", loopback],
        "oob_ip": ["default", mgmt],
    })
dump_yaml("09_device_primary_ips.yml", "DcimDevice", primary_data)

sr_mpls_data = []
for name, desc, mgmt, loopback, net, index in provider_devices:
    sr_mpls_data.append({
        "device": name, "vrf": "default", "status": "active",
        "description": f"{name}-sr-mpls",
        "enabled": True, "segment_index": index,
        "local_block_start": 16000, "local_block_end": 23999,
        "router_id": ["default", loopback],
    })
dump_yaml("10_routing_sr_mpls.yml", "RoutingSRMPLS", sr_mpls_data)

dump_yaml("10b_routing_autonomous_systems.yml", "RoutingAutonomousSystem", [
    {
        "name": "AS65500",
        "asn": provider_asn,
        "description": "Containerlab service provider AS",
        "organization": "Arista SP Lab",
        "location": "sp-lab",
        "devices": [
            {
                "kind": "DcimDevice",
                "data": {"name": name, "location": "sp-lab"},
            }
            for name, *_rest in provider_devices
        ],
    },
    *[
        {
            "name": name,
            "asn": asn,
            "description": desc,
            "organization": "Arista SP Lab",
            "received_prefixes": [["default", prefix] for prefix in prefixes],
        }
        for asn, name, desc, prefixes in remote_asns
    ],
])

bgp_session_data = []
rr_peers = {
    "rr1": ["pe1", "pe2", "pe3", "pe4"],
    "rr2": ["pe1", "pe2", "pe3", "pe4"],
}
for rr, peers in rr_peers.items():
    rr_lo = next(loopback for name, desc, mgmt, loopback, net, index in provider_devices if name == rr)
    for peer in peers:
        peer_lo = next(loopback for name, desc, mgmt, loopback, net, index in provider_devices if name == peer)
        bgp_session_data.append({
            "device": rr,
            "vrf": "default",
            "status": "active",
            "description": f"{rr}-to-{peer}",
            "session_type": "internal",
            "role": "backbone",
            "local_as": ["65500", "AS65500"],
            "remote_as": ["65500", "AS65500"],
            "local_ip": ["default", rr_lo],
            "remote_ip": ["default", peer_lo],
        })
        bgp_session_data.append({
            "device": rr, "vrf": "default", "status": "active",
            "description": f"{rr}-to-{peer}-ipv6", "session_type": "internal", "role": "backbone",
            "local_as": ["65500", "AS65500"], "remote_as": ["65500", "AS65500"],
            "local_ip": ["default", ipv6_loopback(rr)], "remote_ip": ["default", ipv6_loopback(peer)],
        })

for pe_number in range(1, 5):
    pe = f"pe{pe_number}"
    ce = f"AS6550{pe_number}"
    pe_ip = f"10.1.0.{74 + (pe_number - 1) * 4}/30"
    ce_ip = f"10.1.0.{73 + (pe_number - 1) * 4}/30"
    bgp_session_data.append({
        "device": pe,
        "vrf": "default",
        "status": "active",
        "description": f"{pe}-to-{ce}",
        "session_type": "external",
        "role": "peering",
        "local_as": ["65500", "AS65500"],
        "remote_as": [str(65500 + pe_number), ce],
        "local_ip": ["default", pe_ip],
        "remote_ip": ["default", ce_ip],
    })
    bgp_session_data.append({
        "device": pe, "vrf": "default", "status": "active",
        "description": f"{pe}-to-{ce}-ipv6", "session_type": "external", "role": "peering",
        "local_as": ["65500", "AS65500"], "remote_as": [str(65500 + pe_number), ce],
        "local_ip": ["default", f"3fff:10:1:{11 + pe_number}::2/64"],
        "remote_ip": ["default", f"3fff:10:1:{11 + pe_number}::1/64"],
    })
    for rr in ("rr1", "rr2"):
        bgp_session_data.append({
            "device": pe,
            "vrf": "default",
            "status": "active",
            "description": f"{pe}-to-{rr}",
            "session_type": "internal",
            "role": "backbone",
            "local_as": ["65500", "AS65500"],
            "remote_as": ["65500", "AS65500"],
            "local_ip": ["default", next(loopback for name, desc, mgmt, loopback, net, index in provider_devices if name == pe)],
            "remote_ip": ["default", next(loopback for name, desc, mgmt, loopback, net, index in provider_devices if name == rr)],
        })
        bgp_session_data.append({
            "device": pe, "vrf": "default", "status": "active",
            "description": f"{pe}-to-{rr}-ipv6", "session_type": "internal", "role": "backbone",
            "local_as": ["65500", "AS65500"], "remote_as": ["65500", "AS65500"],
            "local_ip": ["default", ipv6_loopback(pe)], "remote_ip": ["default", ipv6_loopback(rr)],
        })

dump_yaml("11_routing_bgp_sessions.yml", "RoutingBGPSession", bgp_session_data)

dump_yaml("16_routing_evpn_services.yml", "RoutingEVPNService", [
    {
        "name": "client1-client3",
        "description": "EVPN point-to-point service between client1 and client3",
        "evi": 101,
        "route_target": "65500:101",
        "endpoint_a_service_id": 1,
        "endpoint_b_service_id": 2,
        "endpoint_a": ["pe1", "Ethernet4"],
        "endpoint_b": ["pe3", "Ethernet4"],
        "vlan": "EVPN-101",
    },
    {
        "name": "client2-client4",
        "description": "EVPN point-to-point service between client2 and client4",
        "evi": 102,
        "route_target": "65500:102",
        "endpoint_a_service_id": 1,
        "endpoint_b_service_id": 2,
        "endpoint_a": ["pe2", "Ethernet4"],
        "endpoint_b": ["pe4", "Ethernet4"],
        "vlan": "EVPN-102",
    },
])

dump_yaml("13_backbone_devices_group.yml", "CoreStandardGroup", [
    {
        "name": "Backbone_Devices",
        "label": "Backbone Devices",
        "description": "Provider and route-reflector devices managed by the lab automation",
        "members": [
            {
                "kind": "DcimDevice",
                "data": {"name": name, "location": "sp-lab"},
            }
            for name in ("p1", "p2", "p3", "p4", "pe1", "pe2", "pe3", "pe4", "rr1", "rr2")
        ],
    }
])

dump_yaml("14_vlan_groups.yml", "IpamVLANGroup", [
    {
        "name": "AS65500-EVPN",
        "description": "EVPN VLAN domains for AS 65500 backbone services",
        "scope": "sp-lab",
    }
])

dump_yaml("15_evpn_vlans.yml", "IpamVLAN", [
    {
        "name": "EVPN-101",
        "description": "Point-to-point EVPN service between client1 and client3",
        "vlan_id": 101,
        "status": "active",
        "vlan_group": "AS65500-EVPN",
    },
    {
        "name": "EVPN-102",
        "description": "Point-to-point EVPN service between client2 and client4",
        "vlan_id": 102,
        "status": "active",
        "vlan_group": "AS65500-EVPN",
    },
])

print("Regenerated complete lab data in infrahub/data/")
