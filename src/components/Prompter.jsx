import React, { useEffect, useRef, useState } from 'react';
import { Controls } from './Controls';

export function Prompter({ script, onBack }) {
    const [isPlaying, setIsPlaying] = useState(false);
    const [speed, setSpeed] = useState(2);
    const [fontSize, setFontSize] = useState(60);
    const [mirror, setMirror] = useState(false);

    const scrollerRef = useRef(null);
    const animationFrameRef = useRef(null);

    useEffect(() => {
        let lastTime = 0;

        const scroll = (time) => {
            if (lastTime !== 0) {
                if (scrollerRef.current) {
                    // Speed factor: pixels per frame roughly
                    // Adjust multiplier to make speed range 0-10 feel natural
                    const move = (speed * 0.5);
                    scrollerRef.current.scrollTop += move;
                }
            }
            lastTime = time;
            if (isPlaying) {
                animationFrameRef.current = requestAnimationFrame(scroll);
            }
        };

        if (isPlaying) {
            animationFrameRef.current = requestAnimationFrame(scroll);
        }

        return () => {
            if (animationFrameRef.current) {
                cancelAnimationFrame(animationFrameRef.current);
            }
        };
    }, [isPlaying, speed]);

    // Handle keyboard shortcuts
    useEffect(() => {
        const handleKeyDown = (e) => {
            if (e.code === 'Space') {
                e.preventDefault();
                setIsPlaying(p => !p);
            } else if (e.code === 'ArrowUp') {
                e.preventDefault();
                setSpeed(s => Math.min(s + 0.5, 10));
            } else if (e.code === 'ArrowDown') {
                e.preventDefault();
                setSpeed(s => Math.max(s - 0.5, 0));
            }
        };

        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, []);

    return (
        <div className="fixed inset-0 bg-black z-40 flex flex-col">
            {/* Mirror Guide Line (optional, helper for center) */}
            <div className="absolute top-1/2 left-0 w-full h-px bg-red-500/20 pointer-events-none z-50" />
            <div className="absolute left-1/2 top-0 h-full w-px bg-red-500/20 pointer-events-none z-50" />

            <div
                ref={scrollerRef}
                className="flex-1 overflow-y-auto no-scrollbar relative"
                style={{
                    scrollBehavior: 'auto' // Disable smooth scrolling for JS control
                }}
            >
                {/* Padding to allow text to start at middle and end at middle */}
                <div style={{ height: '50vh' }} />

                <div
                    className="max-w-5xl mx-auto px-12 pb-32 text-center font-bold leading-tight text-white transition-all duration-300"
                    style={{
                        fontSize: `${fontSize}px`,
                        transform: mirror ? 'scaleX(-1)' : 'none'
                    }}
                >
                    {script}
                </div>

                <div style={{ height: '50vh' }} />
            </div>

            <Controls
                isPlaying={isPlaying}
                onTogglePlay={() => setIsPlaying(!isPlaying)}
                speed={speed}
                onSpeedChange={setSpeed}
                fontSize={fontSize}
                onFontSizeChange={setFontSize}
                mirror={mirror}
                onToggleMirror={() => setMirror(!mirror)}
                onBack={onBack}
            />
        </div>
    );
}
