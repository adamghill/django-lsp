import json
from pathlib import Path
from dataclasses import asdict

import pytest
from django_lsp.generator.common import (
    clean_rst_markup,
    extract_code_example,
    slugify,
    strip_trailing_pointers,
)
from django_lsp.generator.parse_settings import (
    DjangoSetting,
    determine_category,
    parse_settings_rst,
)


@pytest.fixture
def mock_setting() -> DjangoSetting:
    return DjangoSetting(
        label="TEST_SETTING",
        description="A longer description of the test setting.",
        example="TEST_SETTING = 'example'",
        default="'default'",
        docs_url="https://example.com",
        nested_in=None,
        name="TEST_SETTING",
    )


def test_slugify():
    assert slugify("TEST_SETTING") == "test-setting"
    assert slugify("MY_COOL_SETTING") == "my-cool-setting"


def test_strip_trailing_pointers():
    text = "Some description.\n\nThe following options are available."
    assert strip_trailing_pointers(text) == "Some description."

    text = "Another one.\nSee below for more."
    assert strip_trailing_pointers(text) == "Another one."

    text = "Normal text."
    assert strip_trailing_pointers(text) == "Normal text."


def test_clean_rst_markup():
    content = "This is ``code`` and :ref:`ref`."
    expected = "This is `code` and [ref](ref)."
    assert clean_rst_markup(content) == expected

    content = "This is a :setting:`DEBUG` setting."
    expected = "This is a `DEBUG` setting."
    assert clean_rst_markup(content) == expected


def test_extract_code_example():
    content = """
Some text ::

    print("hello")

More text.
"""
    assert extract_code_example(content) == 'print("hello")'

    content = """
Some text

.. code-block:: python

    print("world")
"""
    assert extract_code_example(content) == 'print("world")'


def test_determine_category():
    assert determine_category("AUTH_USER_MODEL", None) == "Auth"
    assert determine_category("CSRF_COOKIE_NAME", None) == "Security"
    assert determine_category("DATABASES", None) == "Databases"
    assert determine_category("UNKNOWN_SETTING", None) == "Core"
    assert determine_category("ENGINE", "DATABASES") == "Databases"


def test_parse_settings_rst():
    rst_content = """
.. setting:: TEST_SETTING

TEST_SETTING
------------

Default: ``'default'``

This is a test setting description.

::

    TEST_SETTING = 'value'
"""
    settings = parse_settings_rst(rst_content)
    assert len(settings) == 1
    s = settings[0]
    assert s.label == "TEST_SETTING"
    assert s.default == "'default'"
    # Description includes the code example in the current implementation
    assert "This is a test setting description." in s.description
    assert (
        "```python\nTEST_SETTING = 'value'\n```" in s.description
        or "::\n\n    TEST_SETTING = 'value'" in s.description
    )
    assert s.example == "TEST_SETTING = 'value'"
    assert (
        s.docs_url
        == "https://docs.djangoproject.com/en/stable/ref/settings/#test-setting"
    )
    assert s.nested_in is None


def test_to_dict_serialization(mock_setting):
    # This logic matches what is inside run() in parse_settings.py
    def to_dict(s: DjangoSetting) -> dict:
        d = asdict(s)
        del d["nested_in"], d["rst_name"], d["parent_labels"]
        d["docsUrl"] = d.pop("docs_url")
        if d["children"] is None:
            del d["children"]
        else:
            d["children"] = [to_dict(c) for c in s.children]
        if not d["deprecated"]:
            del d["deprecated"]
        return d

    data = to_dict(mock_setting)

    assert "docsUrl" in data
    assert "docs_url" not in data
    assert "nested_in" not in data
    assert "rst_name" not in data
    assert data["docsUrl"] == "https://example.com"


def test_run_with_metadata(tmp_path):
    from django_lsp.generator.parse_settings import run

    rst_file = tmp_path / "settings.txt"
    rst_file.write_text(
        ".. setting:: DEBUG\n\nDEBUG\n-----\n\nDefault: ``False``\n", encoding="utf-8"
    )
    output_file = tmp_path / "settings.json"
    metadata = {"sha": "abc", "date": "2024-01-01", "url": "http://example.com"}

    run(rst_file, output_file, metadata=metadata)

    import json

    result = json.loads(output_file.read_text(encoding="utf-8"))
    assert result["sha"] == "abc"
    assert result["date"] == "2024-01-01"
    assert result["url"] == "http://example.com"
    assert len(result["data"]) == 1
    assert result["data"][0]["label"] == "DEBUG"


def test_run_with_extra_settings(tmp_path):
    from django_lsp.generator.parse_settings import run

    rst_file = tmp_path / "settings.txt"
    rst_file.write_text(
        ".. setting:: DEBUG\n\nDEBUG\n-----\n\nDefault: ``False``\n", encoding="utf-8"
    )
    output_file = tmp_path / "settings.json"

    # Create extra_settings.json in the same directory as output
    extra_file = tmp_path / "extra_settings.json"
    extra_file.write_text(
        '[{"label": "BASE_DIR", "name": "BASE_DIR", "category": "Project"}]',
        encoding="utf-8",
    )

    run(rst_file, output_file)

    import json

    result = json.loads(output_file.read_text(encoding="utf-8"))
    labels = [s["label"] for s in result["data"]]
    assert "BASE_DIR" in labels
    assert "DEBUG" in labels


NESTED_RST = """
========
Settings
========

Core Settings
=============

Intro text.

.. setting:: ADMINS

``ADMINS``
----------

Default: ``[]`` (Empty list)

A list of all the people who get code error notifications.

.. setting:: DATABASES

``DATABASES``
-------------

Default: ``{}`` (Empty dictionary)

A dictionary containing the settings for all databases.

.. setting:: DATABASE-ENGINE

``ENGINE``
~~~~~~~~~~

Default: ``''`` (Empty string)

The database backend to use.

.. setting:: DEBUG

``DEBUG``
---------

Default: ``False``

A boolean that turns on/off debug mode.
"""


def test_parse_settings_rst_nesting_follows_section_after_directive():
    settings = {s.rst_name: s for s in parse_settings_rst(NESTED_RST)}

    assert set(settings) == {"ADMINS", "DATABASES", "DATABASE-ENGINE", "DEBUG"}
    assert settings["ADMINS"].nested_in is None
    assert settings["DATABASES"].nested_in is None
    assert settings["DEBUG"].nested_in is None
    assert settings["DATABASE-ENGINE"].nested_in == "DATABASES"
    assert settings["DATABASE-ENGINE"].name == "ENGINE"


def test_parse_settings_rst_content_belongs_to_its_own_setting():
    settings = {s.rst_name: s for s in parse_settings_rst(NESTED_RST)}

    assert settings["ADMINS"].default == "[] (Empty list)"
    assert settings["DEBUG"].default == "False"
    assert not settings["ADMINS"].description.startswith("(")
    assert "code error notifications" in settings["ADMINS"].description
    assert "debug mode" in settings["DEBUG"].description
    assert "debug mode" not in settings["ADMINS"].description
    assert "database backend" in settings["DATABASE-ENGINE"].description
    assert "database backend" not in settings["DATABASES"].description


def test_run_on_django_docs_keeps_top_level_settings(tmp_path):
    from django_lsp.generator.parse_settings import run

    docs = Path(__file__).parents[2] / "docs_cache" / "settings.txt"
    output_file = tmp_path / "settings.json"

    run(docs, output_file)

    data = json.loads(output_file.read_text(encoding="utf-8"))["data"]
    by_label = {s["label"]: s for s in data}
    assert len(data) > 100
    for label in ("DEBUG", "INSTALLED_APPS", "DATABASES", "TEMPLATES", "CACHES"):
        assert label in by_label

    database_children = {c["name"] for c in by_label["DATABASES"]["children"]}
    assert {"ENGINE", "NAME", "HOST"} <= database_children
    template_children = {c["name"] for c in by_label["TEMPLATES"]["children"]}
    assert {"BACKEND", "OPTIONS", "APP_DIRS"} <= template_children
