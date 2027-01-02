# syntax=docker/dockerfile:1

# Hardened, minimal, zero-dependency, non-root Alpine image for dora-roi-xbrl
# Offline EBA DPM 4.0 (Errata 5) EU DORA Register of Information (RoI) xBRL-CSV Validator
# Compatible with --network=none --read-only --cap-drop=ALL --security-opt=no-new-privileges
FROM python:3.12-alpine AS builder

WORKDIR /build

COPY LICENSE /build/LICENSE
COPY src/dora_roi_xbrl /build/dora_roi_xbrl

# Pre-compile bytecode so runtime execution works cleanly on --read-only root filesystems
RUN python3 -m compileall -q /build/dora_roi_xbrl \
    && chmod -R a+rX /build/dora_roi_xbrl

FROM python:3.12-alpine

ARG VERSION=0.2.0
ARG REVISION=""

LABEL org.opencontainers.image.title="dora-roi-xbrl" \
      org.opencontainers.image.description="Zero-dependency EBA DPM 4.0 (Errata 5) EU DORA Register of Information (RoI) xBRL-CSV pre-submission validator CLI (ITS (EU) 2024/2956)" \
      org.opencontainers.image.url="https://doraroi.cuhuuhoang.com/" \
      org.opencontainers.image.documentation="https://github.com/everlasting-data-labs/dora-roi-xbrl#readme" \
      org.opencontainers.image.source="https://github.com/everlasting-data-labs/dora-roi-xbrl" \
      org.opencontainers.image.vendor="Everlasting Data Labs" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1

COPY --from=builder /build/dora_roi_xbrl /usr/local/lib/python3.12/site-packages/dora_roi_xbrl
COPY --from=builder /build/LICENSE /usr/local/share/licenses/dora-roi-xbrl/LICENSE

# Strip pip/ensurepip (zero runtime deps -> smaller image & reduced scanner noise) and install CLI entrypoint
RUN rm -rf /usr/local/lib/python3.12/site-packages/pip* \
           /usr/local/lib/python3.12/ensurepip \
           /usr/local/bin/pip* \
    && printf '#!/usr/bin/env python3\nimport sys\nfrom dora_roi_xbrl.cli import main\nsys.exit(main())\n' \
         > /usr/local/bin/dora-roi \
    && chmod 0755 /usr/local/bin/dora-roi \
    && mkdir -p /data \
    && chmod 0755 /data

WORKDIR /data

# Run strictly as unprivileged non-root nobody:nobody (65534:65534)
USER 65534:65534

ENTRYPOINT ["dora-roi"]
CMD ["--help"]
