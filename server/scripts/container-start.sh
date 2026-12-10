#!/bin/sh
set -eu
if [ -S /proxy/relay.sock ]; then
  python3 /app/server/scripts/proxy-relay.py container /proxy/relay.sock &
fi
exec node /app/server/src/main.ts
