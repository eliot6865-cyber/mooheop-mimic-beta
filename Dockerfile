FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    WUXIA_SAVE_DB_PATH=/data/wuxia_saves.sqlite3 \
    WUXIA_SAVE_VALIDATOR_INTERVAL_SECONDS=300 \
    WUXIA_SAVE_VALIDATOR_SCHEDULER_ENABLED=true \
    PYTHONPATH=/app

WORKDIR /app

RUN addgroup --system wuxia && adduser --system --ingroup wuxia wuxia
COPY --chown=wuxia:wuxia pyproject.toml README.md ./
COPY --chown=wuxia:wuxia app ./app
COPY --chown=wuxia:wuxia docs/canon ./docs/canon
COPY --chown=wuxia:wuxia docs/APPROVED_RULES_ADDENDUM_2026-12-11.md ./docs/

RUN pip install --no-cache-dir .

RUN mkdir -p /data && chown wuxia:wuxia /data
VOLUME ["/data"]

USER wuxia

EXPOSE 8000

CMD ["python", "-m", "app.services.runtime"]
