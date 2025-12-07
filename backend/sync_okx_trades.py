"""
从OKX API同步交易历史到本地数据库
支持同步成交记录、计算盈亏
"""
import sys
import os
from pathlib import Path

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

import json
import time
import hmac
import base64
import requests
from datetime import datetime
from database import get_db

# 读取API配置
CONFIG_FILE = Path(__file__).parent / "strategies" / "config.json"
try:
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        config = json.load(f)
        API_KEY = config.get("api_key")
        SECRET_KEY = config.get("secret_key")
        PASSPHRASE = config.get("passphrase")
except Exception as e:
    print(f"⚠️ 配置文件加载失败: {e}")
    sys.exit(1)

IS_SIMULATION = "1"  # 模拟盘

class OKXClient:
    """OKX API客户端"""
    
    def __init__(self):
        self.base_url = "https://www.okx.com"
        self.api_key = API_KEY
        self.secret_key = SECRET_KEY
        self.passphrase = PASSPHRASE
    
    def _sign(self, timestamp, method, path, body=''):
        """生成签名"""
        message = timestamp + method + path + body
        mac = hmac.new(
            bytes(self.secret_key, encoding='utf8'),
            bytes(message, encoding='utf-8'),
            digestmod='sha256'
        )
        return base64.b64encode(mac.digest()).decode()
    
    def _request(self, method, path, params=None):
        """发送API请求"""
        timestamp = datetime.utcnow().isoformat(timespec='milliseconds') + 'Z'
        body = json.dumps(params) if params else ''
        sign = self._sign(timestamp, method, path, body)
        
        headers = {
            'OK-ACCESS-KEY': self.api_key,
            'OK-ACCESS-SIGN': sign,
            'OK-ACCESS-TIMESTAMP': timestamp,
            'OK-ACCESS-PASSPHRASE': self.passphrase,
            'Content-Type': 'application/json'
        }
        
        if IS_SIMULATION == "1":
            headers['x-simulated-trading'] = '1'
        
        url = self.base_url + path
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=10)
            else:
                response = requests.post(url, headers=headers, json=params, timeout=10)
            
            return response.json()
        except Exception as e:
            print(f"❌ API请求失败: {e}")
            return None
    
    def get_fills(self, inst_type='SWAP', limit=100):
        """
        获取成交历史
        
        Args:
            inst_type: SWAP（合约）或 SPOT（现货）
            limit: 返回数量（最多100）
        """
        path = f'/api/v5/trade/fills?instType={inst_type}&limit={limit}'
        return self._request('GET', path)


def sync_trades_from_okx(inst_id=None, days=7):
    """
    从OKX同步交易历史
    
    Args:
        inst_id: 交易对，如 'XRP-USDT-SWAP'，None表示全部
        days: 同步最近多少天的数据
    """
    print("=" * 60)
    print("🔄 开始从OKX同步交易历史...")
    print("=" * 60)
    
    client = OKXClient()
    db = get_db()
    
    # 获取合约成交记录
    print("\n📡 正在获取合约成交记录...")
    fills_result = client.get_fills(inst_type='SWAP', limit=100)
    
    if not fills_result or fills_result.get('code') != '0':
        print(f"❌ 获取成交记录失败: {fills_result}")
        return
    
    fills = fills_result.get('data', [])
    print(f"✅ 获取到 {len(fills)} 条成交记录")
    
    # 按交易对分组
    trades_by_inst = {}
    for fill in fills:
        inst = fill['instId']
        if inst_id and inst != inst_id:
            continue
        
        if inst not in trades_by_inst:
            trades_by_inst[inst] = []
        trades_by_inst[inst].append(fill)
    
    print(f"\n📊 涉及交易对: {list(trades_by_inst.keys())}")
    
    # 处理每个交易对的记录
    total_synced = 0
    for inst, inst_fills in trades_by_inst.items():
        print(f"\n{'='*50}")
        print(f"处理 {inst} 的 {len(inst_fills)} 条记录...")
        
        # 按时间排序（从旧到新）
        inst_fills.sort(key=lambda x: x['ts'])
        
        # 匹配开仓和平仓
        for fill in inst_fills:
            side = fill['side']  # buy/sell
            pos_side = fill['posSide']  # long/short/net
            price = float(fill['fillPx'])
            size = float(fill['fillSz'])
            fee = float(fill['fee'])
            timestamp = datetime.fromtimestamp(int(fill['ts']) / 1000).isoformat()
            
            # 判断是开仓还是平仓
            # long + buy = 开仓, long + sell = 平仓
            # short + sell = 开仓, short + buy = 平仓
            if pos_side == 'long':
                action = 'open' if side == 'buy' else 'close'
                trade_side = 'long'
            elif pos_side == 'short':
                action = 'open' if side == 'sell' else 'close'
                trade_side = 'short'
            else:
                # net模式暂不处理
                continue
            
            # 如果是平仓，尝试找到对应的开仓记录计算盈亏
            pnl = 0
            pnl_pct = 0
            open_trade_id = None
            
            if action == 'close':
                # 查找最近的未平仓记录
                open_trade = db.get_last_open_trade('okx_api_sync', inst)
                if open_trade:
                    open_price = open_trade['price']
                    if trade_side == 'long':
                        pnl = (price - open_price) * size - abs(fee)
                        pnl_pct = ((price / open_price) - 1) * 100
                    else:
                        pnl = (open_price - price) * size - abs(fee)
                        pnl_pct = ((open_price / price) - 1) * 100
                    open_trade_id = open_trade['id']
            
            # 记录到数据库
            trade_id = db.record_trade(
                strategy_file='okx_api_sync',
                inst_id=inst,
                action=action,
                side=trade_side,
                price=price,
                size=size,
                pnl=pnl,
                pnl_pct=pnl_pct,
                open_trade_id=open_trade_id,
                metadata={'fee': fee, 'fill_id': fill.get('billId', fill.get('tradeId', ''))}
            )
            
            action_icon = "📈" if action == 'open' else "📉"
            pnl_str = f" | 盈亏: ${pnl:.2f}" if action == 'close' else ""
            print(f"{action_icon} {action.upper()} {trade_side} @ ${price:.4f} × {size}{pnl_str}")
            total_synced += 1
    
    print(f"\n{'='*60}")
    print(f"✅ 同步完成！共导入 {total_synced} 条交易记录")
    print(f"{'='*60}")
    
    # 显示统计
    stats = db.get_statistics()
    print(f"\n📊 数据库统计:")
    print(f"   总交易: {stats['total_trades']}")
    print(f"   已平仓: {stats['closed_trades']}")
    print(f"   胜率: {stats['win_rate']}%")
    print(f"   总盈亏: ${stats['total_pnl']}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='从OKX同步交易历史')
    parser.add_argument('--inst-id', type=str, help='指定交易对，如 XRP-USDT-SWAP')
    parser.add_argument('--days', type=int, default=7, help='同步最近几天（默认7天）')
    
    args = parser.parse_args()
    
    sync_trades_from_okx(inst_id=args.inst_id, days=args.days)
