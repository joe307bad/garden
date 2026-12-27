# Brings the hub's database up to date. Everything here can be done again without harm.
export PGPASSWORD=$POSTGRES_PASSWORD
sql() { psql -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -p "$PGPORT" -U postgres garden "$@"; }
n=0; until sql -c "select 'runs'::regclass, 'asks'::regclass" >/dev/null 2>&1; do n=$((n+1)); [ $n -lt 120 ] || { echo "migrate: Postgres doesn't answer"; exit 1; }; sleep 0.5; done
# Two teams may use the same id: the names of tests and projects are ids.
for t in runs catalogues asks; do
  [ "$(sql -c "select count(*) from pg_index where indrelid = '$t'::regclass and indisprimary and indnatts = 2")" = 1 ] ||
    { sql -c "begin; alter table $t drop constraint ${t}_pkey; alter table $t add primary key (team, id); commit"; echo "migrate: $t is kept by team"; }
done
# What each machine is, since 0.0.3; what Garden keeps since it runs nothing itself, since 0.0.4.
for t in machines:report apps:app tickets:ticket tests:test recordings:recording turns:turn; do
  sql -c "create table if not exists ${t%:*} (id text NOT NULL, team text NOT NULL, at text NOT NULL, ${t#*:} text NOT NULL, PRIMARY KEY (team, id))"
done
sql -c "set client_min_messages = warning; create schema if not exists keycloak"
echo "migrate: done"
