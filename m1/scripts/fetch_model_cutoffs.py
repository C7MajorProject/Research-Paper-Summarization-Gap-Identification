"""Fetch and compute the M1-009 publication cutoff manifest.

Reads ``m1/data/model_cutoff_sources.yaml``, verifies each documented model
paper's first-submission date via the live arXiv API, checks Hugging Face model
metadata/cards for explicit pretraining-cutoff statements, reads the latest
publication timestamps of the configured training/dev datasets, and applies
the declared safety margin.

Output: ``results/M1-009/model_cutoffs.json``.

Honesty constraints:
    * Model papers/cards do not state an exact pretraining cutoff; the paper
      first-submission timestamp is recorded as a conservative *upper bound*
      (``PROXY``), never as a verified stated cutoff.
    * The local Ollama LLM tag is not chosen yet (Q-07); its cutoff stays
      ``null`` / ``PENDING-EXTERNAL`` and the overall manifest records that it
      is not yet valid for every evaluated model.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from csmc07.data.recent import (
    DEFAULT_SAFETY_MARGIN_HOURS,
    REPO_ROOT,
    compute_cutoff,
    format_utc_z,
    normalize_arxiv_id,
    parse_utc_timestamp,
)

DEFAULT_CONFIG = REPO_ROOT / "m1" / "data" / "model_cutoff_sources.yaml"
DEFAULT_OUT = REPO_ROOT / "results" / "M1-009" / "model_cutoffs.json"
ARXIV_API_URL = "https://export.arxiv.org/api/query"
USER_AGENT = "csmc07-m1-009-cutoffs/1.0 (mailto:csm-c07@example.edu)"
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"
CUTOFF_RE = re.compile(r"(?i)(knowledge\s+cut.?off|training\s+data\s+cut.?off|pretrain\w*\s+cut.?off|data\s+cut.?off)")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_bytes(
    url: str,
    *,
    timeout: int = 60,
    retries: int = 3,
    sleep_s: float = 0.0,
) -> tuple[bytes | None, str | None, int | None]:
    """Fetch URL bytes with retries; return ``(data, error, http_status)``."""
    last_error: str | None = None
    last_status: int | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                last_status = getattr(resp, "status", 200)
                if sleep_s > 0:
                    time.sleep(sleep_s)
                return (data, None, last_status)
        except urllib.error.HTTPError as exc:
            last_error = f"HTTPError {exc.code}: {exc.reason}"
            last_status = exc.code
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
        if attempt + 1 < retries:
            time.sleep(5 * (attempt + 1) + sleep_s)
            if sleep_s > 0:
                time.sleep(sleep_s)
    return (None, last_error, last_status)


def parse_arxiv_entries(xml_bytes: bytes) -> dict[str, dict[str, Any]]:
    root = ET.fromstring(xml_bytes)
    entries: dict[str, dict[str, Any]] = {}
    for entry in root.findall(f"{ATOM}entry"):
        base_id = normalize_arxiv_id(entry.findtext(f"{ATOM}id", default=""))
        if not base_id:
            continue
        versioned_id = str(entry.findtext(f"{ATOM}id", default="")).rstrip("/").rsplit("/", 1)[-1]
        entries[base_id] = {
            "arxiv_id": base_id,
            "versioned_id": versioned_id,
            "title": " ".join((entry.findtext(f"{ATOM}title", default="") or "").split()),
            "published_utc": format_utc_z(parse_utc_timestamp(entry.findtext(f"{ATOM}published", default=""))),
            "updated_utc": format_utc_z(parse_utc_timestamp(entry.findtext(f"{ATOM}updated", default=""))),
            "abs_url": f"https://arxiv.org/abs/{base_id}",
            "versioned_abs_url": f"https://arxiv.org/abs/{versioned_id}",
            "pdf_url": f"https://arxiv.org/pdf/{versioned_id}",
        }
    return entries


def fetch_arxiv_metadata(arxiv_ids: list[str], *, sleep_s: float) -> tuple[dict[str, Any], list[str]]:
    if not arxiv_ids:
        return ({}, [])
    params = {"id_list": ",".join(arxiv_ids), "max_results": str(max(len(arxiv_ids), 20))}
    url = f"{ARXIV_API_URL}?{urllib.parse.urlencode(params)}"
    data, error, status = fetch_bytes(url, timeout=120, retries=3, sleep_s=sleep_s)
    if data is None:
        raise RuntimeError(f"arXiv API metadata fetch failed for {url}: {error}")
    entries = parse_arxiv_entries(data)
    missing = [aid for aid in arxiv_ids if aid not in entries]
    info = {
        "request_url": url,
        "http_status": status,
        "response_bytes": len(data),
        "response_sha256": hashlib.sha256(data).hexdigest(),
        "entries_returned": len(entries),
        "missing_ids": missing,
    }
    return info, entries


def fetch_hf_checkpoint(repo: str, *, sleep_s: float) -> dict[str, Any]:
    """Fetch HF model metadata and scan README for explicit cutoff statements."""
    api_url = f"https://huggingface.co/api/models/{repo}"
    data, error, status = fetch_bytes(api_url, timeout=60, retries=3, sleep_s=sleep_s)
    record: dict[str, Any] = {
        "repo_id": repo,
        "model_card_url": f"https://huggingface.co/{repo}",
        "api_url": api_url,
        "http_status": status,
        "error": error,
        "created_at": None,
        "last_modified": None,
        "sha": None,
        "metadata_license": None,
        "readme_url": f"https://huggingface.co/{repo}/raw/main/README.md",
        "readme_http_status": None,
        "readme_error": None,
        "readme_sha256": None,
        "explicit_cutoff_mentions": [],
    }
    if data is not None:
        meta = json.loads(data.decode("utf-8", "replace"))
        record["created_at"] = meta.get("createdAt")
        record["last_modified"] = meta.get("lastModified")
        record["sha"] = meta.get("sha")
        card = meta.get("cardData")
        if isinstance(card, dict):
            record["metadata_license"] = card.get("license")
    readme, readme_error, readme_status = fetch_bytes(
        record["readme_url"], timeout=60, retries=3, sleep_s=sleep_s
    )
    record["readme_http_status"] = readme_status
    record["readme_error"] = readme_error
    if readme is not None:
        record["readme_sha256"] = hashlib.sha256(readme).hexdigest()
        text = readme.decode("utf-8", "replace")
        matches: list[str] = []
        for line in text.splitlines():
            if CUTOFF_RE.search(line):
                clean = " ".join(line.split())
                if clean and clean not in matches:
                    matches.append(clean[:240])
            if len(matches) >= 5:
                break
        record["explicit_cutoff_mentions"] = matches
    return record


def inspect_dataset(path: Path, config_entry: dict[str, Any]) -> dict[str, Any]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"Dataset manifest is empty: {path}")
    field = str(config_entry.get("published_field", "published"))
    dated = []
    for row in rows:
        raw = str(row.get(field, "")).strip()
        if not raw:
            continue
        dated.append((parse_utc_timestamp(raw), row))
    if not dated:
        raise ValueError(f"Dataset manifest has no publication timestamps: {path}")
    latest_dt, latest = max(dated, key=lambda pair: (pair[0], str(pair[1].get("arxiv_id", ""))))
    latest_id = str(latest.get("arxiv_id", "")).strip()
    return {
        "id": config_entry.get("id", path.stem),
        "path": str(path.relative_to(REPO_ROOT)).replace("\\", "/")
        if path.is_relative_to(REPO_ROOT)
        else str(path),
        "sha256": _sha256_file(path),
        "row_count": len(rows),
        "primary_training_reference": bool(config_entry.get("primary_training_reference", False)),
        "note": config_entry.get("note", ""),
        "latest_published_utc": format_utc_z(latest_dt),
        "latest_record_arxiv_id": latest_id,
        "latest_record_title": str(latest.get("title", "")).strip(),
        "latest_record_source_url": f"https://arxiv.org/abs/{latest_id}" if latest_id else "",
        "latest_record_retrieval_url": f"https://arxiv.org/pdf/{latest_id}" if latest_id else "",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--arxiv-sleep", type=float, default=3.0)
    parser.add_argument("--hf-sleep", type=float, default=1.0)
    args = parser.parse_args()

    config_path = Path(args.config)
    source_config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(source_config, dict) or source_config.get("schema_version") != 1:
        raise SystemExit("model_cutoff_sources.yaml must declare schema_version: 1")
    safety_margin_hours = int(source_config.get("safety_margin_hours", DEFAULT_SAFETY_MARGIN_HOURS))

    model_specs = list(source_config.get("models", []))
    paper_ids = sorted(
        {
            normalize_arxiv_id(spec["source_paper_arxiv_id"])
            for spec in model_specs
            if spec.get("source_paper_arxiv_id")
        }
    )
    arxiv_info, paper_entries = fetch_arxiv_metadata(paper_ids, sleep_s=args.arxiv_sleep)

    hf_records: dict[str, dict[str, Any]] = {}
    for spec in model_specs:
        for checkpoint_url in spec.get("checkpoint_urls", []) or []:
            repo = str(checkpoint_url).rstrip("/").split("huggingface.co/", 1)[-1]
            if repo not in hf_records:
                hf_records[repo] = fetch_hf_checkpoint(repo, sleep_s=args.hf_sleep)

    models_out: list[dict[str, Any]] = []
    for spec in model_specs:
        paper_id = normalize_arxiv_id(spec.get("source_paper_arxiv_id") or "")
        entry = paper_entries.get(paper_id) if paper_id else None
        checkpoints = [
            hf_records[str(url).rstrip("/").split("huggingface.co/", 1)[-1]]
            for url in spec.get("checkpoint_urls", []) or []
        ]
        status = str(spec.get("cutoff_status", "PROXY"))
        if entry is not None:
            cutoff_used = entry["published_utc"]
            source_url = entry["versioned_abs_url"]
            basis_note = (
                "Model paper/model card does not state an exact pretraining-data cutoff in the "
                "inspected evidence; first arXiv submission timestamp is used as a conservative "
                "upper bound (pretraining data cannot postdate model publication). "
                "Recorded as PROXY, not as a stated pretraining cutoff."
            )
        else:
            cutoff_used = None
            source_url = None
            basis_note = str(spec.get("blocker", "No source paper/card cutoff recorded."))
        models_out.append(
            {
                "id": spec.get("id"),
                "label": spec.get("label"),
                "cutoff_status": status,
                "cutoff_basis": spec.get("cutoff_basis"),
                "cutoff_used_utc": cutoff_used,
                "cutoff_source_url": source_url,
                "source_paper_arxiv_id": paper_id or None,
                "source_paper_versioned_id": entry["versioned_id"] if entry else None,
                "source_paper_title": entry["title"] if entry else None,
                "source_paper_published_utc": entry["published_utc"] if entry else None,
                "source_paper_updated_utc": entry["updated_utc"] if entry else None,
                "source_paper_abs_url": entry["abs_url"] if entry else None,
                "source_paper_versioned_abs_url": entry["versioned_abs_url"] if entry else None,
                "checkpoint_metadata": checkpoints,
                "note": basis_note,
                "blocker": spec.get("blocker") if cutoff_used is None else None,
            }
        )

    dataset_ids = [str(e.get("id")) for e in source_config.get("datasets", [])]
    dataset_out: list[dict[str, Any]] = []
    for entry in source_config.get("datasets", []):
        path = Path(entry.get("path", ""))
        if not path.is_absolute():
            path = REPO_ROOT / path
        dataset_out.append(inspect_dataset(path, entry))
    if not dataset_out:
        raise SystemExit("No training/dev dataset sources configured")

    model_cutoffs = [m["cutoff_used_utc"] for m in models_out if m.get("cutoff_used_utc")]
    max_model_cutoff = max(model_cutoffs, key=parse_utc_timestamp) if model_cutoffs else None
    dataset_latest = max(
        (d["latest_published_utc"] for d in dataset_out), key=parse_utc_timestamp
    )
    cutoff_base = max(
        [x for x in (max_model_cutoff, dataset_latest) if x], key=parse_utc_timestamp
    )
    computed = compute_cutoff(cutoff_base, safety_margin_hours=safety_margin_hours)
    pending_models = [
        {"id": m["id"], "label": m["label"], "blocker": m.get("blocker")}
        for m in models_out
        if m.get("cutoff_used_utc") is None
    ]
    all_models_documented = not pending_models
    payload = {
        "task": "M1-009",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_config_path": str(config_path.relative_to(REPO_ROOT)).replace("\\", "/")
        if config_path.is_relative_to(REPO_ROOT)
        else str(config_path),
        "source_config_sha256": _sha256_file(config_path),
        "arxiv_metadata_request": arxiv_info,
        "models": models_out,
        "training_datasets": dataset_out,
        "dataset_ids": dataset_ids,
        "max_documented_model_cutoff_utc": max_model_cutoff,
        "max_training_dataset_published_utc": dataset_latest,
        "cutoff_base_utc": cutoff_base,
        "safety_margin_hours": safety_margin_hours,
        "safety_margin_rationale": source_config.get("safety_margin_rationale", ""),
        **computed,
        "pending_model_cutoffs": pending_models,
        "all_evaluated_model_cutoffs_recorded": all_models_documented,
        "valid_for_all_evaluated_models": all_models_documented,
        "caveat": (
            "Model paper first-submission dates are conservative upper-bound proxies, not "
            "explicitly stated pretraining cutoffs. Closed-model/closed-corpus contamination "
            "cannot be fully excluded from local overlap checks. The local Ollama LLM cutoff "
            "is PENDING-EXTERNAL until its model tag/card is selected (Q-07)."
        ),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"wrote {out_path}")
    print(
        f"models={len(models_out)} documented={sum(1 for m in models_out if m['cutoff_used_utc'])} "
        f"pending={len(pending_models)} paper_ids={paper_ids}"
    )
    print(f"max_model_cutoff={max_model_cutoff} max_training_dataset={dataset_latest}")
    print(
        f"safety_margin_hours={safety_margin_hours} cutoff_base={cutoff_base} "
        f"cutoff_timestamp={computed['cutoff_timestamp_utc']} cutoff_date={computed['cutoff_date']}"
    )
    for model in models_out:
        print(
            f"model={model['id']} status={model['cutoff_status']} "
            f"cutoff={model['cutoff_used_utc']} source={model['cutoff_source_url']}"
        )
    for dataset in dataset_out:
        print(
            f"dataset={dataset['id']} rows={dataset['row_count']} "
            f"latest={dataset['latest_published_utc']} arxiv_id={dataset['latest_record_arxiv_id']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
