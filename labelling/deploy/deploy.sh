#!/bin/bash
# Install or update the labelling service on the DataLab server. Run with sudo:  sudo bash deploy.sh
set -euo pipefail
REPO=https://github.com/DataLab-UNZA/code-unza25-pothole_detector.git
B=/opt/pothole-labelling
mkdir -p $B/data/images $B/backups
if [ -d $B/app/.git ]; then git -C $B/app pull -q; else git clone -q "$REPO" $B/app; fi
[ -f $B/labelling.env ] || { sed "s/^LABEL_SECRET=.*/LABEL_SECRET=$(openssl rand -hex 32)/" $B/app/labelling/deploy/labelling.env.example > $B/labelling.env; }
chown root:potholes $B/labelling.env && chmod 640 $B/labelling.env
rsync -a --delete --exclude 'adjudication-set.json' --exclude '*.bak*' $B/app/labelling/www/ $B/www/
chown -R potholes:potholes $B/data; chmod 750 $B/data
cp $B/app/labelling/deploy/pothole-labelling.service /etc/systemd/system/
cp $B/app/labelling/deploy/apache-pothole-labelling.conf /etc/apache2/conf-available/pothole-labelling.conf
install -m 755 $B/app/labelling/deploy/pothole-labelling-backup.sh /usr/local/sbin/pothole-labelling-backup.sh
cp $B/app/labelling/deploy/pothole-labelling.cron /etc/cron.d/pothole-labelling
VH=/etc/apache2/sites-enabled/drupal-le-ssl.conf
grep -q "conf-available/pothole-labelling.conf" "$VH" || { cp "$VH" "/root/drupal-le-ssl.conf.bak-$(date +%Y%m%d%H%M)";
  sed -i "0,/<\/VirtualHost>/s##Include /etc/apache2/conf-available/pothole-labelling.conf\n</VirtualHost>#" "$VH"; }
a2enmod -q proxy proxy_http headers >/dev/null
systemctl daemon-reload && systemctl enable -q --now pothole-labelling && systemctl restart pothole-labelling
apachectl configtest && systemctl reload apache2
echo "Deployed: https://datalab.unza.zm/apps/pothole-labelling/"
