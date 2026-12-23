#!/usr/bin/env bash
# Preparación de una instalación nueva. No migra datos ni publica el sitio.
set -euo pipefail
cd /opt/control-alquileres
test -f pyproject.toml && test -f whatsapp/pnpm-lock.yaml || { echo 'Falta el proyecto en /opt/control-alquileres'; exit 1; }
sudo apt update
sudo apt install -y python3 python3-venv python3-pip postgresql postgresql-contrib nginx
if ! id alquileres >/dev/null 2>&1; then
  sudo useradd --system --user-group --no-create-home --home-dir /opt/control-alquileres --shell /usr/sbin/nologin alquileres
fi
sudo install -d -m 0700 -o alquileres -g alquileres storage storage/uploads storage/contracts storage/receipts
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install .
if ! /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin node -e 'process.exit(process.versions.node.split(".")[0] === "24" ? 0 : 1)'; then
  echo 'Instala Node.js 24 con alcance de sistema y vuelve a ejecutar este script.'
  exit 1
fi
PATH=/usr/local/bin:/usr/bin:/bin:$PATH npx --yes pnpm@11.25.0 --dir whatsapp install --prod --frozen-lockfile --ignore-scripts
sudo -u alquileres test -x .venv/bin/uvicorn
sudo -u alquileres test -r whatsapp/node_modules/baileys/package.json
sudo install -m 0644 deploy/control-alquileres.service /etc/systemd/system/control-alquileres.service
sudo systemctl daemon-reload
echo 'Preparación terminada. Consulta docs/SERVIDOR_LINUX.md antes de activar el servicio.'
