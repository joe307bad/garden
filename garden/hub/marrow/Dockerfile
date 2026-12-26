# Marrow as a container: its init is the first program, and the hub's services are its own.
# Context: a folder made by hub.sh.
FROM postgres:17-alpine AS postgres
COPY schema.sql /docker-entrypoint-initdb.d/
COPY backup.sh /
RUN mkdir -p /data /backups
FROM scratch
COPY --from=postgres / /services/postgres/
COPY sync-service rules.yaml join.html /services/sync/
COPY services.toml /etc/
COPY folders/ /
COPY marrow-init /
ENTRYPOINT ["/marrow-init"]
