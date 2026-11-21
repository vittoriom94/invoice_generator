# Generate Dockerfile for python src
# slim instead of the full bookworm image (2026-11-21): the full one ships compilers, ImageMagick and
# ~100 dev libraries the app never uses; they were nearly all of the image's CVEs.
FROM python:3.12-slim-bookworm

EXPOSE 5000

WORKDIR /app
# fonts-dejavu-core: the only font the full image had; templates ask for Arial/Verdana and fall back to
# DejaVu Sans, so PDFs render exactly as before.
RUN apt-get update \
 && apt-get install -y --no-install-recommends wkhtmltopdf fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/

COPY . .

WORKDIR /app/src

CMD ["python", "/app/src/app.py"]
