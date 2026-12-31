FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 MEDIMATE_INDEX=/app/references.sqlite OMP_NUM_THREADS=1 MEDIMATE_MINILM=/app/minilm TOKENIZERS_PARALLELISM=false
COPY requirements-render.txt .
RUN pip install --no-cache-dir -r requirements-render.txt
# Preload both CPU models at build time. No hosted inference is needed.
RUN python -c "from faster_whisper.utils import download_model; download_model('tiny', output_dir='/app/whisper-tiny')"
COPY prepare_resources.py semantic.py ./
RUN python prepare_resources.py --model /app/minilm && python -c "import semantic; assert semantic.encode(['visit']).shape == (1,384)"
COPY data/ data/
COPY *.py ./
RUN python lite_index.py
EXPOSE 7860
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860} --no-access-log"]
