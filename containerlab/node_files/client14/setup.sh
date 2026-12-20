#!/bin/sh
set -eu

while ! ip link show eth1 >/dev/null 2>&1; do sleep 1; done
ip link set eth1 up
ip address replace 10.2.3.114/24 dev eth1
ip -6 address replace 3fff:10:2:3::72/64 dev eth1
ip route replace 10.0.0.0/24 via 10.2.3.104 dev eth1
ip route replace 10.1.0.0/16 via 10.2.3.104 dev eth1
ip route replace 10.2.0.0/16 via 10.2.3.104 dev eth1
ip -6 route replace 3fff:10::/32 via 3fff:10:2:3::68 dev eth1

exec tail -f /dev/null
