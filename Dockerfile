# Generate Dockerfile for python src
FROM python:3.12-bookworm

EXPOSE 5000

WORKDIR /app
RUN apt-get update
RUN apt-get install -y wkhtmltopdf

COPY requirements.txt .

RUN pip install -r requirements.txt
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/

COPY . .

WORKDIR /app/src

CMD ["python", "/app/src/app.py"]