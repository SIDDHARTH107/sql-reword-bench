"""Step 4: Ask an AI model to write SQL for a question, then run that SQL on shop.db.
Works with local Ollama models (free, unlimited) and free cloud providers.
"""

import os
import re
import sqlite3
from openai import OpenAI

# Where each provider lives, and which environment variable holds its key.
PROVIDERS = {
    "ollama": ("http://localhost:11434/v1", None),  # runs on your laptop, no key
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "cerebras": ("https://api.cerebras.ai/v1", "CEREBRAS_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
}
_clients = {}


def get_client(provider):
    if provider not in _clients:
        base_url, key_name = PROVIDERS[provider]
        api_key = os.environ[key_name] if key_name else "ollama"
        _clients[provider] = OpenAI(base_url=base_url, api_key=api_key, timeout=300)
    return _clients[provider]


# What the model is told: the table structure plus the business rules.
SYSTEM_PROMPT = """You write SQL for a SQLite database of an online shop.

Tables:
- customers(customer_id, name, city, region, signup_date)   -- signup_date is 'YYYY-MM-DD' text
- products(product_id, product_name, category, price)
- orders(order_id, customer_id, order_date, status)          -- order_date is 'YYYY-MM-DD' text;
                                                              -- status is 'completed', 'cancelled' or 'refunded'
- order_items(order_item_id, order_id, product_id, quantity, unit_price)

Business rules:
- Revenue (also called sales or money made) = SUM(quantity * unit_price) from order_items,
  counting only orders whose status is 'completed'.
- Counts of orders include every status unless the question says otherwise.
- Round money values and percentages to 2 decimal places.

Reply with exactly one SQLite query and nothing else. Return only the columns the question asks for."""


def clean_sql(text):
    """Pull the SQL out of the reply, removing ```sql fences if the model added them."""
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match:
        text = match.group(1)
    return text.strip().rstrip(";")


def get_sql(provider, model, question):
    response = get_client(
        provider
    ).chat.completions.create(
        model=model,
        temperature=0,  # same input -> (almost) same output, so only the wording changes things
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ],
    )
    return clean_sql(response.choices[0].message.content or "")


if __name__ == "__main__":
    PROVIDER = "ollama"
    MODEL = "qwen2.5-coder:7b"
    question = "how much did we make in 2025"

    sql = get_sql(PROVIDER, MODEL, question)
    print("Question:", question)
    print("AI's SQL:", sql)

    conn = sqlite3.connect("shop.db")
    print("Result:  ", conn.execute(sql).fetchall())
    print(
        "Correct: ",
        conn.execute(
            "SELECT ROUND(SUM(oi.quantity * oi.unit_price), 2) FROM orders o "
            "JOIN order_items oi ON o.order_id = oi.order_id "
            "WHERE o.status = 'completed' AND o.order_date LIKE '2025%'"
        ).fetchall(),
    )
