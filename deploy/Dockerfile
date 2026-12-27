FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend
WORKDIR /app
COPY backend/requirements.lock.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY backend /app/backend
COPY deploy/bootstrap_admin.py /app/bootstrap_admin.py
COPY frontend/dist /app/frontend/dist
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
EXPOSE 8097
CMD ["python","-m","goldi.cli","serve"]
