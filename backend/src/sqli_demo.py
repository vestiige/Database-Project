"""
SQL injection demo for Assignment 5 (CS 4347).

The ticket search below takes three form fields (customer username, category,
status) and runs a SELECT. It exists twice:

  Part (a)  POST /api/sqli/vulnerable
            Builds the SQL text by pasting the form values into the string
            (the same mistake as the PHP example in the lecture slides).

  Part (b)  POST /api/sqli/safe
            The same query rewritten as a prepared statement: the SQL template
            and the data travel to the database separately, so the data can
            never be interpreted as SQL.

The vulnerable endpoint is INTENTIONALLY insecure. It is only meant to be run
on your own machine for the demo. To turn both endpoints off, set
SQLI_DEMO=0 in .env.
"""

import os

import psycopg
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from config import DATABASE_URL  # importing config also loads the .env file

DEMO_ENABLED = os.environ.get("SQLI_DEMO", "1") != "0"
MAX_ROWS = 200

router = APIRouter(prefix="/api/sqli", tags=["SQL injection demo"])


class TicketSearchInput(BaseModel):
    # Long limits on purpose: injected payloads are longer than normal input.
    username: str = Field(max_length=1000)
    category: str = Field(max_length=1000)
    status: str = Field(max_length=1000)


# Everything before the user-controlled values. The whole WHERE clause is kept
# on ONE line so that a "--" comment typed into a field hides the rest of it.
SELECT_PART = (
    "SELECT t.ticket_id, t.category, t.priority, t.status, m.username\n"
    "FROM Ticket t JOIN Member m ON t.customer_id = m.user_id\n"
    "WHERE "
)


def _check_enabled() -> None:
    if not DEMO_ENABLED:
        raise HTTPException(status_code=404, detail="SQL injection demo is disabled")


def _jsonable(value):
    """Rows can hold datetimes etc. (for example after a UNION): send them as text."""
    if value is None or isinstance(value, (int, float, str, bool)):
        return value
    return str(value)


# ---------------------------------------------------------------------------
# Part (a): VULNERABLE (string concatenation)
# ---------------------------------------------------------------------------
@router.post("/vulnerable", status_code=200)
async def search_tickets_vulnerable(input: TicketSearchInput):
    _check_enabled()

    # BAD: the user's text becomes part of the SQL statement itself.
    # `parts` remembers which pieces came from the user so the page can
    # highlight them; `query` is exactly what is sent to the database.
    parts = [
        (SELECT_PART + "m.username = '", False),
        (input.username, True),
        ("' AND t.category = '", False),
        (input.category, True),
        ("' AND t.status = '", False),
        (input.status, True),
        ("'", False),
    ]
    query = "".join(text for text, _ in parts)
    query_parts = [{"text": text, "user_input": user} for text, user in parts]

    try:
        # Containment so the demo cannot damage your data:
        #  * a separate connection whose transactions are READ ONLY
        #  * a 3 second statement timeout
        #  * binary=True makes psycopg use PostgreSQL's extended protocol, which
        #    refuses several statements in one string. So "; DROP TABLE ..." is
        #    rejected (the lecture notes the same for mysqli::query()).
        # An injected SELECT can still read ANY table, which is the point.
        async with await psycopg.AsyncConnection.connect(DATABASE_URL) as conn:
            await conn.set_read_only(True)
            async with conn.cursor() as cur:
                await cur.execute("SET LOCAL statement_timeout = 3000")
                await cur.execute(query, binary=True)  # type: ignore[arg-type]
                rows = await cur.fetchmany(MAX_ROWS)
                columns = [col.name for col in (cur.description or [])]
    except psycopg.Error as error:
        # Showing database errors helps an attacker probe the query (slide 26).
        return {
            "query": query,
            "query_parts": query_parts,
            "columns": [],
            "rows": [],
            "error": str(error).strip(),
        }

    return {
        "query": query,
        "query_parts": query_parts,
        "columns": columns,
        "rows": [[_jsonable(v) for v in row] for row in rows],
        "error": None,
    }


# ---------------------------------------------------------------------------
# Part (b): SAFE (prepared statement)
# ---------------------------------------------------------------------------
# The statement template: %s marks where data goes. The values are NOT in this text.
SAFE_QUERY = (
    SELECT_PART + "m.username = %s AND t.category = %s AND t.status = %s"
)


@router.post("/safe", status_code=200)
async def search_tickets_safe(request: Request, input: TicketSearchInput):
    _check_enabled()

    params = (input.username, input.category, input.status)

    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        # prepare=True: PostgreSQL parses and plans the template first
        # (PREPARE), then the three values are bound to it as DATA and the
        # statement is executed. Code and data use separate channels.
        await cur.execute(SAFE_QUERY, params, prepare=True)
        rows = await cur.fetchmany(MAX_ROWS)
        columns = [col.name for col in (cur.description or [])]

    return {
        "query": SAFE_QUERY,
        "params": list(params),
        "columns": columns,
        "rows": [[_jsonable(v) for v in row] for row in rows],
        "error": None,
    }
