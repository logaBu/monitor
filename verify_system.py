import requests
import websocket
import threading
import time
import json

BASE_URL = "http://localhost:8000"
WS_URL = "ws://localhost:8000/ws"
TEST_FILE = "backend/strategies/test_strategy.py"

def on_message(ws, message):
    data = json.loads(message)
    print(f"✅ WebSocket Received: [{data['level']}] {data['message']}")
    if "Price Update" in data['message']:
        ws.close()

def on_error(ws, error):
    print(f"❌ WebSocket Error: {error}")

def on_close(ws, close_status_code, close_msg):
    print("ℹ️ WebSocket Closed")

def on_open(ws):
    print("ℹ️ WebSocket Connected")

def test_websocket():
    ws = websocket.WebSocketApp(WS_URL,
                                on_open=on_open,
                                on_message=on_message,
                                on_error=on_error,
                                on_close=on_close)
    ws.run_forever()

def run_test():
    # 1. Upload
    print("1️⃣ Uploading strategy...")
    with open(TEST_FILE, 'rb') as f:
        files = {'file': f}
        res = requests.post(f"{BASE_URL}/api/upload", files=files)
        print(f"Upload Response: {res.json()}")
        assert res.status_code == 200

    # 2. Start WebSocket Listener in background
    print("2️⃣ Starting WebSocket Listener...")
    t = threading.Thread(target=test_websocket)
    t.start()
    time.sleep(1)

    # 3. Start Strategy
    print("3️⃣ Starting Strategy...")
    res = requests.post(f"{BASE_URL}/api/start?filename=test_strategy.py")
    print(f"Start Response: {res.json()}")
    assert res.status_code == 200

    # 4. Wait for logs
    time.sleep(5)
    
    # 5. Stop Strategy
    print("4️⃣ Stopping Strategy...")
    res = requests.post(f"{BASE_URL}/api/stop?filename=test_strategy.py")
    print(f"Stop Response: {res.json()}")

    print("✅ Verification Complete")

if __name__ == "__main__":
    time.sleep(2) # Wait for server to be fully ready
    run_test()
