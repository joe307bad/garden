# Garden's site at https://garden.joebad.com: the files that `sh site/build.sh` made, served by Caddy.
# `sh site/deploy.sh` builds and publishes them.
FROM caddy:2-alpine
COPY site/fly/Caddyfile /etc/caddy/Caddyfile
COPY target/site-dist /site
