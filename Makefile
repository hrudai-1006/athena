.PHONY: install seed run test eval benchmark clean

install:
	pip install -r requirements.txt

seed:
	python scripts/seed_db.py

run:
	uvicorn athena.main:app --host 0.0.0.0 --port 8000 --reload

test:
	pytest -q

eval:
	python scripts/run_eval.py

benchmark:
	python scripts/benchmark.py

clean:
	rm -f *.db *.json 2>/dev/null; find . -name __pycache__ -type d -prune -exec rm -rf {} +