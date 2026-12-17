FROM python:3.13-slim

# curl_cffi ships curl-impersonate; its version decides which browser profiles exist.
RUN pip install --no-cache-dir curl_cffi==0.17.1

WORKDIR /app
COPY app.py .

USER nobody
EXPOSE 35358
# Alive and answering: /health asks Pinterest nothing (Pinata's /healthz
# says whether the sidecar's requests to Pinterest work).
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT', '35358'), timeout=4)"]
CMD ["python", "-u", "app.py"]
