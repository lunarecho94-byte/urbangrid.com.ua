#!/bin/sh
# Два процеси в одному контейнері: якщо один зупинився — завершуємо все, Railway перезапустить.
mkdir -p /data
python /app/server.py & A=$!
caddy run --config /etc/caddy/Caddyfile --adapter caddyfile & B=$!
trap 'kill $A $B 2>/dev/null; wait; exit 0' TERM INT
while kill -0 $A 2>/dev/null && kill -0 $B 2>/dev/null; do sleep 2; done
kill $A $B 2>/dev/null; exit 1
