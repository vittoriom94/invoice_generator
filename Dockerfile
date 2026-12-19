# slim instead of the full bookworm image (2026-11-21): the full one ships compilers, ImageMagick and
# ~100 dev libraries the app never uses; they were nearly all of the image's CVEs.
# bookworm, not trixie: trixie no longer packages wkhtmltopdf.
FROM python:3.14-slim-bookworm

EXPOSE 5000

WORKDIR /app
# fonts-dejavu-core: the only font the full image had; templates ask for Arial/Verdana and fall back to
# DejaVu Sans, so PDFs render exactly as before.
RUN apt-get update \
 && apt-get install -y --no-install-recommends wkhtmltopdf fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/
# uv sync installs into /app/.venv; put it first on PATH so `python` below is the project's interpreter.
ENV PATH="/app/.venv/bin:$PATH"

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache

COPY . .

WORKDIR /app/src

CMD ["python", "/app/src/app.py"]
