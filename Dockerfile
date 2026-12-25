FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check

COPY main.py config.toml favicon.ico ./
COPY Functions/ Functions/
COPY Pages/ Pages/

USER 10001:10001
EXPOSE 1111
CMD ["python", "main.py"]
