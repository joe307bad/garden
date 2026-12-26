# What runs the tests a team asks for. Everything heavy happens in containers of the tests' own.
FROM docker:29-cli
RUN apk add --no-cache perl git curl openssl coreutils findutils grep sed gawk
COPY blood-in-docker /usr/local/bin/blood
ENV HOME=/tmp
ENTRYPOINT ["garden", "work"]
