from lsprotocol import types

from .conftest import cursor_at
from .test_settings import complete

VIEWS_PATH = "myapp/views.py"


async def test_filter_completes_model_fields(client, open_document):
    text, position = cursor_at("from myapp.models import MyModel\n\nMyModel.objects.filter(<|>)\n")
    uri = open_document(VIEWS_PATH, text)

    labels = await complete(client, uri, position)

    assert {"name", "description", "created_at", "is_active"} <= set(labels)


async def test_lookup_completions_after_field(client, open_document):
    text, position = cursor_at(
        "from myapp.models import MyModel\n\nMyModel.objects.filter(name__<|>)\n"
    )
    uri = open_document(VIEWS_PATH, text)

    labels = await complete(client, uri, position)

    assert {"name__exact", "name__icontains"} <= set(labels)


async def test_hover_on_field_in_filter(client, open_document):
    text, position = cursor_at(
        'from myapp.models import MyModel\n\nMyModel.objects.filter(na<|>me="x")\n'
    )
    uri = open_document(VIEWS_PATH, text)

    hover = await client.text_document_hover_async(
        types.HoverParams(text_document=types.TextDocumentIdentifier(uri=uri), position=position)
    )

    assert hover is not None
    assert isinstance(hover.contents, types.MarkupContent)
    assert "CharField" in hover.contents.value


async def hover_at(client, open_document, text: str) -> str | None:
    text, position = cursor_at(text)
    uri = open_document(VIEWS_PATH, "from myapp.models import MyModel\n\n" + text)
    hover = await client.text_document_hover_async(
        types.HoverParams(
            text_document=types.TextDocumentIdentifier(uri=uri),
            position=types.Position(line=position.line + 2, character=position.character),
        )
    )
    if hover is None:
        return None
    assert isinstance(hover.contents, types.MarkupContent)
    return hover.contents.value


async def test_hover_on_field_with_trailing_lookup_separator(client, open_document):
    docs = await hover_at(client, open_document, "MyModel.objects.get(na<|>me__)\n")

    assert docs is not None
    assert "name" in docs
    assert "CharField" in docs
    assert "The name of the item" in docs


async def test_hover_on_trailing_separator_itself(client, open_document):
    docs = await hover_at(client, open_document, "MyModel.objects.get(name_<|>_)\n")

    assert docs is not None
    assert "CharField" in docs


async def test_hover_on_field_in_unclosed_call(client, open_document):
    docs = await hover_at(client, open_document, "MyModel.objects.get(na<|>me__\n")

    assert docs is not None
    assert "CharField" in docs


async def test_hover_on_related_path_shows_related_model_field(client, open_document):
    docs = await hover_at(client, open_document, "MyModel.objects.get(author__na<|>me__)\n")

    assert docs is not None
    assert "The author's pen name" in docs
    assert "The name of the item" not in docs


async def test_hover_on_related_field_with_separator(client, open_document):
    docs = await hover_at(client, open_document, "MyModel.objects.get(auth<|>or__)\n")

    assert docs is not None
    assert "ForeignKey" in docs


async def test_hover_on_lookup_after_related_path(client, open_document):
    docs = await hover_at(
        client, open_document, 'MyModel.objects.filter(author__name__iconta<|>ins="x")\n'
    )

    assert docs is not None
    assert "icontains" in docs
    assert "Case-insensitive containment test" in docs
