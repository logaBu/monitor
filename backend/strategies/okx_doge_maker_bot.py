# =============================================================================
# 文件名: okx_doge_maker_bot.py
# 版本: DOGE 狙击手实盘版 (Fix: 补全缺失的ATR参数)
# 策略核心: MA200顺势 + RSI超卖 + 5层倍投 + Maker挂单
# =============================================================================

import json
import time
import hmac
import base64
import requests
import datetime
import numpy as np
import sys
import os
from pathlib import Path

# 添加父目录到路径以导入database
sys.path.insert(0, str(Path(__file__).parent.parent))
from database import get_db

# 尝试导入数据库
try:
    from database import DatabaseHandler
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    print("⚠️ 未检测到 database.py，将运行在无数据库模式")

# ==================== 🔔 微信推送配置 ====================
PUSHPLUS_TOKEN = "96569c97be444bbdad60f9970cc4afcf" 

def send_wechat_msg(title, content):
    if not PUSHPLUS_TOKEN: return
    url = 'http://www.pushplus.plus/send'
    data = {"token": PUSHPLUS_TOKEN, "title": title, "content": content, "template": "html"}
    try:
        requests.post(url, json=data, timeout=3)
    except Exception as e:
        print(f"⚠️ 微信推送失败: {e}")

# ==================== 🔑 API 配置 ====================
CONFIG_FILE = Path(__file__).parent / "config.json"
try:
    if not CONFIG_FILE.exists(): sys.exit(1)
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        config = json.load(f)
        API_KEY = config.get("api_key")
        SECRET_KEY = config.get("secret_key")
        PASSPHRASE = config.get("passphrase")
    if not all([API_KEY, SECRET_KEY, PASSPHRASE]): raise ValueError("Key缺失")
except Exception as e:
    print(f"❌ 配置错误: {e}")
    sys.exit(1)

# ==================== ⚙️ 狙击手策略参数 ====================
IS_SIMULATION = "1"          # "1"=模拟盘, "0"=实盘
INST_ID = "DOGE-USDT-SWAP"   
LEVERAGE = "3"               # 🔥 3x 杠杆

# 1. 微型底仓 (10张 = 100 DOGE ≈ 15 U)
BASE_SIZE = 1               

# 2. 策略参数
RSI_ENTRY = 30               # 精准抄底
MA_PERIOD = 200              # 趋势滤网
ATR_PERIOD = 14              # 🔥 补上了！ATR计算周期

# 3. 5层倍投
MAX_ADD_COUNTS = 2           
# 第一枪跌 3% 补，第二枪跌 6% 补
GRID_COEFFICIENTS = [3.0, 6.0]

# 4. 止盈止损
TP_COEFF = 1.5               
TRAILING_CALLBACK = 0.004    
HARD_STOP_LOSS = -0.20       

# ==================== 📊 监控配置 ====================
MONITOR_FILE = Path(__file__).parent.parent.parent / "doge_monitor_data.json"

def write_monitor_data(data):
    try:
        # Atomic write
        temp_file = MONITOR_FILE.with_suffix('.tmp')
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp_file, MONITOR_FILE)
    except Exception: pass

def log_event(event_type, message, recent_logs_list):
    timestamp = datetime.datetime.now().strftime('%H:%M:%S')
    full_msg = f"[{timestamp}] [{event_type}] {message}"
    print(full_msg)
    log_entry = {"timestamp": datetime.datetime.now().isoformat(), "type": event_type, "message": message}
    recent_logs_list.append(log_entry)
    if len(recent_logs_list) > 50: recent_logs_list.pop(0)

    if event_type in ["BUY", "SELL", "ALERT", "ERROR", "NETWORK"]:
        icon = "💰" if event_type == "SELL" else "🚀" if event_type == "BUY" else "🚨"
        send_wechat_msg(f"{icon} DOGE(Sniper): {event_type}", full_msg)

# ==================== 🧮 金融计算 ====================
class FinancialMath:
    @staticmethod
    def calculate_atr(highs, lows, closes, period=14):
        highs, lows, closes = np.array(highs), np.array(lows), np.array(closes)
        tr1 = highs[1:] - lows[1:]
        tr2 = np.abs(highs[1:] - closes[:-1])
        tr3 = np.abs(lows[1:] - closes[:-1])
        return np.mean(np.maximum(tr1, np.maximum(tr2, tr3))[-period:])

    @staticmethod
    def calculate_ma(closes, period=200):
        if len(closes) < period: return 0
        return np.mean(closes[-period:])

    @staticmethod
    def calculate_rsi(closes, period=14):
        delta = np.diff(np.array(closes))
        up, down = np.maximum(delta, 0), np.abs(np.minimum(delta, 0))
        roll_up = np.convolve(up, np.ones(period)/period, 'valid')
        roll_down = np.convolve(down, np.ones(period)/period, 'valid') + 1e-10
        return 100 - 100 / (1 + roll_up / roll_down)

# ==================== 🛠️ OKX 客户端 (Maker版) ====================
class OkxClientPro:
    def __init__(self, api_key, secret_key, passphrase, flag="1"):
        self.api_key = api_key; self.secret_key = secret_key; self.passphrase = passphrase; self.flag = flag
        self.base_url = "https://www.okx.com"

    def _get_timestamp(self): return datetime.datetime.utcnow().isoformat("T", "milliseconds") + "Z"
    
    def _sign(self, timestamp, method, request_path, body):
        if str(body) == '{}' or str(body) == 'None': body = ''
        message = str(timestamp) + str(method) + str(request_path) + str(body)
        mac = hmac.new(bytes(self.secret_key, encoding='utf8'), bytes(message, encoding='utf-8'), digestmod='sha256')
        return base64.b64encode(mac.digest())

    def _request(self, method, request_path, params={}):
        timestamp = self._get_timestamp()
        body = json.dumps(params) if method == 'POST' else ""
        if method == 'GET' and params: request_path += '?' + '&'.join([f"{k}={v}" for k, v in params.items()])
        headers = {
            'OK-ACCESS-KEY': self.api_key, 'OK-ACCESS-SIGN': self._sign(timestamp, method, request_path, body),
            'OK-ACCESS-TIMESTAMP': timestamp, 'OK-ACCESS-PASSPHRASE': self.passphrase, 'Content-Type': 'application/json'
        }
        if self.flag == "1": headers['x-simulated-trading'] = '1'
        try: return requests.request(method, self.base_url + request_path, headers=headers, data=body, timeout=10).json()
        except Exception: return None

    def set_leverage(self, instId, lever):
        return self._request('POST', '/api/v5/account/set-leverage', {'instId': instId, 'lever': lever, 'mgnMode': 'cross'})
    
    def get_candlesticks(self, instId):
        # 必须获取足够的K线来计算MA200
        return self._request('GET', '/api/v5/market/candles', {'instId': instId, 'bar': '15m', 'limit': '300'})
        
    def get_positions(self, instId): return self._request('GET', '/api/v5/account/positions', {'instId': instId})
    def get_balance(self): return self._request('GET', '/api/v5/account/balance?ccy=USDT')
    def get_ticker(self, instId): return self._request('GET', '/api/v5/market/ticker', {'instId': instId})
    def get_order(self, instId, ordId): return self._request('GET', '/api/v5/trade/order', {'instId': instId, 'ordId': ordId})
    def cancel_order(self, instId, ordId): return self._request('POST', '/api/v5/trade/cancel-order', {'instId': instId, 'ordId': ordId})
    
    def place_order(self, instId, side, sz, ordType='market', px=None):
        params = {'instId': instId, 'tdMode': 'cross', 'side': side, 'ordType': ordType, 'sz': sz, 'posSide': 'long'}
        if px and ordType == 'limit': params['px'] = str(px)
        return self._request('POST', '/api/v5/trade/order', params)

    # 智能 Maker 下单
    def smart_place_order(self, instId, side, sz, max_retries=3):
        print(f"🤖 [Maker算法] 尝试 {side} {sz} 张...")
        remaining_sz = int(sz)
        for i in range(max_retries):
            ticker = self.get_ticker(instId)
            if not ticker or ticker['code'] != '0': time.sleep(1); continue
            price = ticker['data'][0]['bidPx'] if side == 'buy' else ticker['data'][0]['askPx']
            res = self.place_order(instId, side, str(remaining_sz), 'limit', price)
            if not res or res['code'] != '0': time.sleep(1); continue
            ordId = res['data'][0]['ordId']
            print(f"👉 挂单 #{i+1}: {price}..."); time.sleep(5)
            check = self.get_order(instId, ordId)
            if not check or check['code'] != '0': continue
            state = check['data'][0]['state']
            filled = int(check['data'][0]['accFillSz'])
            if state == 'filled': return {'code': '0'}
            if state == 'partially_filled': remaining_sz = int(sz) - filled
            if state in ['live', 'partially_filled']: self.cancel_order(instId, ordId); time.sleep(1)
        print(f"🚨 Maker超时，兜底 {remaining_sz} 张..."); return self.place_order(instId, side, str(remaining_sz), 'market')

# ==================== 🔥 策略主程序 ====================

print("\n" + "="*60)
print(f"🚀 OKX DOGE Sniper Bot (100% WinRate Config) 启动...")
print(f"🎯 模式: {'模拟盘' if IS_SIMULATION=='1' else '实盘'} | 3x杠杆 | MA200顺势")
print("="*60 + "\n")

if DB_AVAILABLE: db = DatabaseHandler()
client = OkxClientPro(API_KEY, SECRET_KEY, PASSPHRASE, IS_SIMULATION)
client.set_leverage(INST_ID, LEVERAGE)

recent_logs = []
current_add_count = 0
last_trade_time = 0
trailing_active = False; trailing_max_pnl = 0.0; network_error_count = 0

while True:
    try:
        # 1. 获取行情
        k_res = client.get_candlesticks(INST_ID)
        if not k_res or k_res.get('code') != '0':
            network_error_count += 1
            if network_error_count >= 5 and network_error_count % 5 == 0: log_event("NETWORK", f"连接异常 {network_error_count}", recent_logs)
            time.sleep(2); continue
        network_error_count = 0
        klines = k_res['data']; klines.reverse()
        closes = [float(k[4]) for k in klines]
        current_price = closes[-1]

        # 2. 指标
        atr_val = FinancialMath.calculate_atr([float(k[2]) for k in klines], [float(k[3]) for k in klines], closes, ATR_PERIOD)
        atr_pct = atr_val / current_price
        rsi_val = FinancialMath.calculate_rsi(closes, 14)[-1]
        ma200_val = FinancialMath.calculate_ma(closes, MA_PERIOD)
        
        # 3. 账户余额
        bal_res = client.get_balance()
        current_balance = 0.0
        if bal_res and bal_res.get('code') == '0' and bal_res.get('data'):
            current_balance = float(bal_res['data'][0]['details'][0]['eq'])
        
        # 4. 持仓
        pos_res = client.get_positions(INST_ID)
        if not pos_res or pos_res.get('code') != '0': time.sleep(2); continue
        long_pos = 0; pnl_ratio = 0.0; unrealized_pnl = 0.0
        avg_px = 0.0; liq_px = 0.0; mark_px = 0.0; margin = 0.0; mgn_ratio = 0.0
        
        if pos_res.get('data'):
            for p in pos_res['data']:
                if p['posSide'] == 'long' and int(p['pos']) > 0:
                    long_pos = int(p['pos'])
                    avg_px = float(p.get('avgPx', 0))
                    liq_px = float(p.get('liqPx', 0))
                    mark_px = float(p.get('markPx', 0) or p.get('last', 0))
                    margin = float(p.get('margin', 0))
                    mgn_ratio = float(p.get('mgnRatio', 0)) * 100
                    
                    if avg_px > 0:
                        pnl_ratio = (current_price - avg_px) / avg_px
                        unrealized_pnl = float(p.get('upl', 0))
        
        if long_pos == 0: current_add_count = 0; trailing_active = False; trailing_max_pnl = 0.0

        # 5. 阈值
        act_thresh = max(atr_pct * TP_COEFF, 0.006)
        next_step = GRID_COEFFICIENTS[min(current_add_count, len(GRID_COEFFICIENTS)-1)]
        drop_thresh = -1.0 * (atr_pct * next_step)

        # 5. 看板
        trend = "📈牛" if current_price > ma200_val else "📉熊"
        t_stat = f"🔥{trailing_max_pnl*100:.2f}%" if trailing_active else "⏳"
        print(f"[{time.strftime('%H:%M:%S')}] P:{current_price:.5f} | RSI:{rsi_val:.1f} | {trend}(MA:{ma200_val:.5f}) | PnL:{pnl_ratio*100:.2f}% | 止盈:{t_stat} | 持:{long_pos}")

        # 6. 交易逻辑
        if long_pos == 0:
            if rsi_val < RSI_ENTRY and current_price > ma200_val: 
                log_event("BUY", f"狙击机会! 顺势回调 RSI:{rsi_val:.1f}", recent_logs)
                client.smart_place_order(INST_ID, 'buy', str(BASE_SIZE))
                if db: db.log_trade(INST_ID, 'buy', current_price, BASE_SIZE, 0, "Sniper Entry")
                time.sleep(5)

        elif long_pos > 0 and current_add_count < MAX_ADD_COUNTS:
            if pnl_ratio < drop_thresh and (time.time() - last_trade_time > 60):
                multiplier = 2 ** current_add_count # 倍投
                buy_size = BASE_SIZE * multiplier
                
                log_event("BUY", f"DOGE 倍投补仓 x{multiplier}! 跌幅:{pnl_ratio*100:.2f}%", recent_logs)
                client.smart_place_order(INST_ID, 'buy', str(buy_size))
                
                current_add_count += 1; trailing_active = False; trailing_max_pnl = 0.0; last_trade_time = time.time()
                if db: db.log_trade(INST_ID, 'buy', current_price, buy_size, 0, f"Grid #{current_add_count}")
                time.sleep(5)

        if long_pos > 0:
            if not trailing_active:
                if pnl_ratio >= act_thresh:
                    trailing_active = True; trailing_max_pnl = pnl_ratio
                    print(f"[{time.strftime('%H:%M:%S')}] [INFO] 🚀 DOGE 激活移动止盈！")
            else:
                if pnl_ratio > trailing_max_pnl: trailing_max_pnl = pnl_ratio
                if (trailing_max_pnl - pnl_ratio) >= TRAILING_CALLBACK:
                    log_event("SELL", f"💰 DOGE 狙击止盈! {pnl_ratio*100:.2f}%", recent_logs)
                    client.smart_place_order(INST_ID, 'sell', str(long_pos))
                    if db: db.log_trade(INST_ID, 'sell', current_price, long_pos, unrealized_pnl, "Sniper TP")
                    time.sleep(5)

            if pnl_ratio < HARD_STOP_LOSS:
                log_event("ALERT", f"💀 硬性止损!", recent_logs)
                client.place_order(INST_ID, 'sell', str(long_pos), 'market')
                if db: db.log_trade(INST_ID, 'sell', current_price, long_pos, unrealized_pnl, "Hard Stop")
                time.sleep(60)

        # 7. 监控
        monitor_data = {
            "timestamp": datetime.datetime.now().isoformat(),
            "status": "doge_sniper_running",
            "strategy_file": os.path.basename(__file__),
            "instId": INST_ID,
            "market": {"price": current_price, "rsi": rsi_val, "ma200": ma200_val},
            "position": {
                "size": long_pos,
                "avgPx": avg_px,
                "liqPx": liq_px,
                "markPx": mark_px,
                "margin": margin,
                "mgnRatio": mgn_ratio,
                "lever": float(LEVERAGE),
                "pnl_pct": pnl_ratio * 100,
                "upnl": unrealized_pnl
            },
            "account": {"balance": current_balance, "upnl": unrealized_pnl}
        }
        write_monitor_data(monitor_data)
        time.sleep(3)

    except Exception as e:
        log_event("ERROR", f"Error: {e}", recent_logs)
        time.sleep(5)