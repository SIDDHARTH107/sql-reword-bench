"""Step 7: Demo web page. Run with:  streamlit run app.py"""

import json

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Same Question, Different Words", page_icon="🔁", layout="wide"
)


@st.cache_data
def load_data():
    df = pd.read_csv("results.csv")
    df["correct"] = (df["status"] == "correct").astype(int)
    questions = {
        q["id"]: q for q in json.load(open("questions.json", encoding="utf-8"))
    }
    return df, questions


def bootstrap_ci(model_df, n=2000):
    """95% error bar, resampling whole questions (all 3 wordings together)."""
    rng = np.random.default_rng(42)
    per_q = model_df.groupby("qid")["correct"].mean().to_numpy()
    samples = rng.choice(per_q, size=(n, len(per_q)), replace=True).mean(axis=1)
    return np.percentile(samples, 2.5) * 100, np.percentile(samples, 97.5) * 100


def consistency(model_df):
    per_q = model_df.groupby("qid")["correct"].agg(["min", "max"])
    return (per_q["min"] == per_q["max"]).mean() * 100


df, questions = load_data()

# ---------- Summary numbers ----------
rows = []
for model, m in df.groupby("model"):
    low, high = bootstrap_ci(m)
    rows.append(
        {
            "Model": model,
            "Accuracy": m["correct"].mean() * 100,
            "Low": low,
            "High": high,
            "Consistency": consistency(m),
            "Silent wrong": int((m["status"] == "wrong").sum()),
            "Broken SQL": int((m["status"] == "error").sum()),
            "Answers": len(m),
        }
    )
summary = pd.DataFrame(rows).sort_values("Accuracy", ascending=False)
best = summary.iloc[0]

# ---------- Header ----------
st.title("🔁 Same question, different words")
st.subheader("Does AI still write the right SQL when you reword the question?")
st.write(
    f"We asked **{df['qid'].nunique()} business questions**, each worded **3 ways** "
    "(formal, casual, jargon), about a small online-shop database. Every AI-written query "
    "was run and auto-graded against an answer key."
)

st.error(
    f"**Headline:** even the best model, **{best['Model']}**, changed its grade on "
    f"**{100 - best['Consistency']:.0f}% of questions** just because the question was reworded, "
    f"and {best['Silent wrong']} of its {best['Silent wrong'] + best['Broken SQL']} mistakes were "
    "**silent wrong answers** (the SQL ran fine but returned the wrong number)."
)

cols = st.columns(len(summary))
for col, (_, r) in zip(cols, summary.iterrows()):
    with col:
        st.metric(r["Model"], f"{r['Accuracy']:.0f}% correct")
        st.caption(
            f"95% range: {r['Low']:.0f}–{r['High']:.0f}%  ·  "
            f"same grade across wordings: {r['Consistency']:.0f}% of questions"
        )

# ---------- Charts ----------
left, right = st.columns(2)

with left:
    st.markdown("#### Accuracy with 95% error bars")
    fig = go.Figure(
        go.Bar(
            x=summary["Model"],
            y=summary["Accuracy"],
            error_y=dict(
                type="data",
                array=summary["High"] - summary["Accuracy"],
                arrayminus=summary["Accuracy"] - summary["Low"],
            ),
            text=[f"{a:.0f}%" for a in summary["Accuracy"]],
            textposition="outside",
        )
    )
    fig.update_layout(
        yaxis=dict(range=[0, 105], title="% correct"),
        height=380,
        margin=dict(t=20, b=20),
    )
    st.plotly_chart(fig, width="stretch")

with right:
    st.markdown("#### Accuracy by wording style")
    by_style = (df.groupby(["model", "style"])["correct"].mean() * 100).reset_index()
    fig = px.bar(
        by_style,
        x="style",
        y="correct",
        color="model",
        barmode="group",
        category_orders={"style": ["formal", "casual", "jargon"]},
        labels={"correct": "% correct", "style": "Wording style"},
    )
    fig.update_layout(yaxis=dict(range=[0, 105]), height=380, margin=dict(t=20, b=20))
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Each style has 20 questions, so a 5-point gap is just one question: treat small gaps as noise."
    )

st.markdown("#### What kind of mistakes?")
mistakes = df.groupby(["model", "status"]).size().reset_index(name="count")
fig = px.bar(
    mistakes,
    x="count",
    y="model",
    color="status",
    orientation="h",
    color_discrete_map={"correct": "#2e9e5b", "wrong": "#e0a100", "error": "#d64545"},
    category_orders={"status": ["correct", "wrong", "error"]},
)
fig.update_layout(
    height=220, margin=dict(t=10, b=10), yaxis_title=None, xaxis_title="answers"
)
st.plotly_chart(fig, width="stretch")
st.caption(
    "**wrong** = silent wrong answer (ran fine, wrong number)  ·  **error** = the SQL failed to run"
)

# ---------- Failure explorer ----------
st.markdown("---")
st.markdown("### 🔍 Where wording changed the answer")
flips = (
    df.groupby(["model", "qid"])["correct"]
    .agg(["min", "max"])
    .query("min != max")
    .reset_index()
)

if flips.empty:
    st.success("No flips: every model gave the same grade for all 3 wordings.")
else:
    labels = [
        f"{r.model}  ·  {r.qid}: {questions[r.qid]['versions']['formal']}"
        for r in flips.itertuples()
    ]
    choice = st.selectbox(
        f"{len(flips)} cases found. Pick one:",
        range(len(labels)),
        format_func=lambda i: labels[i],
    )
    pick = flips.iloc[choice]
    rows = df[(df["model"] == pick["model"]) & (df["qid"] == pick["qid"])]

    icons = {"correct": "✅", "wrong": "⚠️", "error": "❌"}
    for _, r in rows.iterrows():
        st.markdown(
            f"{icons.get(r['status'], '')} **{r['style']}** — “{r['question']}”  →  `{r['status']}`"
        )
        st.code(
            r["sql"] if isinstance(r["sql"], str) and r["sql"] else "(no SQL returned)",
            language="sql",
        )
        if isinstance(r["error"], str) and r["error"]:
            st.caption(f"Error: {r['error']}")
    with st.expander("Answer key (correct SQL)"):
        st.code(questions[pick["qid"]]["gold_sql"], language="sql")

# ---------- Method ----------
st.markdown("---")
with st.expander("How the test works"):
    st.markdown("""
- **Database:** a synthetic SQLite online shop (customers, products, orders, order items), generated with a fixed seed so anyone can rebuild it.
- **Questions:** 20 questions from easy to hard, each worded 3 ways. All 3 wordings share one answer key.
- **Models** got the table structure and business rules (e.g. revenue counts completed orders only), with temperature 0, so differences come from wording rather than randomness.
- **Grading:** each AI query is run on a read-only copy of the database and its result is compared with the answer key's result (numbers rounded to 2 decimals, row order ignored, extra columns allowed).
- **Error bars:** 95% bootstrap intervals, resampling whole questions.
- **Limits:** only 20 questions, so error bars are wide; some jargon (like "refund volume") can fairly be read two ways.
""")
