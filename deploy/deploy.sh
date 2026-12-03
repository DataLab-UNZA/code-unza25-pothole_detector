#!/bin/bash
# Install or update the pothole app on the DataLab server (Ubuntu, Apache). Run with sudo from a checkout:
#   sudo bash deploy/deploy.sh /path/to/frontend-out   (frontend built elsewhere: see HOWTO.md)
set -euo pipefail
OUT=${1:?path to the built frontend out/ folder}
REPO=https://github.com/DataLab-UNZA/code-unza25-pothole_detector.git
id potholes >/dev/null 2>&1 || useradd --system --home /opt/potholes --shell /usr/sbin/nologin potholes
apt-get install -y -q tesseract-ocr python3-venv >/dev/null
mkdir -p /opt/potholes
if [ -d /opt/potholes/app/.git ]; then git -C /opt/potholes/app pull -q; else git clone -q "$REPO" /opt/potholes/app; fi
[ -d /opt/potholes/venv ] || python3 -m venv /opt/potholes/venv
/opt/potholes/venv/bin/pip install -q -r /opt/potholes/app/deploy/requirements-server.txt
mkdir -p /opt/potholes/app/backend/data/jobs
[ -f /opt/potholes/potholes.env ] || { cp /opt/potholes/app/deploy/potholes.env.example /opt/potholes/potholes.env;
  sed -i "s/^UPLOAD_TOKEN=.*/UPLOAD_TOKEN=$(openssl rand -hex 16)/" /opt/potholes/potholes.env; }
chown root:potholes /opt/potholes/potholes.env && chmod 640 /opt/potholes/potholes.env
rsync -a --delete "$OUT"/ /opt/potholes/www/
chown -R potholes:potholes /opt/potholes/app/backend/data
cp /opt/potholes/app/deploy/potholes-api.service /etc/systemd/system/
cp /opt/potholes/app/deploy/apache-potholes.conf /etc/apache2/conf-available/potholes.conf
VH=/etc/apache2/sites-enabled/drupal-le-ssl.conf
grep -q "conf-available/potholes.conf" "$VH" || { cp "$VH" "/root/drupal-le-ssl.conf.bak-$(date +%Y%m%d%H%M)";
  sed -i "0,/<\/VirtualHost>/s##Include /etc/apache2/conf-available/potholes.conf\n</VirtualHost>#" "$VH"; }
a2enmod -q proxy proxy_http headers >/dev/null
systemctl daemon-reload && systemctl enable -q --now potholes-api && systemctl restart potholes-api
apachectl configtest && systemctl reload apache2
echo "Deployed. Model expected at /opt/potholes/app/backend/models/pothole.onnx"
