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
