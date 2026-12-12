import subprocess
import sys

import pytest

from app.services import runtime


def test_interval_seconds_uses_safe_default_and_rejects_busy_loop_values():
    assert runtime.interval_seconds(None) == 300
    assert runtime.interval_seconds("") == 300
    assert runtime.interval_seconds("600") == 600
    for value in ("not-a-number", "0", "1", "59", "86401"):
        with pytest.raises(ValueError):
            runtime.interval_seconds(value)


def test_validator_command_uses_shared_database_and_separate_python_process(tmp_path):
    command = runtime.validator_command(tmp_path / "shared.sqlite3")
    assert command == [
        sys.executable,
        "-m",
        "app.services.save_validator",
        "--database",
        str(tmp_path / "shared.sqlite3"),
        "--all-latest",
    ]


def test_runtime_runs_validator_before_api_and_repeats_after_interval(monkeypatch, tmp_path):
    calls = []
    run_results = iter([
        subprocess.CompletedProcess(args=["validator"], returncode=0),
        subprocess.CompletedProcess(args=["validator"], returncode=1),
    ])

    def fake_run(command, *, check, timeout):
        calls.append(("validator", command, check, timeout))
        return next(run_results)

    class FakeServer:
        def __init__(self, command):
            self.command = command
            self.wait_calls = 0
            self.returncode = None
            self.terminated = False

        def poll(self):
            return self.returncode

        def wait(self, timeout):
            self.wait_calls += 1
            if self.wait_calls == 1:
                raise subprocess.TimeoutExpired("uvicorn", timeout)
            self.returncode = 0
            return 0

        def terminate(self):
            self.terminated = True
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    server_instances = []

    def fake_popen(command):
        server = FakeServer(command)
        server_instances.append(server)
        calls.append(("server", command))
        return server

    monkeypatch.setenv("WUXIA_SAVE_DB_PATH", str(tmp_path / "saves.sqlite3"))
    monkeypatch.setenv("WUXIA_SAVE_VALIDATOR_INTERVAL_SECONDS", "60")
    monkeypatch.setenv("PORT", "8123")
    monkeypatch.setattr(runtime.subprocess, "run", fake_run)
    monkeypatch.setattr(runtime.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(runtime.signal, "signal", lambda *_args: None)

    assert runtime.main() == 0

    assert [item[0] for item in calls] == ["validator", "server", "validator"]
    assert calls[0][1][-3:] == ["--database", str(tmp_path / "saves.sqlite3"), "--all-latest"]
    assert calls[1][1] == [
        sys.executable, "-m", "uvicorn", "app.main:app",
        "--host", "0.0.0.0", "--port", "8123", "--workers", "1",
    ]
    assert calls[2][2:] == (False, runtime.VALIDATOR_TIMEOUT_SECONDS)
    assert server_instances[0].wait_calls == 2
    assert not server_instances[0].terminated


def test_runtime_continues_api_start_when_initial_sidecar_pass_fails(monkeypatch, tmp_path):
    class FakeServer:
        returncode = 0

        def poll(self):
            return self.returncode

        def wait(self, timeout):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    monkeypatch.setenv("WUXIA_SAVE_DB_PATH", str(tmp_path / "saves.sqlite3"))
    monkeypatch.setenv("WUXIA_SAVE_VALIDATOR_INTERVAL_SECONDS", "60")
    monkeypatch.setattr(
        runtime.subprocess,
        "run",
        lambda *_args, **_kwargs: subprocess.CompletedProcess(args=["validator"], returncode=1),
    )
    monkeypatch.setattr(runtime.subprocess, "Popen", lambda _command: FakeServer())
    monkeypatch.setattr(runtime.signal, "signal", lambda *_args: None)

    assert runtime.main() == 0
