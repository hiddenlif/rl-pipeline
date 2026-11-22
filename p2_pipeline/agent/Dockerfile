# Episode agent image. Build:  docker build -t episode-runner/agent:dev p2_pipeline/agent
# The worker runs it with a read-only root filesystem, the host uid:gid, no capabilities, a memory
# limit, and only /input/bundle.json (ro) and /output (rw) mounted.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY agent.py /app/agent.py
ENTRYPOINT ["python", "/app/agent.py"]
