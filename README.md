# Arista Infrahub SR-MPLS / EVPN Lab

This repository builds an SR-MPLS service-provider lab with Containerlab,
Infrahub as source of truth, EOS configuration automation, and telemetry.

Topology highlights:

- Provider AS 65500
- Core P routers: IS-ISIS Level-2 and SR-MPLS
- PEs and RRs: IS-IS, SR-MPLS, and iBGP
- PEs: eBGP to customer ASes 65501-65504
- EVPN point-to-point services: 101 and 102
- Telemetry: gNMIc, Prometheus, Grafana, Alloy, Loki

## Prerequisites

- Linux host with Docker and Containerlab
- `uv` for the Python environment
- Access to the Infrahub instance (the lab address is `192.168.1.10`)
- EOS/container images and Cisco IOL images required by `containerlab/clab.yml`
- Network access to the management subnet `172.20.20.0/24`

Create a private root `.env` from the credentials supplied for the lab:

```dotenv
INFRAHUB_ADDRESS=http://192.168.1.10:8000
INFRAHUB_API_TOKEN=<token>
INFRAHUB_DEFAULT_BRANCH=main
GRAFANA_USER=<grafana-user>
GRAFANA_PASSWORD=<grafana-password>
```

Do not commit `.env`. It contains credentials. For Grafana running in this lab,
credentials are initialized only when the Grafana database is created.

## Step 1: Start and verify the topology

Generate the topology/telemetry derived files and deploy Containerlab:

```bash
cd arista-infrahub-splab
uv run python telemetry/generate_topology.py
containerlab deploy -t containerlab/clab.yml
containerlab inspect -t containerlab/clab.yml
```

Verify that EOS, telemetry, and customer nodes are running.

![Running lab containers and EOS CLI](/docs/images/lab-running.svg)

## Step 2: Load schemas and data into Infrahub

Source the private environment file and generate the Infrahub YAML objects:

```bash
set -a
. ./.env
set +a

cd infrahub
uv run python generate_lab_data.py
```

Load schemas in a dependency-safe order, then load the YAML object files.
The exact Infrahub CLI depends on the installed Infrahub version; example:

> [!IMPORTANT]
> Keep the Infrahub server and `infrahub-sdk[ctl]` on compatible releases.
> A server reporting 1.12.2 with SDK/CLI 1.24.0 can fail while resolving internal
> schemas (for example `InternalIPPrefixAvailable`) even though project schemas
> and built-in schemas such as `CoreStandardGroup` exist. Upgrade or downgrade
> the server/CLI together; do not mix 1.12.x and 1.24.x releases.

```bash
./load_lab.sh
```

`load_lab.sh` loads the traditional schemas together, then routing schemas and
objects in dependency-safe order. Run it from the repository or from `infrahub/`;
it changes into the `infrahub` directory itself.

Load `13_backbone_devices_group.yml` after `DcimDevice` objects exist. The file
creates `Backbone_Devices` and assigns P, PE, and RR devices as members:

```bash
infrahubctl object load infrahub/data/13_backbone_devices_group.yml
```

If the group already exists, update its members in the Infrahub UI or import
workflow instead of creating a duplicate. The automation and `.infrahub.yml`
artifact target refer to `Backbone_Devices`.

## Step 3: Load the EVPN schema and services

The EVPN schema is `infrahub/schemas/routing-evpn/routing_evpn.yml`.
The two intended point-to-point services are in
`infrahub/data/16_routing_evpn_services.yml`:

| Service | EVI | PEs |
|---|---:|---|
| client1-client3 | 101 | pe1/pe3 |
| client2-client4 | 102 | pe2/pe4 |

Load the schema before the objects:

```bash
infrahubctl schema load infrahub/schemas/routing-evpn/routing_evpn.yml
infrahubctl object load infrahub/data/14_vlan_groups.yml
infrahubctl object load infrahub/data/15_evpn_vlans.yml
infrahubctl object load infrahub/data/16_routing_evpn_services.yml
```

Verify the objects in Infrahub at `http://192.168.1.10:8000`.

## Step 4: Render EOS configuration

The device GraphQL query includes EVPN services and endpoint devices.
`automation/templates/evpn.j2` renders VLAN/EVI and route-target configuration
for the PE containing the matching endpoint. It is included from
`automation/templates/arista.j2`.

Create or refresh the Infrahub artifact definition from the repository config:

```bash
infrahubctl repo add arista-infrahub-splab .
```

Then use the deployment workflow:

```bash
cd automation
uv run python deploy.py
```

Set `EOS_USERNAME` and `EOS_PASSWORD` in the private environment if they differ
from the lab defaults used by `deploy.py`. Review/rendered artifacts before
deployment and validate EVPN syntax for the installed EOS release.

EVPN MPLS support depends on EOS feature licensing and platform support. The
template is intended for EOS EVPN/MPLS L2 point-to-point services and should
be tested in a maintenance window or lab before production use.

## Step 5: Start or verify telemetry

After the topology is deployed, start the telemetry stack if it is managed
outside Containerlab:

```bash
docker restart gnmic prometheus loki alloy grafana
```

The ports in this lab are:

| Service | URL |
|---|---|
| Infrahub | http://192.168.1.10:8000 |
| Grafana | http://192.168.1.10:3001 |
| Prometheus | http://192.168.1.10:9091 |
| Loki | http://192.168.1.10:3101 |

The Grafana dashboard refreshes every 10 seconds. Device and interface
variables filter relevant panels. Open:

`http://192.168.1.10:3001/d/sp-lab/arista-sp-lab-7c-observability`

![Grafana telemetry dashboard](/docs/images/grafana-observability.svg)

EOS syslog is collected by Alloy and queried through Loki. The dashboard has
EOS log-volume and EOS syslog panels.

![Grafana EOS syslog](/docs/images/grafana-eos-syslog.svg)

EOS syslog must target Alloy:

```text
logging vrf management host 172.20.20.234
```

This is included in the automation base template for EOS nodes. Apply an
updated configuration to existing nodes if they were created before logging
was added. Remove an obsolete logging destination separately if necessary.
The Alloy address is reserved on `sp_lab_mgmt`.

## Useful checks

```bash
containerlab inspect -t containerlab/clab.yml
docker exec pe1 Cli -c "show hostname"
docker exec pe1 Cli -c "show bgp evpn summary"
docker exec pe1 Cli -c "show vlan"
docker restart gnmic prometheus
```

gNMIc and Prometheus data should appear on Grafana after collectors are
running. Syslog should appear after EOS sends records to Alloy. cEOS resource
statistics may represent shared host resources. BGP panels require an exposed
EOS BGP neighbor subscription.
