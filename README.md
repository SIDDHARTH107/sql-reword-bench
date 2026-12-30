# 🔁 Same Question, Different Words

**Does AI still write the right SQL when you reword the question?**

A small, reproducible text-to-SQL benchmark built at Sundai Club (Dec 2026). Each business question is asked 3 ways (formal, casual, jargon), and every AI-written query is run and auto-graded against one answer key.

**Live demo:** [https://sql-reword-bench.streamlit.app/]

## Story and Architecture

<img width="1200" height="675" alt="sql_reword_bench_story1" src="https://github.com/user-attachments/assets/6022e2f7-a58b-46c0-b2f8-c23fe38ee8b5" />

<img width="1000" height="600" alt="sql_reword_bench_terminal" src="https://github.com/user-attachments/assets/620fbbcd-51dc-48a4-bc0a-9b8fdf9b8abd" />

## Key findings

| Model | Accuracy | 95% range | Same grade across all 3 wordings | Silent wrong answers | Broken SQL |
|---|---|---|---|---|---|
| qwen2.5-coder:7b | 80% | 67–93% | 70% of questions | 10 | 2 |
| llama3.2:3b | 47% | 30–65% | 65% of questions | 14 | 18 |

- Even the better model changed its grade on **3 in 10 questions** just because the question was reworded.
- Most of its mistakes were **silent wrong answers**: the SQL ran fine but returned the wrong number.
- The model ranking stayed the same across all wording styles.

## How it works

1. `create_db.py` builds a synthetic SQLite online shop (customers, products, orders, order items) with a fixed seed.
2. `questions.json` has 20 questions × 3 wordings, with one correct SQL query per question.
3. `ask_model.py` sends a question, the table structure, and the business rules to a model (temperature 0).
4. `run_benchmark.py` runs all 60 prompts per model on a read-only copy of the database and grades each result: **correct**, **wrong** (ran, wrong answer), or **error** (SQL failed).
5. `analyze.py` reports accuracy with bootstrap error bars, consistency, ranking flips, and mistake types.
6. `app.py` is the Streamlit demo.

Models were run locally with [Ollama](https://ollama.com), so the whole benchmark costs $0.

## Run it yourself

```
pip install pandas numpy openai streamlit plotly
ollama pull qwen2.5-coder:7b
ollama pull llama3.2:3b
python create_db.py
python run_benchmark.py
python analyze.py
streamlit run app.py
```

## Limitations

- Only 20 questions, so the error bars are wide.
- Some jargon (like "refund volume") can fairly be read two ways.
- Two small local models only; larger models are a natural next step.
