#!/bin/sh
set -eu
# Render mounts the persistent disk at runtime. Give the application user access.
mkdir -p /var/data/uploads /var/data/model-cache
chown appuser:appuser /var/data /var/data/uploads /var/data/model-cache
exec gosu appuser python /app/deploy/start_render.py
