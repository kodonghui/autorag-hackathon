#!/bin/sh
set -eu
binary=/opt/minsync/minsync
# MinSync 0.7.10 was built on a newer glibc. Prefer the native loader when supported.
if "$binary" --version >/dev/null 2>&1; then
  exec "$binary" "$@"
fi
lib=/opt/minsync-lib
exec "$lib/ld-linux-x86-64.so.2" --library-path "$lib" "$binary" "$@"
