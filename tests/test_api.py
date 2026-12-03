"""API 契约：首页/健康检查/跳过项/运行页/安全头/分页边界。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app import app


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
