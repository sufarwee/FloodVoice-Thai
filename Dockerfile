FROM python:3.12-slim

# REQS เลือกได้: requirements-web.txt (เว็บ เล็ก) หรือ requirements.txt (ตัวสแกน ต้องมี ffmpeg)
ARG REQS=requirements.txt

WORKDIR /app
COPY requirements*.txt ./
RUN if [ "$REQS" = requirements.txt ]; then \
      apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*; \
    fi && pip install --no-cache-dir -r "$REQS"

COPY . .
ENV PYTHONUNBUFFERED=1
CMD ["python", "main.py", "--scan"]
