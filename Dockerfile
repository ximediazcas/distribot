FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# --proxy-headers + --forwarded-allow-ips: detras del proxy del PaaS, request.client.host
# es la IP interna del balanceador, no la del visitante. Sin esto SlowAPI agrupa a TODOS
# los clientes en un solo contador de 120/min y una sola IP puede dejar la API en 429
# para todos los tenants. El wildcard es aceptable solo porque el proxy del PaaS es el
# unico ingress y reescribe X-Forwarded-For.
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "10000", "--proxy-headers", "--forwarded-allow-ips", "*"]
