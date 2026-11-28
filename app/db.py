import os
from pathlib import Path

import psycopg2
import pandas as pd
from dotenv import load_dotenv

# Load database configuration from the root .env file
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def get_connection():
    return psycopg2.connect(
        host=os.getenv("PGHOST", "localhost"),
        port=os.getenv("PGPORT", "5432"),
        user=os.getenv("PGUSER", "postgres"),
        database=os.getenv("PGDATABASE", "tailor"),
        password=os.getenv("PGPASSWORD")
    )


def run_query(query, params=None):
    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(query, params)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
            return pd.DataFrame(rows, columns=columns)
    finally:
        conn.close()