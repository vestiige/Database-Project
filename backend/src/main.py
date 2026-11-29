from contextlib import asynccontextmanager
from typing import Annotated

import jwt
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg_pool import AsyncConnectionPool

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
    except jwt.InvalidTokenError, KeyError, TypeError, ValueError:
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
            SELECT m.user_id, m.email, m.username, d.department_id, d.department_name, manager.user_id, manager.username
            FROM Member m LEFT JOIN Staff s
                ON m.user_id = s.user_id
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
        raise HTTPException(status_code=401, detail="Account not found")

    department = None  # department is null for non-staff

    # if department_id is not none
    if row[3] is not None:
        manager = (
            None  # manager is null for staff whose department does not have a manager
        )

        # if manager id is not none
        if row[5] is not None:
            manager = {
                "user_id": row[5],  # manager.user_id
                "username": row[6],  # manager.username
            }

        department = {
            "department_id": row[3],  # d.department_id
            "department_name": row[4],  # d.department_name
            "manager": manager,
        }

    return {
        "user_id": row[0],  # m.user_id
        "email": row[1],  # m.email
        "username": row[2],  # m.username
        "department": department,
    }


@app.patch("/api/profile/change_password", status_code=200)
async def change_password(
    request: Request, input: ChangePasswordInput, user_id: UserId
):
    # TODO
    pass


# status is the ticket status: /api/customer/tickets?status=open
@app.get("/api/customer/tickets", status_code=200)
async def list_customer_tickets(
    request: Request, user_id: UserId, status: str | None = None
):
    # TODO
    pass


@app.post("/api/customer/tickets", status_code=201)
async def create_ticket(request: Request, input: CreateTicketInput, user_id: UserId):
    # TODO
    # Error if user is not customer
    pass


@app.get("/api/staff/tickets", status_code=200)
async def list_staff_tickets(
    request: Request, user_id: UserId, status: str | None = None
):
    # TODO
    pass


@app.get("/api/staff/tickets/available", status_code=200)
async def list_available_tickets(request: Request, user_id: UserId):
    # TODO
    pass


@app.get("/api/tickets/{ticket_id}", status_code=200)
async def get_ticket(ticket_id: int, request: Request, user_id: UserId):
    # TODO
    pass


@app.get("/api/tickets/{ticket_id}/messages", status_code=200)
async def list_ticket_messages(ticket_id: int, request: Request, user_id: UserId):
    # TODO
    pass


@app.post("/api/tickets/{ticket_id}/messages", status_code=201)
async def send_ticket_message(
    ticket_id: int, request: Request, input: SendMessageInput, user_id: UserId
):
    # TODO
    # Error if user is not part of ticket
    pass


@app.patch("/api/tickets/{ticket_id}/priority", status_code=200)
async def change_ticket_priority(
    ticket_id: int, request: Request, input: ChangeTicketPriorityInput, user_id: UserId
):
    # TODO
    pass


@app.patch("/api/tickets/{ticket_id}/status", status_code=200)
async def change_ticket_status(
    ticket_id: int, request: Request, input: ChangeTicketStatusInput, user_id: UserId
):
    # TODO
    pass


@app.post("/api/tickets/{ticket_id}/join", status_code=201)
async def staff_join_ticket(ticket_id: int, request: Request, user_id: UserId):
    # TODO
    pass


@app.post("/api/tickets/{ticket_id}/add-manager", status_code=201)
async def add_manager_to_ticket(ticket_id: int, request: Request, user_id: UserId):
    # TODO
    pass


# for create_staff_member
@app.get("/api/departments", status_code=200)
async def list_departments(request: Request, user_id: UserId):
    # TODO
    pass


@app.post("/api/admin/staff", status_code=201)
async def create_staff_member(
    request: Request, input: CreateStaffInput, user_id: UserId
):
    # TODO
    pass


@app.get("/api/admin/ticket-counts", status_code=200)
async def get_ticket_counts(request: Request, user_id: UserId):
    # TODO
    pass
