#!/bin/bash
mkdir -p /app/logs /app/screenshots
exec /usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf
