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
python3 -m http.server 5500 --directory frontend
```

Once you get the frontend running, go to `http://localhost:5500/index.html` in your browser. 
