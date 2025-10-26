FROM python:3.14-bookworm

EXPOSE 5000

WORKDIR /app
RUN apt-get update
RUN apt-get install -y wkhtmltopdf

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
COPY pyproject.toml pyproject.toml
COPY uv.lock uv.lock
RUN uv sync

COPY . .


WORKDIR /app/src

CMD ["python", "/app/src/app.py"]