"""Label mapping from external limitation sources to the CSM-C07 taxonomy.

Reference: ``m0/GAP_DEFINITION.md`` section 2 and ``m1/LABEL_MAPPING.md``.
Mapping is deliberately conservative: a category is mapped only when the
external definition unambiguously corresponds to one of the five canonical gap
categories.  Ambiguous categories are returned as ``None`` (never guessed) and
must be adjudicated by a human or a separately validated classifier.
"""
from __future__ import annotations

# Canonical categories copied from csmc07.schemas.GapItem.category (contract v1).
GAP_CATEGORIES: tuple[str, ...] = (
    "Methodological Gap",
    "Dataset Gap",
    "Evaluation Gap",
    "Application Gap",
    "Future Scope Gap",
)

# LimitGen-Syn has 11 human-designed limitation subtypes (HF yale-nlp/LimitGen).
# (mapped_label | None, mapping_note)
LIMITGEN_SYN_MAP: dict[str, tuple[str | None, str]] = {
    "data": (
        "Methodological Gap",
        "Low Data Quality: data-collection method unreliable/bias (matches "
        "m0/GAP_DEFINITION example 1; data-quality handling is Methodological).",
    ),
    "inappropriate": (
        "Methodological Gap",
        "Inappropriate Method: unsuitable method for the research question.",
    ),
    "baseline": (
        "Evaluation Gap",
        "Insufficient Baselines: fails to compare against broad established methods.",
    ),
    "dataset": (
        "Dataset Gap",
        "Limited Datasets: narrow data scope limits generalisability/robustness "
        "(matches m0/GAP_DEFINITION example 2).",
    ),
    "replace": (
        "Dataset Gap",
        "Inappropriate Datasets: data does not reflect target task/real world.",
    ),
    "ablation": (
        "Evaluation Gap",
        "Lack of Ablation Studies: insufficient ablation of components.",
    ),
    "analysis": (
        "Evaluation Gap",
        "Limited Analysis: insufficient evaluation metrics/incomplete assessment.",
    ),
    "metric": (
        "Evaluation Gap",
        "Insufficient Metrics: metrics give insufficient insight into behaviour/failures.",
    ),
    "review": (
        None,
        "Limited Scope of review/literature: could be Methodological or Future Scope; "
        "ambiguous, left null for human adjudication.",
    ),
    "citation": (
        None,
        "Irrelevant Citations: citation-practice issue without a clear canonical gap "
        "category; left null.",
    ),
    "description": (
        None,
        "Inaccurate Description of existing methods: ambiguous between Methodological "
        "and other categories; left null.",
    ),
}

# LimitGen-Human review categories (human/classified_limitations.json).
LIMITGEN_HUMAN_MAP: dict[str, tuple[str | None, str]] = {
    "methodology": (
        "Methodological Gap",
        "Reviewer limitation on methodology -> Methodological per m0/GAP_DEFINITION.",
    ),
    "experimental design": (
        None,
        "Experimental Design covers datasets, ablations and baselines "
        "(m0/GAP_DEFINITION maps it to Dataset or Evaluation depending on content); "
        "category-level label is ambiguous, left null.",
    ),
    "result analysis": (
        "Evaluation Gap",
        "Reviewer limitation on result analysis -> Evaluation per m0/GAP_DEFINITION.",
    ),
    "literature review": (
        "Methodological Gap",
        "Literature review mapped to Methodological per m0/GAP_DEFINITION; comments "
        "about application scope may be Application/Future Scope (lossy; noted).",
    ),
}


def map_limitgen_label(subset: str, category: str) -> tuple[str | None, str]:
    """Map a LimitGen ``(subset, category)`` pair to ``(mapped_label, note)``.

    Unknown categories raise ``KeyError`` rather than silently returning null.
    """
    norm = category.strip().lower()
    if subset == "syn":
        if norm not in LIMITGEN_SYN_MAP:
            raise KeyError(f"Unknown LimitGen-Syn category: {category!r}")
        return LIMITGEN_SYN_MAP[norm]
    if subset == "human":
        if norm not in LIMITGEN_HUMAN_MAP:
            raise KeyError(f"Unknown LimitGen-Human category: {category!r}")
        return LIMITGEN_HUMAN_MAP[norm]
    raise KeyError(f"Unknown LimitGen subset: {subset!r}")


# BAGELS mapping policy: the author ``Limitation`` view is a limitation
# discourse item; ``Reviewer Comment`` is a separate reviewer view.  Neither
# gets a category label from the loader because BAGELS does not provide one and
# ``m0/GAP_DEFINITION.md`` says to map by content or leave null.
BAGELS_VIEW_TO_DISCOURSE: dict[str, str | None] = {
    "author_limitation": "limitation",
    "reviewer_comment": "limitation",
    "future_work_author": "future_work",
}
