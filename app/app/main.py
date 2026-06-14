# ============================================================================
# app/main.py  --  OUR "WEB SERVICE" (the application we are going to test)
# ============================================================================
#
# WHAT IS A WEB SERVICE?
# A web service is just a program that listens on a network port and answers
# HTTP requests. A browser, a mobile app, or a test script sends a request
# ("GET me the list of books") and the service sends back a response (usually
# JSON data + a status code like 200 "OK" or 404 "Not Found").
#
# WHY FastAPI (instead of Flask / Django)?
# - FastAPI is the modern, minimal choice. Very few lines to get a real API.
# - It auto-generates interactive docs at /docs so you can click around.
# - It is async-friendly, which is the same world as Playwright.
# ============================================================================

from fastapi import FastAPI, HTTPException, Header   # the framework + helpers
from pydantic import BaseModel                        # for validating input
from typing import Optional                           # to mark optional fields

# Create the application object. Everything hangs off this `app`.
app = FastAPI(title="Bookstore API", version="1.0.0")

# ----------------------------------------------------------------------------
# DATA MODELS (Pydantic)
# ----------------------------------------------------------------------------
# A "model" describes the SHAPE of the data. Pydantic validates incoming JSON
# against this shape automatically. If a client sends a book without a title,
# FastAPI rejects it with a 422 error before our code even runs.

class BookIn(BaseModel):
    """The data a client must send to CREATE or UPDATE a book."""
    title: str            # required string
    author: str           # required string
    price: float          # required number (decimals allowed)

class BookOut(BookIn):
    """What we send BACK to the client: same as BookIn but with an id added."""
    id: int               # the server assigns this

# ----------------------------------------------------------------------------
# IN-MEMORY "DATABASE"
# ----------------------------------------------------------------------------
# A real service uses Postgres/MySQL. For learning we use a plain dict in RAM.
# It resets every restart, which is PERFECT for tests: a clean slate each run.

_books: dict[int, dict] = {}     # our fake table: id -> book data
_next_id: int = 1                # simple auto-increment id counter

# A hard-coded valid token. Real systems use JWT/OAuth; we keep it trivial so
# you can focus on the TESTING concept of "protected endpoints need a token".
VALID_TOKEN = "secret-token-123"

# ----------------------------------------------------------------------------
# ENDPOINTS  (each function below = one URL the service answers)
# ----------------------------------------------------------------------------

@app.get("/health")
def health():
    """
    Health check. The simplest possible endpoint.
    Used in CI to confirm the service is up before running tests.
    """
    return {"status": "ok"}


@app.post("/auth")
def authenticate(credentials: dict):
    """
    Fake login. Send {"username": "...", "password": "..."} and if it matches
    our one valid user, you get a token back. That token is then required to
    create/update/delete books.
    """
    if credentials.get("username") == "admin" and credentials.get("password") == "admin123":
        return {"token": VALID_TOKEN}
    # 401 = "Unauthorized": you are not who you say you are.
    raise HTTPException(status_code=401, detail="Invalid credentials")


@app.get("/books")
def list_books():
    """GET = read. Returns ALL books as a list. No auth required."""
    return list(_books.values())


@app.get("/books/{book_id}")
def get_book(book_id: int):
    """
    Returns ONE book by its id (from the URL path: /books/5 -> book_id=5).
    If it does not exist we return 404 "Not Found" — common thing to test.
    """
    if book_id not in _books:
        raise HTTPException(status_code=404, detail="Book not found")
    return _books[book_id]


def _check_token(authorization: Optional[str]):
    """
    Private helper (leading underscore by convention) that verifies the
    Authorization header. Expects "Bearer secret-token-123". Reused by
    create/update/delete below = DRY (Don't Repeat Yourself).
    """
    if authorization != f"Bearer {VALID_TOKEN}":
        raise HTTPException(status_code=401, detail="Missing or invalid token")


@app.post("/books", status_code=201)   # 201 = "Created" (not just 200 OK)
def create_book(book: BookIn, authorization: Optional[str] = Header(default=None)):
    """
    POST = create. The new book comes in the REQUEST BODY (JSON).
    `authorization` is pulled from the HTTP HEADER automatically.
    WHY 201 instead of 200: REST convention says "I created a new resource".
    """
    global _next_id
    _check_token(authorization)                 # protected endpoint
    new = book.model_dump()                      # turn the model into a dict
    new["id"] = _next_id                         # assign the server-side id
    _books[_next_id] = new                       # store it
    _next_id += 1                                # bump the counter
    return new                                   # echo it back (now with id)


@app.put("/books/{book_id}")
def update_book(book_id: int, book: BookIn, authorization: Optional[str] = Header(default=None)):
    """PUT = full update of an existing book. 404 if the id doesn't exist."""
    _check_token(authorization)
    if book_id not in _books:
        raise HTTPException(status_code=404, detail="Book not found")
    updated = book.model_dump()
    updated["id"] = book_id
    _books[book_id] = updated
    return updated


@app.delete("/books/{book_id}", status_code=204)  # 204 = "No Content" (success, empty body)
def delete_book(book_id: int, authorization: Optional[str] = Header(default=None)):
    """DELETE = remove a book. On success returns 204 with an empty body."""
    _check_token(authorization)
    if book_id not in _books:
        raise HTTPException(status_code=404, detail="Book not found")
    del _books[book_id]
    return None