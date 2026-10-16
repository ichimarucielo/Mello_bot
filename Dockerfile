FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements-api.txt requirements-core.txt ./
RUN pip install --no-cache-dir -r requirements-api.txt

COPY api ./api
COPY core ./core
COPY manifests ./manifests
COPY examples ./examples
COPY projects ./projects

RUN mkdir -p storage inputs outputs logs

EXPOSE 8000

CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
