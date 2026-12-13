FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1
# A interface pública lê apenas snapshots Gold versionados em public_data; não baixa dados ao iniciar.
CMD ["streamlit","run","public_app.py","--server.address=0.0.0.0","--server.port=8501"]
