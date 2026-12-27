#!/bin/sh
set -eu
if [ "${RENEWED_LINEAGE:-}" = /etc/letsencrypt/live/goldi.fleeton.info ]; then
    /usr/sbin/nginx -t
    /usr/sbin/nginx -s reload
fi
