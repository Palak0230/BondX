.PHONY: run stop logs test benchmark migrate

run:
	docker compose up --build -d
	@echo ""
	@echo "========================================================"
	@echo "  BondX is running!"
	@echo "  Frontend UI : http://localhost:3000"
	@echo "  Backend API : http://localhost:8000/docs"
	@echo "========================================================"

stop:
	docker compose down

logs:
	docker compose logs -f

migrate:
	docker compose exec backend alembic upgrade head

test:
	python3 -m pytest -v || backend/.venv/Scripts/python.exe -m pytest -v

benchmark:
	python3 benchmarks/pricing_benchmark.py || backend/.venv/Scripts/python.exe benchmarks/pricing_benchmark.py
