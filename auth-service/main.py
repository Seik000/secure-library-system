from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
import bcrypt
import jwt
import psycopg2
from psycopg2.extras import RealDictCursor
import os
from datetime import datetime, timedelta

# THIS IS THE UPDATED LINE! Tells FastAPI where Nginx is routing the docs.
app = FastAPI(docs_url="/api/auth/docs", openapi_url="/api/auth/openapi.json")

# Connect to PostgreSQL using the environment variables from .env
def get_db_connection():
    return psycopg2.connect(
        host="postgres", # Matches the service name in docker-compose
        database=os.environ.get("POSTGRES_DB", "library_db"),
        user=os.environ.get("POSTGRES_USER", "libadmin"),
        password=os.environ.get("POSTGRES_PASSWORD", "super_secure_db_password_123"),
        port=5432
    )

JWT_SECRET = os.environ.get("JWT_SECRET", "my_ultra_secure_jwt_signing_key_456")

# Input models for validation
class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "user"

class UserLogin(BaseModel):
    username: str
    password: str

# --- REGISTRATION ENDPOINT ---
@app.post("/api/auth/register")
def register(user: UserCreate):
    # Hash the password using bcrypt
    salt = bcrypt.gensalt()
    hashed_password = bcrypt.hashpw(user.password.encode('utf-8'), salt).decode('utf-8')

    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Store only the hashed password
        cur.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s) RETURNING id, username, role",
            (user.username, hashed_password, user.role)
        )
        new_user = cur.fetchone()
        conn.commit()
        return {"message": "User registered successfully", "user": new_user}
    except Exception as e:
        conn.rollback()
        print(f"Error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        cur.close()
        conn.close()

# --- LOGIN ENDPOINT ---
@app.post("/api/auth/login")
def login(user: UserLogin):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Find user
        cur.execute("SELECT * FROM users WHERE username = %s", (user.username,))
        db_user = cur.fetchone()

        if not db_user:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        # Compare password with hash
        if not bcrypt.checkpw(user.password.encode('utf-8'), db_user['password_hash'].encode('utf-8')):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        # Generate JWT Token with expiration
        expiration = datetime.utcnow() + timedelta(hours=1)
        token_payload = {
            "userId": db_user['id'],
            "role": db_user['role'],
            "exp": expiration
        }
        token = jwt.encode(token_payload, JWT_SECRET, algorithm="HS256")

        return {"message": "Login successful", "token": token}
    finally:
        cur.close()
        conn.close()