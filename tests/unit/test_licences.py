"""Tests for the machine-readable licence registry and guard (M1-002)."""
from __future__ import annotations

import pytest
import yaml

from csmc07.config import load_settings
from csmc07.licences import (
    PERMITTED_USES,
    LicenceRegistryError,
    find_paper,
    get_dataset_licence,
    is_paper_pdf_redistribution_permitted,
    is_use_permitted,
    load_paper_registry,
    load_registry,
    load_registry_document,
)

REQUIRED_DATASETS = {"arxiv", "pubmed", "scitldr", "multixscience", "bagels", "limitgen"}


def test_registry_covers_required_datasets():
    reg = load_registry()
    assert REQUIRED_DATASETS <= set(reg)


def test_every_entry_is_well_formed_and_evidenced():
    doc = load_registry_document()
    assert doc.schema_version == 1
    for entry in doc.datasets:
        assert entry.name.strip()
        assert entry.notes.strip()
        assert entry.evidence_url.startswith(("http://", "https://"))
        assert entry.accessed is not None
        if entry.licence_spdx == "UNKNOWN":
            assert entry.commercial_ok is None
            assert entry.redistribution_ok is None
            assert entry.derivative_ok is None
        else:
            assert isinstance(entry.commercial_ok, bool)
            assert isinstance(entry.redistribution_ok, bool)
            assert isinstance(entry.derivative_ok, bool)


def test_no_evaluation_dataset_is_unknown():
    settings = load_settings()
    # `evaluation_datasets` is the dataset-level cleared evaluation list; it must
    # be explicitly configured and every entry must be known and usable.
    assert settings.evaluation_datasets, "settings.yaml evaluation_datasets must not be empty"
    reg = load_registry()
    for ds in settings.evaluation_datasets:
        assert ds in reg, f"{ds} missing from licence registry"
        assert reg[ds].licence_spdx != "UNKNOWN", f"{ds} is UNKNOWN but listed for evaluation"
        assert is_use_permitted(ds, "evaluation") is True


def test_unknown_datasets_deny_all_uses():
    reg = load_registry()
    for ds in sorted(k for k, v in reg.items() if v.licence_spdx == "UNKNOWN"):
        assert reg[ds].commercial_ok is None
        for use in sorted(PERMITTED_USES):
            assert is_use_permitted(ds, use) is False, f"{ds} unexpectedly permitted {use}"


def test_known_limitgen_licence_permits_research_uses():
    assert is_use_permitted("limitgen", "evaluation") is True
    assert is_use_permitted("LimitGen", "research") is True
    assert is_use_permitted("limitgen", "model_training") is True
    assert is_use_permitted("limitgen", "redistribution") is True
    assert is_use_permitted("limitgen", "commercial") is True
    assert is_use_permitted("limitgen", "derivative") is True


def test_guard_rejects_unknown_dataset_and_use():
    with pytest.raises(KeyError):
        is_use_permitted("not_a_dataset", "evaluation")
    with pytest.raises(KeyError):
        get_dataset_licence("not_a_dataset")
    with pytest.raises(ValueError):
        is_use_permitted("limitgen", "teleportation")


def test_paper_entries_present_and_validated():
    papers = load_paper_registry()
    assert len(papers) >= 8
    for p in papers:
        assert p.doi or p.arxiv_id
        assert p.evidence_url.startswith(("http://", "https://"))
        if p.licence == "UNKNOWN":
            assert p.pdf_redistribution_ok is False


def test_paper_pdf_redistribution_guard():
    assert is_paper_pdf_redistribution_permitted(doi="10.3390/fi17090389") is True
    assert is_paper_pdf_redistribution_permitted(arxiv_id="2507.02694v1") is True
    assert is_paper_pdf_redistribution_permitted(arxiv_id="2505.18207") is False
    assert is_paper_pdf_redistribution_permitted(doi="10.5220/0014207300004932") is False
    assert is_paper_pdf_redistribution_permitted(doi="10.9999/not-in-registry") is False
    with pytest.raises(ValueError):
        is_paper_pdf_redistribution_permitted()


def test_find_paper_by_doi_and_versioned_arxiv():
    assert find_paper(doi="10.18653/V1/2025.FINDINGS-EMNLP.1050").id == "alazher2025bagels"
    assert find_paper(arxiv_id="2503.16561v3").id == "alazher2025futuregen"
    assert find_paper(doi="10.0000/none") is None


def test_load_registry_accepts_explicit_path(tmp_path):
    path = tmp_path / "reg.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "datasets": [
                    {
                        "id": "demo",
                        "name": "Demo dataset",
                        "licence_spdx": "CC-BY-4.0",
                        "evidence_url": "https://example.org/demo",
                        "accessed": "2026-12-18",
                        "commercial_ok": True,
                        "redistribution_ok": True,
                        "derivative_ok": True,
                        "notes": "demo",
                    }
                ],
                "papers": [],
            }
        ),
        encoding="utf-8",
    )
    reg = load_registry(path)
    assert reg["demo"].licence_spdx == "CC-BY-4.0"


def test_unknown_with_guessed_permission_is_rejected(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "datasets": [
                    {
                        "id": "bad",
                        "name": "Bad",
                        "licence_spdx": "UNKNOWN",
                        "evidence_url": "https://example.org/bad",
                        "accessed": "2026-12-18",
                        "commercial_ok": True,
                        "redistribution_ok": None,
                        "derivative_ok": None,
                        "notes": "guessed permission",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(LicenceRegistryError):
        load_registry(path)


def test_missing_registry_raises(tmp_path):
    with pytest.raises(LicenceRegistryError):
        load_registry(tmp_path / "missing.yaml")
