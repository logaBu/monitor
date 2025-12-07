import subprocess
import threading
import os
import signal
import queue

class StrategyEngine:
    def __init__(self):
        self.processes = {}  # pid -> process
        self.log_queue = queue.Queue()

    def run_strategy(self, script_path):
        # Stop if already running
        if script_path in self.processes:
            if self.processes[script_path].poll() is None:
                return "Running"
        
        # Run as a separate process
        # unbuffered output (-u) is crucial for real-time logs
        try:
            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"
            
            process = subprocess.Popen(
                ["python3", "-u", os.path.basename(script_path)], 
                stdout=subprocess.PIPE, 
                stderr=subprocess.PIPE, 
                text=True, 
                bufsize=1,
                cwd=os.path.dirname(script_path) or ".",
                env=env
            )
            
            self.processes[script_path] = process
            
            # Start threads to read stdout/stderr
            threading.Thread(target=self._monitor_output, args=(process, script_path, "INFO"), daemon=True).start()
            threading.Thread(target=self._monitor_output, args=(process, script_path, "ERROR"), daemon=True).start()
            
            return "Started"
        except Exception as e:
            return f"Failed: {e}"

    def stop_strategy(self, script_path):
        if script_path in self.processes:
            p = self.processes[script_path]
            p.terminate()
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()
            del self.processes[script_path]
            return "Stopped"
        return "Not Found"

    def _monitor_output(self, process, script_path, level):
        stream = process.stdout if level == "INFO" else process.stderr
        filename = os.path.basename(script_path)
        while True:
            line = stream.readline()
            if not line and process.poll() is not None:
                break
            if line:
                print(f"[DEBUG Engine] Captured: {line.strip()}")
                self.log_queue.put({
                    "strategy": filename,
                    "level": level,
                    "message": line.strip()
                })

    def get_status(self):
        """Return list of running strategies"""
        running = []
        for script_path, process in list(self.processes.items()):
            if process.poll() is None:
                running.append(os.path.basename(script_path))
            else:
                # Cleanup finished processes
                del self.processes[script_path]
        return running
