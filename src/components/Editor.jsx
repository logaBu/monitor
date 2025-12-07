import React from 'react';
import { Play } from 'lucide-react';

export function Editor({ value, onChange, onStart }) {
    return (
        <div className="flex flex-col h-screen max-w-4xl mx-auto p-6">
            <header className="flex justify-between items-center mb-6">
                <h1 className="text-3xl font-bold bg-gradient-to-r from-blue-400 to-purple-500 bg-clip-text text-transparent">
                    Teleprompter
                </h1>
                <button
                    onClick={onStart}
                    className="flex items-center gap-2 px-6 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-full font-medium transition-all shadow-lg hover:shadow-blue-500/25"
                >
                    <Play size={20} />
                    Start Prompter
                </button>
            </header>

            <div className="flex-1 bg-zinc-900 rounded-2xl p-1 shadow-2xl border border-zinc-800">
                <textarea
                    value={value}
                    onChange={(e) => onChange(e.target.value)}
                    placeholder="Enter your script here..."
                    className="w-full h-full bg-zinc-900 text-zinc-100 p-6 rounded-xl resize-none focus:outline-none text-lg leading-relaxed placeholder:text-zinc-600"
                    spellCheck={false}
                />
            </div>

            <footer className="mt-4 text-center text-zinc-500 text-sm">
                {value.split(/\s+/).filter(Boolean).length} words · {Math.ceil(value.split(/\s+/).filter(Boolean).length / 150)} min read
            </footer>
        </div>
    );
}
