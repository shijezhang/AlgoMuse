import os
from contextlib import nullcontext
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import Mock


path = Path(__file__).resolve().parents[2] / "scripts" / "local_services.py"
spec = spec_from_file_location("local_services", path)
services = module_from_spec(spec)
spec.loader.exec_module(services)


def test_stale_pid_of_unrelated_process_is_ignored(monkeypatch, tmp_path):
    monkeypatch.setattr(services, "STATE", tmp_path)
    services.pid_file("api").write_text(str(os.getpid()), encoding="utf-8")
    assert services.recorded_process("api") is None
    assert services.stop_processes() == 0
    assert not services.pid_file("api").exists()


def test_start_rolls_back_when_web_process_cannot_spawn(monkeypatch, tmp_path):
    monkeypatch.setattr(services, "STATE", tmp_path)
    monkeypatch.setattr(services, "service_ports", lambda defaults: ("12345", "12346"))
    monkeypatch.setattr(services, "create_server", lambda address: nullcontext())
    programs = {name: tmp_path / name for name in ("api", "web")}
    for program in programs.values():
        program.touch()
    monkeypatch.setattr(services, "PROGRAMS", programs)
    api = Mock(pid=123)
    api.poll.return_value = None
    monkeypatch.setattr(services.subprocess, "Popen", Mock(side_effect=[api, OSError("can't spawn web")]))

    assert services.start_processes() == 1
    api.terminate.assert_called_once()
    api.wait.assert_called_once_with(timeout=5)
    assert not list(tmp_path.glob("*.pid"))
