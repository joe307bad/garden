# blood-toolchain: the pinned Blood release plus Clang, verified by checksum.
# Every Linux artifact in this workspace is built inside this image.
FROM ubuntu:24.04
ARG BLOOD_VERSION=0.0.23
ARG BLOOD_SHA256=22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends \
      ca-certificates clang curl git lld llvm musl-dev \
 && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /tmp/blood.tar.gz \
      "https://github.com/anomalyco/blood/releases/download/v${BLOOD_VERSION}/blood-${BLOOD_VERSION}-linux-x86_64.tar.gz" \
 && echo "${BLOOD_SHA256}  /tmp/blood.tar.gz" | sha256sum -c - \
 && mkdir -p /opt/blood && tar -xzf /tmp/blood.tar.gz -C /opt/blood && rm /tmp/blood.tar.gz
ENV PATH=/opt/blood:$PATH
WORKDIR /src
