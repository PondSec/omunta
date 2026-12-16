# syntax=docker/dockerfile:1.7
# Omunta v0.19 – one image for omuntad, omunta, omunta-wallet and omunta-explorer.
#
# * Debian trixie ships OpenSSL 3.5, which provides ML-DSA-65 and ML-KEM-768
#   natively; the node checks this at startup (no classical fallback).
# * Multi-stage: build wheels in a throwaway stage, install them into a clean
#   runtime stage. No compilers, no keys, no wallets, no devnet state in the image.
# * Runs as an unprivileged user (uid 10001). Designed for read-only rootfs.
ARG PYTHON_IMAGE=python:3.13-slim-trixie

FROM ${PYTHON_IMAGE} AS build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /src
COPY pyproject.toml README.md ./
COPY src ./src
# Optional build secret "pipca": extra CA bundle for TLS-intercepting proxies.
RUN --mount=type=secret,id=pipca,required=false \
    if [ -s /run/secrets/pipca ]; then export PIP_CERT=/run/secrets/pipca; fi; \
    pip wheel --wheel-dir /wheels .

FROM ${PYTHON_IMAGE} AS runtime
LABEL org.opencontainers.image.title="Omunta private testnet" \
      org.opencontainers.image.description="Research private testnet; test units have no intended monetary value" \
      org.opencontainers.image.version="0.21.0"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1 \
    OMUNTA_PQ_BACKEND=auto
RUN --mount=type=bind,from=build,source=/wheels,target=/wheels \
    pip install --no-index --find-links /wheels omunta \
 && groupadd --system --gid 10001 omunta \
 && useradd --system --uid 10001 --gid omunta --home-dir /var/lib/omunta --shell /usr/sbin/nologin omunta \
 && install -d -o omunta -g omunta -m 0700 /var/lib/omunta /devnet \
 && python -c "from omunta.core import pq; i = pq.info(); print('PQ self-test OK:', i); assert not i['classical_fallback']"
COPY --chmod=0755 docker/devnet-init.sh /usr/local/bin/omunta-devnet-init
USER 10001:10001
WORKDIR /var/lib/omunta
EXPOSE 9645 8645 8650 8660
HEALTHCHECK --interval=15s --timeout=4s --start-period=20s --retries=4 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8645/healthz', timeout=3)" || exit 1
ENTRYPOINT ["omuntad"]
CMD ["-c", "/var/lib/omunta/node.toml"]
