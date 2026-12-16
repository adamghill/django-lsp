import json
from unittest.mock import patch

from django_lsp.orm.documentation import DocumentationGenerator


def test_dg_load_catalog_new_format(tmp_path):
    # Mock __init__ to avoid loading real files
    with patch.object(DocumentationGenerator, "__init__", lambda x, v="stable": None):
        dg = DocumentationGenerator()
        dg.django_version = "stable"
        dg._data_dir = tmp_path

        # Create a mock lookups.json in the new format
        lookups_data = {
            "sha": "123",
            "data": [{"name": "exact", "description": "Exact match"}],
        }
        (tmp_path / "lookups.json").write_text(json.dumps(lookups_data))

        # Now call the real _load_catalog
        result = dg._load_catalog("lookups.json")
        assert "exact" in result
        assert result["exact"]["description"] == "Exact match"


def test_dg_load_catalog_fields_special_case(tmp_path):
    with patch.object(DocumentationGenerator, "__init__", lambda x, v="stable": None):
        dg = DocumentationGenerator()
        dg._data_dir = tmp_path

        # Create a mock fields.json in the new format
        fields_data = {
            "data": {
                "fields": [{"name": "CharField", "description": "Char field"}],
                "common_options": [{"name": "null", "description": "Allow null"}],
            }
        }
        (tmp_path / "fields.json").write_text(json.dumps(fields_data))

        result = dg._load_catalog("fields.json")
        assert "CharField" in result
        assert "null" in result
        assert result["CharField"]["description"] == "Char field"
        assert result["null"]["description"] == "Allow null"
