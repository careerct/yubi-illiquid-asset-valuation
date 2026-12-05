.PHONY: run test backend frontend
run:
	docker compose up --build

test:
	pytest -q

backend:
	uvicorn src.backend.main:app --reload --host 127.0.0.1 --port 8000

frontend:
	cd frontend && npm run dev
