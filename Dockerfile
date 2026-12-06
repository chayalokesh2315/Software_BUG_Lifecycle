FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN addgroup --system sbl && adduser --system --ingroup sbl sbl
COPY requirements.txt requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements-prod.txt
COPY . .
RUN mkdir -p /app/instance /app/instance/uploads && chown -R sbl:sbl /app
USER sbl
EXPOSE 8000
CMD ["gunicorn", "--bind=0.0.0.0:8000", "--workers=3", "--timeout=90", "--access-logfile=-", "--error-logfile=-", "wsgi:app"]
