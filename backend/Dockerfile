# syntax=docker/dockerfile:1
# Multi-stage Dockerfile for Essential Gene GNN backend
# Base: python:3.11-slim — respects fail-closed release gate (no env override here)

FROM python:3.11-slim AS builder
WORKDIR /app

# System deps for building native wheels (torch may need them, keep minimal)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim AS runtime
WORKDIR /app

# Create non-root user
RUN useradd -m appuser
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy only what the backend needs at runtime
COPY requirements.txt ./requirements.txt
COPY pyproject.toml ./pyproject.toml
COPY backend/ ./backend/
COPY src/ ./src/
COPY data_pipeline/ ./data_pipeline/

# Ensure artifacts dir exists (empty until release gate approved)
RUN mkdir -p artifacts && chown -R appuser:appuser /app
RUN chmod +x backend/entrypoint.sh

# Fail-closed defaults: release gate stays OFF unless explicitly enabled at run time
# Do NOT set MODEL_RELEASE_APPROVED=true here — container must boot in abstention mode by default.
ENV MODEL_RELEASE_APPROVED=false
ENV APPROVED_ARTIFACT_REVISION=""
ENV MODEL_ARTIFACT_PATH=artifacts/model.pt
ENV MODEL_DATA_PATH="artifacts/pyg_dataset.pt"
ENV PYTHONUNBUFFERED=1

USER appuser
EXPOSE 8000

# Health check uses the /health endpoint (does not require release gate)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; r=urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4); sys.exit(0 if r.status==200 else 1)" || exit 1

CMD ["./backend/entrypoint.sh"]
