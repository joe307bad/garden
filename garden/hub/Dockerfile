# The hub's Sync service: one static program and three files. Context: a folder made by hub.sh.
FROM scratch
COPY sync-service rules.yaml join.html /
ENV SYNC_RULES=/rules.yaml SYNC_PAGE=/join.html SYNC_AUDIENCE=garden
USER 65534:65534
ENTRYPOINT ["/sync-service"]
