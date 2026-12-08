
from datasets import load_dataset

print("Loading a sample from arXiv...")

dataset = load_dataset(
    "armanc/scientific_papers",
    "arxiv",
    split="train",
    streaming=True,
    trust_remote_code=True
)

# Read only the first paper
paper = next(iter(dataset))

print("\nDATASET LOADED SUCCESSFULLY!")

print("\nAvailable columns:")
print(paper.keys())

print("\nARTICLE PREVIEW:")
print(paper["article"][:1000])

print("\nABSTRACT:")
print(paper["abstract"])

print("\nSECTION NAMES:")
print(paper["section_names"])
