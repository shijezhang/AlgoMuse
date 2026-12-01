"""Start and stop this checkout's API and web processes."""

import fcntl
import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from socket import create_server
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener


ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".museum"
PROGRAMS = {
    "api": ROOT / "backend" / ".venv" / "bin" / "uvicorn",
    "web": ROOT / "frontend" / "node_modules" / "vite" / "bin" / "vite.js",
}


def pid_file(service):
    return STATE / f"{service}.pid"


def owns_process(service, pid):
    command = subprocess.run(
        ["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True, check=False,
    ).stdout.strip()
    return f" {PROGRAMS[service]} " in f" {command} "


def recorded_process(service):
    try:
        pid = int(pid_file(service).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None
    return pid if pid > 0 and owns_process(service, pid) else None


def service_ports(defaults):
    api_port = int(os.environ.get("MUSEUM_API_PORT") or defaults["apiPort"])
    web_port = int(os.environ.get("MUSEUM_WEB_PORT") or defaults["webPort"])
    if not (1 <= api_port <= 65535 and 1 <= web_port <= 65535) or api_port == web_port:
        raise ValueError
    return str(api_port), str(web_port)


def wait_for_health(url, processes):
    opener = build_opener(ProxyHandler({}))
    deadline = monotonic() + 12
    while monotonic() < deadline:
        if any(process.poll() is not None for process in processes):
            return False
        try:
            with opener.open(f"{url}/api/health", timeout=.3) as response:
                health = json.load(response)
                if isinstance(health, dict) and health.get("status") == "ok":
                    return all(process.poll() is None for process in processes)
        except (URLError, TimeoutError, ValueError):
            pass
        sleep(.2)
    return False


def stop_processes():
    success = True
    for service in reversed(PROGRAMS):
        pid = recorded_process(service)
        if pid is not None:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            deadline = monotonic() + 5
            while monotonic() < deadline and owns_process(service, pid):
                sleep(.1)
            if owns_process(service, pid):
                print(f"{service} 仍在运行，查看 .museum/{service}.log", file=sys.stderr)
                success = False
                continue
        pid_file(service).unlink(missing_ok=True)
    return 0 if success else 1


def start_processes():
    if any(recorded_process(service) is not None for service in PROGRAMS):
        print("已有服务在运行，停止命令为 scripts/stop", file=sys.stderr)
        return 1
    for service in PROGRAMS:
        pid_file(service).unlink(missing_ok=True)
    if not all(program.is_file() for program in PROGRAMS.values()):
        print("请先运行 scripts/setup", file=sys.stderr)
        return 1

    defaults = json.loads((ROOT / "config" / "local-services.json").read_text(encoding="utf-8"))
    host = defaults["host"]
    try:
        api_port, web_port = service_ports(defaults)
    except ValueError:
        print("API 与网页需要使用不同的有效端口。", file=sys.stderr)
        return 1
    for port in (api_port, web_port):
        try:
            with create_server((host, int(port))):
                pass
        except OSError:
            print(f"本地端口 {port} 无法使用。", file=sys.stderr)
            return 1
    url = f"http://{host}:{web_port}"
    commands = {
        "api": [PROGRAMS["api"], "app.main:app", "--app-dir", ROOT / "backend",
                "--host", host, "--port", api_port],
        "web": ["node", PROGRAMS["web"], ROOT / "frontend", "--port", web_port],
    }
    processes = []
    ready = False
    try:
        for service, command in commands.items():
            with (STATE / f"{service}.log").open("wb") as log:
                process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log,
                                           stderr=subprocess.STDOUT, start_new_session=True,
                                           env={**os.environ, "MUSEUM_API_PORT": api_port})
            processes.append((service, process))
            pid_file(service).write_text(str(process.pid), encoding="utf-8")
        ready = wait_for_health(url, [process for _, process in processes])
    except OSError as exc:
        print(str(exc), file=sys.stderr)
    finally:
        if not ready:
            for service, process in reversed(processes):
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                pid_file(service).unlink(missing_ok=True)
    if ready:
        print(f"Algorithm Museum  {url}")
        return 0
    print("启动失败，查看 .museum/api.log 与 .museum/web.log", file=sys.stderr)
    return 1


if __name__ == "__main__":
    STATE.mkdir(exist_ok=True)
    with (STATE / "services.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        action = {"start": start_processes, "stop": stop_processes}[sys.argv[1]]
        sys.exit(action())
