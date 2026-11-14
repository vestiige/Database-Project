import os
from pathlib import Path
from typing import LiteralString, cast

import psycopg
from dotenv import load_dotenv

load_dotenv()
database_url: str = os.environ["DATABASE_URL"]

sql_str = Path("setup/create.sql").read_text()
sql = cast(LiteralString, sql_str)

with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
    cur.execute(sql, prepare=False)

cur.close()
conn.close()
