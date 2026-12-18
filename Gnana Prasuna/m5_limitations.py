"""
M5: Limitation Extraction & Generation
Author: Pavan Sai (CSM-C07)
Covers:
  - M5.1: Explicit extraction from limitation sections
  - M5.2: Citation-aware RAG prompt generation (for local LLM via Ollama)
  - M5.3: Coverage Precision / Recall / F1 & LimitGen-Syn accuracy scaffold
"""

import re
import json
from typing import List, Dict
import requests


# ---------------------------------------------------------
# M5.1: Explicit Limitation Extraction
# ---------------------------------------------------------
LIMITATION_HEADERS = re.compile(
    r"(?i)^(limitation[s]?|weakness(es)?|threats?\s+to\s+validity|discussion\s+and\s+limitations)\s*[:.]?$"
)

def extract_explicit_limitations(sections: Dict[str, str]) -> List[str]:
    """Extract text from sections whose heading matches limitation keywords."""
    found = []
    for heading, body in sections.items():
        if LIMITATION_HEADERS.match(heading.strip()):
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if len(s.strip()) > 20]
            found.extend(sentences)
    return found


# ---------------------------------------------------------
# M5.2: Citation-Aware RAG Prompt Builder (Local LLM / Ollama)
# ---------------------------------------------------------
def build_rag_limitation_prompt(paper_abstract: str, explicit_lims: List[str], cited_contexts: List[str]) -> str:
    """Build a structured prompt combining the paper and cited-paper context."""
    explicit_block = "\n".join(f"- {l}" for l in explicit_lims) if explicit_lims else "None explicitly stated."
    cited_block = "\n".join(f"- {c}" for c in cited_contexts[:5]) if cited_contexts else "No citation context retrieved."

    return f"""You are a scholarly reviewer. Identify the key technical and methodological limitations of the paper below.
Output a concise bulleted list of distinct limitations grounded in the text and citation context.

[Paper Abstract]
{paper_abstract}

[Explicitly Stated Limitations]
{explicit_block}

[Related / Cited Paper Context]
{cited_block}

[Output Requirements]
- List 3 to 6 specific, verifiable limitations.
- Avoid generic filler statements.
"""

def generate_with_ollama(prompt: str, model: str = "llama3") -> str:
    """Call a local Ollama instance to generate limitations."""
    resp = requests.post(
        "http://localhost:11434/api/generate",
        json={"model": model, "prompt": prompt, "stream": False},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json().get("response", "").strip()


# ---------------------------------------------------------
# M5.3: Coverage F1 & LimitGen-Syn Accuracy
# ---------------------------------------------------------
def compute_coverage_f1(matched_pred: int, total_pred: int, matched_gold: int, total_gold: int) -> Dict[str, float]:
    """Compute PointWise coverage Precision, Recall, and F1 (BAGELS protocol)."""
    precision = matched_pred / total_pred if total_pred else 0.0
    recall = matched_gold / total_gold if total_gold else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }

def compute_limitgen_accuracy(predictions: List[bool], ground_truth: List[bool]) -> float:
    """Compute binary limitation-detection accuracy on LimitGen-Syn."""
    if not ground_truth or len(predictions) != len(ground_truth):
        return 0.0
    correct = sum(p == g for p, g in zip(predictions, ground_truth))
    return round(correct / len(ground_truth), 4)


if __name__ == "__main__":
    sample_sections = {
        "Abstract": "We propose a transformer model for scientific summarization.",
        "Limitations": "Our evaluation is limited to English computer science papers. Compute constraints prevented testing models above 3B parameters.",
    }
    lims = extract_explicit_limitations(sample_sections)
    print("Extracted explicit limitations:", json.dumps(lims, indent=2))

    # Example M5.3 metric check
    print("Sample BAGELS coverage F1:", compute_coverage_f1(matched_pred=3, total_pred=4, matched_gold=3, total_gold=5))
    print("Sample LimitGen-Syn accuracy:", compute_limitgen_accuracy([True, False, True, True], [True, True, True, False]))