# =============================================================================
# 文件名: okx_xrp_spot_bot.py
# 版本: XRP 调试版 (Debug Mode)
# 用途: 强制显示所有错误，排查卡顿原因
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

# 数据库
sys.path.insert(0, str(Path(__file__).parent.parent))
try:
    from database import get_db
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    print("⚠️ 无数据库模式")

# ==================== 🔔 微信推送配置 ====================
PUSHPLUS_TOKEN = "96569c97be444bbdad60f9970cc4afcf" 

def send_wechat_msg(title, content):
    if not PUSHPLUS_TOKEN: return
    url = 'http://www.pushplus.plus/send'
    data = {"token": PUSHPLUS_TOKEN, "title": title, "content": content, "template": "html"}
    try:
        requests.post(url, json=data, timeout=3)
    except Exception as e:
        print(f"⚠️ 推送失败: {e}")

# ==================== 🔑 API 配置 ====================
CONFIG_FILE = Path(__file__).parent / "config.json"
try:
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        config = json.load(f)
        API_KEY = config.get("api_key")
        SECRET_KEY = config.get("secret_key")
        PASSPHRASE = config.get("passphrase")
except Exception as e:
    print(f"⚠️ 配置文件加载失败: {e}")
    sys.exit(1)

# ==================== ⚙️ 策略参数 (XRP 500U) ====================
IS_SIMULATION = "1"          # 实盘
INST_ID = "XRP-USDT-SWAP"    
LEVERAGE = "5"               

BASE_SIZE = 1                
RSI_ENTRY = 45               
ATR_PERIOD = 14              

MAX_ADD_COUNTS = 3           
GRID_COEFFICIENTS = [2.0, 4.0, 8.0] 

TP_COEFF = 2.0               
TRAILING_CALLBACK = 0.005    
HARD_STOP_LOSS = -0.30       

# ==================== 📊 监控配置 ====================
MONITOR_FILE = Path(__file__).resolve().parent.parent.parent / "xrp_monitor_data.json"

def write_monitor_data(data):
    try:
        # Atomic write: write to temp file then rename
        temp_file = MONITOR_FILE.with_suffix('.tmp')
        with open(temp_file, 'w') as f: json.dump(data, f)
        os.replace(temp_file, MONITOR_FILE)
    except: pass

def log_event(type, msg, logs):
    t = datetime.datetime.now().strftime('%H:%M:%S')
    print(f"[{t}] [{type}] {msg}")
    logs.append({"t": t, "type": type, "msg": msg})
    if len(logs) > 50: logs.pop(0)
    if type in ["BUY", "SELL", "ALERT", "ERROR", "NETWORK"]:
        icon = "💰" if type == "SELL" else "🐢" if type == "BUY" else "🚨"
        send_wechat_msg(f"{icon} XRP: {type}", msg)

# ==================== 🧮 金融计算 ====================
class FinancialMath:
    @staticmethod
    def calculate_atr(highs, lows, closes, period=14):
        h, l, c = np.array(highs), np.array(lows), np.array(closes)
        tr1 = h[1:] - l[1:]
        tr2 = np.abs(h[1:] - c[:-1])
        tr3 = np.abs(l[1:] - c[:-1])
        tr = np.maximum(tr1, np.maximum(tr2, tr3))
        return np.mean(tr[-period:])

    @staticmethod
    def calculate_rsi(closes, period=14):
        delta = np.diff(np.array(closes))
        up, down = np.maximum(delta, 0), np.abs(np.minimum(delta, 0))
        ru = np.convolve(up, np.ones(period)/period, 'valid')
        rd = np.convolve(down, np.ones(period)/period, 'valid') + 1e-10
        return 100 - 100 / (1 + ru / rd)

# ==================== 🛠️ 客户端 (调试版) ====================
class OkxClientPro:
    def __init__(self, ak, sk, ps, flag="1"):
        self.ak=ak; self.sk=sk; self.ps=ps; self.flag=flag
        self.base="https://www.okx.com"
    
    def _sign(self, t, m, p, b):
        msg = str(t)+str(m)+str(p)+str(b)
        return base64.b64encode(hmac.new(bytes(self.sk,'utf8'), bytes(msg,'utf-8'), digestmod='sha256').digest())
    
    def _req(self, m, p, body=""):
        # 兼容旧版 python 的时间写法
        t = datetime.datetime.utcnow().isoformat("T", "milliseconds") + "Z"
        h = {'OK-ACCESS-KEY':self.ak,'OK-ACCESS-SIGN':self._sign(t,m,p,body),'OK-ACCESS-TIMESTAMP':t,'OK-ACCESS-PASSPHRASE':self.ps,'Content-Type':'application/json'}
        if self.flag=="1": h['x-simulated-trading']='1'
        
        # 🔥 如果你没开 TUN 模式，请把下面这行的 # 号去掉！
        # proxies = {"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"}
        
        try:
            # 这里的 timeout=10，如果网络不通，就会卡10秒
            resp = requests.request(m, self.base+p, headers=h, data=body, timeout=10) #, proxies=proxies)
            return resp.json()
        except Exception as e:
            # 🔥 调试重点：打印具体的网络错误
            print(f"🔌 API请求失败: {e}") 
            return None

    def set_leverage(self, i, l): return self._req('POST', '/api/v5/account/set-leverage', json.dumps({'instId':i,'lever':l,'mgnMode':'cross'}))
    def get_k(self, i): return self._req('GET', f'/api/v5/market/candles?instId={i}&bar=15m&limit=100')
    def get_pos(self, i): return self._req('GET', f'/api/v5/account/positions?instId={i}')
    def get_tick(self, i): return self._req('GET', f'/api/v5/market/ticker?instId={i}')
    def get_bal(self): return self._req('GET', '/api/v5/account/balance?ccy=USDT')
    def get_ord(self, i, o): return self._req('GET', f'/api/v5/trade/order?instId={i}&ordId={o}')
    def cancel(self, i, o): return self._req('POST', '/api/v5/trade/cancel-order', json.dumps({'instId':i,'ordId':o}))
    
    def order(self, i, s, sz, type='market', px=None):
        d = {'instId':i,'tdMode':'cross','side':s,'ordType':type,'sz':sz,'posSide':'long'}
        if px: d['px']=str(px)
        return self._req('POST', '/api/v5/trade/order', json.dumps(d))
    
    def smart_order(self, i, s, sz):
        print(f"🐢 [XRP挂单] 尝试 {s} {sz} 张...")
        rem = float(sz)
        for _ in range(3):
            tick = self.get_tick(i)
            if not tick or tick['code']!='0': time.sleep(1); continue
            px = tick['data'][0]['bidPx'] if s=='buy' else tick['data'][0]['askPx']
            sz_str = str(int(rem)) if rem.is_integer() else str(rem)
            
            res = self.order(i, s, sz_str, 'limit', px)
            if not res or res['code']!='0': 
                print(f"⚠️ 挂单失败: {res}")
                time.sleep(1); continue
            
            oid = res['data'][0]['ordId']
            print(f"👉 挂单: {px}..."); time.sleep(5)
            
            chk = self.get_ord(i, oid)
            if not chk or chk['code']!='0': continue
            
            st = chk['data'][0]['state']
            fill = float(chk['data'][0]['accFillSz'])
            
            if st=='filled': return
            if st=='partially_filled': rem = float(sz) - fill
            if st in ['live','partially_filled']: self.cancel(i, oid); time.sleep(1)
            
        print(f"🚨 兜底吃单...")
        sz_str = str(int(rem)) if rem.is_integer() else str(rem)
        self.order(i, s, sz_str, 'market')

# ==================== 🔥 主程序 ====================
print(f"\n🚀 OKX XRP Spot Bot (Debug Mode) 启动...")
print(f"🐢 目标: {INST_ID} | 5x杠杆")

if DB_AVAILABLE: db = DatabaseHandler()
client = OkxClientPro(API_KEY, SECRET_KEY, PASSPHRASE, IS_SIMULATION)

# 设置杠杆
print("⚙️ 设置杠杆中...")
lev_res = client.set_leverage(INST_ID, LEVERAGE)
print(f"⚙️ 杠杆设置结果: {lev_res}")

logs = []; add_cnt = 0; last_t = 0
tr_active = False; tr_max = 0.0; net_err = 0

# Data persistence to prevent flickering
last_valid_pos = None
last_valid_bal = None

while True:
    try:
        # 心跳显示 (已移除，避免日志污染)
        # sys.stdout.write("."); sys.stdout.flush()
        
        # 1. 行情
        res = client.get_k(INST_ID)
        if not res or res['code']!='0':
            print(f"[调试] 获取K线失败: {res}")
            time.sleep(2); continue
        
        ks = res['data']; ks.reverse()
        cls = [float(k[4]) for k in ks]
        price = cls[-1]

        # 2. 指标
        atr_val = FinancialMath.calculate_atr([float(k[2]) for k in ks], [float(k[3]) for k in ks], cls, ATR_PERIOD)
        atr_pct = atr_val / price
        rsi_val = FinancialMath.calculate_rsi(cls, 14)[-1]
        
        # 3. 持仓 & 余额 (带持久化机制)
        pos = client.get_pos(INST_ID)
        bal_res = client.get_bal()
        
        # Only update if we get valid data, otherwise keep old data
        if pos and pos.get('code') == '0':
            last_valid_pos = pos
        
        if bal_res and bal_res.get('code') == '0':
            last_valid_bal = bal_res
            
        # Use valid data for calculation
        current_eq = 0.0
        if last_valid_bal and last_valid_bal.get('data'):
             # 获取账户总权益 (totalEq)
             current_eq = float(last_valid_bal['data'][0]['details'][0]['eq'])

        sz = 0.0; pnl = 0.0; upnl = 0.0
        avg_px = 0.0; liq_px = 0.0; lever = 0.0
        mark_px = 0.0; margin = 0.0; mgn_ratio = 0.0
        
        # Helper for safe float conversion
        def safe_float(val, default=0.0):
            try:
                if val is None or str(val).strip() == "":
                    return default
                return float(val)
            except:
                return default

        # Process position from LAST VALID data
        if last_valid_pos and last_valid_pos.get('data'):
            p = last_valid_pos['data'][0]
            # Use safe_float for size check
            raw_sz = safe_float(p.get('pos'), 0.0)
            
            # [Fix] XRP Contract Size = 100 Coins
            # API returns contracts (e.g. 13), App shows coins (e.g. 1300)
            CT_VAL = 100.0
            
            if p['posSide']=='long' and raw_sz > 0:
                sz = raw_sz * CT_VAL
                avg_px = safe_float(p.get('avgPx'))
                liq_px = safe_float(p.get('liqPx'))
                lever = safe_float(p.get('lever'))
                
                mark_px = safe_float(p.get('markPx'))
                margin = safe_float(p.get('margin'))
                mgn_ratio = safe_float(p.get('mgnRatio')) * 100
                
                # [Fix] If margin is 0 (Cross Mode), calculate approx Initial Margin
                if margin == 0 and lever > 0:
                     price_for_calc = mark_px if mark_px > 0 else avg_px
                     margin = (sz * price_for_calc) / lever

                # [DEBUG] Diagnose missing data
                if mark_px == 0:
                    print(f"[调试] 缺字段? Raw Pos: {json.dumps(p)[:200]}...", flush=True)

                if avg_px > 0: pnl = (price - avg_px)/avg_px
                upnl = safe_float(p.get('upl'))
        
        if sz == 0: add_cnt = 0; tr_active = False; tr_max = 0.0
        
        # 5. 看板 (换行显示)
        ts = f"🔥{tr_max*100:.2f}%" if tr_active else "⏳"
        print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] P:{price:.4f} | RSI:{rsi_val:.1f} | PnL:{pnl*100:.2f}% | 止盈:{ts} | 持:{sz}", flush=True)

        # ... (rest of logic) ...

        # 监控
        write_monitor_data({
            "status":"xrp_spot", 
            "instId": INST_ID, 
            "strategy_file": os.path.basename(__file__),
            "market":{"price":price,"rsi":rsi_val},
            "position":{
                "size": sz,
                "avgPx": avg_px,
                "liqPx": liq_px,
                "markPx": mark_px,
                "margin": margin,
                "mgnRatio": mgn_ratio,
                "lever": lever,
                "pnl_pct": pnl*100,
                "upnl": upnl
            },
            "account": {"balance": current_eq, "upnl": upnl}
        })
        time.sleep(3)

    except Exception as e:
        log_event("ERROR", f"{e}", logs); time.sleep(5)