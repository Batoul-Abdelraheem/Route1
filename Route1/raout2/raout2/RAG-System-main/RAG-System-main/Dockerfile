FROM python:3.11-slim
ARG REQUIREMENTS=requirements-lite.txt
ARG PORT=8001
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY requirements.txt requirements-lite.txt ./
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r ${REQUIREMENTS}
COPY . .
EXPOSE ${PORT}
CMD ["python", "-m", "app.api"]
