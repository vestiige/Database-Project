from contextlib import asynccontextmanager
from typing import Annotated

import jwt
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg_pool import AsyncConnectionPool
from fastapi.middleware.cors import CORSMiddleware

import security
from config import DATABASE_URL
from schemas import *
from sqli_demo import router as sqli_demo_router

bearer_scheme = HTTPBearer(auto_error=False)
Credentials = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(bearer_scheme),
]


async def get_user_id(credentials: Credentials) -> int:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        data = security.decode_access_token(credentials.credentials)
        return int(data["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


UserId = Annotated[int, Depends(get_user_id)]

# ---------------------------------------------------------------------------
# Small shared checks. Every endpoint below still runs its own SQL; these only
# hold the authorisation patterns that were repeated word for word.
# ---------------------------------------------------------------------------


async def require_admin(cur, user_id: int) -> None:
    """Reject the request unless this user is an administrator."""
    await cur.execute("SELECT 1 FROM Administrator WHERE user_id = %s", (user_id,))
    if await cur.fetchone() is None:
        raise HTTPException(status_code=403, detail="Admins only")


async def require_ticket_editor(cur, ticket_id: int, user_id: int) -> None:
    """Reject unless this user is assigned to the ticket, or is an administrator."""
    await cur.execute(
        """
        SELECT EXISTS (
            SELECT 1 FROM AssignedTo WHERE ticket_id = %s AND support_id = %s
        ) OR EXISTS (
            SELECT 1 FROM Administrator WHERE user_id = %s
        )
        """,
        (ticket_id, user_id, user_id),
    )
    if not (await cur.fetchone())[0]:
        raise HTTPException(status_code=403, detail="Must be assigned to this ticket")


async def ticket_access(cur, ticket_id: int, user_id: int):
    """Return (status, is_member) for a ticket, or raise 404 if it does not exist.

    is_member covers everyone allowed to see a ticket: the customer who opened
    it, a staff member assigned to it, and any administrator.
    """
    await cur.execute(
        """
        SELECT t.status,
               t.customer_id = %s
               OR EXISTS (
                   SELECT 1 FROM AssignedTo a
                   WHERE a.ticket_id = t.ticket_id AND a.support_id = %s
               )
               OR EXISTS (SELECT 1 FROM Administrator WHERE user_id = %s)
        FROM Ticket t
        WHERE t.ticket_id = %s
        """,
        (user_id, user_id, user_id, ticket_id),
    )
    row = await cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return row[0], row[1]


def ticket_summary(row) -> dict:
    """Shape a Ticket row the way every ticket list returns it.

    Row order must be: ticket_id, category, priority, status, created_at, updated_at.
    """
    return {
        "ticket_id": row[0],
        "category": row[1],
        "priority": row[2],
        "status": row[3],
        "created_at": row[4].isoformat(),
        "updated_at": row[5].isoformat(),
    }



@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = AsyncConnectionPool(
        conninfo=DATABASE_URL,
        open=False,
    )

    try:
        await pool.open()
        await pool.wait(timeout=10)
        app.state.db_pool = pool
        print("\nBackend is running at http://localhost:8000/")
        print(
            "Important: http://localhost:8000/docs is up for the demonstration. Normally, it is diabled in production."
        )
        yield

    # close on program end
    finally:
        await pool.close()


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5500"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Assignment 5: SQL injection demo (vulnerable + prepared statement versions)
app.include_router(sqli_demo_router)

@app.get("/test_connection", status_code=200)
async def test_connection(request: Request):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        await cur.execute("SELECT version();")
        row = await cur.fetchone()

    if row is None:
        return {"error": "Unable to get the version."}

    return {"version": row[0]}


@app.post("/api/login", status_code=200)
async def login(request: Request, input: LoginInput):
    identifier = input.identifier.strip().lower()

    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT user_id, password_hash
            FROM Member
            WHERE email = %s OR username = %s
            """,
            (identifier, identifier),
        )
        row = await cur.fetchone()

    # no account or invalid password
    if row is None or not await security.verify_password(row[1], input.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    return {
        "access_token": security.create_access_token(row[0]),
        "token_type": "bearer",
    }


@app.post("/api/create_customer", status_code=201)
async def create_customer(request: Request, input: CreateCustomerInput):
    email = input.email.strip().lower()
    username = input.username.strip().lower()

    if not username:
        raise HTTPException(status_code=422, detail="Username cannot be blank")
    if not email:
        raise HTTPException(status_code=422, detail="Email cannot be blank")

    password_hash = await security.hash_password(input.password)

    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            await cur.execute(
                """
                INSERT INTO Member (email, username, password_hash)
                VALUES (%s, %s, %s)
                RETURNING user_id
                """,
                (email, username, password_hash),
            )
            user_id = (await cur.fetchone())[0]

            await cur.execute(
                "INSERT INTO Customer (user_id) VALUES (%s)",
                (user_id,),
            )

    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="Email or username is already registered",
        )

    return {
        "access_token": security.create_access_token(user_id),
        "token_type": "bearer",
    }


@app.get("/api/profile", status_code=200)
async def get_profile(request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT
                m.user_id,
                m.email,
                m.username,
                CASE
                    WHEN a.user_id IS NOT NULL THEN 'administrator'
                    WHEN s.user_id IS NOT NULL THEN 'customer_support'
                    WHEN c.user_id IS NOT NULL THEN 'customer'
                    ELSE 'unknown'
                END AS role,
                d.department_id,
                d.department_name,
                manager.user_id,
                manager.username
            FROM Member m
            LEFT JOIN Customer c
                ON m.user_id = c.user_id
            LEFT JOIN Staff s
                ON m.user_id = s.user_id
            LEFT JOIN Administrator a
                ON m.user_id = a.user_id
            LEFT JOIN Department d
                ON s.department_id = d.department_id
            LEFT JOIN Member manager
                ON d.manager_id = manager.user_id
            WHERE m.user_id = %s
            """,
            (user_id,),
        )
        row = await cur.fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Account not found")

    department = None

    if row[4] is not None:
        manager = None

        if row[6] is not None:
            manager = {
                "user_id": row[6],
                "username": row[7],
            }

        department = {
            "department_id": row[4],
            "department_name": row[5],
            "manager": manager,
        }

    return {
        "user_id": row[0],
        "email": row[1],
        "username": row[2],
        "role": row[3],
        "department": department,
    }

@app.patch("/api/profile/change_password", status_code=200)
async def change_password(
    request: Request, input: ChangePasswordInput, user_id: UserId
):
    # transaction so the read + update are atomic
    async with (
        request.app.state.db_pool.connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        # fetch the stored hash to verify the current password
        await cur.execute(
            "SELECT password_hash FROM Member WHERE user_id = %s",
            (user_id,),
        )
        row = await cur.fetchone()

        if row is None:
            raise HTTPException(status_code=401, detail="Account not found")

        # reject if the current password doesn't match
        if not await security.verify_password(row[0], input.current_password):
            raise HTTPException(status_code=401, detail="Current password is incorrect")

        # store the new password as a hash
        new_hash = await security.hash_password(input.new_password)
        await cur.execute(
            "UPDATE Member SET password_hash = %s WHERE user_id = %s",
            (new_hash, user_id),
        )

    return {"detail": "Password changed"}


# status is the ticket status: /api/customer/tickets?status=open
@app.get("/api/customer/tickets", status_code=200)
async def list_customer_tickets(
    request: Request, user_id: UserId, status: str | None = None
):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT t.ticket_id, t.category, t.priority, t.status, t.created_at, t.updated_at
            FROM Ticket t
            WHERE t.customer_id = %s
            AND (%s::text IS NULL OR t.status = %s)
            ORDER BY t.created_at DESC
            """,
            (user_id, status, status),
        )
        rows = await cur.fetchall()

    return [ticket_summary(row) for row in rows]


@app.post("/api/customer/tickets", status_code=201)
async def create_ticket(request: Request, input: CreateTicketInput, user_id: UserId):
    # Validate priority
    if input.priority not in ("low", "medium", "high", "critical"):
        raise HTTPException(status_code=422, detail="Invalid priority")

    async with (
        request.app.state.db_pool.connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        # Make sure the user is a customer
        await cur.execute(
            "SELECT 1 FROM Customer WHERE user_id = %s",
            (user_id,),
        )
        if await cur.fetchone() is None:
            raise HTTPException(
                status_code=403,
                detail="Only customers can create tickets",
            )

        # Create the ticket
        await cur.execute(
            """
            INSERT INTO Ticket (category, priority, customer_id)
            VALUES (%s, %s, %s)
            RETURNING ticket_id
            """,
            (input.category, input.priority, user_id),
        )
        ticket_id = (await cur.fetchone())[0]

        # Save the initial description as a message
        await cur.execute(
            """
            INSERT INTO Message (ticket_id, content, sender_id)
            VALUES (%s, %s, %s)
            """,
            (ticket_id, input.description, user_id),
        )

    return {
        "ticket_id": ticket_id,
        "detail": "Ticket created successfully",
    }


@app.get("/api/staff/tickets", status_code=200)
async def list_staff_tickets(
    request: Request, user_id: UserId, status: str | None = None
):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        # tickets this staff member is assigned to, optionally filtered by status
        await cur.execute(
            """
            SELECT t.ticket_id, t.category, t.priority, t.status, t.created_at, t.updated_at
            FROM Ticket t JOIN AssignedTo a ON t.ticket_id = a.ticket_id
            WHERE a.support_id = %s
            AND (%s::text IS NULL OR t.status = %s)
            ORDER BY t.created_at DESC
            """,
            (user_id, status, status),
        )
        rows = await cur.fetchall()

    return [ticket_summary(row) for row in rows]


@app.get("/api/staff/tickets/available", status_code=200)
async def list_available_tickets(request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        # open / in-progress tickets this staff member is NOT already on
        await cur.execute(
            """
            SELECT t.ticket_id, t.category, t.priority, t.status, t.created_at, t.updated_at
            FROM Ticket t
            WHERE t.status IN ('open', 'in progress')
            AND NOT EXISTS (
                SELECT 1 FROM AssignedTo a
                WHERE a.ticket_id = t.ticket_id AND a.support_id = %s
            )
            ORDER BY t.created_at DESC
            """,
            (user_id,),
        )
        rows = await cur.fetchall()

    return [ticket_summary(row) for row in rows]


@app.get("/api/tickets/{ticket_id}", status_code=200)
async def get_ticket(ticket_id: int, request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT ticket_id, category, priority, status, created_at, updated_at, closed_at, customer_id
            FROM Ticket WHERE ticket_id = %s
            """,
            (ticket_id,),
        )
        row = await cur.fetchone()

        if row is None:
            raise HTTPException(status_code=404, detail="Ticket not found")

        # Only the owning customer or a staff member may view a ticket.
        # Administrator rows reference Staff, so checking Staff covers admins too.
        if row[7] != user_id:
            await cur.execute("SELECT 1 FROM Staff WHERE user_id = %s", (user_id,))
            if await cur.fetchone() is None:
                raise HTTPException(
                    status_code=403, detail="Not allowed to view this ticket"
                )

    # closed_at is only set once the ticket is closed
    return {
        **ticket_summary(row),
        "closed_at": row[6].isoformat() if row[6] else None,
    }


@app.get("/api/tickets/{ticket_id}/messages", status_code=200)
async def list_ticket_messages(ticket_id: int, request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        # the customer who opened it, assigned staff, or an admin may read it
        _, is_member = await ticket_access(cur, ticket_id, user_id)
        if not is_member:
            raise HTTPException(status_code=403, detail="Not part of this ticket")

        # messages oldest-first, with the sender's username for display
        await cur.execute(
            """
            SELECT m.message_id, m.content, m.created_at, sender.user_id, sender.username
            FROM Message m JOIN Member sender ON m.sender_id = sender.user_id
            WHERE m.ticket_id = %s
            ORDER BY m.created_at
            """,
            (ticket_id,),
        )
        rows = await cur.fetchall()

    return [
        {
            "message_id": row[0],
            "content": row[1],
            "created_at": row[2].isoformat(),
            "sender_id": row[3],
            "sender_username": row[4],
        }
        for row in rows
    ]


@app.post("/api/tickets/{ticket_id}/messages", status_code=201)
async def send_ticket_message(
    ticket_id: int, request: Request, input: SendMessageInput, user_id: UserId
):
    async with (
        request.app.state.db_pool.connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        # same membership rule as reading, plus the closed-ticket rule below
        status, is_member = await ticket_access(cur, ticket_id, user_id)
        if not is_member:
            raise HTTPException(status_code=403, detail="Not part of this ticket")
        # no new messages on a closed ticket
        if status == "closed":
            raise HTTPException(status_code=403, detail="Ticket is closed")

        await cur.execute(
            "INSERT INTO Message (ticket_id, content, sender_id) VALUES (%s, %s, %s) RETURNING message_id",
            (ticket_id, input.content, user_id),
        )
        message_id = (await cur.fetchone())[0]

    return {"message_id": message_id}


@app.patch("/api/tickets/{ticket_id}/priority", status_code=200)
async def change_ticket_priority(
    ticket_id: int, request: Request, input: ChangeTicketPriorityInput, user_id: UserId
):
    async with (
        request.app.state.db_pool.connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        await require_ticket_editor(cur, ticket_id, user_id)

        await cur.execute(
            "UPDATE Ticket SET priority = %s, updated_at = LOCALTIMESTAMP WHERE ticket_id = %s",
            (input.priority, ticket_id),
        )

    return {"detail": "Priority updated"}


@app.patch("/api/tickets/{ticket_id}/status", status_code=200)
async def change_ticket_status(
    ticket_id: int, request: Request, input: ChangeTicketStatusInput, user_id: UserId
):
    async with (
        request.app.state.db_pool.connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        await require_ticket_editor(cur, ticket_id, user_id)

        # closed_at must be set iff status is 'closed' (enforced by a table CHECK)
        await cur.execute(
            """
            UPDATE Ticket
            SET status = %s,
                closed_at = CASE WHEN %s = 'closed' THEN LOCALTIMESTAMP ELSE NULL END,
                updated_at = LOCALTIMESTAMP
            WHERE ticket_id = %s
            """,
            (input.status, input.status, ticket_id),
        )

    return {"detail": "Status updated"}


@app.post("/api/tickets/{ticket_id}/join", status_code=201)
async def staff_join_ticket(ticket_id: int, request: Request, user_id: UserId):
    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            # only support staff can be assigned to tickets
            await cur.execute("SELECT 1 FROM CustomerSupport WHERE user_id = %s", (user_id,))
            if await cur.fetchone() is None:
                raise HTTPException(status_code=403, detail="Only support staff can join tickets")

            await cur.execute(
                "INSERT INTO AssignedTo (ticket_id, support_id) VALUES (%s, %s)",
                (ticket_id, user_id),
            )
            # a ticket with at least one staff member is 'in progress'
            await cur.execute(
                "UPDATE Ticket SET status = 'in progress', updated_at = LOCALTIMESTAMP WHERE ticket_id = %s AND status = 'open'",
                (ticket_id,),
            )

    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Already joined this ticket")
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return {"detail": "Joined ticket"}


@app.post("/api/tickets/{ticket_id}/add-manager", status_code=201)
async def add_manager_to_ticket(ticket_id: int, request: Request, user_id: UserId):
    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            # find the manager of the caller's own department
            await cur.execute(
                """
                SELECT d.manager_id
                FROM Staff s JOIN Department d ON s.department_id = d.department_id
                WHERE s.user_id = %s
                """,
                (user_id,),
            )
            row = await cur.fetchone()
            if row is None:
                raise HTTPException(status_code=403, detail="Only staff can add a manager")
            manager_id = row[0]
            if manager_id is None:
                raise HTTPException(status_code=404, detail="Your department has no manager")

            await cur.execute(
                "INSERT INTO AssignedTo (ticket_id, support_id) VALUES (%s, %s)",
                (ticket_id, manager_id),
            )
            await cur.execute(
                "UPDATE Ticket SET status = 'in progress', updated_at = LOCALTIMESTAMP WHERE ticket_id = %s AND status = 'open'",
                (ticket_id,),
            )

    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Manager is already on this ticket")
    except psycopg.errors.ForeignKeyViolation:
        # manager must be a support agent (AssignedTo references CustomerSupport), or ticket missing
        raise HTTPException(status_code=409, detail="Manager is not a support agent, or ticket not found")

    return {"detail": "Manager added"}


# for create_staff_member
@app.get("/api/departments", status_code=200)
async def list_departments(request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        # only admins create staff, so only admins need the department list
        await require_admin(cur, user_id)

        await cur.execute(
            "SELECT department_id, department_name FROM Department ORDER BY department_name"
        )
        rows = await cur.fetchall()

    return [{"department_id": row[0], "department_name": row[1]} for row in rows]


@app.post("/api/admin/staff", status_code=201)
async def create_staff_member(
    request: Request, input: CreateStaffInput, user_id: UserId
):
    email = input.email.strip().lower()
    username = input.username.strip().lower()

    if not username:
        raise HTTPException(status_code=422, detail="Username cannot be blank")
    if not email:
        raise HTTPException(status_code=422, detail="Email cannot be blank")

    if input.role not in ("customer_support", "administrator"):
        raise HTTPException(status_code=422, detail="Invalid staff role")

    password_hash = await security.hash_password(input.password)

    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            await require_admin(cur, user_id)

            # Create the member account
            await cur.execute(
                """
                INSERT INTO Member (email, username, password_hash)
                VALUES (%s, %s, %s)
                RETURNING user_id
                """,
                (email, username, password_hash),
            )
            new_id = (await cur.fetchone())[0]

            # Add the user to Staff
            await cur.execute(
                """INSERT INTO Staff (user_id, department_id, reports_to)
                VALUES (%s, %s, %s)""",
                (new_id, input.department_id, input.manager_id),
            )

            # Add the appropriate role
            if input.role == "customer_support":
                await cur.execute(
                    "INSERT INTO CustomerSupport (user_id) VALUES (%s)",
                    (new_id,)
                )
            else:
                await cur.execute(
                    "INSERT INTO Administrator (user_id) VALUES (%s)",
                    (new_id,)
                )

    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="Email or username is already registered"
        )
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(
            status_code=422,
            detail="Department does not exist"
        )

    return {
        "user_id": new_id,
        "role": input.role
    }


@app.get("/api/admin/ticket-counts", status_code=200)
async def get_ticket_counts(request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        await require_admin(cur, user_id)

        await cur.execute("SELECT status, COUNT(*) FROM Ticket GROUP BY status")
        rows = await cur.fetchall()

    # always return all three keys, even when a status has zero tickets
    counts = {"open": 0, "in progress": 0, "closed": 0}
    for status_value, count in rows:
        counts[status_value] = count
    return counts

@app.get("/api/admin/tickets", status_code=200)
async def list_all_tickets(request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:

        await require_admin(cur, user_id)

        # Retrieve all tickets
        await cur.execute(
            """
            SELECT
                t.ticket_id,
                t.category,
                t.priority,
                t.status,
                t.created_at,
                t.updated_at
            FROM Ticket t
            ORDER BY t.created_at DESC
            """
        )

        rows = await cur.fetchall()

    return [ticket_summary(row) for row in rows]

@app.get("/api/admin/managers", status_code=200)
async def list_managers(request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:

        await require_admin(cur, user_id)

        # Get department managers
        await cur.execute(
            """
            SELECT
                s.user_id,
                m.username,
                d.department_name
            FROM Department d
            JOIN Staff s ON s.user_id = d.manager_id
            JOIN Member m ON m.user_id = s.user_id
            ORDER BY m.username
            """
        )

        rows = await cur.fetchall()

    return [
        {
            "user_id": row[0],
            "username": row[1],
            "department": row[2]
        }
        for row in rows
    ]


# ---------------------------------------------------------------------------
# UPDATE / DELETE operations
#
# Customer, CustomerSupport, Administrator and AssignedTo hold nothing but a
# primary key, so there is no column to UPDATE: for those tables the row either
# exists or it does not, and INSERT / DELETE is the whole story (joining or
# leaving a ticket, granting or revoking a role).
# ---------------------------------------------------------------------------


@app.patch("/api/profile", status_code=200)
async def update_profile(request: Request, input: UpdateProfileInput, user_id: UserId):
    # normalise the same way account creation does
    email = input.email.strip().lower() if input.email is not None else None
    username = input.username.strip().lower() if input.username is not None else None

    if email is None and username is None:
        raise HTTPException(status_code=422, detail="Nothing to update")
    if email == "":
        raise HTTPException(status_code=422, detail="Email cannot be blank")
    if username == "":
        raise HTTPException(status_code=422, detail="Username cannot be blank")

    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            # COALESCE keeps the existing value when a field was not sent,
            # which avoids building the SQL string at runtime
            await cur.execute(
                """
                UPDATE Member
                SET email = COALESCE(%s::varchar, email),
                    username = COALESCE(%s::varchar, username)
                WHERE user_id = %s
                """,
                (email, username, user_id),
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=401, detail="Account not found")

    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=409, detail="Email or username is already registered"
        )

    return {"detail": "Profile updated"}


@app.delete("/api/admin/staff/{staff_id}", status_code=200)
async def delete_staff_member(staff_id: int, request: Request, user_id: UserId):
    # an admin deleting themselves would lock the role out of the system
    if staff_id == user_id:
        raise HTTPException(status_code=409, detail="Cannot delete your own account")

    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            await require_admin(cur, user_id)

            await cur.execute("SELECT 1 FROM Staff WHERE user_id = %s", (staff_id,))
            if await cur.fetchone() is None:
                raise HTTPException(status_code=404, detail="Staff member not found")

            # deleting the Member cascades to Staff, CustomerSupport / Administrator
            # and AssignedTo, so this one statement removes the whole staff account
            await cur.execute("DELETE FROM Member WHERE user_id = %s", (staff_id,))

    except (psycopg.errors.RestrictViolation, psycopg.errors.ForeignKeyViolation):
        # Message.sender_id is ON DELETE RESTRICT, so anyone who has posted stays.
        # RESTRICT raises RestrictViolation (23001), not ForeignKeyViolation (23503)
        raise HTTPException(
            status_code=409,
            detail="Staff member has posted messages and cannot be deleted",
        )

    return {"detail": "Staff member deleted"}


@app.post("/api/admin/departments", status_code=201)
async def create_department(
    request: Request, input: CreateDepartmentInput, user_id: UserId
):
    department_name = input.department_name.strip()
    if not department_name:
        raise HTTPException(status_code=422, detail="Department name cannot be blank")

    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            await require_admin(cur, user_id)

            await cur.execute(
                """
                INSERT INTO Department (department_name, manager_id)
                VALUES (%s, %s)
                RETURNING department_id
                """,
                (department_name, input.manager_id),
            )
            department_id = (await cur.fetchone())[0]

    except psycopg.errors.UniqueViolation:
        # department_name and manager_id are both UNIQUE
        raise HTTPException(
            status_code=409,
            detail="Department name is taken, or that manager already runs a department",
        )
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(status_code=422, detail="Manager is not a staff member")

    return {"department_id": department_id}


@app.patch("/api/admin/departments/{department_id}", status_code=200)
async def update_department(
    department_id: int, request: Request, input: UpdateDepartmentInput, user_id: UserId
):
    department_name = (
        input.department_name.strip() if input.department_name is not None else None
    )

    if department_name is None and input.manager_id is None:
        raise HTTPException(status_code=422, detail="Nothing to update")
    if department_name == "":
        raise HTTPException(status_code=422, detail="Department name cannot be blank")

    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            await require_admin(cur, user_id)

            # shortcut: COALESCE cannot clear manager_id back to NULL, add a
            # dedicated endpoint if unassigning a manager is ever needed
            await cur.execute(
                """
                UPDATE Department
                SET department_name = COALESCE(%s::varchar, department_name),
                    manager_id = COALESCE(%s::int, manager_id)
                WHERE department_id = %s
                """,
                (department_name, input.manager_id, department_id),
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Department not found")

    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="Department name is taken, or that manager already runs a department",
        )
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(status_code=422, detail="Manager is not a staff member")

    return {"detail": "Department updated"}


@app.delete("/api/admin/departments/{department_id}", status_code=200)
async def delete_department(department_id: int, request: Request, user_id: UserId):
    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            await require_admin(cur, user_id)

            await cur.execute(
                "DELETE FROM Department WHERE department_id = %s", (department_id,)
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Department not found")

    except (psycopg.errors.RestrictViolation, psycopg.errors.ForeignKeyViolation):
        # Staff.department_id is ON DELETE RESTRICT, which raises RestrictViolation
        raise HTTPException(
            status_code=409, detail="Department still has staff and cannot be deleted"
        )

    return {"detail": "Department deleted"}


@app.patch("/api/admin/staff/{staff_id}", status_code=200)
async def update_staff_member(
    staff_id: int, request: Request, input: UpdateStaffInput, user_id: UserId
):
    if input.department_id is None and input.reports_to is None:
        raise HTTPException(status_code=422, detail="Nothing to update")
    if input.reports_to == staff_id:
        raise HTTPException(
            status_code=422, detail="A staff member cannot report to themselves"
        )

    try:
        async with (
            request.app.state.db_pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            await require_admin(cur, user_id)

            await cur.execute(
                """
                UPDATE Staff
                SET department_id = COALESCE(%s::int, department_id),
                    reports_to = COALESCE(%s::int, reports_to)
                WHERE user_id = %s
                """,
                (input.department_id, input.reports_to, staff_id),
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Staff member not found")

    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(
            status_code=422, detail="Department or manager does not exist"
        )

    return {"detail": "Staff member updated"}


@app.patch("/api/tickets/{ticket_id}/messages/{message_id}", status_code=200)
async def edit_ticket_message(
    ticket_id: int,
    message_id: int,
    request: Request,
    input: SendMessageInput,
    user_id: UserId,
):
    async with (
        request.app.state.db_pool.connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        await cur.execute(
            """
            SELECT m.sender_id, t.status
            FROM Message m JOIN Ticket t ON t.ticket_id = m.ticket_id
            WHERE m.ticket_id = %s AND m.message_id = %s
            """,
            (ticket_id, message_id),
        )
        row = await cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Message not found")

        # only the author may edit, and a closed ticket is frozen
        if row[0] != user_id:
            raise HTTPException(status_code=403, detail="Not your message")
        if row[1] == "closed":
            raise HTTPException(status_code=403, detail="Ticket is closed")

        await cur.execute(
            "UPDATE Message SET content = %s WHERE ticket_id = %s AND message_id = %s",
            (input.content, ticket_id, message_id),
        )

    return {"detail": "Message updated"}


@app.delete("/api/tickets/{ticket_id}/messages/{message_id}", status_code=200)
async def delete_ticket_message(
    ticket_id: int, message_id: int, request: Request, user_id: UserId
):
    async with (
        request.app.state.db_pool.connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        await cur.execute(
            """
            SELECT m.sender_id, t.status
            FROM Message m JOIN Ticket t ON t.ticket_id = m.ticket_id
            WHERE m.ticket_id = %s AND m.message_id = %s
            """,
            (ticket_id, message_id),
        )
        row = await cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Message not found")

        if row[0] != user_id:
            raise HTTPException(status_code=403, detail="Not your message")
        if row[1] == "closed":
            raise HTTPException(status_code=403, detail="Ticket is closed")

        await cur.execute(
            "DELETE FROM Message WHERE ticket_id = %s AND message_id = %s",
            (ticket_id, message_id),
        )

    return {"detail": "Message deleted"}


@app.delete("/api/tickets/{ticket_id}", status_code=200)
async def delete_ticket(ticket_id: int, request: Request, user_id: UserId):
    async with (
        request.app.state.db_pool.connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        # destructive and irreversible, so admins only
        await require_admin(cur, user_id)

        # cascades to Message and AssignedTo
        await cur.execute("DELETE FROM Ticket WHERE ticket_id = %s", (ticket_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Ticket not found")

    return {"detail": "Ticket deleted"}
