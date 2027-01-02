FROM python:3.12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends git openssh-client ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -u 1000 -M -d /tmp -s /usr/sbin/nologin sat
RUN pip install --no-cache-dir "spiceypy>=6.0" "sgp4>=2.23" numpy tzdata pillow
WORKDIR /app
COPY sat.py wetter.py polarlicht.py quellen.py sonne_archiv.py sonnensystem.py asteroiden.py laufen.py konfig.json known_hosts cgm_110km_2027.npz /app/
COPY web /app/web
ENV PYTHONUNBUFFERED=1 HOME=/tmp TZ=Europe/Berlin
CMD ["python3", "/app/laufen.py"]
