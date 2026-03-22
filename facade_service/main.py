import time
import uuid
import httpx
import random
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

# Три копії logging-service
LOGGING_NODES = ["http://logging1:8000", "http://logging2:8000", "http://logging3:8000"]
COUNTER_SERVICE_URL = "http://counter-service:8000"

stats = {"logging_time": 0.0, "counter_time": 0.0, "request_count": 0}

class TransactionRequest(BaseModel):
    user_id: str
    amount: int

async def request_logging_service(method: str, path: str, json_data=None):
    nodes = LOGGING_NODES.copy()
    random.shuffle(nodes) # Випадковий порядок 
    
    async with httpx.AsyncClient() as client:
        for node in nodes:
            try:
                if method == "POST":
                    resp = await client.post(f"{node}{path}", json=json_data, timeout=2.0)
                else:
                    resp = await client.get(f"{node}{path}", timeout=2.0)
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                print(f"Node {node} unavailable, trying next... Error: {e}")
                
    raise Exception("All logging services are down!")

@app.post("/transaction")
async def process_transaction(tx: TransactionRequest):
    transaction_id = str(uuid.uuid4())
    
    start_log = time.time()
    await request_logging_service("POST", "/log", {
        "uuid": transaction_id,
        "msg": tx.dict()
    })
    stats["logging_time"] += (time.time() - start_log)

    start_count = time.time()
    async with httpx.AsyncClient() as client:
        await client.post(f"{COUNTER_SERVICE_URL}/update_balance", json={
            "user_id": tx.user_id,
            "amount": tx.amount
        })
    stats["counter_time"] += (time.time() - start_count)

    stats["request_count"] += 1
    return {"transaction_id": transaction_id}

@app.get("/user/{user_id}")
async def get_user_data(user_id: str):
    async with httpx.AsyncClient() as client:
        balance_resp = await client.get(f"{COUNTER_SERVICE_URL}/balance/{user_id}")
        balance = balance_resp.json().get("balance")
        
    all_logs = await request_logging_service("GET", "/logs")
    
    return {"balance": balance, "transactions": all_logs}

@app.get("/accounts")
async def get_accounts():
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{COUNTER_SERVICE_URL}/balances")
        return resp.json()

@app.get("/stats")
def get_stats():
    return stats