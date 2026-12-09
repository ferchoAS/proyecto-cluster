#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

echo "==> [balanceador] Instalando HAProxy..."
apt-get update -y
apt-get install -y haproxy

echo "==> [balanceador] Copiando y validando configuracion de HAProxy..."
cp /vagrant/config/haproxy.cfg /etc/haproxy/haproxy.cfg
haproxy -c -f /etc/haproxy/haproxy.cfg

echo "==> [balanceador] Habilitando y reiniciando HAProxy..."
systemctl enable haproxy
systemctl restart haproxy

echo "==> [balanceador] Aprovisionamiento completado."
