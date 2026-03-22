import os
import hazelcast
from fastapi import FastAPI
from pydantic import BaseModel
import time

app = FastAPI()
INSTANCE_NAME = os.getenv("INSTANCE_NAME", "Unknown-Node")

# Підключення до кластера Hazelcast
client = hazelcast.HazelcastClient(
    cluster_members=["hz1:5701", "hz2:5701", "hz3:5701"],
    cluster_name="dev"
)
# Отримуємо Distributed Map
msg_map = client.get_map("messages").blocking()

class Message(BaseModel):
    uuid: str
    msg: dict

@app.post("/log")
def log_message(data: Message):
    msg_map.put(data.uuid, str(data.msg))
    print(f"[{INSTANCE_NAME}] Logged message: {data.uuid}")
    return {"status": "ok", "node": INSTANCE_NAME}

@app.get("/logs")
def get_logs():
    print(f"[{INSTANCE_NAME}] Reading all logs...")
    entries = msg_map.entry_set()
    return [{"uuid": k, "msg": v} for k, v in entries]