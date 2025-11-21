import os
import sys
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import (
    accuracy_score, precision_recall_fscore_support, confusion_matrix,
    roc_auc_score, roc_curve, precision_recall_curve, average_precision_score
)

FEATURES_CSV = "Data/features_shuffled.csv"        
MODEL_PATH = "Efficient_Models/efficient_xgb_model.pkl"
SCALER_PATH = "Efficient_Models/efficient_scaler.pkl"
FEATURE_COLUMNS_PATH = "Efficient_Models/efficient_feature_columns.pkl"
TRAIN_MEANS_PATH = "Efficient_Models/efficient_train_feature_means.pkl"   

RESULTS_DIR = "Efficient_Model_Results"
os.makedirs(RESULTS_DIR, exist_ok=True)


def load_or_exit(path, name):
    if not os.path.exists(path):
        print(f"❌ Required file not found: {path}  (expected {name})")
        sys.exit(1)
    return joblib.load(path)

def save_fig(fig, fname):
    out = os.path.join(RESULTS_DIR, fname)
    fig.savefig(out, bbox_inches="tight", dpi=150)
    print("Saved:", out)

model = load_or_exit(MODEL_PATH, "model")
scaler = load_or_exit(SCALER_PATH, "scaler")
feature_columns = load_or_exit(FEATURE_COLUMNS_PATH, "feature_columns")

train_means = None
if os.path.exists(TRAIN_MEANS_PATH):
    train_means = joblib.load(TRAIN_MEANS_PATH)
    if isinstance(train_means, (pd.DataFrame, pd.Series)):
        train_means = pd.Series(train_means).squeeze()


threshold = 0.5

if not os.path.exists(FEATURES_CSV):
    print("❌ features.csv not found at", FEATURES_CSV)
    sys.exit(1)

df = pd.read_csv(FEATURES_CSV)
df["label"] = df["label"].map({"Healthy": 0, "Depressed": 1})

if 'split' not in df.columns or 'label' not in df.columns:
    print("❌ features.csv must contain 'split' and 'label' columns.")
    sys.exit(1)

test_df = df[df['split'].str.lower() == 'test']
if test_df.shape[0] == 0:
    print("❌ No test rows found in features.csv (split=='Test').")
    sys.exit(1)

X_test = test_df[feature_columns].copy()
y_test = test_df['label'].values

X_test.replace([np.inf, -np.inf], np.nan, inplace=True)

if train_means is not None:
    fill_vals = {}
    for c in feature_columns:
        fill_vals[c] = train_means.get(c, 0.0) if hasattr(train_means, 'get') else (train_means[c] if c in train_means.index else 0.0)
    X_test.fillna(pd.Series(fill_vals), inplace=True)
else:
    X_test.fillna(0.0, inplace=True)

try:
    X_test_scaled = scaler.transform(X_test)
except Exception as e:
    print("❌ Error scaling test features:", e)
    print("Columns in X_test:", list(X_test.columns))
    print("Expected:", feature_columns[:10], "...")
    sys.exit(1)

if hasattr(model, "predict_proba"):
    proba_all = model.predict_proba(X_test_scaled) 
    try:
        idx_one = list(model.classes_).index(1)
    except Exception:
        idx_one = -1
    y_prob = proba_all[:, idx_one]
else:
    preds = model.predict(X_test_scaled).astype(int)
    y_prob = preds.astype(float)


y_pred = (y_prob >= threshold).astype(int)

pred_df = test_df[['path']].copy() if 'path' in test_df.columns else test_df.reset_index()[['index']]
pred_df['y_true'] = y_test
pred_df['y_prob'] = y_prob
pred_df['y_pred'] = y_pred
pred_csv = os.path.join(RESULTS_DIR, "efficient_predictions_test.csv")
pred_df.to_csv(pred_csv, index=False)
print("Saved predictions to", pred_csv)

acc = accuracy_score(y_test, y_pred)
prec, rec, f1, _ = precision_recall_fscore_support(y_test, y_pred, average='binary')
cm = confusion_matrix(y_test, y_pred)

print("\nEvaluation on TEST set")
print(f"Accuracy: {acc:.4f}")
print(f"Precision: {prec:.4f}, Recall: {rec:.4f}, F1: {f1:.4f}")
print("Confusion matrix:\n", cm)

report_txt = os.path.join(RESULTS_DIR, "efficient_evaluation_report.txt")
with open(report_txt, "w") as fh:
    fh.write("Test Evaluation Report\n")
    fh.write("======================\n")
    fh.write(f"Samples: {len(y_test)}\n")
    fh.write(f"Accuracy: {acc:.4f}\n")
    fh.write(f"Precision: {prec:.4f}\n")
    fh.write(f"Recall: {rec:.4f}\n")
    fh.write(f"F1: {f1:.4f}\n")
    fh.write(f"Threshold used: {threshold}\n")
    fh.write("\nConfusion matrix:\n")
    fh.write(np.array2string(cm))
print("Saved text report to", report_txt)

fig, ax = plt.subplots(figsize=(5,4))
sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", ax=ax)
ax.set_xlabel("Predicted")
ax.set_ylabel("True")
ax.set_xticklabels(['Healthy', 'Depressed'])
ax.set_yticklabels(['Healthy', 'Depressed'])
ax.set_title("Efficient Confusion Matrix (Test)")
save_fig(fig, "efficient_confusion_matrix_test.png")
plt.close(fig)

if len(np.unique(y_test)) > 1:
    auc = roc_auc_score(y_test, y_prob)
    fpr, tpr, _ = roc_curve(y_test, y_prob)
    fig, ax = plt.subplots(figsize=(5,4))
    ax.plot(fpr, tpr, label=f"AUC = {auc:.3f}")
    ax.plot([0,1], [0,1], '--', color='gray')
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_title("ROC Curve (Test)")
    ax.legend()
    save_fig(fig, "efficient_roc_curve_test.png")
    plt.close(fig)

    ap = average_precision_score(y_test, y_prob)
    precision_vals, recall_vals, _ = precision_recall_curve(y_test, y_prob)
    fig, ax = plt.subplots(figsize=(5,4))
    ax.plot(recall_vals, precision_vals, label=f"AP = {ap:.3f}")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Efficient Precision-Recall Curve (Test)")
    ax.legend()
    save_fig(fig, "efficient_pr_curve_test.png")
    plt.close(fig)

if hasattr(model, "feature_importances_"):
    try:
        importances = model.feature_importances_
        fi = pd.Series(importances, index=feature_columns).sort_values(ascending=False)[:40]
        fig, ax = plt.subplots(figsize=(8,6))
        sns.barplot(x=fi.values, y=fi.index, ax=ax)
        ax.set_title("Feature importances (Test model)")
        save_fig(fig, "efficient_feature_importances.png")
        plt.close(fig)
    except Exception as e:
        print("Could not plot feature importances:", e)

print("\nDone. All outputs saved in:", RESULTS_DIR)
