# Arista Infrahub SP Lab

Containerlab topology for an SR-MPLS service provider underlay.

- Provider AS: **65500**
- Customer ASes: **65001-65004**
- Core P routers: IS-IS Level-2 and SR-MPLS; no BGP
- PE and RR routers: IS-IS, SR-MPLS and iBGP
- PE routers: eBGP to customer ASes

## Generate Infrahub data

```bash
cd infrahub
python generate_lab_data.py
```

Load the schemas and YAML object data using Infrahub's schema and object import workflow.

## Render and deploy

```bash
cd automation
python deploy.py
```

Set `INFRAHUB_ADDRESS`, `INFRAHUB_API_TOKEN`, `EOS_USERNAME`, and `EOS_PASSWORD` as needed.

## EVPN inventory

The EVPN schema is `infrahub/schemas/routing-evpn/routing_evpn.yml`; the
two point-to-point service objects are in `infrahub/data/12_routing_evpn_services.yml`.
Load the schema before the objects. These objects describe intent only: the
current templates do not yet render or deploy EVPN.

## Telemetry and syslog

The telemetry services are deployed as nodes in `containerlab/clab.yml` on the
existing `sp_lab_mgmt` network. They collect EOS OpenConfig interface counters,
interface state, CPU, memory and BGP neighbors with gNMIc, and receive EOS
syslog via Alloy and Loki. Loki uses `telemetry/loki.yml` for its local filesystem
configuration. The provisioned Grafana dashboard has dark-theme
operational summaries, device/interface variables, topology and interface
state, a port faceplate, throughput, errors, CPU and memory, BGP neighbors and
EOS syslog. The interactive SVG shows outbound traffic on each EOS end of a
link; click a line or rate to filter the device and interface panels. Gray
links have no EOS telemetry. Colors indicate absolute traffic rates, not link
utilization. The cabled-port table and faceplate show live state. Grafana
installs the Flow panel plugin on startup, which requires internet access.
Device and interface selectors filter the relevant panels; syslog
is filtered by the hostname reported by EOS. cEOS resource statistics may
describe shared host resources. BGP data requires BGP to be configured and
exposed by EOS. Panels show no data when a subscription is unavailable; the
dashboard does not infer IS-IS or EVPN state from configuration.

Create a private root `.env` file containing `EOS_USERNAME`,
`EOS_PASSWORD`, `GRAFANA_USER` and `GRAFANA_PASSWORD` (Grafana credentials
are set only on initial database creation). Do not use production credentials:
this lab uses plaintext gNMI and syslog on its management network. Start the
lab before the telemetry stack:

```bash
python telemetry/generate_topology.py
set -a
. ./.env
set +a
containerlab deploy -t containerlab/clab.yml
```

Grafana listens on http://localhost:3001, Prometheus on
http://localhost:9091 and Loki on http://localhost:3101. The dashboard refreshes
every 10 seconds. Regenerate the topology SVG, Flow mappings and Prometheus
rules after changing `containerlab/clab.yml`. New node names also need
coordinates in `telemetry/generate_topology.py`:

```bash
python telemetry/generate_topology.py
docker restart prometheus
```

EOS devices must have `logging vrf management host 172.20.20.234`; the
automation template includes it. Apply the updated configuration to existing
EOS devices for syslog to reach Alloy; remove an obsolete logging destination
separately if needed. The Alloy address is reserved in the Containerlab
topology and must be free on `sp_lab_mgmt`. This logging configuration applies
to EOS devices, not the Cisco IOL nodes.

After changing the gNMIc or Prometheus configuration, restart the corresponding
Containerlab containers (`docker restart gnmic prometheus`). Grafana reloads the
provisioned dashboard automatically. The collector replaces EOS timestamps
with receipt time because EOS can return old timestamps for unchanged state.
