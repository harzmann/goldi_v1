#!/bin/sh
# Run as host root after DNS has propagated. Does not request a certificate before DNS resolves.
set -eu
getent ahosts goldi.fleeton.info >/dev/null
certbot certonly --webroot -w /var/www/letsencrypt -d goldi.fleeton.info --non-interactive --agree-tos --register-unsafely-without-email
test -s /etc/letsencrypt/live/goldi.fleeton.info/fullchain.pem
cp /etc/nginx/sites-available/goldi.fleeton.info /opt/goldi/backups/nginx.goldi-before-tls.conf
cp /opt/goldi/deploy/goldi-https.conf /etc/nginx/sites-available/goldi.fleeton.info
if nginx -t; then nginx -s reload; else cp /opt/goldi/backups/nginx.goldi-before-tls.conf /etc/nginx/sites-available/goldi.fleeton.info; exit 1; fi
curl --fail --silent --retry 5 --retry-all-errors --retry-delay 1 https://goldi.fleeton.info/api/health
