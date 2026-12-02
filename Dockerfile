FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates unzip && rm -rf /var/lib/apt/lists/*
ARG XRAY_VERSION=26.2.2
RUN curl -fsSL "https://github.com/XTLS/Xray-core/releases/download/v${XRAY_VERSION}/Xray-linux-64.zip" -o /tmp/x.zip && mkdir /tmp/x && unzip -q /tmp/x.zip -d /tmp/x && install -m 0755 /tmp/x/xray /usr/local/bin/xray && rm -rf /tmp/x /tmp/x.zip
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh && mkdir -p /app/data /app/xray
EXPOSE 8080
CMD ["./entrypoint.sh"]
