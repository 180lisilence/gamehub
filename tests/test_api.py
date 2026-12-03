"""API 契约：首页/健康检查/跳过项/运行页/安全头/分页边界。"""
from __future__ import annotations

import subprocess

import pytest
from fastapi.testclient import TestClient

import app as app_module
from app import app, registry
from core.scanner import Game


def test_root_ok():
    with TestClient(app) as client:
        res = client.get("/")
        assert res.status_code == 200
        assert "TERMINAL ARCADE" in res.text


def test_healthz():
    with TestClient(app) as client:
        res = client.get("/healthz")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["db"] is True
        assert body["games"] >= 1


def test_skipped_endpoint():
    with TestClient(app) as client:
        res = client.get("/api/games/skipped")
        assert res.status_code == 200
        assert isinstance(res.json()["skipped"], list)


def test_play_known_and_unknown():
    with TestClient(app) as client:
        ok = client.get("/play/2048")
        assert ok.status_code == 200
        missing = client.get("/play/__not_exist__")
        assert missing.status_code == 404


def test_launch_rejected_in_web_mode():
    with TestClient(app) as client:
        res = client.get("/launch/2048")
        assert res.status_code == 400


def test_security_headers_present():
    with TestClient(app) as client:
        res = client.get("/")
        assert "Content-Security-Policy" in res.headers
        assert res.headers["X-Content-Type-Options"] == "nosniff"


def test_page_clamped_out_of_range():
    with TestClient(app) as client:
        # 超末页与第 0 页都应被夹回合法范围，返回 200
        assert client.get("/?page=999").status_code == 200
        assert client.get("/?page=0").status_code == 200


def test_filter_and_sort_routes():
    with TestClient(app) as client:
        assert client.get("/?category=休闲").status_code == 200
        assert client.get("/?sort=popular").status_code == 200
        assert client.get("/?sort=recent").status_code == 200
        assert client.get("/?q=2048").status_code == 200


def test_reload_endpoint():
    with TestClient(app) as client:
        res = client.get("/reload")
        assert res.status_code == 200
        assert res.json()["loaded"] >= 1


def test_launch_unknown_game_404():
    with TestClient(app) as client:
        assert client.get("/launch/__not_exist__").status_code == 404


@pytest.fixture()
def desktop_env(monkeypatch, tmp_path):
    """切到桌面模式并指向临时 games 目录，构造一个 exe 测试条目。"""
    games_dir = tmp_path / "games"
    fx = games_dir / "fxexe"
    fx.mkdir(parents=True)
    (fx / "app.exe").write_bytes(b"MZ")

    monkeypatch.setattr(app_module, "DESKTOP_MODE", True)
    monkeypatch.setattr(app_module, "GAMES_DIR", games_dir)

    def _make(exe: str, gtype: str = "exe") -> Game:
        return Game(id="fxexe", title="FX", type=gtype, exe=exe, folder="fxexe")

    return _make


def test_launch_desktop_non_exe_rejected(desktop_env, monkeypatch):
    monkeypatch.setattr(registry, "get_by_id", lambda gid: desktop_env("app.exe", "html"))
    with TestClient(app) as client:
        assert client.get("/launch/fxexe").status_code == 400


def test_launch_desktop_absolute_path_rejected(desktop_env, monkeypatch):
    monkeypatch.setattr(registry, "get_by_id", lambda gid: desktop_env("/etc/passwd"))
    with TestClient(app) as client:
        assert client.get("/launch/fxexe").status_code == 400


def test_launch_desktop_traversal_rejected(desktop_env, monkeypatch):
    monkeypatch.setattr(registry, "get_by_id", lambda gid: desktop_env("../../evil.exe"))
    with TestClient(app) as client:
        assert client.get("/launch/fxexe").status_code == 400


def test_launch_desktop_missing_exe_404(desktop_env, monkeypatch):
    monkeypatch.setattr(registry, "get_by_id", lambda gid: desktop_env("nope.exe"))
    with TestClient(app) as client:
        assert client.get("/launch/fxexe").status_code == 404


def test_launch_desktop_success(desktop_env, monkeypatch):
    monkeypatch.setattr(registry, "get_by_id", lambda gid: desktop_env("app.exe"))
    launched: list[list[str]] = []

    def fake_popen(argv, cwd=None):
        launched.append(argv)
        return object()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    with TestClient(app) as client:
        res = client.get("/launch/fxexe")
        assert res.status_code == 200
        assert res.json()["launched"] == "app.exe"
        assert launched and launched[0][0].endswith("app.exe")
