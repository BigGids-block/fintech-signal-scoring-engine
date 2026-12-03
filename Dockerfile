FROM python:3.12-slim
WORKDIR /app
COPY sse ./sse
COPY data ./data
ENV PORT=8088
EXPOSE 8088
HEALTHCHECK CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8088/health')" || exit 1
CMD ["python", "-m", "sse.server"]
