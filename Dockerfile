FROM python:3.12-slim AS packages

WORKDIR /app

RUN useradd --create-home appuser

COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements.txt

FROM packages AS test

RUN pip install --no-cache-dir -r requirements-dev.txt
COPY app app
COPY tests tests
COPY pytest.ini pytest.ini
RUN chown -R appuser:appuser /app

USER appuser

CMD ["pytest"]

FROM packages AS runtime

COPY app app
RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
