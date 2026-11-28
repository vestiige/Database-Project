from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from psycopg_pool import AsyncConnectionPool

from config import DATABASE_URL

load_dotenv()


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
        print("Important: http://localhost:8000/docs is up for the demonstration. Normally, it is diabled in production.")
        yield

    # close on program end
    finally:
        await pool.close()


app = FastAPI(lifespan=lifespan)


@app.get("/test_connection")
async def test_connection(request: Request):
    async with request.app.state.db_pool.connection() as conn, conn.cursor() as cur:
        await cur.execute("SELECT version();")
        row = await cur.fetchone()

    if row is None:
        return {"error": "Unable to get the version."}

    return {"version": row[0]}


@app.post("/api/login")
async def login(request: Request):
    pass


@app.post("/api/create_customer")
async def create_customer(request: Request):
    pass


@app.get("/api/profile")
async def get_profile(request: Request):
    pass


@app.patch("/api/profile/change_password")
async def change_password(request: Request):
    pass


# status is the ticket status: /api/customer/tickets?status=open
@app.get("/api/customer/tickets")
async def list_customer_tickets(request: Request, status: str | None = None):
    pass


@app.post("/api/customer/tickets")
async def create_ticket(request: Request):
    pass


@app.get("/api/staff/tickets")
async def list_staff_tickets(request: Request, status: str | None = None):
    pass


@app.get("/api/staff/tickets/available")
async def list_available_tickets(request: Request):
    pass


@app.get("/api/tickets/{ticket_id}")
async def get_ticket(ticket_id: int, request: Request):
    pass


@app.get("/api/tickets/{ticket_id}/messages")
async def list_ticket_messages(ticket_id: int, request: Request):
    pass


@app.post("/api/tickets/{ticket_id}/messages")
async def send_ticket_message(ticket_id: int, request: Request):
    pass


@app.patch("/api/tickets/{ticket_id}/priority")
async def change_ticket_priority(ticket_id: int, request: Request):
    pass


@app.patch("/api/tickets/{ticket_id}/status")
async def change_ticket_status(ticket_id: int, request: Request):
    pass


@app.post("/api/tickets/{ticket_id}/join")
async def staff_join_ticket(ticket_id: int, request: Request):
    pass


@app.post("/api/tickets/{ticket_id}/add-manager")
async def add_manager_to_ticket(ticket_id: int, request: Request):
    pass


# for create_staff_member
@app.get("/api/departments")
async def list_departments(request: Request):
    pass


@app.post("/api/admin/staff")
async def create_staff_member(request: Request):
    pass


@app.get("/api/admin/ticket-counts")
async def get_ticket_counts(request: Request):
    pass
