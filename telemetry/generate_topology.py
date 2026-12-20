from pathlib import Path
from math import hypot
from xml.etree import ElementTree as ET

import yaml


ROOT = Path(__file__).resolve().parents[1]
ROUTERS = {f"{prefix}{number}" for prefix, count in (("p", 4), ("pe", 4), ("rr", 2)) for number in range(1, count + 1)}

POSITIONS = {
    "rr1": (160, 155), "rr2": (1440, 155),
    "p1": (590, 150), "p2": (1010, 150),
    "p3": (590, 350), "p4": (1010, 350),
    "pe1": (180, 555), "pe2": (590, 555),
    "pe3": (1010, 555), "pe4": (1420, 555),
    "asn65501": (125, 735), "asn65502": (535, 735),
    "asn65503": (955, 735), "asn65504": (1365, 735),
    "client1": (270, 735), "client2": (680, 735),
    "client3": (1100, 735), "client4": (1510, 735),
    "client11": (125, 890), "client12": (535, 890),
    "client13": (955, 890), "client14": (1365, 890),
}
SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


def interface_name(name: str) -> str:
    return f"Ethernet{name[2:]}" if name.startswith("et") and name[2:].isdigit() else name


def topology_rules(topology: dict) -> dict:
    rules = []
    for link in topology["topology"]["links"]:
        endpoints = [endpoint.split(":", 1) for endpoint in link["endpoints"]]
        for (device, interface), (peer, peer_interface) in (endpoints, endpoints[::-1]):
            if device not in ROUTERS:
                continue
            rules.append({
                "record": "sp_lab_topology_link",
                "expr": "vector(1)",
                "labels": {
                    "source": device,
                    "interface_name": interface_name(interface),
                    "peer": peer,
                    "peer_interface": interface_name(peer_interface),
                },
            })
    return {"groups": [
        {"name": "topology", "interval": "10s", "rules": rules},
        {"name": "traffic", "interval": "10s", "rules": [
            {"record": "sp_lab_interface_out_octets_total", "expr": "intf_ctrs_out_octets"},
        ]},
    ]}


def topology_flow(topology: dict) -> tuple[str, dict]:
    svg = ET.Element(f"{{{SVG_NS}}}svg", {
        "width": "1600", "height": "990", "viewBox": "0 0 1600 990",
        "font-family": "Arial, sans-serif",
    })
    ET.SubElement(svg, f"{{{SVG_NS}}}text", {
        "x": "800", "y": "35", "text-anchor": "middle",
        "fill": "#d9e3f0", "font-size": "20", "font-weight": "bold",
    }).text = "SP LAB  |  INTERFACE TRAFFIC"
    ET.SubElement(svg, f"{{{SVG_NS}}}text", {
        "x": "800", "y": "65", "text-anchor": "middle",
        "fill": "#aab7ca", "font-size": "14",
    }).text = "Each half is outbound traffic from its nearest EOS router. Click a link to filter the dashboard."

    cells = {}
    thresholds = [
        {"color": "#3cbd92", "level": 0},
        {"color": "#3ca9e8", "level": 1000000},
        {"color": "#f2a93b", "level": 10000000},
        {"color": "#ee5454", "level": 100000000},
    ]
    nodes = set()
    for link in topology["topology"]["links"]:
        endpoints = [endpoint.split(":", 1) for endpoint in link["endpoints"]]
        if len(endpoints) != 2:
            raise ValueError(f"Expected two endpoints: {link['endpoints']}")
        (a, a_intf), (b, b_intf) = endpoints
        if a not in POSITIONS or b not in POSITIONS:
            raise ValueError(f"Add positions for topology link: {link['endpoints']}")
        nodes.update((a, b))
        ax, ay = POSITIONS[a]
        bx, by = POSITIONS[b]
        dx, dy = bx - ax, by - ay
        length = hypot(dx, dy)
        if length == 0:
            raise ValueError(f"Nodes have identical positions: {a}, {b}")
        mx, my = (ax + bx) / 2, (ay + by) / 2
        for node, intf, peer, x, y, sign in (
            (a, a_intf, b, ax, ay, 1),
            (b, b_intf, a, bx, by, -1),
        ):
            start_x = x + sign * dx / length * 42
            start_y = y + sign * dy / length * 30
            name = interface_name(intf)
            cell_id = f"{node}-{name.replace('/', '-')}"
            group = ET.SubElement(svg, f"{{{SVG_NS}}}g", {"id": f"link-{cell_id}"})
            ET.SubElement(group, f"{{{SVG_NS}}}title").text = f"{node} {name} -> {peer} (outbound)"
            ET.SubElement(group, f"{{{SVG_NS}}}path", {
                "d": f"M {start_x:.1f} {start_y:.1f} L {mx:.1f} {my:.1f}",
                "stroke": "#64748b", "stroke-width": "5", "fill": "none",
                "stroke-linecap": "round",
            })
            if node not in ROUTERS:
                continue
            data_ref = f"{node}/{name}"
            click = {"grafanaVariables": {"on": {"device": node, "interface": name}}}
            cells[f"link-{cell_id}"] = {
                "dataRef": data_ref,
                "strokeColor": {"gradientMode": "none", "thresholds": thresholds},
                "clickActions": click,
            }
            tx = start_x * 0.6 + mx * 0.4 + sign * -dy / length * 9
            ty = start_y * 0.6 + my * 0.4 + sign * dx / length * 9
            if node.startswith("pe") and peer.startswith(("asn", "client")):
                tx += -28 if mx < start_x else 28
            ET.SubElement(svg, f"{{{SVG_NS}}}text", {
                "id": f"rate-{cell_id}", "x": f"{tx:.1f}", "y": f"{ty:.1f}",
                "text-anchor": "middle", "fill": "#dbeafe", "font-size": "12",
                "stroke": "#111827", "stroke-width": "3", "paint-order": "stroke",
            }).text = name.replace("Ethernet", "Et")
            cells[f"rate-{cell_id}"] = {
                "dataRef": data_ref,
                "label": {"separator": "space", "units": "bps", "decimalPoints": 1},
                "clickActions": click,
            }

    for node in sorted(nodes):
        x, y = POSITIONS[node]
        kind = "EOS" if node in ROUTERS else "IOL" if node.startswith("asn") else "CLIENT"
        color = "#146886" if kind == "EOS" else "#6c5688" if kind == "IOL" else "#465466"
        group = ET.SubElement(svg, f"{{{SVG_NS}}}g")
        ET.SubElement(group, f"{{{SVG_NS}}}rect", {
            "x": str(x - 44), "y": str(y - 23), "width": "88", "height": "46",
            "rx": "10", "fill": "#1c2a3a", "stroke": color, "stroke-width": "2",
        })
        ET.SubElement(group, f"{{{SVG_NS}}}text", {
            "x": str(x), "y": str(y - 2), "text-anchor": "middle",
            "fill": "#f2f6fc", "font-size": "14", "font-weight": "bold",
        }).text = node
        ET.SubElement(group, f"{{{SVG_NS}}}text", {
            "x": str(x), "y": str(y + 14), "text-anchor": "middle",
            "fill": "#aab7ca", "font-size": "10",
        }).text = kind

    ET.SubElement(svg, f"{{{SVG_NS}}}text", {
        "x": "800", "y": "960", "text-anchor": "middle",
        "fill": "#aab7ca", "font-size": "14",
    }).text = "Green < 1 Mb/s | Blue >= 1 Mb/s | Orange >= 10 Mb/s | Red >= 100 Mb/s | Gray: no EOS telemetry"
    return ET.tostring(svg, encoding="unicode"), {
        "datapoint": "last",
        "zoomPanPinch": {"wheelActivationKeys": ["Alt"]},
        "cells": cells,
    }


if __name__ == "__main__":
    topology = yaml.safe_load((ROOT / "containerlab/clab.yml").read_text())
    (ROOT / "telemetry/topology_rules.yml").write_text(
        yaml.safe_dump(topology_rules(topology), sort_keys=False)
    )
    svg, flow = topology_flow(topology)
    flow_dir = ROOT / "telemetry/grafana/flow_panels"
    (flow_dir / "sp-lab.svg").write_text(svg)
    (flow_dir / "sp-lab.yml").write_text(yaml.safe_dump(flow, sort_keys=False))
