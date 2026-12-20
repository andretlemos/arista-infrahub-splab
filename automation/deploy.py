import os
import argparse
from ipaddress import ip_network
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from infrahub_sdk import Config, InfrahubClientSync
from nornir import InitNornir
from nornir.core.task import Task, Result
from netmiko import ConnectHandler

from nornir_utils.plugins.functions import print_result


# Load GraphQL query & Jinja2 template relative to this file
AUTOMATION_DIR = Path(__file__).resolve().parent
QUERY = (AUTOMATION_DIR / "queries/device_config.gql").read_text()

jinja_env = Environment(
    loader=FileSystemLoader(str(AUTOMATION_DIR / "templates")),
    trim_blocks=True,
    lstrip_blocks=True,
)

template = jinja_env.get_template("arista.j2")


def send_configs(task: Task, configs: list[str]) -> Result:
    connection = ConnectHandler(
        device_type="arista_eos",
        host=task.host.hostname,
        username=task.host.username,
        password=task.host.password,
        fast_cli=False,
        timeout=30,
    )
    try:
        connection.enable()
        output = connection.send_config_set(
            configs,
            error_pattern=r"% (?:Invalid input|Incomplete command|Ambiguous command|Error)",
        )
        connection.save_config()
        return Result(host=task.host, changed=True, result=output)
    finally:
        connection.disconnect()

config = Config(
    api_token=os.getenv("INFRAHUB_API_TOKEN")
)

client = InfrahubClientSync(
    address=os.getenv(
        "INFRAHUB_ADDRESS",
        "http://localhost:8000",
    ),
    config=config,
)


def render_and_deploy(task: Task, dry_run: bool = False) -> Result:
    # Query Infrahub
    resp = client.execute_graphql(
        query=QUERY,
        variables={"device_name": task.host.name},
    )

    device_edges = resp["DcimDevice"]["edges"]
    if not device_edges:
        return Result(
            host=task.host,
            failed=True,
            result=f"Device {task.host.name} not found in Infrahub",
        )
    device = device_edges[0]["node"]

    isis_edges = resp["RoutingISIS"]["edges"]
    isis = isis_edges[0]["node"] if isis_edges else None
    sr_mpls_edges = resp["RoutingSRMPLS"]["edges"]
    sr_mpls = sr_mpls_edges[0]["node"] if sr_mpls_edges else None
    bgp_edges = resp["RoutingBGPSession"]["edges"]
    bgp_sessions = []
    bgp_by_remote_ip = {}
    for edge in bgp_edges:
        session = edge["node"]
        if session["status"]["value"] != "active":
            continue
        remote_ip = (
            session.get("remote_ip", {})
            .get("node", {})
            .get("address", {})
            .get("value")
        )
        if not remote_ip:
            continue
        existing = bgp_by_remote_ip.get(remote_ip)
        if existing is None:
            bgp_by_remote_ip[remote_ip] = session
        elif (
            existing.get("remote_as", {}).get("node") is None
            and session.get("remote_as", {}).get("node") is not None
        ):
            bgp_by_remote_ip[remote_ip] = session
    bgp_sessions = list(bgp_by_remote_ip.values())
    customer_ipv6_prefixes = sorted({
        prefix["node"]["prefix"]["value"]
        for session in bgp_sessions
        if session["session_type"]["value"] == "external"
        and ":" in session["remote_ip"]["node"]["address"]["value"]
        and session.get("remote_as", {}).get("node")
        for prefix in session["remote_as"]["node"]["received_prefixes"]["edges"]
        if ip_network(prefix["node"]["prefix"]["value"]).version == 6
    })

    isis_interfaces = {}

    if isis:
        for edge in isis["interfaces"]["edges"]:
            node = edge["node"]
            isis_interfaces[
                node["interface"]["node"]["name"]["value"]
            ] = node

    # Render configuration
    config_text = template.render(
        device=device,
        isis=isis,
        isis_interfaces=isis_interfaces,
        sr_mpls=sr_mpls,
        bgp_sessions=bgp_sessions,
        customer_ipv6_prefixes=customer_ipv6_prefixes,
    )

    rendered_dir = AUTOMATION_DIR / "rendered"
    rendered_dir.mkdir(exist_ok=True)
    (rendered_dir / f"{task.host.name}.cfg").write_text(config_text)

    if dry_run:
        return Result(
            host=task.host,
            changed=False,
            result=config_text,
        )

    # Remove separators used in configs
    config_lines = [
        line.rstrip()
        for line in config_text.splitlines()
        if line.strip() and set(line.strip()) != {"!"}
    ]

    return task.run(
        task=send_configs,
        configs=config_lines,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    nr = InitNornir(config_file=str(AUTOMATION_DIR / "config.yml"))

    for host in nr.inventory.hosts.values():
        if host.hostname and "/" in host.hostname:
            host.hostname = host.hostname.split("/")[0]

        host.username = os.getenv("EOS_USERNAME", "admin")
        host.password = os.getenv("EOS_PASSWORD", "admin")
        host.platform = "arista_eos"

    results = nr.run(
        task=render_and_deploy,
        dry_run=args.dry_run,
    )

    print_result(results)