py := "cd python &&"

# List commands
_default:
    just --list --unsorted --justfile {{ justfile() }}

# Install dependencies: the Python venv, the extension's node modules, and the git hooks
sync:
    {{ py }} uv sync
    cd vscode && npm install
    uvx prek install

# Python tests: the server, the catalog parsers and the end-to-end LSP tests
test *ARGS:
    {{ py }} .venv/bin/python -m pytest {{ ARGS }}

# The CI matrix (python x django) locally, via nox + uv. e.g. `just matrix -s tests-3.13`
matrix *ARGS="-s tests":
    {{ py }} uvx nox {{ ARGS }}

# Lint Python
lint:
    {{ py }} .venv/bin/ruff check src tests scripts
    {{ py }} .venv/bin/ruff format --check src tests scripts

# Format Python
fmt:
    {{ py }} .venv/bin/ruff format src tests scripts
    {{ py }} .venv/bin/ruff check --fix src tests scripts

# Type-check the package code with ty
type *ARGS:
    {{ py }} .venv/bin/ty check {{ ARGS }}

# Lint, type-check and test: run before you commit
check: lint type test

# Build the Python sdist and wheel into python/dist/
build:
    {{ py }} rm -rf dist && uv build

# Regenerate the JSON catalogs from the cached Django docs in python/docs_cache
catalog:
    {{ py }} .venv/bin/python scripts/sync_django_docs.py --no-download

# Download the Django docs into python/docs_cache, then regenerate the catalogs
catalog-download *ARGS:
    {{ py }} .venv/bin/python scripts/sync_django_docs.py {{ ARGS }}

# Build the VS Code extension (.vsix) with the current Python source and catalog
vsix:
    cd vscode && npm run package
