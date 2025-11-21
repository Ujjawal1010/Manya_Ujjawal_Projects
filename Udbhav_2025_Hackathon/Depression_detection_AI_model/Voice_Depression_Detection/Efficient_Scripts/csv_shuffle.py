import pandas as pd
from sklearn.model_selection import train_test_split

# Load your full features CSV
df = pd.read_csv("Data/features.csv")

# Shuffle the dataset randomly but reproducibly
df = df.sample(frac=1, random_state=42).reset_index(drop=True)

# Now split with stratification (to preserve label balance)
train_df, temp_df = train_test_split(df, test_size=0.3, stratify=df['label'], random_state=42)
val_df, test_df = train_test_split(temp_df, test_size=0.5, stratify=temp_df['label'], random_state=42)

# Save new splits
train_df['split'] = 'Train'
val_df['split'] = 'Validate'
test_df['split'] = 'Test'

df_new = pd.concat([train_df, val_df, test_df])
df_new.to_csv("Data/features_shuffled.csv", index=False)
print(df_new['split'].value_counts(), df_new['label'].value_counts())
