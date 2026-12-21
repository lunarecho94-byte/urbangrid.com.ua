FROM caddy:2-alpine AS caddy
FROM python:3.13-alpine
RUN apk add --no-cache tzdata
COPY --from=caddy /usr/bin/caddy /usr/bin/caddy
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DB_PATH=/data/shop.sqlite3 SITE_ROOT=/srv SEED_DIR=/app/seed GOMEMLIMIT=40MiB
COPY shop/Caddyfile /etc/caddy/Caddyfile
COPY index.html 404.html robots.txt favicon.ico /srv/
COPY assets /srv/assets
RUN rm -f /srv/assets/products.js
COPY shop/app /app
COPY tools/data/imported.json tools/data/stock.json tools/data/overrides.json tools/data/settings.json tools/data/brand_proofs.json tools/data/size_charts.json tools/data/mydrop_slugs.json /app/seed/
COPY shop/start.sh /start.sh
CMD ["sh", "/start.sh"]
