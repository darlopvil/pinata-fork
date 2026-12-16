FROM python:3.13-slim

# curl_cffi ships curl-impersonate; its version decides which browser profiles exist.
RUN pip install --no-cache-dir curl_cffi==0.17.1

WORKDIR /app
COPY app.py .

USER nobody
EXPOSE 35358
CMD ["python", "-u", "app.py"]
