"""
交易数据库工具类
用于记录和查询交易历史
"""
import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

# 数据库文件路径
DB_FILE = Path(__file__).parent.parent / "trades.db"


class TradeDatabase:
    """交易数据库管理类"""
    
    def __init__(self, db_path: str = None):
        self.db_path = db_path or str(DB_FILE)
        self._init_database()
    
    def _init_database(self):
        """初始化数据库表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建交易记录表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                strategy_file TEXT NOT NULL,
                inst_id TEXT NOT NULL,
                action TEXT NOT NULL,
                side TEXT NOT NULL,
                price REAL NOT NULL,
                size REAL NOT NULL,
                pnl REAL DEFAULT 0,
                pnl_pct REAL DEFAULT 0,
                timestamp TEXT NOT NULL,
                open_trade_id INTEGER,
                metadata TEXT,
                FOREIGN KEY (open_trade_id) REFERENCES trades(id)
            )
        ''')
        
        # 创建索引提高查询性能
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_strategy_time 
            ON trades(strategy_file, timestamp DESC)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_inst_id 
            ON trades(inst_id, timestamp DESC)
        ''')
        
        conn.commit()
        conn.close()
    
    def record_trade(
        self,
        strategy_file: str,
        inst_id: str,
        action: str,
        side: str,
        price: float,
        size: float,
        pnl: float = 0,
        pnl_pct: float = 0,
        open_trade_id: Optional[int] = None,
        metadata: Optional[Dict] = None
    ) -> int:
        """
        记录交易
        
        Args:
            strategy_file: 策略文件名
            inst_id: 交易对
            action: 'open' 或 'close'
            side: 'long' 或 'short'
            price: 价格
            size: 数量
            pnl: 盈亏（仅平仓时有值）
            pnl_pct: 盈亏百分比
            open_trade_id: 关联的开仓记录ID（仅平仓时有值）
            metadata: 其他元数据（JSON格式）
        
        Returns:
            int: 插入记录的ID
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        timestamp = datetime.now().isoformat()
        metadata_json = json.dumps(metadata) if metadata else None
        
        cursor.execute('''
            INSERT INTO trades (
                strategy_file, inst_id, action, side, price, size,
                pnl, pnl_pct, timestamp, open_trade_id, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            strategy_file, inst_id, action, side, price, size,
            pnl, pnl_pct, timestamp, open_trade_id, metadata_json
        ))
        
        trade_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return trade_id
    
    def get_trades(
        self,
        strategy_file: Optional[str] = None,
        inst_id: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict]:
        """
        查询交易记录
        
        Args:
            strategy_file: 策略文件名（可选）
            inst_id: 交易对（可选）
            limit: 返回记录数量限制
        
        Returns:
            List[Dict]: 交易记录列表
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = 'SELECT * FROM trades WHERE 1=1'
        params = []
        
        if strategy_file:
            query += ' AND strategy_file = ?'
            params.append(strategy_file)
        
        if inst_id:
            query += ' AND inst_id = ?'
            params.append(inst_id)
        
        query += ' ORDER BY timestamp DESC LIMIT ?'
        params.append(limit)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        trades = []
        for row in rows:
            trade = dict(row)
            if trade['metadata']:
                trade['metadata'] = json.loads(trade['metadata'])
            trades.append(trade)
        
        conn.close()
        return trades
    
    def get_last_open_trade(self, strategy_file: str, inst_id: str) -> Optional[Dict]:
        """
        获取最后一个未平仓的开仓记录
        
        Args:
            strategy_file: 策略文件名
            inst_id: 交易对
        
        Returns:
            Optional[Dict]: 开仓记录，如果没有则返回None
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 查找最近的开仓记录，且没有对应的平仓记录
        cursor.execute('''
            SELECT * FROM trades 
            WHERE strategy_file = ? 
              AND inst_id = ? 
              AND action = 'open'
              AND id NOT IN (
                  SELECT open_trade_id FROM trades 
                  WHERE open_trade_id IS NOT NULL AND action = 'close'
              )
            ORDER BY timestamp DESC 
            LIMIT 1
        ''', (strategy_file, inst_id))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            trade = dict(row)
            if trade['metadata']:
                trade['metadata'] = json.loads(trade['metadata'])
            return trade
        return None
    
    def get_statistics(self, strategy_file: Optional[str] = None) -> Dict:
        """
        获取交易统计信息
        
        Args:
            strategy_file: 策略文件名（可选）
        
        Returns:
            Dict: 统计信息（总盈亏、胜率等）
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        query = '''
            SELECT 
                COUNT(*) as total_trades,
                SUM(CASE WHEN action = 'close' THEN 1 ELSE 0 END) as closed_trades,
                SUM(CASE WHEN action = 'close' AND pnl > 0 THEN 1 ELSE 0 END) as winning_trades,
                SUM(CASE WHEN action = 'close' THEN pnl ELSE 0 END) as total_pnl,
                AVG(CASE WHEN action = 'close' AND pnl > 0 THEN pnl END) as avg_win,
                AVG(CASE WHEN action = 'close' AND pnl < 0 THEN pnl END) as avg_loss
            FROM trades
            WHERE 1=1
        '''
        
        params = []
        if strategy_file:
            query += ' AND strategy_file = ?'
            params.append(strategy_file)
        
        cursor.execute(query, params)
        row = cursor.fetchone()
        conn.close()
        
        if row:
            total_trades, closed_trades, winning_trades, total_pnl, avg_win, avg_loss = row
            
            # Convert None to 0 for safe comparison
            total_trades = total_trades or 0
            closed_trades = closed_trades or 0
            winning_trades = winning_trades or 0
            total_pnl = total_pnl or 0
            avg_win = avg_win or 0
            avg_loss = avg_loss or 0
            
            win_rate = (winning_trades / closed_trades * 100) if closed_trades > 0 else 0
            
            return {
                'total_trades': total_trades,
                'closed_trades': closed_trades,
                'winning_trades': winning_trades,
                'win_rate': round(win_rate, 2),
                'total_pnl': round(total_pnl, 2),
                'avg_win': round(avg_win, 2),
                'avg_loss': round(avg_loss, 2),
            }
        
        return {}


# 全局单例
_db_instance = None

def get_db() -> TradeDatabase:
    """获取数据库实例（单例模式）"""
    global _db_instance
    if _db_instance is None:
        _db_instance = TradeDatabase()
    return _db_instance
