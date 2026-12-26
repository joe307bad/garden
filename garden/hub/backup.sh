# A copy of everything the team shares, every day; the newest 14 are kept.
export PGPASSWORD=$POSTGRES_PASSWORD; umask 077; trap 'exit 0' TERM
while :; do
  f=/backups/garden-$(date -u +%Y-%m-%d).sql wait=60
  if pg_dump -h 127.0.0.1 -p "$PGPORT" -U postgres garden > "$f.part" 2>/dev/null; then mv "$f.part" "$f"; echo "backup: kept $f"; ls /backups/garden-*.sql | head -n -14 | xargs -r rm; wait=86400; fi
  sleep $wait & wait $!
done
