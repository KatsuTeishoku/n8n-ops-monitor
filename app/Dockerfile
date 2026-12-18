FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin ops \
    && mkdir -p /app

WORKDIR /app
COPY app/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app/ /app/
COPY tests/ /tests/
COPY workflows/ /workflows/
COPY scripts/verify_http.py /app/verify_http.py

COPY app/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod 755 /entrypoint.sh

EXPOSE 8098
USER 10001
ENTRYPOINT ["/entrypoint.sh"]
