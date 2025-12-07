import React, { useEffect, useRef, useState } from 'react';
import { createChart, ColorType, CandlestickSeries } from 'lightweight-charts';

const CandleChart = ({ instId }) => {
    // ... refs ...
    const chartContainerRef = useRef(null);
    const chartRef = useRef(null);
    const seriesRef = useRef(null);
    const [price, setPrice] = useState(null);
    const [error, setError] = useState(null);

    useEffect(() => {
        if (!chartContainerRef.current) return;

        try {
            // Initialize Chart
            chartRef.current = createChart(chartContainerRef.current, {
                width: chartContainerRef.current.clientWidth,
                height: 300,
                layout: {
                    background: { type: ColorType.Solid, color: '#0f172a' },
                    textColor: '#94a3b8',
                },
                grid: {
                    vertLines: { color: '#1e293b' },
                    horzLines: { color: '#1e293b' },
                },
                localization: {
                    locale: 'zh-CN',
                    timeFormatter: (timestamp) => {
                        return new Date(timestamp * 1000).toLocaleString('zh-CN', {
                            hour12: false,
                            month: 'numeric',
                            day: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit'
                        });
                    }
                },
                timeScale: {
                    timeVisible: true,
                    secondsVisible: false,
                },
                rightPriceScale: {
                    visible: true,
                    borderVisible: false,
                },
            });

            seriesRef.current = chartRef.current.addSeries(CandlestickSeries, {
                upColor: '#22c55e',
                downColor: '#ef4444',
                borderVisible: false,
                wickUpColor: '#22c55e',
                wickDownColor: '#ef4444',
            });

            const handleResize = () => {
                if (chartRef.current) {
                    chartRef.current.applyOptions({ width: chartContainerRef.current.clientWidth });
                }
            };
            window.addEventListener('resize', handleResize);

            return () => {
                window.removeEventListener('resize', handleResize);
                if (chartRef.current) chartRef.current.remove();
            };
        } catch (e) {
            console.error("Chart Error:", e);
            setError(e.toString());
        }
    }, []);

    // ... (rest of data fetching unchanged) ...

    // Data Fetching
    useEffect(() => {
        if (!instId || !seriesRef.current) return;

        const fetchData = async () => {
            try {
                // Fetch history (last 100 1m bars)
                // OKX API returns: [ts, open, high, low, close, vol, ...]
                const res = await fetch(`https://www.okx.com/api/v5/market/candles?instId=${instId}&bar=15m&limit=100`);
                const json = await res.json();

                if (json.code === '0') {
                    const data = json.data.reverse().map(item => ({
                        time: parseInt(item[0]) / 1000,
                        open: parseFloat(item[1]),
                        high: parseFloat(item[2]),
                        low: parseFloat(item[3]),
                        close: parseFloat(item[4]),
                    }));

                    seriesRef.current.setData(data);
                    if (data.length > 0) setPrice(data[data.length - 1].close);
                }
            } catch (err) {
                console.error("Failed to fetch candle data:", err);
            }
        };

        fetchData();
        const interval = setInterval(fetchData, 5000); // Update every 5s

        return () => clearInterval(interval);
    }, [instId]);

    if (error) {
        return <div className="p-4 text-red-500 bg-red-900/20 rounded">Chart Error: {error}</div>;
    }

    return (
        <div className="w-full relative">
            <div ref={chartContainerRef} className="w-full h-80" />
            <div className="absolute top-2 left-2 bg-slate-800/80 px-2 py-1 rounded text-xs text-white">
                {instId} {price && <span className="font-mono text-green-400">${price}</span>}
            </div>
        </div>
    );
};

export default CandleChart;
