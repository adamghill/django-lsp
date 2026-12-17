# Django Language Server

## 🎯 Project Overview
A Language Server Protocol (LSP) server for Django: completions, hover documentation and diagnostics for `settings.py` files and for ORM querysets. Documentation comes from catalogs parsed out of the official Django docs.

It follows the conventions in `../django-lib-conventions/docs/conventions.md`: uv, just, the shared ruff rule set, ty, Python 3.11+ and Django 5.2+. It is not a dj-overdrive library, so dj-overdrive's layer (the identity contract, the `ENABLED` kill switch) doesn't apply.

## 🏗️ Architecture

### 1. The Catalogs (`python/src/dj_lsp/generator`, `python/src/dj_lsp/data`)
JSON catalogs (`settings.json`, `lookups.json`, `fields.json`, `functions.json`, `meta_options.json`) are generated from the Django RST docs cached in `python/docs_cache`.
- `scripts/sync_django_docs.py` downloads the docs and runs every `generator/parse_*.py`. `docs_cache/source.json` records the Django commit and download date.
- `generator/common.py` parses RST with docutils. Label directives (`.. setting::`, `.. fieldlookup::`) sit *before* their heading, so docutils puts them at the end of the previous section: read the section that follows them (`get_labelled_content`). Other directives (`.. class::`, `.. attribute::`) carry their own indented content (`get_section_content`).
- Hierarchical Structure: The settings catalog understands nesting (e.g., `NAME` is nested inside `DATABASES.{}.NAME`).
- After changing a parser, run `just catalog` and compare the counts of entries, descriptions and examples against the committed JSON. `tests/catalog/test_parse_settings.py` runs the parser over the real `settings.txt`.

### 2. The LSP Server (`python/src/dj_lsp`)
Built with `pygls` and `lsprotocol`.
- `server.py`: The entry point and main logic.
- `catalog.py`: Loads the JSON catalog and provides query methods (e.g., `get_nested`, `find_similar`).
- **Context Detection**: Uses regex and bracket counting (`get_current_context`) to determine if the cursor is at the top-level or inside a specific nested dict (like `DATABASES` or `TEMPLATES`).

> [!IMPORTANT]
> **pygls v2 API**: This project uses pygls v2 which has different method names than v1:
> | Feature | pygls v2 (current) | pygls v1 (old) |
> |---------|-------------------|----------------|
> | Get configuration | `server.workspace_configuration()` | `server.get_configuration()` |
> | Publish diagnostics | `server.text_document_publish_diagnostics()` | `server.publish_diagnostics()` |
>
> ⚠️ **CRITICAL**: `workspace_configuration()` is async. **Never call `.result()` synchronously** — it blocks the event loop and causes "Loading..." hangs. Always use `callback=`:
> ```python
> server.workspace_configuration(params, callback=lambda cfg: handle(cfg))
> ```

### 3. VS Code Extension (`/vscode`)
A TypeScript wrapper that bundles the Python LSP server.
- The extension packages the Python source and the JSON catalog into a VSIX (`just vsix`).
- In development (F5 in `vscode/`), `extension.ts` puts `python/src` first on `PYTHONPATH`, so the extension runs the live source; `npm run sync-code` is only for packaging.

## 🛠️ Key Workflows

Commands run from the repository root. Python recipes run inside `python/`; running `uv` from the root, where there is no `pyproject.toml`, hangs.

```bash
just sync              # uv sync, npm install in vscode/, prek hooks
just check             # lint + type + test: the "am I done?" command, run before you commit
just test [ARGS]       # pytest, e.g. `just test tests/lsp -k hover`
just matrix            # the CI matrix: Python 3.11-3.14 x Django 5.2/6.0/6.1 (python/noxfile.py)
just fmt               # ruff format + fix
just catalog           # regenerate the JSON catalogs from docs_cache
just catalog-download  # download the Django docs again, then regenerate
```

### Testing a change
Test through the real server before opening VS Code. `tests/e2e/` starts `python -m dj_lsp` over stdio with pytest-lsp, points it at `tests/mock_project` (`DJANGO_SETTINGS_MODULE=mock_project.settings`) and sends the requests an editor sends: completion, hover, and the diagnostics the server publishes. Write a new feature's test there first, with `cursor_at("...<|>...")` marking the cursor. `just test tests/e2e` runs them alone.

The unit tests in `tests/lsp/` call handlers directly with a mocked workspace; use them for logic that is awkward to reach over the protocol. Reserve the VS Code Extension Development Host (F5 in `vscode/`) for checking the extension itself: interpreter discovery, `DJANGO_SETTINGS_MODULE` detection, packaging.

### Releasing
1. Set the same version in `python/pyproject.toml` and `vscode/package.json` (the only places it lives).
2. `just check` and `just matrix`, then commit.
3. Push a `vX.Y.Z` tag. `.github/workflows/release.yml` checks the tag against both versions, publishes the wheel and sdist to PyPI (trusted publishing, `pypi` environment), publishes the extension to the VS Code Marketplace when the `VSCE_PAT` secret is set, and creates a GitHub release with the wheel, sdist and `.vsix`.

## 🔍 Dependency & Vendoring Clarity
This repo has two distinct Python contexts that often confuse agents:
- `python/` is the source package and uses `uv` with `pyproject.toml` for dependencies.
- `vscode/` is the VS Code extension bundle and includes a `vendor/` directory that is curated for runtime use.

To avoid thrashing or accidental re-vendoring:
- `parso` is a required dependency and is vendored into `vscode/vendor` with the other Python runtime libraries.
- Do not install or copy dependencies into `vscode/vendor` unless the user explicitly asks.
- Treat `vscode/vendor` as output from the extension packaging process, not a development target.

## 🧠 Architectural Nuances

### Contextual Completions
The server doesn't just look for strings; it calculates "depth".
- **Depth 0**: Top-level settings (e.g., `DEBUG`).
- **Depth 1 (Alias level)**: Inside a dict like `DATABASES`, it suggests aliases like `"default": { ... }`.
- **Depth 2+ (Nested level)**: Inside an alias, it suggests keys like `"ENGINE"`.

### Preventing Quote Duplication
The `get_completion_range` function is critical. It detects if the cursor is already inside quotes (e.g., `""`) and returns a range that includes those quotes. This allows the `TextEdit` to replace the quotes entirely, preventing the common bug where completions result in double-quoted strings like `""NAME""`.

### Typo Detection (Diagnostics)
The server uses `difflib.SequenceMatcher` to find settings similar to unknown keys. If an agent adds a new diagnostic, ensure it is debounced/triggered correctly in `_validate_document`.

## 📏 Standards & Rules
1. **Imports**: Always at the top of the file. No local imports unless strictly necessary to avoid circularity.
2. **Linting**: `just fmt`, then `just check`. The `[tool.ruff.lint]` block is the shared rule set (django-lib-conventions' `templates/pyproject.toml`): change it there and here together. An intended hit gets `# noqa: CODE - <why>`. `except Exception` is only for calls into Django or the user's project (`django.setup()`, model and manager introspection), and for the ORM entry points in `server.py` (`_orm_completions`, `_orm_hover`, `_refresh_orm_analysis`), which log the traceback with `logger.exception`. Code beneath those boundaries lets exceptions propagate: a catch-all there turns a bug into a silent empty result.
3. **No AI "Thinking"**: Remove comments like "New case:", "Step 1:", or any conversational meta-commentary before finishing a task.
4. **Documentation**: Keep the catalog and the hover text in sync. If you change setting metadata, you must rebuild the catalog.

## 🚀 Proactive Actions
- If you change `server.py` logic, pro-actively run `just check`.
- If you notice `settings.json` is missing or outdated, pro-actively suggest/run the parser.
