FROM python:3.12-slim

ARG OPENCODE_VERSION=2.5.1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git \
    && rm -rf /var/lib/apt/lists/*

# Same CLI family the host uses (v2 installer; the v1 installer refuses v2).
RUN curl -fsSL https://opencode.ai/v2/install | bash -s -- --version "${OPENCODE_VERSION}" --no-modify-path
ENV PATH="/root/.opencode/bin:${PATH}"

# The wheel is built by lab.sh before the image (see lab.sh). Keeping the
# build context inside lab/ means no stray files at the repository root.
COPY dist/*.whl /tmp/
RUN pip install --no-cache-dir /tmp/*.whl pytest \
    && rm -f /tmp/*.whl

WORKDIR /lab
