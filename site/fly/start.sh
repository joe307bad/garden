#!/bin/sh
# What the site's machine runs: Garden's posts as a user without any rights, started again if it ends, and Caddy.
# Without posts the rest of the site works as ever.
set -eu
mkdir -p /data/posts; chown posts /data/posts; chmod 700 /data/posts
(while true; do sh /usr/local/bin/posts serve --address "$POSTS_ADDRESS" --name "Posts" --inside || true; sleep 1; done) &
exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
