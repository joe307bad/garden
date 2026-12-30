# Garden's server: one static program. Context: a folder made by image.sh.
FROM scratch
ARG TARGETARCH
COPY garden-$TARGETARCH /garden
COPY --chown=65534:65534 data /data
USER 65534:65534
VOLUME /data
EXPOSE 8437
ENTRYPOINT ["/garden"]
