# Generate Dockerfile for python src
FROM python:3.10

EXPOSE 5000

WORKDIR /app
RUN apt-get update
RUN apt-get install -y wkhtmltopdf

COPY requirements.txt .

RUN pip install -r requirements.txt

COPY . .

WORKDIR /app/src

CMD ["python", "app.py"]