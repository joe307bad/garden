# Garden's site with results and releases: the files that `sh site/build.sh` made, served by Caddy, and beside it
# `garden posts`, which serves results and releases. `sh site/deploy.sh` builds and publishes both.
FROM caddy:2-alpine
COPY site/fly/results/Caddyfile /etc/caddy/Caddyfile
COPY target/site-dist /site
# Posts are on a volume at /data, so a new image has them too. `sh site/garden.sh` puts Garden for Linux there.
RUN adduser -D -H -s /sbin/nologin posts
COPY site/fly/results/start.sh site/fly/results/posts /usr/local/bin/
COPY target/site-garden /usr/local/bin/garden
ENV POSTS_ADDRESS=https://garden.joebad.com
CMD ["sh", "/usr/local/bin/start.sh"]
