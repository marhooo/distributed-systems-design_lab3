import psycopg2
from fastapi import FastAPI
from pydantic import BaseModel
import time

app = FastAPI()

# Підключення до БД
def get_db_connection():
    return psycopg2.connect(
        host="postgres-db",
        database="bank_db",
        user="admin",
        password="password"
    )

@app.on_event("startup")
def startup():
    # Намагаємось підключитись до БД кілька разів з інтервалом
    retries = 5
    while retries > 0:
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS balances (
                    user_id VARCHAR(50) PRIMARY KEY,
                    balance INTEGER NOT NULL DEFAULT 0
                )
            """)
            conn.commit()
            cur.close()
            conn.close()
            print("Successfully connected to the database and ensured table exists.")
            break # Успішно підключились, виходимо з циклу
        except Exception as e:
            print(f"Database not ready yet, retrying in 10 seconds... ({retries} left). Error: {e}")
            time.sleep(10)
            retries -= 1

class Transaction(BaseModel):
    user_id: str
    amount: int

@app.post("/update_balance")
def update_balance(tx: Transaction):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Атомарне оновлення або створення запису (UPSERT)
    cur.execute("""
        INSERT INTO balances (user_id, balance) 
        VALUES (%s, %s) 
        ON CONFLICT (user_id) 
        DO UPDATE SET balance = balances.balance + EXCLUDED.balance
        RETURNING balance;
    """, (tx.user_id, tx.amount))
    
    new_balance = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    
    return {"status": "ok", "new_balance": new_balance}

@app.get("/balance/{user_id}")
def get_balance(user_id: str):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT balance FROM balances WHERE user_id = %s", (user_id,))
    res = cur.fetchone()
    cur.close()
    conn.close()
    return {"balance": res[0] if res else 0}

@app.get("/balances")
def get_all_balances():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT user_id, balance FROM balances")
    res = {row[0]: row[1] for row in cur.fetchall()}
    cur.close()
    conn.close()
    return res