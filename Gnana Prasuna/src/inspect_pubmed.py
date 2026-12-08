
from datasets import load_dataset

print("Loading a sample from PubMed...")

# Load PubMed scientific papers
dataset = load_dataset(
    "armanc/scientific_papers",
    "pubmed",
    split="train",
    streaming=True,
    trust_remote_code=True
)

# Retrieve the first research paper
paper = next(iter(dataset))

print("\nPUBMED DATASET LOADED SUCCESSFULLY!")

# Display available columns
print("\nAvailable columns:")
print(paper.keys())

# Display article preview
print("\nARTICLE PREVIEW:")
print(paper["article"][:1000])

# Display abstract
print("\nABSTRACT:")
print(paper["abstract"])

# Display section names
print("\nSECTION NAMES:")
print(paper["section_names"])
