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
            SELECT t.ticket_id, t.category, t.status, t.priority, t.created_at, t.updated_at
            FROM Ticket t
            WHERE t.customer_id = %s
            AND (%s::text IS NULL OR t.status = %s)
            ORDER BY t.created_at DESC
            """,
            (user_id, status, status),
        )
        rows = await cur.fetchall()

    return [
        {
            "ticket_id": row[0],
            "category": row[1],
            "status": row[2],
            "priority": row[3],
            "created_at": row[4].isoformat(),
            "updated_at": row[5].isoformat(),
        }
        for row in rows
    ]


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
            SELECT t.ticket_id, t.category, t.status, t.priority, t.created_at, t.updated_at
            FROM Ticket t JOIN AssignedTo a ON t.ticket_id = a.ticket_id
            WHERE a.support_id = %s
            AND (%s::text IS NULL OR t.status = %s)
            ORDER BY t.created_at DESC
            """,
            (user_id, status, status),
        )
        rows = await cur.fetchall()

    return [
        {
            "ticket_id": row[0],
            "category": row[1],
            "status": row[2],
            "priority": row[3],
            "created_at": row[4].isoformat(),
            "updated_at": row[5].isoformat(),
        }
        for row in rows
    ]


@app.get("/api/staff/tickets/available", status_code=200)
async def list_available_tickets(request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        # open / in-progress tickets this staff member is NOT already on
        await cur.execute(
            """
            SELECT t.ticket_id, t.category, t.status, t.priority, t.created_at, t.updated_at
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

    return [
        {
            "ticket_id": row[0],
            "category": row[1],
            "status": row[2],
            "priority": row[3],
            "created_at": row[4].isoformat(),
            "updated_at": row[5].isoformat(),
        }
        for row in rows
    ]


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

        # Viewable by the owning customer, staff, or administrator
        if row[7] != user_id:
            await cur.execute(
                """
                SELECT EXISTS (
                    SELECT 1 FROM Staff WHERE user_id = %s
                ) OR EXISTS (
                    SELECT 1 FROM Administrator WHERE user_id = %s
                )
                """,
                (user_id, user_id),
            )

            if not (await cur.fetchone())[0]:
                raise HTTPException(
                    status_code=403,
                    detail="Not allowed to view this ticket",
                )

    return {
        "ticket_id": row[0],
        "category": row[1],
        "priority": row[2],
        "status": row[3],
        "created_at": row[4].isoformat(),
        "updated_at": row[5].isoformat(),
        "closed_at": row[6].isoformat() if row[6] else None,
    }


@app.get("/api/tickets/{ticket_id}/messages", status_code=200)
async def list_ticket_messages(ticket_id: int, request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        # authorize: must be the owning customer or an assigned staff member
        await cur.execute(
            """
            SELECT t.customer_id,
                EXISTS (
                    SELECT 1 FROM AssignedTo a
                    WHERE a.ticket_id = t.ticket_id AND a.support_id = %s
                ),
                EXISTS (
                    SELECT 1 FROM Administrator a
                    WHERE a.user_id = %s
                )
            FROM Ticket t
            WHERE t.ticket_id = %s
            """,
            (user_id, user_id, ticket_id),
        )
        row = await cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Ticket not found")
        if row[0] != user_id and not row[1] and not row[2]:
            raise HTTPException(status_code=403, detail="Not part of this ticket",)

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
        # fetch status + authorization in one query
        await cur.execute(
            """
            SELECT t.status, t.customer_id,
                EXISTS (
                    SELECT 1 FROM AssignedTo a
                    WHERE a.ticket_id = t.ticket_id AND a.support_id = %s
                ),
                EXISTS (
                    SELECT 1 FROM Administrator a
                    WHERE a.user_id = %s
                )
            FROM Ticket t
            WHERE t.ticket_id = %s
            """,
            (user_id, user_id, ticket_id),
        )
        row = await cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Ticket not found")

        status, customer_id, assigned, is_admin = row

        if customer_id != user_id and not assigned and not is_admin:
            raise HTTPException(
                status_code=403,
                detail="Not part of this ticket",
            )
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
        # Only assigned staff or administrators can change priority
        await cur.execute(
            """
            SELECT EXISTS (
                SELECT 1 FROM AssignedTo
                WHERE ticket_id = %s AND support_id = %s
            ) OR EXISTS (
                SELECT 1 FROM Administrator
                WHERE user_id = %s
            )
            """,
            (ticket_id, user_id, user_id),
        )

        if not (await cur.fetchone())[0]:
            raise HTTPException(
                status_code=403,
                detail="Must be assigned to this ticket",
            )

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
        # Only assigned staff or administrators can change priority
        await cur.execute(
            """
            SELECT EXISTS (
                SELECT 1 FROM AssignedTo
                WHERE ticket_id = %s AND support_id = %s
            ) OR EXISTS (
                SELECT 1 FROM Administrator
                WHERE user_id = %s
            )
            """,
            (ticket_id, user_id, user_id),
        )

        if not (await cur.fetchone())[0]:
            raise HTTPException(
                status_code=403,
                detail="Must be assigned to this ticket",
            )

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
        await cur.execute("SELECT 1 FROM Administrator WHERE user_id = %s", (user_id,))
        if await cur.fetchone() is None:
            raise HTTPException(status_code=403, detail="Admins only")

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
            # Verify that the current user is an administrator
            await cur.execute(
                "SELECT 1 FROM Administrator WHERE user_id = %s",
                (user_id,)
            )
            if await cur.fetchone() is None:
                raise HTTPException(
                    status_code=403,
                    detail="Only admins can create staff"
                )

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
        await cur.execute("SELECT 1 FROM Administrator WHERE user_id = %s", (user_id,))
        if await cur.fetchone() is None:
            raise HTTPException(status_code=403, detail="Admins only")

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

        # Verify that the user is an administrator
        await cur.execute(
            "SELECT 1 FROM Administrator WHERE user_id = %s",
            (user_id,)
        )

        if await cur.fetchone() is None:
            raise HTTPException(status_code=403, detail="Admins only")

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

    return [
        {
            "ticket_id": row[0],
            "category": row[1],
            "priority": row[2],
            "status": row[3],
            "created_at": row[4].isoformat(),
            "updated_at": row[5].isoformat(),
        }
        for row in rows
    ]

@app.get("/api/admin/managers", status_code=200)
async def list_managers(request: Request, user_id: UserId):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:

        # Check admin access
        await cur.execute(
            "SELECT 1 FROM Administrator WHERE user_id = %s",
            (user_id,)
        )

        if await cur.fetchone() is None:
            raise HTTPException(status_code=403, detail="Admins only")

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
