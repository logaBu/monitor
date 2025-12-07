import React from 'react';
import { Play, Pause, Settings, ArrowLeft, Type, MoveVertical, FlipHorizontal } from 'lucide-react';
import { cn } from '../lib/utils';

export function Controls({
    isPlaying,
    onTogglePlay,
    speed,
    onSpeedChange,
    fontSize,
    onFontSizeChange,
    mirror,
    onToggleMirror,
    onBack
}) {
    return (
        <div className="fixed bottom-8 left-1/2 -translate-x-1/2 bg-zinc-900/90 backdrop-blur-md border border-zinc-800 p-4 rounded-2xl shadow-2xl flex items-center gap-6 z-50 transition-all hover:bg-zinc-900">
            <button
                onClick={onBack}
                className="p-2 hover:bg-zinc-800 rounded-full text-zinc-400 hover:text-white transition-colors"
                title="Back to Editor"
            >
                <ArrowLeft size={20} />
            </button>

            <div className="h-8 w-px bg-zinc-800" />

            <button
                onClick={onTogglePlay}
                className={cn(
                    "p-3 rounded-full transition-all",
                    isPlaying
                        ? "bg-red-500/10 text-red-500 hover:bg-red-500/20"
                        : "bg-green-500/10 text-green-500 hover:bg-green-500/20"
                )}
            >
                {isPlaying ? <Pause size={24} fill="currentColor" /> : <Play size={24} fill="currentColor" />}
            </button>

            <div className="h-8 w-px bg-zinc-800" />

            <div className="flex flex-col gap-1 w-32">
                <div className="flex justify-between text-xs text-zinc-500 font-medium">
                    <span className="flex items-center gap-1"><MoveVertical size={10} /> Speed</span>
                    <span>{speed}</span>
                </div>
                <input
                    type="range"
                    min="0"
                    max="10"
                    step="0.5"
                    value={speed}
                    onChange={(e) => onSpeedChange(Number(e.target.value))}
                    className="h-1.5 bg-zinc-800 rounded-full appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-blue-500"
                />
            </div>

            <div className="flex flex-col gap-1 w-32">
                <div className="flex justify-between text-xs text-zinc-500 font-medium">
                    <span className="flex items-center gap-1"><Type size={10} /> Size</span>
                    <span>{fontSize}px</span>
                </div>
                <input
                    type="range"
                    min="20"
                    max="150"
                    step="2"
                    value={fontSize}
                    onChange={(e) => onFontSizeChange(Number(e.target.value))}
                    className="h-1.5 bg-zinc-800 rounded-full appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-purple-500"
                />
            </div>

            <div className="h-8 w-px bg-zinc-800" />

            <button
                onClick={onToggleMirror}
                className={cn(
                    "p-2 rounded-full transition-colors",
                    mirror ? "bg-blue-500/10 text-blue-500" : "hover:bg-zinc-800 text-zinc-400 hover:text-white"
                )}
                title="Mirror Mode"
            >
                <FlipHorizontal size={20} />
            </button>
        </div>
    );
}
