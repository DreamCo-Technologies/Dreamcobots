# Digest-addressed at runtime after the image is built; candidates run without network.
FROM swift:6.0.3-jammy
USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 clang rustc time ca-certificates libjson-c-dev \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin arena \
    && mkdir -p /workspace \
    && chown 10001:10001 /workspace

ENV HOME=/tmp
ENV SWIFT_MODULECACHE_PATH=/tmp/swift-module-cache
ENV CLANG_MODULE_CACHE_PATH=/tmp/clang-module-cache

USER 10001:10001
WORKDIR /workspace
