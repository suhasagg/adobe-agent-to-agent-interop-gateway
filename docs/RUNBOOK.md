# Runbook
```bash
cp .env.example .env
docker compose up --build -d
docker compose ps
curl http://localhost:8000/health
pytest -q
ruff check .
docker compose logs -f gateway
docker compose down
```
