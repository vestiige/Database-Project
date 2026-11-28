# Database Project
## Requirements
- PostgreSQL database (local or cloud)
  - Even for cloud, install the Command Line Tools at a minimum
- Python 3.10 or later

## Database Setup
1. Clone this repository
2. Create a `.env` file in the project's root directory
3. In `.env`, add a line with `DATABASE_URL="connection_string"`. Replace `connection_string` with your database connection URL
4. In `.env`, add a line with `JWT_SECRET="secret_key"`. Replace `secret_key` with any key from https://jwtsecretkeygenerator.com/
5. Install dependencies with `pip install -r setup/requirements.txt`
6. Run `python setup/test_connection.py` (there should be no errors)

## Create Tables
Run `python setup/create_tables.py` and check your database to make sure the tables were created. Prints nothing on success.

## Load Data
Run `python setup/load_data.py` and check your database to make sure data was inserted. Prints the command output.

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
