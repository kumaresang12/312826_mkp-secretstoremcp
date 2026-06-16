# # ---------- Stage 1: Build ----------
# FROM python:3.12-slim AS builder

# WORKDIR /build
# # Copy all source + assets into builder
# COPY . .
# # Install dependencies into builder so we can run compileall
# RUN pip install --no-cache-dir -r requirements.txt
# # Compile all Python files to bytecode (pyc)
# RUN python -O -m compileall -b .
# # Remove all .py sources and __pycache__ dirs so only .pyc remain
# RUN find . -type f -name "*.py" -delete && \
#     find . -type d -name "__pycache__" -exec rm -rf {} +

# # ---------- Stage 2: Final ----------
# FROM python:3.12-slim

# WORKDIR /app

# # Copy only requirements and install them in final image
# COPY --from=builder /build/requirements.txt .
# RUN pip install --no-cache-dir -r requirements.txt

# # Copy compiled bytecode but NOT the .py sources
# # First copy all non-Python assets:
# COPY --from=builder /build/adapters /app/adapters
# COPY --from=builder /build/config /app/config
# COPY --from=builder /build/tools /app/tools
# COPY --from=builder /build/utilities /app/utilities
# # Now copy only compiled .pyc files:
# # For single .py files:
# COPY --from=builder /build/server.pyc ./server.pyc

# EXPOSE 9000

# CMD ["python","server.pyc"]


# ------------------------------------

# Development Dockerfile — NOT for production use.
# Runs server.py with watchfiles so the server restarts automatically on any code change.
# Source files are kept as plain .py, making them editable inside the running pod.

FROM python:3.12-slim

WORKDIR /app

# System packages
RUN apt-get update && apt-get install -y --no-install-recommends git vim && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir watchfiles

# Copy full source code as plain .py (no bytecode compilation)
COPY . .

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE 9000

# Runs server.py directly with watchfiles for auto-reload on code changes.
# Editing files inside the pod (via kubectl cp or kubectl exec) triggers a live reload.
CMD ["python", "-m", "watchfiles", "--filter", "python", "python server.py", "/app"]
