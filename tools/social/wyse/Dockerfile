FROM python:3.12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium fonts-dejavu-core ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir tzdata pillow
WORKDIR /app
COPY himmelsbot.py x_lauf.py /app/
ENV PYTHONUNBUFFERED=1 HOME=/tmp TZ=Europe/Berlin CHROME=/usr/bin/chromium
CMD ["python3", "/app/x_lauf.py"]
