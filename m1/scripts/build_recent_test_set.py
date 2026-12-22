"""Build the M1-009 contamination-controlled recent-paper test set.

Inputs (read-only):
    * ``results/M1-009/model_cutoffs.json`` (cutoff timestamp/date + sources)
    * ``results/M1-009/arxiv_candidates.json`` (pinned candidate metadata)
    * ``m1/data/corpus_manifest.csv`` + ``m1/data/shortlist_final.csv``
      (available training/development identity records)
    * local ignored PDFs ``data/corpus_pdfs/`` + ``data/shortlist_pdfs/``
      (available training/development full texts for 8-gram checks)

Outputs:
    * ``m1/data/recent_test_set.csv`` (tracked deliverable; PDFs stay ignored)
    * ``results/M1-009/{screening_log,licence_checks,pdf_checks,
      contamination_check,summary}.json``

Policy:
    * Strictly after both the cutoff timestamp and date (+ explicit margin).
    * Allowed primary categories: cs.AI, cs.CL, cs.IR, cs.LG.
    * Per-paper licence status must be ``OK`` (CC BY 4.0, CC BY-SA 4.0 or
      CC0 1.0); restricted/unknown candidates are rejected without downloading
      their PDF.
    * Exact paper-ID, normalized-title or DOI collision with available
      training/dev records is prohibited.  Any exact normalized 8-gram overlap
      with available training/dev full texts is also prohibited.
    * PDFs are downloaded only for OK-licensed candidates and only into the
      ignored ``data/recent_pdfs/`` directory; never committed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:  # PyMuPDF >= 1.24 exposes both names; prefer the non-deprecated one
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz

from csmc07.data.recent import (
    ALLOWED_CATEGORIES,
    CORE_RELEVANCE_GROUPS,
    DEFAULT_SAFETY_MARGIN_HOURS,
    MIN_ABSTRACT_CHARS,
    MIN_RECENT_TEST_PAPERS,
    MIN_TEXT_CHARS,
    REPO_ROOT,
    TARGET_RECENT_TEST_PAPERS,
    RecentTestSetError,
    build_identity_index,
    canonical_text_sha256,
    canonical_text_size,
    classify_licence_url,
    dedupe_candidate_records,
    duplicate_report,
    eight_gram_overlap_sets,
    eight_grams,
    filter_ok_licensed,
    format_utc_z,
    identity_conflicts,
    is_after_cutoff,
    is_relevant_screening,
    looks_english,
    normalize_arxiv_id,
    normalize_doi,
    normalize_title,
    normalize_tokens,
    parse_abs_metadata,
    parse_bool,
    parse_utc_timestamp,
    screen_relevance,
    serialize_recent_rows,
    substantive_eight_grams,
    summarize_recent_rows,
    validate_recent_rows,
)

DEFAULT_CUTOFFS = REPO_ROOT / "results" / "M1-009" / "model_cutoffs.json"
DEFAULT_CANDIDATES = REPO_ROOT / "results" / "M1-009" / "arxiv_candidates.json"
DEFAULT_OUT_CSV = REPO_ROOT / "m1" / "data" / "recent_test_set.csv"
DEFAULT_RESULTS_DIR = REPO_ROOT / "results" / "M1-009"
DEFAULT_PDF_DIR = REPO_ROOT / "data" / "recent_pdfs"
DEFAULT_CACHE_DIR = REPO_ROOT / "data" / "recent_cache"
DEFAULT_REFERENCE_CSVS = [
    REPO_ROOT / "m1" / "data" / "corpus_manifest.csv",
    REPO_ROOT / "m1" / "data" / "shortlist_final.csv",
]
DEFAULT_REFERENCE_PDF_DIRS = [
    REPO_ROOT / "data" / "corpus_pdfs",
    REPO_ROOT / "data" / "shortlist_pdfs",
]
USER_AGENT = "csmc07-m1-009-build/1.0 (mailto:csm-c07@example.edu)"
MAX_DOWNLOAD_BYTES = 150 * 1024 * 1024

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SPACE_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_THIS_URL_RE = re.compile(r"this https? url", re.IGNORECASE)
_LATEX_CMD_RE = re.compile(r"\\([a-z]+)")
ABS_ABSTRACT_MIN_JACCARD = 0.95
_BOILERPLATE_STOPWORDS = (
    " the ",
    " of ",
    " and ",
    " in ",
    " to ",
    " for ",
    " is ",
    " that ",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def canonical_abstract(text: str) -> str:
    norm = unicodedata.normalize("NFKC", str(text or "")).lower()
    return _SPACE_RE.sub(" ", norm).strip()


def normalized_abstract_for_similarity(text: str) -> str:
    """Normalize arXiv abs-page URL/math formatting for abstract verification."""
    norm = canonical_abstract(text)
    norm = _URL_RE.sub(" ", norm)
    norm = _THIS_URL_RE.sub(" ", norm)
    norm = _LATEX_CMD_RE.sub(r"\1", norm)
    return norm


def abstract_token_jaccard(a: str, b: str) -> float:
    left = set(normalize_tokens(normalized_abstract_for_similarity(a)))
    right = set(normalize_tokens(normalized_abstract_for_similarity(b)))
    if not left and not right:
        return 1.0
    return len(left & right) / max(1, len(left | right))


def english_metrics(text: str) -> dict[str, Any]:
    sample = f" {(text or '')[:8000].lower()} "
    hits = sum(sample.count(word) for word in _BOILERPLATE_STOPWORDS)
    latin = sum(ch.isascii() and ch.isalpha() for ch in sample)
    letters = sum(ch.isalpha() for ch in sample) or 1
    latin_ratio = latin / letters
    return {
        "stopword_hits": hits,
        "latin_letter_ratio": round(latin_ratio, 6),
        "english": hits >= 20 and latin_ratio >= 0.6,
    }


def title_token_recall(title: str, text: str) -> float:
    title_tokens = normalize_tokens(title)
    if not title_tokens:
        return 0.0
    body_tokens = set(normalize_tokens(text))
    return round(sum(1 for token in title_tokens if token in body_tokens) / len(title_tokens), 6)


def extract_pdf_info(path: Path) -> dict[str, Any]:
    raw_head = path.read_bytes()[:5] if path.exists() else b""
    info: dict[str, Any] = {
        "local_path": _relpath(path),
        "magic_ok": raw_head.startswith(b"%PDF-"),
        "sha256": sha256_file(path) if path.exists() else "",
        "bytes": path.stat().st_size if path.exists() else 0,
        "n_pages": 0,
        "text_chars": 0,
        "extract_error": None,
        "text": "",
        "first_pages_text": "",
    }
    if not path.exists():
        info["extract_error"] = "file not found"
        return info
    try:
        doc = fitz.open(path)
        try:
            page_texts = [page.get_text("text") or "" for page in doc]
            info["n_pages"] = len(page_texts)
            info["text"] = "\n".join(page_texts)
            info["first_pages_text"] = "\n".join(page_texts[:3])
        finally:
            doc.close()
        info["text_chars"] = len(info["text"])
    except Exception as exc:  # noqa: BLE001 - record extraction failure in evidence
        info["extract_error"] = f"{type(exc).__name__}: {exc}"
    return info


def _relpath(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


class CachedPoliteFetcher:
    """Polite HTTP fetcher with retries, minimum spacing and local cache."""

    def __init__(
        self,
        cache_dir: Path,
        *,
        sleep_s: float = 3.0,
        timeout: int = 120,
        retries: int = 4,
        use_cache: bool = True,
    ) -> None:
        self.cache_dir = cache_dir
        self.sleep_s = max(float(sleep_s), 0.0)
        self.timeout = int(timeout)
        self.retries = int(retries)
        self.use_cache = bool(use_cache)
        self._last_network_at: float | None = None
        self.network_requests = 0
        self.cache_hits = 0

    def _wait(self) -> None:
        if self._last_network_at is not None and self.sleep_s > 0:
            remaining = self.sleep_s - (time.monotonic() - self._last_network_at)
            if remaining > 0:
                time.sleep(remaining)

    def _network_get(self, url: str) -> dict[str, Any]:
        error: str | None = None
        status: int | None = None
        for attempt in range(self.retries):
            self._wait()
            try:
                request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = response.read(MAX_DOWNLOAD_BYTES + 1)
                    status = int(getattr(response, "status", 200))
                    self._last_network_at = time.monotonic()
                    self.network_requests += 1
                    if len(data) > MAX_DOWNLOAD_BYTES:
                        return {
                            "data": None,
                            "error": f"response exceeds {MAX_DOWNLOAD_BYTES} bytes",
                            "http_status": status,
                            "fetched_utc": format_utc_z(datetime.now(timezone.utc)),
                            "cached": False,
                        }
                    return {
                        "data": data,
                        "error": None,
                        "http_status": status,
                        "fetched_utc": format_utc_z(datetime.now(timezone.utc)),
                        "cached": False,
                    }
            except urllib.error.HTTPError as exc:
                status = int(exc.code)
                self._last_network_at = time.monotonic()
                self.network_requests += 1
                error = f"HTTPError {exc.code}: {exc.reason}"
                if 400 <= status < 500 and status not in {408, 429}:
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                self._last_network_at = time.monotonic()
                self.network_requests += 1
                error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < self.retries:
                time.sleep(4 * (attempt + 1))
        return {
            "data": None,
            "error": error,
            "http_status": status,
            "fetched_utc": format_utc_z(datetime.now(timezone.utc)),
            "cached": False,
        }

    def get_html_cached(self, url: str, cache_key: str) -> dict[str, Any]:
        cache_path = self.cache_dir / cache_key
        meta_path = cache_path.with_suffix(cache_path.suffix + ".meta.json")
        if self.use_cache and cache_path.exists():
            data = cache_path.read_bytes()
            meta: dict[str, Any] = {}
            if meta_path.exists():
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    meta = {}
            self.cache_hits += 1
            return {
                "data": data,
                "error": None,
                "http_status": int(meta.get("http_status", 200)),
                "fetched_utc": str(meta.get("fetched_utc", "")),
                "cached": True,
            }
        result = self._network_get(url)
        if result["data"] is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(cache_path.suffix + ".tmp")
            tmp.write_bytes(result["data"])
            tmp.replace(cache_path)
            meta_path.write_text(
                json.dumps(
                    {
                        "url": url,
                        "http_status": result["http_status"],
                        "fetched_utc": result["fetched_utc"],
                        "bytes": len(result["data"]),
                        "sha256": sha256_bytes(result["data"]),
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        return result

    def get_pdf_cached(
        self, url: str, *, target_path: Path, meta_key: str
    ) -> dict[str, Any]:
        meta_path = self.cache_dir / "pdf" / f"{meta_key}.json"
        if self.use_cache and target_path.exists():
            data = target_path.read_bytes()
            meta = {}
            if meta_path.exists():
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    meta = {}
            if data.startswith(b"%PDF-") and (
                not meta.get("sha256") or meta.get("sha256") == sha256_bytes(data)
            ):
                self.cache_hits += 1
                return {
                    "data": data,
                    "error": None,
                    "http_status": int(meta.get("http_status", 200)),
                    "fetched_utc": str(meta.get("fetched_utc", "")),
                    "cached": True,
                }
        result = self._network_get(url)
        if result["data"] is not None and result["data"].startswith(b"%PDF-"):
            target_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = target_path.with_suffix(target_path.suffix + ".tmp")
            tmp.write_bytes(result["data"])
            tmp.replace(target_path)
            meta_path.parent.mkdir(parents=True, exist_ok=True)
            meta_path.write_text(
                json.dumps(
                    {
                        "url": url,
                        "http_status": result["http_status"],
                        "fetched_utc": result["fetched_utc"],
                        "bytes": len(result["data"]),
                        "sha256": sha256_bytes(result["data"]),
                        "target_path": _relpath(target_path),
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        return result


def build_reference_data(
    reference_csvs: list[Path], reference_pdf_dirs: list[Path]
) -> dict[str, Any]:
    identity_rows: list[dict[str, str]] = []
    identity_sources: list[dict[str, Any]] = []
    for path in reference_csvs:
        rows = read_csv_rows(path)
        identity_rows.extend(rows)
        identity_sources.append(
            {
                "path": _relpath(path),
                "sha256": canonical_text_sha256(path),
                "rows": len(rows),
                "unique_arxiv_ids": len(
                    {normalize_arxiv_id(row.get("arxiv_id", "")) for row in rows if row.get("arxiv_id")}
                ),
            }
        )
    index = build_identity_index(identity_rows)
    ref_ids = sorted(
        {
            normalize_arxiv_id(row.get("arxiv_id", ""))
            for row in identity_rows
            if normalize_arxiv_id(row.get("arxiv_id", ""))
        }
    )
    pdf_records: list[dict[str, Any]] = []
    missing_pdfs: list[str] = []
    ref_ngrams: dict[str, set[str]] = {}
    ref_raw_ngrams: dict[str, set[str]] = {}
    union: set[str] = set()
    raw_union: set[str] = set()
    for arxiv_id in ref_ids:
        chosen: Path | None = None
        for pdf_dir in reference_pdf_dirs:
            candidate = pdf_dir / f"{arxiv_id}.pdf"
            if candidate.exists():
                chosen = candidate
                break
        if chosen is None:
            missing_pdfs.append(arxiv_id)
            continue
        info = extract_pdf_info(chosen)
        raw_ngrams = eight_grams(info["text"])
        ngrams = substantive_eight_grams(info["text"])
        ref_raw_ngrams[arxiv_id] = raw_ngrams
        ref_ngrams[arxiv_id] = ngrams
        union |= ngrams
        raw_union |= raw_ngrams
        pdf_records.append(
            {
                "arxiv_id": arxiv_id,
                "local_path": _relpath(chosen),
                "sha256": info["sha256"],
                "bytes": info["bytes"],
                "magic_ok": info["magic_ok"],
                "n_pages": info["n_pages"],
                "text_chars": info["text_chars"],
                "ngram_count": len(ngrams),
                "raw_ngram_count": len(raw_ngrams),
                "extract_error": info["extract_error"],
            }
        )
    if missing_pdfs:
        raise SystemExit(
            "Missing local PDFs for available training/dev reference ids "
            f"({len(missing_pdfs)}): {missing_pdfs[:20]}"
        )
    return {
        "identity_sources": identity_sources,
        "identity_row_count": len(identity_rows),
        "identity_unique_arxiv_ids": len(ref_ids),
        "identity_index_sizes": {k: len(v) for k, v in index.items()},
        "identity_index": index,
        "reference_pdf_records": pdf_records,
        "reference_pdf_count": len(pdf_records),
        "reference_ngram_union_size": len(union),
        "reference_raw_ngram_union_size": len(raw_union),
        "reference_ngrams": ref_ngrams,
        "reference_ngram_union": union,
        "reference_raw_ngrams": ref_raw_ngrams,
        "reference_raw_ngram_union": raw_union,
    }


def _overlap_stats(
    candidate_ngrams: set[str], union: set[str], per_paper: dict[str, set[str]]
) -> dict[str, Any]:
    intersection = candidate_ngrams & union
    if not intersection:
        return {
            "overlap_count": 0,
            "overlap_arxiv_ids": [],
            "overlap_sha256": "",
            "per_paper_overlap_counts": {},
        }
    per_counts: dict[str, int] = {}
    for ref_id, ref_ngrams in per_paper.items():
        count = len(candidate_ngrams & ref_ngrams)
        if count:
            per_counts[ref_id] = count
    return {
        "overlap_count": len(intersection),
        "overlap_arxiv_ids": sorted(per_counts),
        "overlap_sha256": hashlib.sha256(
            "\n".join(sorted(intersection)).encode("utf-8")
        ).hexdigest(),
        "per_paper_overlap_counts": dict(sorted(per_counts.items())),
    }


def reference_8gram_check(
    candidate_id: str,
    candidate_ngrams: set[str],
    raw_candidate_ngrams: set[str],
    reference: dict[str, Any],
) -> dict[str, Any]:
    substantive = _overlap_stats(
        candidate_ngrams,
        reference["reference_ngram_union"],
        reference["reference_ngrams"],
    )
    raw = _overlap_stats(
        raw_candidate_ngrams,
        reference["reference_raw_ngram_union"],
        reference["reference_raw_ngrams"],
    )
    return {
        "candidate_substantive_ngram_count": len(candidate_ngrams),
        "candidate_raw_ngram_count": len(raw_candidate_ngrams),
        "reference_8gram_overlap_count": substantive["overlap_count"],
        "reference_overlap_arxiv_ids": substantive["overlap_arxiv_ids"],
        "reference_overlap_sha256": substantive["overlap_sha256"],
        "reference_per_paper_overlap_counts": substantive["per_paper_overlap_counts"],
        "raw_reference_8gram_overlap_count": raw["overlap_count"],
        "raw_reference_overlap_arxiv_ids": raw["overlap_arxiv_ids"],
        "raw_reference_overlap_sha256": raw["overlap_sha256"],
        "raw_reference_per_paper_overlap_counts": raw["per_paper_overlap_counts"],
    }


def rank_candidate(record: dict[str, Any], relevance: dict[str, Any]) -> tuple[Any, ...]:
    return (
        -int(relevance.get("relevance_score", 0)),
        -int(relevance.get("core_group_count", 0)),
        str(record.get("published", "")),
        str(record.get("arxiv_id", "")),
    )


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cutoffs", default=str(DEFAULT_CUTOFFS))
    parser.add_argument("--candidates", default=str(DEFAULT_CANDIDATES))
    parser.add_argument("--out-csv", default=str(DEFAULT_OUT_CSV))
    parser.add_argument("--results-dir", default=str(DEFAULT_RESULTS_DIR))
    parser.add_argument("--pdf-dir", default=str(DEFAULT_PDF_DIR))
    parser.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR))
    parser.add_argument("--max-accepted", type=int, default=TARGET_RECENT_TEST_PAPERS)
    parser.add_argument("--min-papers", type=int, default=MIN_RECENT_TEST_PAPERS)
    parser.add_argument("--sleep", type=float, default=3.0)
    parser.add_argument("--no-cache", action="store_true")
    args = parser.parse_args()

    cutoffs_path = Path(args.cutoffs)
    candidates_path = Path(args.candidates)
    results_dir = Path(args.results_dir)
    pdf_dir = Path(args.pdf_dir)
    cache_dir = Path(args.cache_dir)
    out_csv = Path(args.out_csv)

    cutoffs = json.loads(cutoffs_path.read_text(encoding="utf-8"))
    candidates_payload = json.loads(candidates_path.read_text(encoding="utf-8"))
    cutoff_timestamp = str(cutoffs["cutoff_timestamp_utc"])
    cutoff_date = str(cutoffs["cutoff_date"])
    safety_margin_hours = int(cutoffs.get("safety_margin_hours", DEFAULT_SAFETY_MARGIN_HOURS))
    generated_utc = datetime.now(timezone.utc).isoformat()

    print(
        f"[cutoff] timestamp={cutoff_timestamp} date={cutoff_date} "
        f"margin_hours={safety_margin_hours} "
        f"valid_for_all_evaluated_models={cutoffs.get('valid_for_all_evaluated_models')}"
    )

    reference = build_reference_data(DEFAULT_REFERENCE_CSVS, DEFAULT_REFERENCE_PDF_DIRS)
    print(
        f"[reference] rows={reference['identity_row_count']} "
        f"unique_ids={reference['identity_unique_arxiv_ids']} "
        f"pdfs={reference['reference_pdf_count']} "
        f"ngram_union={reference['reference_ngram_union_size']}"
    )

    records = list(candidates_payload.get("records", []))
    if not records:
        raise SystemExit(f"No candidate records in {candidates_path}")

    prefilter: list[dict[str, Any]] = []
    prefilter_counts = Counter()
    rejected_prefilter: list[dict[str, Any]] = []
    for record in records:
        arxiv_id = normalize_arxiv_id(record.get("arxiv_id", record.get("paper_id", "")))
        title = str(record.get("title", ""))
        abstract = str(record.get("abstract", ""))
        published = str(record.get("published", ""))
        category = str(record.get("primary_category", ""))
        relevance = screen_relevance(title, abstract)
        reason: str | None = None
        if not arxiv_id:
            reason = "missing_arxiv_id"
        else:
            try:
                after = is_after_cutoff(
                    published,
                    cutoff_timestamp_utc=cutoff_timestamp,
                    cutoff_date=cutoff_date,
                )
            except ValueError:
                after = False
            if not after:
                reason = "not_after_cutoff"
            elif category not in ALLOWED_CATEGORIES:
                reason = "category_not_allowed"
            elif len(abstract.strip()) < MIN_ABSTRACT_CHARS:
                reason = "abstract_too_short"
            elif not is_relevant_screening(relevance["matched_groups"]):
                reason = "relevance_screening_failed"
            else:
                conflicts = identity_conflicts(record, reference["identity_index"])
                if conflicts:
                    reason = "reference_identity_conflict"
                    prefilter_counts["reference_identity_conflict"] += 1
                    rejected_prefilter.append(
                        {
                            "arxiv_id": arxiv_id,
                            "title": title,
                            "reason": reason,
                            "identity_conflicts": conflicts,
                        }
                    )
                    continue
        if reason is not None:
            prefilter_counts[reason] += 1
            rejected_prefilter.append(
                {"arxiv_id": arxiv_id, "title": title, "reason": reason}
            )
            continue
        prefilter.append(
            {
                "record": record,
                "arxiv_id": arxiv_id,
                "relevance": relevance,
                "published": published,
                "category": category,
            }
        )
        prefilter_counts["passed_prefilter"] += 1

    prefilter.sort(key=lambda item: rank_candidate(item["record"], item["relevance"]))
    print(
        f"[prefilter] total={len(records)} passed={len(prefilter)} "
        f"reasons={dict(sorted(prefilter_counts.items()))}"
    )

    fetcher = CachedPoliteFetcher(
        cache_dir, sleep_s=args.sleep, use_cache=not args.no_cache
    )
    licence_checks: list[dict[str, Any]] = []
    pdf_checks: list[dict[str, Any]] = []
    contamination_candidates: list[dict[str, Any]] = []
    screening_entries: list[dict[str, Any]] = []
    accepted_rows: list[dict[str, Any]] = []
    accepted_ngrams: dict[str, set[str]] = {}
    accepted_texts: dict[str, str] = {}
    accepted_titles: dict[str, str] = {}
    accepted_dois: dict[str, str] = {}
    rejected_reasons = Counter()
    checked_count = 0

    for item in prefilter:
        if len(accepted_rows) >= args.max_accepted:
            break
        record = item["record"]
        arxiv_id = item["arxiv_id"]
        versioned_id = str(record.get("versioned_id") or arxiv_id).strip()
        title = str(record.get("title", ""))
        abstract = str(record.get("abstract", ""))
        published = item["published"]
        category = item["category"]
        relevance = item["relevance"]
        checked_count += 1
        checked_order = checked_count
        abs_request_url = f"https://arxiv.org/abs/{versioned_id}"
        entry: dict[str, Any] = {
            "checked_order": checked_order,
            "arxiv_id": arxiv_id,
            "versioned_id": versioned_id,
            "title": title,
            "submitted_date": published,
            "primary_category": category,
            "relevance_score": relevance["relevance_score"],
            "matched_groups": relevance["matched_groups"],
            "matched_keywords": relevance["matched_keywords"],
            "accepted": False,
            "rejection_reason": None,
        }

        # Duplicate check against already accepted rows (different base IDs).
        title_key = normalize_title(title)
        if title_key and title_key in accepted_titles:
            entry["rejection_reason"] = "duplicate_title_in_test_set"
            rejected_reasons[entry["rejection_reason"]] += 1
            screening_entries.append(entry)
            print(f"[{checked_order}] {arxiv_id} REJECT duplicate_title_in_test_set")
            continue
        api_doi = normalize_doi(record.get("doi", ""))
        if api_doi and api_doi in accepted_dois:
            entry["rejection_reason"] = "duplicate_doi_in_test_set"
            rejected_reasons[entry["rejection_reason"]] += 1
            screening_entries.append(entry)
            print(f"[{checked_order}] {arxiv_id} REJECT duplicate_doi_in_test_set")
            continue

        # 1) arXiv abs page metadata + licence evidence.
        abs_response = fetcher.get_html_cached(
            abs_request_url, f"abs/{versioned_id}.html"
        )
        abs_html = abs_response["data"].decode("utf-8", "replace") if abs_response["data"] else ""
        parsed = parse_abs_metadata(abs_html) if abs_html else {
            "title": None,
            "abstract": None,
            "licence_url": None,
            "licence_text": None,
        }
        licence_found, licence_status = (
            classify_licence_url(parsed.get("licence_url"), parsed.get("licence_text") or "")
            if parsed.get("licence_url")
            else classify_licence_url(None)
        )
        parsed_title = str(parsed.get("title") or "")
        parsed_abstract = str(parsed.get("abstract") or "")
        title_matches = bool(parsed_title) and normalize_title(parsed_title) == normalize_title(title)
        abstract_exact = bool(parsed_abstract) and (
            canonical_abstract(parsed_abstract) == canonical_abstract(abstract)
        )
        abstract_jaccard = (
            abstract_token_jaccard(parsed_abstract, abstract) if parsed_abstract else 0.0
        )
        abstract_matches = bool(parsed_abstract) and (
            abstract_exact or abstract_jaccard >= ABS_ABSTRACT_MIN_JACCARD
        )
        if abstract_exact:
            abstract_match_method = "exact_canonical"
        elif abstract_matches:
            abstract_match_method = f"normalized_token_jaccard>={ABS_ABSTRACT_MIN_JACCARD}"
        else:
            abstract_match_method = "mismatch"
        licence_record = {
            "checked_order": checked_order,
            "arxiv_id": arxiv_id,
            "versioned_id": versioned_id,
            "evidence_url": f"https://arxiv.org/abs/{arxiv_id}",
            "request_url": abs_request_url,
            "http_status": abs_response.get("http_status"),
            "error": abs_response.get("error"),
            "fetched_utc": abs_response.get("fetched_utc"),
            "cached": bool(abs_response.get("cached")),
            "response_bytes": len(abs_response["data"]) if abs_response.get("data") else 0,
            "response_sha256": sha256_bytes(abs_response["data"]) if abs_response.get("data") else "",
            "parsed_title": parsed_title,
            "parsed_abstract_chars": len(parsed_abstract),
            "title_matches_snapshot": title_matches,
            "abstract_exact_match": abstract_exact,
            "abstract_similarity_jaccard": round(abstract_jaccard, 6),
            "abstract_matches_snapshot": abstract_matches,
            "abstract_match_method": abstract_match_method,
            "licence_url": parsed.get("licence_url"),
            "licence_text": parsed.get("licence_text"),
            "licence_found": licence_found,
            "licence_status": licence_status,
        }
        licence_checks.append(licence_record)
        entry.update(
            {
                "licence_found": licence_found,
                "licence_status": licence_status,
                "licence_url": parsed.get("licence_url"),
                "abs_title_matches": title_matches,
                "abs_abstract_exact_match": abstract_exact,
                "abs_abstract_similarity_jaccard": round(abstract_jaccard, 6),
                "abs_abstract_matches": abstract_matches,
                "abs_abstract_match_method": abstract_match_method,
                "abs_response_cached": bool(abs_response.get("cached")),
            }
        )

        if abs_response["data"] is None:
            entry["rejection_reason"] = "abs_fetch_failed"
        elif not parsed_title or not parsed_abstract:
            entry["rejection_reason"] = "abs_metadata_missing"
        elif not title_matches:
            entry["rejection_reason"] = "abs_title_mismatch"
        elif not abstract_matches:
            entry["rejection_reason"] = "abs_abstract_mismatch"
        elif licence_status != "OK" or licence_found not in {
            "CC BY 4.0",
            "CC BY-SA 4.0",
            "CC0 1.0",
        }:
            entry["rejection_reason"] = (
                "licence_restricted" if licence_status == "RESTRICTED" else "licence_not_ok"
            )
        if entry["rejection_reason"]:
            rejected_reasons[entry["rejection_reason"]] += 1
            screening_entries.append(entry)
            print(
                f"[{checked_order}] {arxiv_id} REJECT {entry['rejection_reason']} "
                f"(licence={licence_found}/{licence_status}, title_match={title_matches}, "
                f"abs_match={abstract_matches} jaccard={abstract_jaccard:.4f})"
            )
            continue

        # 2) Download PDF only for OK-licensed candidates into ignored data/recent_pdfs/.
        local_pdf_path = pdf_dir / f"{arxiv_id}.pdf"
        pdf_url = f"https://arxiv.org/pdf/{versioned_id}"
        pdf_response = fetcher.get_pdf_cached(
            pdf_url, target_path=local_pdf_path, meta_key=versioned_id
        )
        pdf_check: dict[str, Any] = {
            "checked_order": checked_order,
            "arxiv_id": arxiv_id,
            "versioned_id": versioned_id,
            "pdf_url": pdf_url,
            "http_status": pdf_response.get("http_status"),
            "error": pdf_response.get("error"),
            "fetched_utc": pdf_response.get("fetched_utc"),
            "cached": bool(pdf_response.get("cached")),
            "response_bytes": len(pdf_response["data"]) if pdf_response.get("data") else 0,
            "magic_ok": False,
            "pdf_sha256": "",
            "local_path": _relpath(local_pdf_path),
            "n_pages": 0,
            "text_chars": 0,
            "english": False,
            "english_metrics": {},
            "pdf_title_token_recall": 0.0,
            "extract_error": None,
        }
        if pdf_response["data"] is None:
            pdf_check["error"] = pdf_response.get("error") or "pdf fetch failed"
            pdf_checks.append(pdf_check)
            entry["rejection_reason"] = "pdf_fetch_failed"
            rejected_reasons[entry["rejection_reason"]] += 1
            screening_entries.append(entry)
            print(f"[{checked_order}] {arxiv_id} REJECT pdf_fetch_failed: {pdf_check['error']}")
            continue
        if not local_pdf_path.exists():
            pdf_check["error"] = "cached pdf file missing after fetch"
            pdf_checks.append(pdf_check)
            entry["rejection_reason"] = "pdf_missing_after_fetch"
            rejected_reasons[entry["rejection_reason"]] += 1
            screening_entries.append(entry)
            print(f"[{checked_order}] {arxiv_id} REJECT pdf_missing_after_fetch")
            continue
        info = extract_pdf_info(local_pdf_path)
        english_info = english_metrics(info["text"])
        pdf_title_recall = title_token_recall(title, info["first_pages_text"])
        sha = sha256_file(local_pdf_path)
        pdf_check.update(
            {
                "magic_ok": info["magic_ok"],
                "pdf_sha256": sha,
                "bytes": local_pdf_path.stat().st_size,
                "n_pages": info["n_pages"],
                "text_chars": info["text_chars"],
                "english": english_info["english"],
                "english_metrics": english_info,
                "pdf_title_token_recall": pdf_title_recall,
                "extract_error": info["extract_error"],
            }
        )
        entry.update(
            {
                "pdf_sha256": sha,
                "pdf_n_pages": info["n_pages"],
                "text_chars": info["text_chars"],
                "english": english_info["english"],
                "pdf_title_token_recall": pdf_title_recall,
            }
        )

        # 3) Full-text contamination / English / metadata checks.
        raw_candidate_ngrams = eight_grams(info["text"])
        candidate_ngrams = substantive_eight_grams(info["text"])
        ref_overlap = reference_8gram_check(
            arxiv_id, candidate_ngrams, raw_candidate_ngrams, reference
        )
        identity_check = identity_conflicts(record, reference["identity_index"])
        contamination_entry = {
            "checked_order": checked_order,
            "arxiv_id": arxiv_id,
            "versioned_id": versioned_id,
            "identity_conflicts": identity_check,
            "pdf_sha256": sha,
            "n_pages": info["n_pages"],
            "text_chars": info["text_chars"],
            **ref_overlap,
        }
        contamination_candidates.append(contamination_entry)
        entry.update(
            {
                "identity_conflicts": identity_check,
                "reference_8gram_overlap_count": ref_overlap["reference_8gram_overlap_count"],
                "reference_overlap_arxiv_ids": ref_overlap["reference_overlap_arxiv_ids"],
                "raw_reference_8gram_overlap_count": ref_overlap["raw_reference_8gram_overlap_count"],
                "raw_reference_overlap_arxiv_ids": ref_overlap["raw_reference_overlap_arxiv_ids"],
            }
        )

        if info["extract_error"]:
            entry["rejection_reason"] = "pdf_extract_error"
        elif not info["magic_ok"]:
            entry["rejection_reason"] = "pdf_magic_invalid"
        elif info["n_pages"] <= 0:
            entry["rejection_reason"] = "pdf_no_pages"
        elif info["text_chars"] <= MIN_TEXT_CHARS:
            entry["rejection_reason"] = "pdf_text_layer_too_short"
        elif not english_info["english"]:
            entry["rejection_reason"] = "english_heuristic_failed"
        elif pdf_title_recall < 0.5:
            entry["rejection_reason"] = "pdf_title_mismatch"
        elif identity_check:
            entry["rejection_reason"] = "reference_identity_conflict"
        elif ref_overlap["reference_8gram_overlap_count"] > 0:
            entry["rejection_reason"] = "reference_8gram_overlap"

        pdf_checks.append(pdf_check)
        if entry["rejection_reason"]:
            rejected_reasons[entry["rejection_reason"]] += 1
            screening_entries.append(entry)
            print(
                f"[{checked_order}] {arxiv_id} REJECT {entry['rejection_reason']} "
                f"(licence={licence_found}, pages={info['n_pages']}, chars={info['text_chars']}, "
                f"recall={pdf_title_recall}, "
                f"ref8_substantive={ref_overlap['reference_8gram_overlap_count']}, "
                f"ref8_raw={ref_overlap['raw_reference_8gram_overlap_count']})"
            )
            continue

        # 4) Accept row.
        doi = api_doi if api_doi else f"10.48550/arXiv.{arxiv_id}"
        doi_source = "arxiv_api" if api_doi else "arxiv_issued"
        selection_rank = len(accepted_rows) + 1
        row = {
            "arxiv_id": arxiv_id,
            "doi": doi,
            "title": title,
            "submitted_date": published,
            "category": category,
            "licence_status": licence_status,
            "pdf_sha256": sha,
            "has_abstract": "true",
            "n_pages": str(info["n_pages"]),
            "versioned_id": versioned_id,
            "licence_found": licence_found,
            "licence_evidence_url": f"https://arxiv.org/abs/{arxiv_id}",
            "source_url": abs_request_url,
            "pdf_url": pdf_url,
            "pdf_local_path": _relpath(local_pdf_path),
            "text_chars": str(info["text_chars"]),
            "abstract_chars": str(len(parsed_abstract)),
            "relevance_score": str(relevance["relevance_score"]),
            "matched_groups": "; ".join(relevance["matched_groups"]),
            "matched_keywords": "; ".join(relevance["matched_keywords"]),
            "doi_source": doi_source,
            "split": "test",
            "selection_rank": str(selection_rank),
        }
        accepted_rows.append(row)
        accepted_ngrams[arxiv_id] = candidate_ngrams
        accepted_texts[arxiv_id] = info["text"]
        accepted_titles[title_key] = arxiv_id
        accepted_dois[normalize_doi(doi)] = arxiv_id
        entry["accepted"] = True
        entry["selection_rank"] = selection_rank
        screening_entries.append(entry)
        print(
            f"[{checked_order}] {arxiv_id} ACCEPT #{selection_rank} "
            f"licence={licence_found} pages={info['n_pages']} chars={info['text_chars']} "
            f"relevance={relevance['relevance_score']} ref8=0"
        )

    # Pairwise 8-gram overlap within the accepted test set (documented, not a
    # training/dev leakage signal; duplicate IDs/titles/DOIs are rejected).
    accepted_ids = [row["arxiv_id"] for row in accepted_rows]
    pairwise_overlaps: list[dict[str, Any]] = []
    for i, left in enumerate(accepted_ids):
        for right in accepted_ids[i + 1 :]:
            overlap = eight_gram_overlap_sets(
                accepted_ngrams[left], accepted_ngrams[right]
            )
            if overlap["overlap_count"] > 0:
                pairwise_overlaps.append(
                    {
                        "arxiv_id_a": left,
                        "arxiv_id_b": right,
                        "overlap_count": overlap["overlap_count"],
                        "fraction_of_a": round(overlap["fraction_of_a"], 6),
                        "fraction_of_b": round(overlap["fraction_of_b"], 6),
                        "overlap_sha256": overlap["overlap_sha256"],
                    }
                )
    pairwise_overlaps.sort(key=lambda item: (-item["overlap_count"], item["arxiv_id_a"], item["arxiv_id_b"]))

    # Serialize and validate the accepted CSV.
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    csv_text = serialize_recent_rows(accepted_rows)
    out_csv.write_text(csv_text, encoding="utf-8", newline="")

    minimum_met = len(accepted_rows) >= args.min_papers
    target_met = len(accepted_rows) >= args.max_accepted
    validation_error: str | None = None
    try:
        validate_recent_rows(
            accepted_rows,
            cutoff_timestamp_utc=cutoff_timestamp,
            cutoff_date=cutoff_date,
            min_papers=args.min_papers,
            require_minimum=minimum_met,
        )
    except RecentTestSetError as exc:
        validation_error = str(exc)

    duplicates = duplicate_report(accepted_rows)
    has_duplicates = any(duplicates[key] for key in duplicates)
    duplicate_identity = {
        key: value for key, value in duplicates.items() if value
    }

    results_dir.mkdir(parents=True, exist_ok=True)
    screening_log = {
        "task": "M1-009",
        "generated_utc": generated_utc,
        "inputs": {
            "cutoffs_path": _relpath(cutoffs_path),
            "cutoffs_sha256": canonical_text_sha256(cutoffs_path),
            "candidates_path": _relpath(candidates_path),
            "candidates_sha256": canonical_text_sha256(candidates_path),
            "candidate_snapshot_generated_utc": candidates_payload.get("generated_utc"),
            "candidate_snapshot_caveat": candidates_payload.get("snapshot_caveat"),
        },
        "cutoff": {
            "cutoff_timestamp_utc": cutoff_timestamp,
            "cutoff_date": cutoff_date,
            "safety_margin_hours": safety_margin_hours,
            "valid_for_all_evaluated_models": bool(
                cutoffs.get("valid_for_all_evaluated_models", False)
            ),
            "pending_model_cutoffs": cutoffs.get("pending_model_cutoffs", []),
        },
        "ranking_rule": (
            "descending relevance group count, descending core-topic group count, "
            "ascending arXiv published timestamp, ascending base arXiv id"
        ),
        "prefilter": {
            "records_total": len(records),
            "counts": dict(sorted(prefilter_counts.items())),
            "passed": len(prefilter),
            "rejected": len(rejected_prefilter),
            "rejected_preview": rejected_prefilter[:50],
        },
        "metadata_verification": {
            "title_rule": "normalized_title equality (abs page vs arXiv API snapshot)",
            "abstract_rule": (
                "canonical abstract equality OR normalized token Jaccard >= "
                f"{ABS_ABSTRACT_MIN_JACCARD} after stripping URLs/arXiv 'this https URL' "
                "rewrites and LaTeX command backslashes"
            ),
            "abstract_min_jaccard": ABS_ABSTRACT_MIN_JACCARD,
        },
        "network": {
            "abs_checked": len(licence_checks),
            "pdf_checked": len(pdf_checks),
            "network_requests": fetcher.network_requests,
            "cache_hits": fetcher.cache_hits,
            "sleep_s": args.sleep,
        },
        "checked_candidates": screening_entries,
        "rejected_reason_counts": dict(sorted(rejected_reasons.items())),
        "accepted_count": len(accepted_rows),
        "minimum_required": args.min_papers,
        "target": args.max_accepted,
        "minimum_met": minimum_met,
        "target_met": target_met,
        "shortfall_vs_target": max(0, args.max_accepted - len(accepted_rows)),
        "not_checked_due_to_target_reached": max(0, len(prefilter) - checked_count),
        "validation_error": validation_error,
        "accepted_csv_path": _relpath(out_csv),
        "accepted_csv_sha256": canonical_text_sha256(out_csv),
    }
    licence_payload = {
        "task": "M1-009",
        "generated_utc": generated_utc,
        "policy": (
            "Per-paper status OK only for CC BY 4.0, CC BY-SA 4.0 or CC0 1.0; "
            "restricted/unknown candidates rejected fail-closed and never downloaded."
        ),
        "checked_count": len(licence_checks),
        "status_counts": dict(
            sorted(Counter(r["licence_status"] for r in licence_checks).items())
        ),
        "licence_found_counts": dict(
            sorted(Counter(r["licence_found"] for r in licence_checks).items())
        ),
        "records": licence_checks,
    }
    pdf_payload = {
        "task": "M1-009",
        "generated_utc": generated_utc,
        "policy": (
            "PDF downloaded only after OK licence check, stored under ignored "
            "data/recent_pdfs/; SHA-256 + PyMuPDF text-layer checks recorded."
        ),
        "downloaded_count": len(pdf_checks),
        "records": pdf_checks,
    }
    contamination_payload = {
        "task": "M1-009",
        "generated_utc": generated_utc,
        "reference_identity": {
            "sources": reference["identity_sources"],
            "row_count": reference["identity_row_count"],
            "unique_arxiv_ids": reference["identity_unique_arxiv_ids"],
            "index_sizes": reference["identity_index_sizes"],
        },
        "reference_pdfs": {
            "count": reference["reference_pdf_count"],
            "ngram_union_size": reference["reference_ngram_union_size"],
            "raw_ngram_union_size": reference["reference_raw_ngram_union_size"],
            "records": reference["reference_pdf_records"],
        },
        "candidate_checks": contamination_candidates,
        "accepted_cross_check": {
            "accepted_count": len(accepted_rows),
            "accepted_vs_reference_identity_conflicts": {
                row["arxiv_id"]: identity_conflicts(row, reference["identity_index"])
                for row in accepted_rows
                if identity_conflicts(row, reference["identity_index"])
            },
            "accepted_vs_reference_8gram_overlap_count": sum(
                1
                for row in accepted_rows
                if reference_8gram_check(
                    row["arxiv_id"],
                    accepted_ngrams[row["arxiv_id"]],
                    eight_grams(accepted_texts[row["arxiv_id"]]),
                    reference,
                )["reference_8gram_overlap_count"]
                > 0
            ),
            "accepted_duplicate_identity": duplicate_identity,
            "accepted_pairwise_8gram_overlap_pairs": len(pairwise_overlaps),
            "accepted_pairwise_8gram_overlap_pair_details": pairwise_overlaps,
        },
        "rules": {
            "identity_fields": ["arxiv_id", "normalized_title", "doi"],
            "ngram_size": 8,
            "normalization": (
                "Unicode NFKC lowercased alphanumeric token sequence; whitespace-joined "
                "8-token shingles; exact set intersection"
            ),
            "text_cleaning": (
                "Substantive 8-gram test strips the first standalone References/Bibliography "
                "section and publisher copyright/template boilerplate lines (ACM/AAAI notices), "
                "and ignores n-grams with fewer than 4 alphabetic tokens to filter figure/table "
                "number noise. Raw full-text overlap counts are recorded too."
            ),
            "prohibited": (
                "Any identity collision or any exact substantive 8-gram overlap with available "
                "M1-004/M1-005 training/development references rejects a candidate. The local "
                "test is stringent; shared bibliography/template boilerplate is excluded from "
                "the substantive test but retained in the raw overlap counts for audit."
            ),
            "future_gate": (
                "The same paper IDs/titles/DOIs and normalized substantive 8-gram overlap test "
                "must be re-run against every future M3 fine-tuning train/val manifest before "
                "training; these recent test papers must never enter train/val."
            ),
        },
        "caveat": (
            "Passing local identity and 8-gram checks against the available training/dev "
            "references does not prove zero contamination in closed-corpus/closed-model "
            "pretraining or in unseen M3 training data."
        ),
    }
    summary = {
        "task": "M1-009",
        "generated_utc": generated_utc,
        "cutoff": {
            "cutoff_timestamp_utc": cutoff_timestamp,
            "cutoff_date": cutoff_date,
            "cutoff_base_utc": cutoffs.get("cutoff_base_utc"),
            "safety_margin_hours": safety_margin_hours,
            "valid_for_all_evaluated_models": bool(
                cutoffs.get("valid_for_all_evaluated_models", False)
            ),
            "pending_model_cutoffs": cutoffs.get("pending_model_cutoffs", []),
        },
        "candidate_pool": {
            "unique_candidates": candidates_payload.get("unique_candidates", len(records)),
            "combined_rows_before_dedupe": candidates_payload.get(
                "combined_rows_before_dedupe"
            ),
            "collapsed_version_rows_total": candidates_payload.get(
                "collapsed_version_rows_total"
            ),
            "revised_version_candidates": candidates_payload.get(
                "revised_version_candidates"
            ),
            "failed_queries": candidates_payload.get("failed_queries", []),
            "candidate_published_min": candidates_payload.get("candidate_published_min"),
            "candidate_published_max": candidates_payload.get("candidate_published_max"),
        },
        "prefilter_counts": dict(sorted(prefilter_counts.items())),
        "checked_candidates": checked_count,
        "rejected_reason_counts": dict(sorted(rejected_reasons.items())),
        "accepted_count": len(accepted_rows),
        "minimum_required": args.min_papers,
        "target": args.max_accepted,
        "minimum_met": minimum_met,
        "target_met": target_met,
        "shortfall_vs_target": max(0, args.max_accepted - len(accepted_rows)),
        "not_checked_due_to_target_reached": max(0, len(prefilter) - checked_count),
        "row_summary": summarize_recent_rows(accepted_rows),
        "duplicate_identity": duplicate_identity,
        "pairwise_8gram_overlap_pairs": len(pairwise_overlaps),
        "local_validation_error": validation_error,
        "outputs": {
            "csv_path": _relpath(out_csv),
            "csv_sha256": canonical_text_sha256(out_csv),
            "csv_bytes": canonical_text_size(out_csv),
        },
        "evidence_files": {
            "screening_log.json": "",
            "licence_checks.json": "",
            "pdf_checks.json": "",
            "contamination_check.json": "",
        },
        "network_requests": fetcher.network_requests,
        "cache_hits": fetcher.cache_hits,
        "caveats": [
            "Model paper first-submission dates are conservative upper-bound proxies, not stated pretraining cutoffs.",
            "Local Ollama LLM cutoff is PENDING-EXTERNAL until its tag/card is chosen (Q-07); valid_for_all_evaluated_models=false.",
            "Local overlap checks cannot fully exclude closed-model/closed-corpus contamination.",
            "Future M3 train/val manifests must be checked against this test set before training.",
        ],
    }

    filename_payloads = {
        "screening_log.json": screening_log,
        "licence_checks.json": licence_payload,
        "pdf_checks.json": pdf_payload,
        "contamination_check.json": contamination_payload,
    }
    for name, payload in filename_payloads.items():
        _write_json(results_dir / name, payload)
    summary["evidence_files"] = {
        name: {
            "path": _relpath(results_dir / name),
            "sha256": canonical_text_sha256(results_dir / name),
            "bytes": canonical_text_size(results_dir / name),
        }
        for name in filename_payloads
    }
    _write_json(results_dir / "summary.json", summary)

    print(
        f"[result] accepted={len(accepted_rows)} minimum={args.min_papers} "
        f"target={args.max_accepted} minimum_met={minimum_met} target_met={target_met} "
        f"checked={checked_count} not_checked={screening_log['not_checked_due_to_target_reached']}"
    )
    print(f"[wrote] {out_csv} sha256={summary['outputs']['csv_sha256']}")
    print(f"[wrote] {results_dir}/summary.json rejection_counts={dict(sorted(rejected_reasons.items()))}")
    if validation_error:
        print(f"[validation] ERROR: {validation_error}", file=sys.stderr)
    if validation_error or has_duplicates:
        return 2
    if not minimum_met:
        print(
            f"[shortfall] accepted {len(accepted_rows)} < required minimum {args.min_papers}; "
            "not lowering the threshold.",
            file=sys.stderr,
        )
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
