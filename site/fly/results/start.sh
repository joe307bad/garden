#!/bin/sh
# What the site's machine runs: Garden's posts as a user without any rights, started again if it ends, and Caddy.
# While it is away, the rest of the site works as ever.
set -eu
mkdir -p /data/posts; chown posts /data/posts; chmod 700 /data/posts
(while true; do posts serve --address "$POSTS_ADDRESS" --login "$POSTS_LOGIN" --login-inside "${POSTS_LOGIN_INSIDE:-}" --frame /site/posts/frame.html --inside || true; sleep 1; done) &
exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
