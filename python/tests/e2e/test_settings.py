import asyncio

from lsprotocol import types
from pytest_lsp import LanguageClient

from .conftest import cursor_at

SETTINGS_PATH = "mock_project/settings.py"


async def complete(client: LanguageClient, uri: str, position: types.Position) -> list[str]:
    result = await client.text_document_completion_async(
        types.CompletionParams(
            text_document=types.TextDocumentIdentifier(uri=uri),
            position=position,
        )
    )
    items = result.items if isinstance(result, types.CompletionList) else result or []
    return [item.label for item in items]


async def test_top_level_setting_completions(client, open_document):
    text, position = cursor_at("DEBUG = True\n<|>")
    uri = open_document(SETTINGS_PATH, text)

    labels = await complete(client, uri, position)

    assert {"INSTALLED_APPS", "DATABASES", "TEMPLATES", "SECRET_KEY"} <= set(labels)
    assert len(labels) > 100


async def test_nested_database_key_completions(client, open_document):
    text, position = cursor_at('DATABASES = {"default": {"<|>"}}')
    uri = open_document(SETTINGS_PATH, text)

    labels = await complete(client, uri, position)

    assert {"ENGINE", "NAME", "HOST", "PORT"} <= set(labels)
    assert "DEBUG" not in labels


async def test_nested_template_keys_skip_existing_ones(client, open_document):
    text, position = cursor_at(
        'TEMPLATES = [\n    {\n        "BACKEND": "x",\n        "<|>"\n    },\n]\n'
    )
    uri = open_document(SETTINGS_PATH, text)

    labels = await complete(client, uri, position)

    assert {"OPTIONS", "APP_DIRS", "DIRS"} <= set(labels)
    assert "BACKEND" not in labels


async def test_hover_shows_setting_documentation(client, open_document):
    uri = open_document(SETTINGS_PATH, "DEBUG = True\n")

    hover = await client.text_document_hover_async(
        types.HoverParams(
            text_document=types.TextDocumentIdentifier(uri=uri),
            position=types.Position(line=0, character=2),
        )
    )

    assert hover is not None
    assert isinstance(hover.contents, types.MarkupContent)
    assert "DEBUG" in hover.contents.value
    assert "debug mode" in hover.contents.value
    assert "https://docs.djangoproject.com/en/stable/ref/settings/#debug" in hover.contents.value


async def wait_for_diagnostics(client: LanguageClient, uri: str) -> list[types.Diagnostic]:
    """Wait for non-empty diagnostics for uri.

    The server validates on open with its default settings, then again once the
    client's configuration arrives, so the first publish can be empty.
    """
    async with asyncio.timeout(10):
        while not client.diagnostics.get(uri):
            await client.wait_for_notification(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)
    return client.diagnostics[uri]


async def test_typo_diagnostic_suggests_setting(client, open_document):
    uri = open_document(SETTINGS_PATH, "DEUBG = True\n")

    diagnostics = await wait_for_diagnostics(client, uri)

    assert len(diagnostics) == 1
    assert "Unknown setting 'DEUBG'" in diagnostics[0].message
    assert "DEBUG" in diagnostics[0].message
