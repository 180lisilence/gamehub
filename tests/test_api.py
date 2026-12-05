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
        assert res.headers["X-Frame-Options"] == "DENY"
        assert res.headers["Referrer-Policy"] == "no-referrer"
        assert "Permissions-Policy" in res.headers


def test_admin_rejects_cross_origin_reload():
    with TestClient(app) as client:
        res = client.get("/reload", headers={"Origin": "https://evil.example"})
        assert res.status_code == 403


def test_admin_rejects_cross_origin_launch(desktop_env, monkeypatch):
    monkeypatch.setattr(registry, "get_by_id", lambda gid: desktop_env("app.exe"))
    with TestClient(app) as client:
        res = client.get("/launch/fxexe", headers={"Origin": "https://evil.example"})
        assert res.status_code == 403


def test_launch_requires_token_when_configured(desktop_env, monkeypatch):
    monkeypatch.setattr(app_module, "ADMIN_TOKEN", "secret")
    monkeypatch.setattr(registry, "get_by_id", lambda gid: desktop_env("app.exe"))
    launched: list[list[str]] = []

    def fake_popen(argv, cwd=None):
        launched.append(argv)
        return object()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    with TestClient(app) as client:
        assert client.get("/launch/fxexe").status_code == 401
        assert client.get("/launch/fxexe?token=wrong").status_code == 401
        ok = client.get("/launch/fxexe", headers={"X-Admin-Token": "secret"})
        assert ok.status_code == 200
        assert launched and launched[0][0].endswith("app.exe")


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


def test_reload_requires_token_when_configured(monkeypatch):
    monkeypatch.setattr(app_module, "ADMIN_TOKEN", "secret")
    with TestClient(app) as client:
        assert client.get("/reload").status_code == 401
        assert client.get("/reload?token=wrong").status_code == 401
        assert client.get("/reload?token=secret").status_code == 200
        assert client.get("/reload", headers={"X-Admin-Token": "secret"}).status_code == 200


def test_launch_placeholder_rejected(desktop_env, monkeypatch):
    placeholder = Game(id="demo", title="Demo", type="exe", placeholder=True, folder="fxexe")
    monkeypatch.setattr(registry, "get_by_id", lambda gid: placeholder)
    with TestClient(app) as client:
        res = client.get("/launch/demo")
        assert res.status_code == 400
        assert "占位" in res.json()["detail"]


def test_query_params_encoded():
    from app import _query_params

    qs = _query_params(category="休闲", tag="a b&c", q="x?y", sort="popular")
    assert " " not in qs
    assert "休闲" not in qs  # 中文被编码
    # & 只作为参数分隔符，值内部的 &/空格/? 已被百分号编码
    assert "a%20b%26c" in qs
    assert "x%3Fy" in qs


def test_play_accepts_forwarded_for():
    with TestClient(app) as client:
        res = client.get("/play/2048", headers={"X-Forwarded-For": "203.0.113.7, 10.0.0.1"})
        assert res.status_code == 200
