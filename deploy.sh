#!/bin/bash
set -e
if [ -f /etc/systemd/system/sis-api.service ]; then systemctl restart sis-api; fi
if [ -d /usr/share/nginx/html ]; then
  cp /opt/sis/web/index.html /usr/share/nginx/html/index.html
  cp -r /opt/sis/web/admin /usr/share/nginx/html/
fi
