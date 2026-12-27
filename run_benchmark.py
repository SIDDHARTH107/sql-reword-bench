"""Step 5: Run all 60 prompts on every model, grade each answer, save to results.csv.
Safe to stop and restart: answers already in results.csv are skipped.
"""

import csv
import json
import os
import sqlite3
import time
from itertools import permutations

from ask_model import get_sql

# Which models to test: (provider, model id). Add a cloud model here later.
MODELS = [
    ("ollama", "qwen2.5-coder:7b"),
    ("ollama", "llama3.2:3b"),
    # ("groq", "PASTE_GROQ_MODEL_ID"),
]
RESULTS_FILE = "results.csv"
FIELDS = [
    "provider",
    "model",
    "qid",
    "difficulty",
    "style",
    "question",
    "sql",
    "status",
    "error",
    "seconds",
]

# Read-only connection: an AI query can never change or delete your data.
db = sqlite3.connect("file:shop.db?mode=ro", uri=True)


def normalize(value):
    """Make values comparable: round numbers, tidy text."""
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    if value is None:
        return None
    return str(value).strip().lower()


def as_rows(rows):
    """Normalize every value and sort the rows, so row order doesn't matter."""
    return sorted([tuple(normalize(v) for v in row) for row in rows], key=repr)


def results_match(gold_rows, ai_rows):
    """True if the AI's rows contain the gold answer.
    Extra columns are allowed (e.g. a name next to the requested ID); extra or missing rows are not."""
    gold = as_rows(gold_rows)
    if len(gold) != len(ai_rows):
        return False
    if not gold:
        return True
    gold_width, ai_width = len(gold[0]), len(ai_rows[0])
    if ai_width < gold_width or ai_width > 6:
        return False
    for cols in permutations(range(ai_width), gold_width):
        if as_rows([[row[c] for c in cols] for row in ai_rows]) == gold:
            return True
    return False


def grade(gold_sql, ai_sql):
    """Returns (status, error). status is 'correct', 'wrong' (ran but wrong answer) or 'error'."""
    gold_rows = db.execute(gold_sql).fetchall()
    try:
        ai_rows = db.execute(ai_sql).fetchall()
    except Exception as e:
        return "error", str(e)[:200]
    return ("correct" if results_match(gold_rows, ai_rows) else "wrong"), ""


def already_done():
    if not os.path.exists(RESULTS_FILE):
        return set()
    with open(RESULTS_FILE, newline="", encoding="utf-8") as f:
        return {(r["model"], r["qid"], r["style"]) for r in csv.DictReader(f)}


def main():
    questions = json.load(open("questions.json", encoding="utf-8"))
    done = already_done()
    new_file = not os.path.exists(RESULTS_FILE)

    with open(RESULTS_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()

        for provider, model in MODELS:
            print(f"\n=== {model} ===")
            for q in questions:
                for style, question in q["versions"].items():
                    if (model, q["id"], style) in done:
                        continue
                    start = time.time()
                    try:
                        sql = get_sql(provider, model, question)
                        status, error = grade(q["gold_sql"], sql)
                    except Exception as e:  # the API call itself failed
                        sql, status, error = "", "error", f"API: {str(e)[:180]}"
                    seconds = round(time.time() - start, 1)

                    writer.writerow(
                        {
                            "provider": provider,
                            "model": model,
                            "qid": q["id"],
                            "difficulty": q["difficulty"],
                            "style": style,
                            "question": question,
                            "sql": sql,
                            "status": status,
                            "error": error,
                            "seconds": seconds,
                        }
                    )
                    f.flush()  # save after every answer
                    print(f"{q['id']} {style:<7} {status:<8} ({seconds}s)")

                    if provider != "ollama":
                        time.sleep(3)  # stay under free-tier per-minute limits

    print(f"\nDone! Results saved to {RESULTS_FILE}")


if __name__ == "__main__":
    main()
