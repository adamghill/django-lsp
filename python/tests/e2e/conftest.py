"""End-to-end fixtures: the real server over stdio, driven like an editor would drive it."""

import os
import sys
from pathlib import Path

import pytest
import pytest_lsp
from lsprotocol import types
from pytest_lsp import ClientServerConfig, LanguageClient, client_capabilities

TESTS_DIR = Path(__file__).parent.parent
MOCK_PROJECT = TESTS_DIR / "mock_project"
SRC_DIR = TESTS_DIR.parent / "src"

# What the editor answers when the server asks for the "django-lsp" configuration section.
CLIENT_SETTINGS = {"ignoreUnknownSettings": False, "djangoVersion": "stable"}


@pytest_lsp.fixture(
    config=ClientServerConfig(
        server_command=[sys.executable, "-m", "django_lsp"],
        server_env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join([str(SRC_DIR), str(MOCK_PROJECT)]),
            "DJANGO_SETTINGS_MODULE": "mock_project.settings",
        },
    ),
)
async def client(lsp_client: LanguageClient):
    lsp_client.set_configuration(CLIENT_SETTINGS, section="django-lsp")

    await lsp_client.initialize_session(
        types.InitializeParams(
            capabilities=client_capabilities("visual-studio-code"),
            root_uri=MOCK_PROJECT.as_uri(),
            workspace_folders=[types.WorkspaceFolder(uri=MOCK_PROJECT.as_uri(), name="mock")],
        )
    )

    yield

    await lsp_client.shutdown_session()


@pytest.fixture
def open_document(client: LanguageClient):
    """Open a document with the given text at a path inside the mock project; return its URI."""

    def _open(relative_path: str, text: str) -> str:
        uri = (MOCK_PROJECT / relative_path).as_uri()
        client.text_document_did_open(
            types.DidOpenTextDocumentParams(
                text_document=types.TextDocumentItem(
                    uri=uri, language_id="python", version=1, text=text
                )
            )
        )
        return uri

    return _open


def cursor_at(text: str, marker: str = "<|>") -> tuple[str, types.Position]:
    """Strip the cursor marker from text and return the text and the marker's position."""
    before, _, after = text.partition(marker)
    lines = before.split("\n")
    return before + after, types.Position(line=len(lines) - 1, character=len(lines[-1]))
