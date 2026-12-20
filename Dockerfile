FROM python:3.14-slim

WORKDIR /bot

RUN apt-get update && apt get install -y --no-install-recommends ffmpeg libopus0 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "-u", "main.py"]
