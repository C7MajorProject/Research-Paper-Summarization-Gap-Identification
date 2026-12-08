
from datasets import load_dataset

print("Retrying arXiv TEST split...")

try:
    dataset = load_dataset(
        "armanc/scientific_papers",
        "arxiv",
        split="test",
        streaming=True,
        trust_remote_code=True,
        cache_dir="./hf_cache_retry"
    )

    paper = next(iter(dataset))

    print("\nARXIV TEST SPLIT LOADED SUCCESSFULLY!")
    print("Available columns:", list(paper.keys()))
    print("Article characters:", len(paper["article"]))
    print("Abstract characters:", len(paper["abstract"]))
    print("Section names:")
    print(paper["section_names"][:300])

except StopIteration:
    print("The test split contains no records.")

except Exception as error:
    print("\nTEST SPLIT RETRY FAILED")
    print("Error type:", type(error).__name__)
    print("Error details:", error)
