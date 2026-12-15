.PHONY: install dev run test

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

dev:
	.venv/bin/pip install -r requirements-dev.txt

run:
	.venv/bin/python run.py

test:
	.venv/bin/python -m pytest