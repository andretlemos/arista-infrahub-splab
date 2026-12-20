#!/bin/sh
set -eu
while ! ip link show eth1 >/dev/null 2>&1; do sleep 1; done
ip link set eth1 up
ip address replace 10.2.5.122/24 dev eth1
ip -6 address replace 3fff:10:2:5::7a/64 dev eth1
exec tail -f /dev/null
