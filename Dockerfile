# syntax=docker/dockerfile:1

# Stage 1: install the packages into a virtual environment.
FROM python:3.13-slim AS builder
WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Include the AI search model, so the container needs no download later.
COPY resume_analyzer ./resume_analyzer
RUN RESUME_ANALYZER_MODEL_DIR=/opt/models python -c \
    "from resume_analyzer.ai.embeddings import MiniLmEmbedder; MiniLmEmbedder().embed(['ready'])" \
    && rm -f /opt/models/onnx.tar.gz

# Stage 2: copy only what the app needs to run.
FROM python:3.13-slim AS runtime
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    RESUME_ANALYZER_MODEL_DIR=/opt/models \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
WORKDIR /app
RUN useradd --create-home --uid 10001 analyzer
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /opt/models /opt/models
COPY --chown=analyzer:analyzer .streamlit ./.streamlit
COPY --chown=analyzer:analyzer resume_analyzer ./resume_analyzer
COPY --chown=analyzer:analyzer sample_data ./sample_data
COPY --chown=analyzer:analyzer app.py main.py ./
USER analyzer
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4)"]
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
