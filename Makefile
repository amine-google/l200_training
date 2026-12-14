.PHONY: install lint test eval web tf-validate

install:
	uv sync --extra dev

lint:
	uv run ruff check src tests

test:
	uv run pytest -v

eval:
	uv run pytest -v tests/test_eval_regression.py

web:
	uv run adk web src

tf-validate:
	terraform -chdir=infra/terraform fmt -check
	terraform -chdir=infra/terraform init -backend=false
	terraform -chdir=infra/terraform validate
