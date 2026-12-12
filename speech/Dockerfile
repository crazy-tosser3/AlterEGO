FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir faster-whisper==1.2.1
RUN useradd --create-home speech && mkdir /models && chown speech /models
USER speech
COPY server.py .
CMD ["python", "-u", "server.py"]
