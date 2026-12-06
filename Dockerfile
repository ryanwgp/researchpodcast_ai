# One image for local unit testing now and for the Fargate pipeline later (DECISIONS P1, D7).
# syntax and BuildKit: needs Docker 23+ (default builder).
# Build:  docker build -t researchpodcast:dev .
# Test:   docker run --rm researchpodcast:dev
# Dev:    docker compose run --rm test   (mounts the working tree, no rebuild after edits)

FROM python:3.12-slim AS base

# Optional: behind a TLS-inspecting proxy, pass its CA bundle as a build secret:
#   docker build --secret id=ca,src=/path/to/ca.crt ...
# Without the secret the build uses the default trust store.
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip install --no-cache-dir "uv==0.9.*"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=0 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Dependencies first, so source edits do not invalidate this layer.
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export SSL_CERT_FILE=/run/secrets/ca; fi; \
    uv sync --frozen --no-install-project --group dev

COPY . .

# Run as a non-root user, as the Fargate task will.
RUN useradd --create-home --uid 1000 app && chown -R app /app
USER app

CMD ["pytest"]
