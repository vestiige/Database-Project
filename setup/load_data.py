# Important: Required PostgreSQL Command Line Tools
import os
import subprocess

from dotenv import load_dotenv

load_dotenv()
database_url: str = os.environ["DATABASE_URL"]

subprocess.run(
    [
        "psql",
        "-X",
        database_url,
        "-f",
        "setup/load.sql",
    ],
    check=True,
)
