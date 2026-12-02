# Isti image koriste Engine i worker (razlikuje se samo komanda pokretanja).
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN useradd --create-home --uid 1000 app && chown -R app:app /app
USER app

EXPOSE 5000

# Jedan proces sa vise niti: Socket.IO u "threading" modu ne sme na vise procesa
# bez sticky sesija. Poruke ka klijentima idu preko Redis-a, pa to ne smeta workeru.
CMD ["gunicorn", "--worker-class", "gthread", "--workers", "1", "--threads", "100", \
     "--bind", "0.0.0.0:5000", "--timeout", "120", "run:app"]
