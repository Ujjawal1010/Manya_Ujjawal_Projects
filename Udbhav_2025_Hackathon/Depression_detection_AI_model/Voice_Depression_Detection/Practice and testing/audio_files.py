import os
import csv

# Root directory where Test, Train, Validation folders are located
DATASET_ROOT = "Splits"  # <-- change this

# Output CSV file path
OUTPUT_CSV = "audio_dataset.csv"

# Define the dataset splits
splits = ["Train", "Validation", "Test"]

# Prepare a list to store rows
rows = []

for split in splits:
    split_path = os.path.join(DATASET_ROOT, split)
    if not os.path.exists(split_path):
        print(f"Warning: {split_path} not found, skipping...")
        continue

    # Each split has two subfolders: Healthy and Depressed
    for label in ["Healthy", "Depressed"]:
        label_path = os.path.join(split_path, label)
        if not os.path.exists(label_path):
            print(f"Warning: {label_path} not found, skipping...")
            continue

        # Loop through all audio files
        for filename in os.listdir(label_path):
            if filename.lower().endswith((".wav", ".mp3", ".flac", ".ogg")):
                file_path = os.path.join(label_path, filename)
                rows.append([file_path, split, label])

# Write to CSV
with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as csvfile:
    writer = csv.writer(csvfile)
    writer.writerow(["Filename", "Split", "Label"])
    writer.writerows(rows)

print(f"✅ CSV file created successfully: {OUTPUT_CSV}")
print(f"Total samples: {len(rows)}")
