.PHONY: install run test pycheck ci-local docker-build compose-up compose-down

install:
	python3 -m venv .venv
	.venv/bin/python -m pip install --upgrade pip
	.venv/bin/pip3 install -r requirements-dev.txt

run:
	.venv/bin/python -m app.main

test:
	.venv/bin/pytest -q

pycheck:
	.venv/bin/python -m py_compile app/*.py tests/*.py

ci-local:
	.venv/bin/python -m py_compile app/*.py tests/*.py
	.venv/bin/pytest -q

docker-build:
	docker build -t blockchain-gateway-api .

compose-up:
	docker compose up -d --build

compose-down:
	docker compose down
