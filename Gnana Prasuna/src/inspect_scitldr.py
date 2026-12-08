
from datasets import load_dataset

print("Loading a sample from SciTLDR...")

# Load SciTLDR dataset
dataset = load_dataset(
    "allenai/scitldr",
    "AIC",
    split="train"
)

# Retrieve the first research paper
paper = dataset[0]

print("\nSCITLDR DATASET LOADED SUCCESSFULLY!")

print("\nAvailable columns:")
print(paper.keys())

print("\nPAPER ID:")
print(paper["paper_id"])

print("\nSOURCE TEXT:")
print(paper["source"][:3])

print("\nREFERENCE SUMMARIES:")
print(paper["target"])

print("\nSOURCE LABELS:")
print(paper["source_labels"][:10])

print("\nROUGE SCORES:")
print(paper["rouge_scores"][:10])
