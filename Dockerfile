# FROM python:3.12-slim

# ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# WORKDIR /app

# RUN apt-get update && apt-get install -y --no-install-recommends \
#     curl ca-certificates build-essential && rm -rf /var/lib/apt/lists/*

# COPY requirements.txt ./
# # RUN if [ -f requirements.txt ]; then pip install -r requirements.txt; fi
# RUN if [ -f requirements.txt ]; then \
#       pip install --no-cache-dir \
#         --trusted-host pypi.org \
#         --trusted-host files.pythonhosted.org \
#         -r requirements.txt; \
#     fi
# COPY . .

# EXPOSE 50051
# CMD ["python", "-m", "services.ingest_services.server"]
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates build-essential && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./

# התקנה תוך התעלמות מחבילות שלא מתאימות ללינוקס
RUN if [ -f requirements.txt ]; then \
      pip install --no-cache-dir \
        --trusted-host pypi.org \
        --trusted-host files.pythonhosted.org \
        -r requirements.txt || true; \
    fi

COPY . .

EXPOSE 50053
CMD ["python", "-m", "services.ingest_services.server"]
