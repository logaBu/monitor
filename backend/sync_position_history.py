"""
从OKX API同步历史仓位到本地数据库
使用 positions-history API 获取完整的开仓-平仓记录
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
    
    def get_positions_history(self, inst_type='SWAP', inst_id=None, limit=100):
        """
        获取历史仓位
        
        Args:
            inst_type: SWAP（合约）或 SPOT（现货）
            inst_id: 指定交易对，如 'XRP-USDT-SWAP'
            limit: 返回数量（最多100）
        """
        path = f'/api/v5/account/positions-history?instType={inst_type}&limit={limit}'
        if inst_id:
            path += f'&instId={inst_id}'
        return self._request('GET', path)


def sync_positions_from_okx(inst_id=None, limit=100):
    """
    从OKX同步历史仓位
    
    Args:
        inst_id: 交易对，如 'XRP-USDT-SWAP'，None表示全部
        limit: 同步数量（最多100）
    """
    print("=" * 60)
    print("🔄 开始从OKX同步历史仓位...")
    print("=" * 60)
    
    client = OKXClient()
    db = get_db()
    
    # 获取历史仓位
    print("\n📡 正在获取历史仓位记录...")
    positions_result = client.get_positions_history(inst_type='SWAP', inst_id=inst_id, limit=limit)
    
    if not positions_result or positions_result.get('code') != '0':
        print(f"❌ 获取历史仓位失败: {positions_result}")
        return
    
    positions = positions_result.get('data', [])
    print(f"✅ 获取到 {len(positions)} 条历史仓位")
    
    if len(positions) == 0:
        print("⚠️ 没有历史仓位数据")
        return
    
    # 处理每条仓位记录
    total_synced = 0
    for pos in positions:
        inst = pos['instId']
        direction = pos['direction']  # 'long' or 'short'
        
        # 开仓信息
        open_time = datetime.fromtimestamp(int(pos['cTime']) / 1000).isoformat()
        open_price = float(pos['openAvgPx'])
        open_size = float(pos['openMaxPos'])
        
        # 平仓信息
        close_time = datetime.fromtimestamp(int(pos['uTime']) / 1000).isoformat()
        close_price = float(pos['closeAvgPx'])
        close_size = float(pos['closeTotalPos'])
        
        # 盈亏信息
        pnl = float(pos['realizedPnl'])  # 已实现盈亏（包含资金费）
        pnl_ratio = float(pos['pnlRatio']) * 100  # 盈亏比例（转为百分比）
        fee = float(pos['fee'])
        funding_fee = float(pos['fundingFee'])
        
        # 记录开仓
        open_trade_id = db.record_trade(
            strategy_file='okx_position_history',
            inst_id=inst,
            action='open',
            side=direction,
            price=open_price,
            size=open_size,
            pnl=0,
            pnl_pct=0,
            open_trade_id=None,
            metadata={
                'pos_id': pos['posId'],
                'lever': pos['lever'],
                'mgnMode': pos['mgnMode'],
                'timestamp_override': open_time  # 使用真实开仓时间
            }
        )
        
        # 更新开仓记录的时间戳为真实时间
        db.conn.execute(
            "UPDATE trades SET timestamp = ? WHERE id = ?",
            (open_time, open_trade_id)
        )
        db.conn.commit()
        
        # 记录平仓
        close_trade_id = db.record_trade(
            strategy_file='okx_position_history',
            inst_id=inst,
            action='close',
            side=direction,
            price=close_price,
            size=close_size,
            pnl=pnl,
            pnl_pct=pnl_ratio,
            open_trade_id=open_trade_id,
            metadata={
                'pos_id': pos['posId'],
                'fee': fee,
                'funding_fee': funding_fee,
                'timestamp_override': close_time
            }
        )
        
        # 更新平仓记录的时间戳为真实时间
        db.conn.execute(
            "UPDATE trades SET timestamp = ? WHERE id = ?",
            (close_time, close_trade_id)
        )
        db.conn.commit()
        
        # 打印信息
        pnl_color = "🟢" if pnl >= 0 else "🔴"
        print(f"{pnl_color} {inst} {direction.upper()}")
        print(f"   开仓: {open_time[:16]} @ ${open_price:.4f} × {open_size}")
        print(f"   平仓: {close_time[:16]} @ ${close_price:.4f} × {close_size}")
        print(f"   盈亏: ${pnl:.2f} ({pnl_ratio:.2f}%) | 手续费: ${fee:.2f} | 资金费: ${funding_fee:.2f}")
        print()
        
        total_synced += 1
    
    print(f"{'='*60}")
    print(f"✅ 同步完成！共导入 {total_synced} 条仓位记录（{total_synced * 2} 条交易）")
    print(f"{'='*60}")
    
    # 显示统计
    stats = db.get_statistics(strategy_file='okx_position_history')
    print(f"\n📊 数据库统计:")
    print(f"   总交易: {stats['total_trades']}")
    print(f"   已平仓: {stats['closed_trades']}")
    print(f"   胜率: {stats['win_rate']}%")
    print(f"   总盈亏: ${stats['total_pnl']:.2f}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='从OKX同步历史仓位')
    parser.add_argument('--inst-id', type=str, help='指定交易对，如 XRP-USDT-SWAP')
    parser.add_argument('--limit', type=int, default=100, help='同步数量（默认100，最多100）')
    
    args = parser.parse_args()
    
    sync_positions_from_okx(inst_id=args.inst_id, limit=args.limit)
