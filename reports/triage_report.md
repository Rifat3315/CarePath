# Triage model evaluation

Generated: 2026-10-15 12:46  
Data: 7200 synthetic records · 110 symptoms · 36 condition groups  
Split: 80% train / 20% test (stratified). CV = stratified 5-fold on the training set.

Test sets:
- **Clean** — held-out records as generated.
- **Noisy** — 5% of symptom values flipped at random.
- **Incomplete** — 40% of each patient's symptoms removed (users rarely report everything).

| Model | CV accuracy | CV macro-F1 | Test accuracy | Test macro-F1 | Noisy macro-F1 | Incomplete macro-F1 | Incomplete top-3 acc. |
|---|---|---|---|---|---|---|---|
| Naive Bayes (Bernoulli) **(selected)** | 0.962 | 0.962 | 0.959 | 0.959 | 0.843 | 0.758 | 0.918 |
| Logistic Regression | 0.960 | 0.960 | 0.956 | 0.956 | 0.844 | 0.738 | 0.907 |
| Random Forest | 0.949 | 0.949 | 0.943 | 0.943 | 0.821 | 0.702 | 0.896 |
| Gradient Boosting (HistGB) | 0.800 | 0.798 | 0.942 | 0.942 | 0.839 | 0.702 | 0.873 |

The selected model is the one with the best macro-F1 on the incomplete test set: **Naive Bayes (Bernoulli)**.

Safety note: the model's output is never shown as a diagnosis. Red-flag symptoms override it (always *Emergency*), and predictions below 40% confidence are referred to a general physician.

![Confusion matrix](triage_confusion_matrix.png)