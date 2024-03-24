# Generate Dockerfile for python app
FROM python:3.10

EXPOSE 5000

WORKDIR /app
RUN apt-get update
RUN apt-get install -y wkhtmltopdf

COPY requirements.txt .

RUN pip install -r requirements.txt

COPY . .

CMD ["python", "app.py", "server"]