#!/usr/bin/env bash
set -euo pipefail
sudo apt update
sudo apt install -y python3 python3-venv python3-pip postgresql postgresql-contrib nginx
sudo useradd --system --create-home --home-dir /opt/control-alquileres --shell /usr/sbin/nologin alquileres || true
sudo mkdir -p /opt/control-alquileres
sudo chown -R "$USER":www-data /opt/control-alquileres
# Copy project files into /opt/control-alquileres before running the remaining commands.
cd /opt/control-alquileres
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install .
# Create PostgreSQL role/database separately with a strong password and set DATABASE_URL in .env.
# Configure .env, then: alembic upgrade head
sudo cp deploy/control-alquileres.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now control-alquileres
sudo cp deploy/nginx.conf /etc/nginx/sites-available/control-alquileres
sudo ln -sf /etc/nginx/sites-available/control-alquileres /etc/nginx/sites-enabled/control-alquileres
sudo nginx -t && sudo systemctl reload nginx
