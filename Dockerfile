FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UNIFI_BIND_HOST=0.0.0.0 \
    UNIFI_PORT=8765

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY unifi_mapper.py unifi_client.py topology_analyzer.py unifi_provisioner.py html_renderer.py ./

EXPOSE 8765

ENTRYPOINT ["python3", "unifi_mapper.py"]
CMD ["--serve"]
