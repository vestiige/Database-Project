# Important: Required PostgreSQL Command Line Tools
import os
import subprocess

from dotenv import load_dotenv

load_dotenv()
database_url: str = os.environ["DATABASE_URL"]

print("What do you want to run?")
print("1. create.sql (create tables)")
print("2. load.sql (load data input tables)")
print("3. drop.sql (drops all tables)")
print("4. Show database version to test your connection")
print("5. Quit")

i = input("Enter 1, 2, 3, 4, or 5: ").strip()

files = {
    "1": "setup/SQL/create.sql",
    "2": "setup/SQL/load.sql",
    "3": "setup/SQL/drop.sql",
}

if i in files:
    subprocess.run(
        [
            "psql",
            "-X",
            database_url,
            "-f",
            files[i],
        ],
        check=True,
    )
elif i == "4":
    subprocess.run(
        [
            "psql",
            "-X",
            database_url,
            "-c",
            "SELECT version();",
        ],
        check=True,
    )
elif i == "5":
    pass
else:
    print("Invalid choice")
