from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import psycopg2
from psycopg2.extras import RealDictCursor
import pika
import os
import jwt
import json

app = FastAPI(docs_url="/api/borrow/docs", openapi_url="/api/borrow/openapi.json")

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

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

# RabbitMQ Connection setup
def publish_to_queue(message: dict):
    try:
        credentials = pika.PlainCredentials(
            os.environ.get("RABBITMQ_DEFAULT_USER", "libqueueadmin"),
            os.environ.get("RABBITMQ_DEFAULT_PASS", "super_secure_queue_password_123")
        )
        connection = pika.BlockingConnection(pika.ConnectionParameters(host='rabbitmq', credentials=credentials))
        channel = connection.channel()
        channel.queue_declare(queue='notification_queue', durable=True)
        
        channel.basic_publish(
            exchange='',
            routing_key='notification_queue',
            body=json.dumps(message),
            properties=pika.BasicProperties(delivery_mode=2) # make message persistent
        )
        connection.close()
    except Exception as e:
        print(f"Failed to publish to queue: {e}")

class BorrowRequest(BaseModel):
    book_id: int

@app.post("/api/borrow/")
def borrow_book(request: BorrowRequest, user: dict = Depends(verify_token)):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # 1. Check if book exists and has stock
        cur.execute("SELECT * FROM books WHERE id = %s", (request.book_id,))
        book = cur.fetchone()
        
        if not book:
            raise HTTPException(status_code=404, detail="Book not found")
        if book['stock'] <= 0:
            raise HTTPException(status_code=400, detail="Book is out of stock")

        # 2. Decrement stock
        cur.execute("UPDATE books SET stock = stock - 1 WHERE id = %s", (request.book_id,))
        
        # 3. Create borrow record
        cur.execute(
            "INSERT INTO borrow_records (user_id, book_id) VALUES (%s, %s) RETURNING *",
            (user['userId'], request.book_id)
        )
        record = cur.fetchone()
        conn.commit()

        # 4. Publish message to RabbitMQ for the background worker
        publish_to_queue({
            "event": "book_borrowed",
            "user_id": user['userId'],
            "book_title": book['title']
        })

        return {"message": "Book borrowed successfully!", "record": record}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cur.close()
        conn.close()