"""Step 6: Turning results.csv into the numbers for your demo."""

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
df = pd.read_csv("results.csv")
df["correct"] = (df["status"] == "correct").astype(int)


def bootstrap_ci(model_df, n=2000):
    """95% error bar for accuracy. Resamples whole questions (all 3 versions together)."""
    per_q = model_df.groupby("qid")["correct"].mean().to_numpy()
    samples = rng.choice(per_q, size=(n, len(per_q)), replace=True).mean(axis=1)
    return np.percentile(samples, 2.5) * 100, np.percentile(samples, 97.5) * 100


def consistency(model_df):
    """% of questions where all 3 wordings got the same grade (all right or all wrong)."""
    per_q = model_df.groupby("qid")["correct"].agg(["min", "max"])
    return (per_q["min"] == per_q["max"]).mean() * 100


print("\n=== 1. Accuracy (with 95% error bars) ===")
for model, m in df.groupby("model"):
    low, high = bootstrap_ci(m)
    acc = m["correct"].mean() * 100
    print(
        f"{model:<22} {acc:5.1f}%   (95% range: {low:.0f}% to {high:.0f}%)   n={len(m)}"
    )

print("\n=== 2. Accuracy by wording style ===")
print((df.pivot_table(index="model", columns="style", values="correct") * 100).round(1))

print("\n=== 3. Consistency: same grade across all 3 wordings ===")
for model, m in df.groupby("model"):
    print(f"{model:<22} {consistency(m):5.1f}% of questions")

print("\n=== 4. Does the ranking change with wording? ===")
for style, s in df.groupby("style"):
    ranking = s.groupby("model")["correct"].mean().sort_values(ascending=False)
    print(
        f"{style:<8} "
        + "  >  ".join(f"{m} ({v * 100:.0f}%)" for m, v in ranking.items())
    )

print("\n=== 5. What kind of mistakes? ===")
print(
    df.pivot_table(
        index="model", columns="status", values="qid", aggfunc="count", fill_value=0
    )
)
print("('wrong' = silent wrong answers: the SQL ran fine but gave the wrong number)")

print("\n=== 6. Questions where wording changed the result ===")
flips = (
    df.groupby(["model", "qid"])["correct"]
    .agg(["min", "max"])
    .query("min != max")
    .reset_index()
)
if flips.empty:
    print("None! Every model gave the same grade for all 3 wordings.")
for _, row in flips.iterrows():
    rows = df[(df["model"] == row["model"]) & (df["qid"] == row["qid"])]
    print(f"\n{row['model']} - {row['qid']}")
    for _, r in rows.iterrows():
        print(f'  [{r["status"]:<7}] {r["style"]:<7} "{r["question"]}"')
