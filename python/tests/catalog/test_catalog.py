import json
from pathlib import Path

import pytest
from django_lsp.catalog import SettingsCatalog


def test_load_catalog_old_format(tmp_path):
    catalog_path = tmp_path / "settings.json"
    data = [{"label": "DEBUG", "description": "Debug mode", "name": "DEBUG"}]
    catalog_path.write_text(json.dumps(data), encoding="utf-8")

    catalog = SettingsCatalog(catalog_path)
    assert "DEBUG" in catalog.settings
    assert catalog.settings["DEBUG"].description == "Debug mode"


def test_load_catalog_new_format(tmp_path):
    catalog_path = tmp_path / "settings.json"
    data = {
        "sha": "123",
        "data": [{"label": "DEBUG", "description": "Debug mode", "name": "DEBUG"}],
    }
    catalog_path.write_text(json.dumps(data), encoding="utf-8")

    catalog = SettingsCatalog(catalog_path)
    assert "DEBUG" in catalog.settings
    assert catalog.settings["DEBUG"].description == "Debug mode"


def test_load_catalog_missing_file(tmp_path):
    catalog_path = tmp_path / "nonexistent.json"
    # Should not raise exception
    catalog = SettingsCatalog(catalog_path)
    assert catalog.settings == {}


def test_process_setting_with_children(tmp_path):
    catalog_path = tmp_path / "settings.json"
    data = [
        {
            "label": "DATABASES",
            "name": "DATABASES",
            "children": [
                {
                    "label": "DATABASES.{}.ENGINE",
                    "name": "ENGINE",
                    "description": "DB Engine",
                }
            ],
        }
    ]
    catalog_path.write_text(json.dumps(data), encoding="utf-8")

    catalog = SettingsCatalog(catalog_path)
    assert "DATABASES" in catalog.settings
    assert "DATABASES.{}.ENGINE" in catalog.settings

    databases = catalog.settings["DATABASES"]
    assert len(databases.children) == 1
    assert databases.children[0].label == "DATABASES.{}.ENGINE"
    assert databases.children[0].nested_in == "DATABASES"
