from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score

def evaluate_model(model, X, y, threshold=0.5):
    y_prob = model.predict_proba(X)[:, 1]
    y_pred = (y_prob >= threshold).astype(int)
    return {
        "F1": f1_score(y, y_pred),
        "Precision": precision_score(y, y_pred),
        "Recall": recall_score(y, y_pred),
        "AUC": roc_auc_score(y, y_prob)
    }
