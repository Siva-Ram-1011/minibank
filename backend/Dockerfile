FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir flask==3.0.3 gunicorn==23.0.0 "psycopg[binary]==3.2.3"
COPY app.py .
ARG VERSION=dev
ENV VERSION=$VERSION
USER 10001
EXPOSE 5000
CMD ["gunicorn", "-b", "0.0.0.0:5000", "app:app"]
