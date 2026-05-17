from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import psycopg2
from psycopg2.extras import RealDictCursor
import os
import jwt

app = FastAPI(docs_url="/api/catalog/docs", openapi_url="/api/catalog/openapi.json")

# Security scheme for Swagger UI so you can paste your token
security = HTTPBearer()
JWT_SECRET = os.environ.get("JWT_SECRET", "my_ultra_secure_jwt_signing_key_456")

def get_db_connection():
    return psycopg2.connect(
        host="postgres",
        database=os.environ.get("POSTGRES_DB", "library_db"),
        user=os.environ.get("POSTGRES_USER", "libadmin"),
        password=os.environ.get("POSTGRES_PASSWORD", "super_secure_db_password_123"),
        port=5432
    )

# --- SECURITY & AUTHORIZATION DEPENDENCIES ---
def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

def require_admin(user: dict = Depends(verify_token)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

# --- DATA MODELS (Task 8: Input Validation) ---
class BookCreate(BaseModel):
    title: str
    author: str
    isbn: str
    stock: int

# --- ENDPOINTS ---

# 1. View all books (Requires valid login, any role)
@app.get("/api/catalog/books")
def get_books(user: dict = Depends(verify_token)):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT * FROM books")
        books = cur.fetchall()
        return {"books": books}
    finally:
        cur.close()
        conn.close()

# 2. Add a new book (Requires Admin role!)
@app.post("/api/catalog/books")
def add_book(book: BookCreate, user: dict = Depends(require_admin)):
    if book.stock < 0:
        raise HTTPException(status_code=400, detail="Stock cannot be negative")

    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute(
            "INSERT INTO books (title, author, isbn, stock) VALUES (%s, %s, %s, %s) RETURNING *",
            (book.title, book.author, book.isbn, book.stock)
        )
        new_book = cur.fetchone()
        conn.commit()
        return {"message": "Book added successfully", "book": new_book}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail="Error adding book (ISBN might already exist)")
    finally:
        cur.close()
        conn.close()