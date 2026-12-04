# Database Project
## Requirements
- PostgreSQL database (local or cloud)
  - Even for cloud, install the Command Line Tools at a minimum
- Python 3.10 or later

## Database Setup
1. Clone this repository
2. Create a `.env` file in the project's root directory
3. In `.env`, add a line with `DATABASE_URL="connection_string"`. Replace `connection_string` with your database connection URL
4. In `.env`, add a line with `JWT_KEY="secret_key"`. Replace `secret_key` with any key from https://jwtsecretkeygenerator.com/

## Create Tables, Load Data, and Drop Tables
Run `setup/main.py` and choose the option you want. The password for all the default accounts is set to their username. For example, the password for the "admin" account is "admin".

### pip
```bash
pip install -r setup/requirements.txt
python setup/main.py
```

### uv
```bash
uv run setup/main.py
```

## Backend setup
Run the command(s) below based on your package manager. If you normally use `pip install`, your package manager is pip. When the server starts running, visit http://localhost:8000/test_connection to make sure your database connected successfully.

### pip
> These instructions should work, but they have not been tested.
```bash
pip install -r backend/requirements.txt
uvicorn main:app --app-dir backend/src --reload --log-level warning
```

### uv
```bash
uv --directory backend run uvicorn main:app --app-dir src --reload --log-level warning
```

## Frontend setup
After getting the backend running, open a new terminal, navigate to the root directory, and run this command: 
```bash
python3 frontend/serve.py
```

Once you get the frontend running, go to http://localhost:5500/index.html in your browser.

## SQL Injection Demo (Assignment 5)
This page shows the same ticket search built two ways: (a) by pasting the typed text into the SQL string (vulnerable), and (b) as a prepared statement (safe). Both forms search tickets by customer username, category and status.

### Run it
1. Finish **Database Setup** above (`.env` with `DATABASE_URL` and `JWT_KEY`).
2. Create and load the database: run `python setup/main.py`, choose **1** (create tables), then run it again and choose **2** (load sample data). **The demo returns nothing if the data is not loaded.**
3. Start the backend (see **Backend setup**) and the frontend (see **Frontend setup**).
4. Open http://localhost:5500/sqli_demo.html (or click **SQL Injection Demo** on the home page).

### Check that it works
Press **1. Normal search**, then **Search** in both panels. Each should return 1 row (customer `user1`, category `test`, status `open`). If you get 0 rows, the sample data is probably not loaded (step 2) or `.env` points at a different database.

### Part (a): the injection
Press each example button, which fills in both forms, then press **Search** in the red panel (vulnerable) and the green panel (prepared statement) and compare:

| Example | What it shows | Vulnerable | Prepared statement |
|---|---|---|---|
| 1. Normal search | All three fields correct | 1 row | 1 row |
| 2. `user1' --` | `--` comments out the category and status checks, so a ticket is found with two wrong fields | returns the ticket | 0 rows |
| 3. `' OR 1=1 --` | WHERE clause is always true | every ticket | 0 rows |
| 4. `' OR '1'='1` in status | Always-true condition without a comment | every ticket | 0 rows |
| 5. UNION | Reads another table through the ticket search (emails, usernames, password hashes) | Member rows | 0 rows |
| 6. `'` | Syntax error is shown, which helps an attacker probe | database error | 0 rows, no error |

The page shows the exact SQL sent to the database, with the typed text highlighted.

### Part (b): the fix
The prepared version is `POST /api/sqli/safe` in `backend/src/sqli_demo.py`. The SQL template (`... WHERE m.username = %s AND t.category = %s AND t.status = %s`) is sent to PostgreSQL first, and the three values are sent separately as data, so they can never change the structure of the query.


### Troubleshooting
- **No rows for any search:** sample data not loaded. Run `python setup/main.py` and choose **2**.
- **`KeyError` / `JWT_KEY was not found`:** `.env` is missing or is not in the project root.
- **`No module named 'security'`:** start the backend with `--app-dir backend/src` exactly as shown in **Backend setup**.
- **Network error on the page:** the backend must be running on port 8000 and the frontend on port 5500.
- **Duplicate key error when loading data:** the data is already loaded. This is harmless.
