import os

import psycopg
from dotenv import load_dotenv

load_dotenv()
database_url: str = os.environ["DATABASE_URL"]

with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
    cur.execute("SELECT version();", prepare=False)
    row = cur.fetchone()
    if row is not None:
        print(row[0])
    else:
        print("nothing returned")

cur.close()
conn.close()
