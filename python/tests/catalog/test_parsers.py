import json

from django_lsp.generator import (
    parse_fields,
    parse_functions,
    parse_lookups,
    parse_meta,
)


def test_parse_lookups(tmp_path):
    rst_file = tmp_path / "querysets.txt"
    rst_file.write_text(
        """
Field lookups
-------------

.. fieldlookup:: exact

``exact``
~~~~~~~~~

Exact match.

Example::

    Entry.objects.get(id__exact=14)

.. fieldlookup:: iexact

``iexact``
~~~~~~~~~~

Case-insensitive exact match.
""",
        encoding="utf-8",
    )
    output_file = tmp_path / "lookups.json"
    metadata = {"sha": "123", "date": "now", "url": "local"}

    parse_lookups.run(rst_file, output_file, metadata=metadata)

    result = json.loads(output_file.read_text(encoding="utf-8"))
    assert result["sha"] == "123"
    lookups = {lookup["name"]: lookup for lookup in result["data"]}
    assert set(lookups) == {"exact", "iexact"}
    assert lookups["exact"]["description"].startswith("Exact match.")
    assert "Case-insensitive" not in lookups["exact"]["description"]
    assert lookups["exact"]["example"] == "Entry.objects.get(id__exact=14)"
    assert lookups["iexact"]["description"] == "Case-insensitive exact match."


def test_parse_fields(tmp_path):
    rst_file = tmp_path / "fields.txt"
    rst_file.write_text(
        """
Field options
=============

``null``
--------

.. attribute:: Field.null

If ``True``, Django will store empty values as ``NULL``.

Field types
===========

``CharField``
-------------

.. class:: CharField(max_length=None, **options)

A string field, for small- to large-sized strings.

.. attribute:: CharField.max_length

    The maximum length (in characters) of the field.
""",
        encoding="utf-8",
    )
    output_file = tmp_path / "fields.json"
    metadata = {"sha": "123", "date": "now", "url": "local"}

    parse_fields.run(rst_file, output_file, metadata=metadata)

    result = json.loads(output_file.read_text(encoding="utf-8"))
    char_field = result["data"]["fields"][0]
    assert char_field["name"] == "CharField"
    assert char_field["description"].startswith("A string field")
    assert char_field["arguments"][0]["name"] == "max_length"
    assert char_field["arguments"][0]["description"].startswith("The maximum length")
    null = result["data"]["common_options"][0]
    assert null["name"] == "null"
    assert "store empty values" in null["description"]


def test_parse_functions(tmp_path):
    # parse_functions expects a directory containing database-functions.txt
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "database-functions.txt").write_text(
        """
``Lower``
---------

.. class:: Lower(expression, **extra)

    Returns the lowercase form of a string.

.. class:: TruncHour(expression, output_field=None, tzinfo=None, **extra)
    :noindex:

    .. attribute:: kind = 'hour'

.. class:: TruncMinute(expression, output_field=None, tzinfo=None, **extra)

    Truncates to the minute.
""",
        encoding="utf-8",
    )

    output_file = tmp_path / "functions.json"
    metadata = {"sha": "123", "date": "now", "url": "local"}

    parse_functions.run(docs_dir, output_file, metadata=metadata)

    result = json.loads(output_file.read_text(encoding="utf-8"))
    functions = {function["name"]: function for function in result["data"]}
    assert functions["Lower"]["description"] == "Returns the lowercase form of a string."
    assert ":noindex:" not in functions["TruncHour"]["description"]
    assert "Truncates to the minute" not in functions["TruncHour"]["description"]
    assert functions["TruncMinute"]["description"] == "Truncates to the minute."


def test_parse_meta(tmp_path):
    rst_file = tmp_path / "options.txt"
    rst_file.write_text(
        """
``abstract``
------------

.. attribute:: Options.abstract

    If ``abstract = True``, this model will be an abstract base class.

``app_label``
-------------

.. attribute:: Options.app_label

    The app label.
""",
        encoding="utf-8",
    )
    output_file = tmp_path / "meta_options.json"
    metadata = {"sha": "123", "date": "now", "url": "local"}

    parse_meta.run(rst_file, output_file, metadata=metadata)

    result = json.loads(output_file.read_text(encoding="utf-8"))
    options = {option["name"]: option for option in result["data"]}
    assert options["abstract"]["description"].startswith("If `abstract = True`")
    assert "app label" not in options["abstract"]["description"]
    assert options["app_label"]["description"] == "The app label."
