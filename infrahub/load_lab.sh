#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

BRANCH="${INFRAHUB_DEFAULT_BRANCH:-main}"

infrahubctl schema load --branch "$BRANCH" --wait 30 \
  schemas/traditional-infrastructure-sot/*.yml

for schema in \
  schemas/routing.yml \
  schemas/routing-bgp/routing_bgp.yml \
  schemas/routing-isis/routing_isis.yml \
  schemas/routing-sr-mpls/routing_sr_mpls.yml \
  schemas/routing-evpn/routing_evpn.yml
do
  infrahubctl schema load --branch "$BRANCH" --wait 30 "$schema"
done

for objects in \
  data/00a_manufacturer.yml \
  data/00b_device_types.yml \
  data/00b_vrf.yml \
  data/00c_platform.yml \
  data/00_locations_country.yml \
  data/00_locations_metro.yml \
  data/00_locations.yml \
  data/00_organization.yml \
  data/00_site_and_vrf.yml \
  data/01_base_infra.yml \
  data/02_prefixes.yml \
  data/03_interfaces_physical.yml \
  data/04_interfaces_virtual.yml \
  data/05_ip_addresses.yml \
  data/06_cables.yml \
  data/07_routing_isis.yml \
  data/08_routing_isis_interfaces.yml \
  data/09_device_primary_ips.yml \
  data/10_routing_sr_mpls.yml \
  data/10b_routing_autonomous_systems.yml \
  data/11_routing_bgp_sessions.yml \
  data/13_backbone_devices_group.yml \
  data/14_vlan_groups.yml \
  data/15_evpn_vlans.yml \
  data/16_routing_evpn_services.yml
do
  infrahubctl object load --branch "$BRANCH" "$objects"
done
