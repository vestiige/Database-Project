# Database Project
## Requirements
- PostgreSQL database (local or cloud)
- Python 3.10 or later

## Setup
1. Clone this repository
2. Create a `.env` file in the project's root directory
3. In `.env`, add a line with `DATABASE_URL="connection_string"`. Replace `connection_string` with your database connection URL
4. Install dependencies with `pip install -r setup/requirements.txt`
5. Run `python setup/test_connection.py` (there should be no errors)

## Create Tables
Run `python setup/create_tables.py` and check your database to make sure the tables were created. Prints nothing on success.

## Load Data
Work in progress...
