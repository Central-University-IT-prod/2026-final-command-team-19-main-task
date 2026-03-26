.PHONY: lint format lint-check install-hooks

lint:          ## Show lint errors without changing files
	cd backend && ruff check .

format:        ## Auto-fix: ruff format (whitespace/quotes) + ruff check --fix (imports/lint)
	cd backend && ruff format . && ruff check --fix .

lint-check:    ## Strict check with no changes — same as CI
	cd backend && ruff check . && ruff format --check .

install-hooks: ## Install pre-commit hooks into .git/hooks
	pip install pre-commit && pre-commit install
