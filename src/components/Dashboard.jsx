import React, { useEffect, useState, useRef } from 'react';
import { Activity, Terminal, DollarSign, PlayCircle, Square } from 'lucide-react';
import StrategyUploader from './StrategyUploader';
import CandleChart from './CandleChart';

const Dashboard = () => {
    const [logs, setLogs] = useState([]);
    const [monitorDataList, setMonitorDataList] = useState([]); // List of all strategies
    const [activeStrategyFile, setActiveStrategyFile] = useState(null); // Currently selected tab
    const [runningStrategies, setRunningStrategies] = useState([]); // Track running strategies
    const [trades, setTrades] = useState([]);
    const [tradeStats, setTradeStats] = useState({});
    const [activeTab, setActiveTab] = useState('logs'); // 'logs', 'history'
    const [currentPage, setCurrentPage] = useState(1);
    const tradesPerPage = 20;

    // Derived state for the currently selected strategy
    const currentData = monitorDataList.find(d => d.strategy_file === activeStrategyFile) || {};
    const isRunning = runningStrategies.includes(activeStrategyFile); // Naive check, improved below

    // Status ref to track running files
    const runningFilesRef = useRef([]);

    const ws = useRef(null);

    const connectWebSocket = () => {
        if (ws.current) ws.current.close();
        ws.current = new WebSocket('ws://localhost:8000/ws');

        ws.current.onopen = () => {
            console.log('Connected to WebSocket');
            // Don't show connection logs in UI
        };

        ws.current.onmessage = (event) => {
            try {
                const message = JSON.parse(event.data);
                if (message.level && message.message) {
                    addLog(message.strategy, `[${message.level}] ${message.message}`);
                }
            } catch (e) {
                addLog('Server', event.data);
            }
        };

        ws.current.onclose = () => {
            setTimeout(connectWebSocket, 3000);
        };
    };

    useEffect(() => {
        connectWebSocket();

        // Sync Status & Monitor Data
        const syncStatus = () => {
            // 1. Get List of Running Strategies
            fetch('http://localhost:8000/api/status')
                .then(res => res.json())
                .then(data => {
                    const running = data.running || [];
                    runningFilesRef.current = running;
                    setRunningStrategies(running);
                })
                .catch(err => console.error("Failed to fetch status:", err));

            // 2. Get Trades History
            fetch('http://localhost:8000/api/trades')
                .then(res => res.json())
                .then(data => {
                    setTrades(data.trades || []);
                    setTradeStats(data.statistics || {});
                })
                .catch(err => console.error("Failed to fetch trades:", err));

            // 3. Get Monitor Data
            fetch('http://localhost:8000/api/monitor')
                .then(res => res.json())
                .then(dataList => {
                    // dataList is an array of monitor objects
                    if (Array.isArray(dataList)) {
                        setMonitorDataList(dataList);

                        // Auto-select first tab if none selected
                        if (!activeStrategyFile && dataList.length > 0) {
                            setActiveStrategyFile(dataList[0].strategy_file);
                        }
                    }
                })
                .catch(() => { });
        };

        syncStatus();
        const interval = setInterval(syncStatus, 2000); // Faster polling

        return () => {
            if (ws.current) ws.current.close();
            clearInterval(interval);
        };
    }, [activeStrategyFile]);

    const addLog = (source, message) => {
        // Filter out noisy system messages
        if (message.includes('Connected to server') || message.includes('Disconnected from server')) {
            return;
        }
        setLogs(prev => [`[${new Date().toLocaleTimeString()}] [${source}]: ${message}`, ...prev].slice(0, 100));
    };

    const handleStrategyStart = async () => {
        if (!activeStrategyFile) return;
        try {
            await fetch(`http://localhost:8000/api/start?filename=${activeStrategyFile}`, { method: 'POST' });
            addLog('System', `Starting strategy: ${activeStrategyFile}`);
        } catch (e) {
            addLog('System', `Error starting strategy: ${e}`);
        }
    };

    const handleStrategyStop = async () => {
        if (!activeStrategyFile) return;
        try {
            await fetch(`http://localhost:8000/api/stop?filename=${activeStrategyFile}`, { method: 'POST' });
            addLog('System', `Stopping strategy: ${activeStrategyFile}`);
        } catch (e) {
            addLog('System', `Error stopping strategy: ${e}`);
        }
    };

    // Filter logs for current strategy
    const filteredLogs = activeStrategyFile
        ? logs.filter(l => l.includes(`[${activeStrategyFile}]`) || l.includes('[System]'))
        : logs; // Show all logs if no strategy selected

    return (
        <div className="min-h-screen bg-black text-white p-4 w-full">
            <header className="mb-4 flex justify-between items-center border-b border-slate-800 pb-3">
                <h1 className="text-2xl font-bold bg-gradient-to-r from-blue-400 to-purple-500 bg-clip-text text-transparent">
                    Quant Platform
                </h1>
                <div className="text-sm text-slate-400">
                    Status: <span className="text-green-400">Online</span>
                </div>
            </header>

            {/* TAB BAR */}
            {monitorDataList.length > 0 && (
                <div className="flex gap-2 mb-4 border-b border-slate-800 pb-2 overflow-x-auto">
                    {monitorDataList.map((m, idx) => (
                        <button
                            key={idx}
                            onClick={() => setActiveStrategyFile(m.strategy_file)}
                            className={`px-4 py-2 rounded-t-lg font-mono text-sm transition-colors ${activeStrategyFile === m.strategy_file
                                ? 'bg-slate-800 text-blue-400 border-t border-x border-slate-700'
                                : 'text-slate-500 hover:text-slate-300'
                                }`}
                        >
                            {m.instId || m.strategy_file}
                        </button>
                    ))}
                </div>
            )}

            <div className="grid grid-cols-1 xl:grid-cols-4 gap-4">
                {/* Left Column: Upload & Controls */}
                <div className="xl:col-span-1 flex flex-col gap-4">
                    <StrategyUploader onUploadSuccess={filename => {
                        // When uploaded, switch to it (naive) or wait for it to appear in monitor list
                        setActiveStrategyFile(filename);
                    }} />

                    {activeStrategyFile && (
                        <div className="p-6 bg-slate-900 rounded-lg border border-slate-800 shadow-xl">
                            <h2 className="text-xl font-bold text-white mb-4">当前策略 (Strategy)</h2>
                            <div className="text-blue-400 mb-4 font-mono text-sm">{activeStrategyFile}</div>
                            <div className="flex gap-4">
                                <button
                                    onClick={handleStrategyStart}
                                    disabled={isRunning}
                                    className={`flex-1 flex items-center justify-center gap-2 py-2 rounded font-bold ${isRunning ? 'bg-slate-700 text-slate-500 cursor-not-allowed' : 'bg-green-600 hover:bg-green-700'}`}
                                >
                                    <PlayCircle size={18} /> 启动策略
                                </button>
                                <button
                                    onClick={handleStrategyStop}
                                    disabled={!isRunning}
                                    className={`flex-1 flex items-center justify-center gap-2 py-2 rounded font-bold ${!isRunning ? 'bg-slate-700 text-slate-500 cursor-not-allowed' : 'bg-red-600 hover:bg-red-700'}`}
                                >
                                    <Square size={18} /> 停止策略
                                </button>
                            </div>
                        </div>
                    )}

                    <div className="p-6 bg-slate-900 rounded-lg border border-slate-800 shadow-xl flex-1 flex flex-col justify-between">
                        <h2 className="text-xl font-bold text-white mb-4 flex items-center gap-2">
                            <DollarSign className="text-green-500" />
                            资产概览 (Assets)
                        </h2>
                        <div className="space-y-4">
                            <div className="flex justify-between items-baseline border-b border-slate-800 pb-4">
                                <span className="text-slate-400">账户权益 (USDT)</span>
                                <span className="text-2xl font-mono text-white font-bold">
                                    ${parseFloat(currentData?.account?.balance || 0).toFixed(2)}
                                </span>
                            </div>
                            <div className="flex justify-between items-baseline pt-2">
                                <span className="text-slate-400">未实现盈亏</span>
                                <span className={`text-xl font-mono font-bold ${parseFloat(currentData?.account?.upnl || 0) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                    {parseFloat(currentData?.account?.upnl || 0) > 0 ? '+' : ''}${parseFloat(currentData?.account?.upnl || 0).toFixed(2)}
                                </span>
                            </div>
                        </div>
                    </div>

                    {currentData?.position && currentData.instId && (
                        <div className="p-6 bg-slate-900 rounded-lg border border-slate-800 shadow-xl animate-in fade-in slide-in-from-bottom-4 flex-1 flex flex-col">
                            {/* Header: Symbol & PnL */}
                            <div className="flex justify-between items-start mb-6">
                                <div>
                                    <h2 className="text-lg font-bold text-white flex items-center gap-2">
                                        {currentData.instId}
                                    </h2>
                                    <div className="flex gap-2 mt-1">
                                        <span className="bg-green-900/40 text-green-400 text-xs px-1.5 py-0.5 rounded border border-green-900">Long</span>
                                        <span className="bg-slate-800 text-slate-400 text-xs px-1.5 py-0.5 rounded border border-slate-700">Cross</span>
                                        <span className="bg-slate-800 text-slate-400 text-xs px-1.5 py-0.5 rounded border border-slate-700">{currentData.position.lever}x</span>
                                    </div>
                                </div>
                                <div className="text-right">
                                    <div className="text-xs text-slate-400 mb-1">未实现盈亏 (USDT)</div>
                                    <div className={`text-xl font-mono font-bold ${parseFloat(currentData.position.upnl || 0) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                        {parseFloat(currentData.position.upnl || 0) > 0 ? '+' : ''}{parseFloat(currentData.position.upnl || 0).toFixed(2)}
                                        <span className="text-sm ml-1">({parseFloat(currentData.position.pnl_pct || 0).toFixed(2)}%)</span>
                                    </div>
                                </div>
                            </div>

                            {/* Grid Data */}
                            <div className="grid grid-cols-3 gap-y-6 gap-x-4">
                                <div>
                                    <div className="text-xs text-slate-500 mb-1">持仓数量 (XRP)</div>
                                    <div className="text-lg font-mono text-white">{currentData.position.size || 0}</div>
                                </div>
                                <div>
                                    <div className="text-xs text-slate-500 mb-1">保证金 (USDT)</div>
                                    <div className="text-lg font-mono text-white">{parseFloat(currentData.position.margin || 0).toFixed(2)}</div>
                                </div>
                                <div className="text-right">
                                    <div className="text-xs text-slate-500 mb-1">保证金率</div>
                                    <div className="text-lg font-mono text-white">{parseFloat(currentData.position.mgnRatio || 0).toFixed(2)}%</div>
                                </div>

                                <div>
                                    <div className="text-xs text-slate-500 mb-1">开仓均价</div>
                                    <div className="text-lg font-mono text-white">{parseFloat(currentData.position.avgPx || 0).toFixed(4)}</div>
                                </div>
                                <div>
                                    <div className="text-xs text-slate-500 mb-1">标记价格</div>
                                    <div className="text-lg font-mono text-white">{parseFloat(currentData.position.markPx || 0).toFixed(4)}</div>
                                </div>
                                <div className="text-right">
                                    <div className="text-xs text-slate-500 mb-1">预估强平价</div>
                                    <div className="text-lg font-mono text-orange-500">
                                        {parseFloat(currentData.position.liqPx || 0) > 0 ? parseFloat(currentData.position.liqPx).toFixed(4) : '--'}
                                    </div>
                                </div>
                            </div>
                        </div>
                    )}
                </div>

                {/* Right Column: Charts & Logs */}
                <div className="xl:col-span-3 space-y-4">
                    {/* Chart Section */}
                    <div className="p-4 bg-slate-900 rounded-lg border border-slate-800 shadow-xl h-[400px] flex flex-col">
                        <h2 className="text-xl font-bold text-white mb-4 flex items-center gap-2">
                            <Activity className="text-purple-500" />
                            实时监控 (Live Monitor)
                        </h2>
                        <div className="flex-1 w-full bg-slate-950 rounded overflow-hidden relative">
                            {currentData.instId ? (
                                <CandleChart instId={currentData.instId} />
                            ) : (
                                <div className="absolute inset-0 flex items-center justify-center text-slate-500">
                                    正在等待策略启动...
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Logs & Trading History Section with Tabs */}
                    <div className="p-4 bg-slate-900 rounded-lg border border-slate-800 shadow-xl h-[400px] flex flex-col">
                        {/* Tab Bar for Logs/History */}
                        <div className="flex gap-2 border-b border-slate-700 mb-4">
                            <button
                                onClick={() => setActiveTab('logs')}
                                className={`px-4 py-2 flex items-center gap-2 transition-colors ${activeTab === 'logs' ? 'text-yellow-400 border-b-2 border-yellow-400' : 'text-slate-400 hover:text-slate-200'}`}
                            >
                                <Terminal size={16} /> 系统日志
                            </button>
                            <button
                                onClick={() => setActiveTab('history')}
                                className={`px-4 py-2 flex items-center gap-2 transition-colors ${activeTab === 'history' ? 'text-green-400 border-b-2 border-green-400' : 'text-slate-400 hover:text-slate-200'}`}
                            >
                                📊 交易记录
                            </button>
                        </div>

                        {/* Logs Content */}
                        {activeTab === 'logs' && (
                            <div className="flex-1 overflow-y-auto font-mono text-xs text-slate-300 bg-black p-4 rounded border border-slate-800">
                                {filteredLogs.length === 0 ? (
                                    <span className="text-slate-600">正在等待日志...</span>
                                ) : (
                                    filteredLogs.map((log, index) => (
                                        <div key={index} className="mb-1 border-b border-slate-900 pb-1">{log}</div>
                                    ))
                                )}
                            </div>
                        )}

                        {/* Trading History Content */}
                        {activeTab === 'history' && (
                            <div className="flex-1 flex flex-col">
                                {/* Statistics Cards */}
                                {tradeStats.closed_trades > 0 && (
                                    <div className="grid grid-cols-4 gap-3 mb-3">
                                        <div className="bg-slate-800 p-2 rounded">
                                            <div className="text-slate-400 text-xs">已平仓</div>
                                            <div className="text-white text-lg font-bold">{tradeStats.closed_trades}</div>
                                        </div>
                                        <div className="bg-slate-800 p-2 rounded">
                                            <div className="text-slate-400 text-xs">胜率</div>
                                            <div className="text-white text-lg font-bold">{tradeStats.win_rate}%</div>
                                        </div>
                                        <div className="bg-slate-800 p-2 rounded">
                                            <div className="text-slate-400 text-xs">总盈亏</div>
                                            <div className={`text-lg font-bold ${tradeStats.total_pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                                ${tradeStats.total_pnl?.toFixed(2)}
                                            </div>
                                        </div>
                                        <div className="bg-slate-800 p-2 rounded">
                                            <div className="text-slate-400 text-xs">平均盈利</div>
                                            <div className="text-green-400 text-lg font-bold">${tradeStats.avg_win?.toFixed(2)}</div>
                                        </div>
                                    </div>
                                )}

                                {/* Trading History Table */}
                                <div className="flex-1 overflow-auto">
                                    {trades.length === 0 ? (
                                        <div className="flex items-center justify-center h-full text-slate-500">
                                            暂无交易记录
                                        </div>
                                    ) : (
                                        <>
                                            <table className="w-full text-xs">
                                                <thead className="sticky top-0 bg-slate-800">
                                                    <tr className="text-left text-slate-400">
                                                        <th className="p-2">时间</th>
                                                        <th className="p-2">交易对</th>
                                                        <th className="p-2">动作</th>
                                                        <th className="p-2">方向</th>
                                                        <th className="p-2">价格</th>
                                                        <th className="p-2">数量</th>
                                                        <th className="p-2">盈亏</th>
                                                    </tr>
                                                </thead>
                                                <tbody>
                                                    {(() => {
                                                        const indexOfLastTrade = currentPage * tradesPerPage;
                                                        const indexOfFirstTrade = indexOfLastTrade - tradesPerPage;
                                                        const currentTrades = trades.slice(indexOfFirstTrade, indexOfLastTrade);
                                                        return currentTrades.map((trade, idx) => (
                                                            <tr key={idx} className="border-b border-slate-800 hover:bg-slate-800/30">
                                                                <td className="p-2 text-slate-300">
                                                                    {new Date(trade.timestamp).toLocaleString('zh-CN', {
                                                                        month: '2-digit',
                                                                        day: '2-digit',
                                                                        hour: '2-digit',
                                                                        minute: '2-digit',
                                                                        second: '2-digit'
                                                                    })}
                                                                </td>
                                                                <td className="p-2 text-white font-mono">{trade.inst_id}</td>
                                                                <td className="p-2">
                                                                    <span className={`px-2 py-0.5 rounded text-xs ${trade.action === 'open' ? 'bg-blue-900/40 text-blue-400' : 'bg-purple-900/40 text-purple-400'}`}>
                                                                        {trade.action === 'open' ? '开仓' : '平仓'}
                                                                    </span>
                                                                </td>
                                                                <td className="p-2">
                                                                    <span className={`px-2 py-0.5 rounded text-xs ${trade.side === 'long' ? 'bg-green-900/40 text-green-400' : 'bg-red-900/40 text-red-400'}`}>
                                                                        {trade.side === 'long' ? '做多' : '做空'}
                                                                    </span>
                                                                </td>
                                                                <td className="p-2 text-white font-mono">${trade.price?.toFixed(4)}</td>
                                                                <td className="p-2 text-slate-300">{trade.size}</td>
                                                                <td className={`p-2 font-bold ${trade.pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                                                    {trade.action === 'close' ? `$${trade.pnl?.toFixed(2)}` : '--'}
                                                                </td>
                                                            </tr>
                                                        ));
                                                    })()}
                                                </tbody>
                                            </table>

                                            {/* Pagination Controls */}
                                            <div className="flex items-center justify-between mt-4 px-2">
                                                <div className="text-xs text-slate-400">
                                                    显示 {Math.min((currentPage - 1) * tradesPerPage + 1, trades.length)} - {Math.min(currentPage * tradesPerPage, trades.length)} / 共 {trades.length} 条
                                                </div>
                                                <div className="flex gap-2">
                                                    <button
                                                        onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
                                                        disabled={currentPage === 1}
                                                        className={`px-3 py-1 rounded text-xs ${currentPage === 1 ? 'bg-slate-800 text-slate-600 cursor-not-allowed' : 'bg-slate-700 text-white hover:bg-slate-600'}`}
                                                    >
                                                        上一页
                                                    </button>
                                                    <div className="px-3 py-1 bg-slate-800 rounded text-xs text-white">
                                                        {currentPage} / {Math.ceil(trades.length / tradesPerPage)}
                                                    </div>
                                                    <button
                                                        onClick={() => setCurrentPage(prev => Math.min(Math.ceil(trades.length / tradesPerPage), prev + 1))}
                                                        disabled={currentPage >= Math.ceil(trades.length / tradesPerPage)}
                                                        className={`px-3 py-1 rounded text-xs ${currentPage >= Math.ceil(trades.length / tradesPerPage) ? 'bg-slate-800 text-slate-600 cursor-not-allowed' : 'bg-slate-700 text-white hover:bg-slate-600'}`}
                                                    >
                                                        下一页
                                                    </button>
                                                </div>
                                            </div>
                                        </>
                                    )}
                                </div>
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default Dashboard;
