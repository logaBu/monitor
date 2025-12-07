from fastapi import FastAPI, UploadFile, File, WebSocket, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import shutil
import os
import asyncio
import json
from market import OKXMarket
from engine import StrategyEngine
from database import get_db

app = FastAPI()

# Allow CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize modules
market = OKXMarket()
engine = StrategyEngine()

UPLOAD_DIR = "strategies"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Global list of connected websockets
connected_websockets = []

@app.get("/")
def read_root():
    return {"status": "Quant Platform Backend Running"}

@app.post("/api/upload")
async def upload_strategy(file: UploadFile = File(...)):
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"filename": file.filename, "status": "uploaded"}

@app.post("/api/start")
def start_strategy(filename: str):
    file_path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(file_path):
        return {"error": "File not found"}
    status = engine.run_strategy(file_path)
    return {"status": status, "file": filename}

@app.post("/api/stop")
def stop_strategy(filename: str):
    file_path = os.path.join(UPLOAD_DIR, filename)
    status = engine.stop_strategy(file_path)
    return {"status": status, "file": filename}

@app.get("/api/status")
def get_strategy_status():
    running_strategies = engine.get_status()
    return {"running": running_strategies}

@app.get("/api/monitor")
def get_monitor_data():
    import glob
    # Read all monitor files from project root
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    monitor_files = glob.glob(os.path.join(root_dir, "*_monitor_data.json"))
    
    data_list = []
    for m_file in monitor_files:
        try:
             with open(m_file, "r") as f:
                d = json.load(f)
                # Ensure filename is attached if missing (backwards compatibility)
                if "strategy_file" not in d:
                    # Guess from filename? e.g. xrp_monitor_data.json -> okx_xrp_spot_bot.py
                    # Ideally the strategy writes it. If not, just ignore or use basics.
                    d["strategy_file"] = "unknown"
                data_list.append(d)
        except:
            pass
            
    return data_list

@app.get("/api/trades")
def get_trades(strategy_file: str = None, limit: int = 100):
    """获取交易历史记录"""
    try:
        db = get_db()
        trades = db.get_trades(strategy_file=strategy_file, limit=limit)
        statistics = db.get_statistics(strategy_file=strategy_file)
        return {
            "trades": trades,
            "statistics": statistics
        }
    except Exception as e:
        import traceback
        print(f"[ERROR] /api/trades failed: {e}")
        traceback.print_exc()
        return {"error": str(e), "traceback": traceback.format_exc()}


async def log_broadcaster():
    while True:
        try:
            # Non-blocking get from queue
            log_entry = engine.log_queue.get_nowait()
            message = json.dumps(log_entry)
            print(f"[DEBUG Broadcaster] Sending: {message[:50]}...")
            # Broadcast to all connected clients
            for ws in connected_websockets:
                try:
                    await ws.send_text(message)
                except Exception as e:
                    print(f"[DEBUG Broadcaster] Failed to send: {e}")
                    pass
        except:
            await asyncio.sleep(0.1)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(log_broadcaster())

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_websockets.append(websocket)
    try:
        while True:
            await websocket.receive_text()
    except Exception:
        connected_websockets.remove(websocket)

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
