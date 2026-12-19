FROM python:3.12-alpine
RUN addgroup -S -g 65534 runner && adduser -S -D -H -u 65534 -G runner runner
WORKDIR /workspace
USER 65534:65534
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "-I"]
