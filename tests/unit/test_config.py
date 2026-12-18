"""Tests for config loading (M2-001)."""
from __future__ import annotations

import pytest
import yaml

from csmc07.config import ConfigError, load_settings


def test_default_settings_load():
    s = load_settings()
    assert s.max_pdf_mb == 50
    assert s.seed == 42
    assert s.parser_quality.min_sections == 3
    assert s.parser_quality.min_chars == 3000
    assert s.get("paths") if isinstance(s, dict) else True
    assert s.grobid_url.startswith("http")


def test_missing_explicit_path_raises(tmp_path):
    with pytest.raises(ConfigError):
        load_settings(tmp_path / "nope.yaml")


def test_custom_yaml_and_env(tmp_path, monkeypatch):
    p = tmp_path / "settings.yaml"
    p.write_text(yaml.safe_dump({"max_pdf_mb": 5, "parser_quality": {"min_sections": 2, "min_chars": 100}}),
                 encoding="utf-8")
    monkeypatch.setenv("CSMC07_GROBID_URL", "http://grobid:8070")
    monkeypatch.setenv("SEMANTIC_SCHOLAR_API_KEY", "secret-test")
    monkeypatch.setenv("CSMC07_DATA_DIR", str(tmp_path / "data"))
    s = load_settings(p)
    assert s.max_pdf_mb == 5 and s.parser_quality.min_sections == 2
    assert s.grobid_url == "http://grobid:8070"
    assert s.s2_api_key == "secret-test"
    assert s.data_dir == tmp_path / "data"


def test_invalid_values_raise_config_error(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("max_pdf_mb: -1\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_settings(p)
    p.write_text("max_pdf_mb: [not, a, number]\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_settings(p)
