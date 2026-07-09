import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server as server


def test_local_demo_login_works_without_mongo(monkeypatch):
    monkeypatch.setattr(server, "db", None)
    monkeypatch.setattr(server, "demo_store", server.load_demo_store())

    result = asyncio.run(server.login(server.LoginReq(email="engenheiro@demo.com", password="demo123")))

    assert result["token"]
    assert result["user"]["email"] == "engenheiro@demo.com"
    assert result["user"]["role"] == "engenheiro"


def test_use_demo_mode_falls_back_quickly_on_slow_ping(monkeypatch):
    class SlowDB:
        async def command(self, *args, **kwargs):
            await asyncio.sleep(5)
            return {}

    monkeypatch.setattr(server, "db", SlowDB())

    result = asyncio.run(asyncio.wait_for(server.use_demo_mode(), timeout=1.0))

    assert result is True


def test_seed_works_without_mongo(monkeypatch):
    monkeypatch.setattr(server, "db", None)
    monkeypatch.setattr(server, "demo_store", server.load_demo_store())

    result = asyncio.run(server.seed())

    assert result["ok"] is True
    assert result["obra_id"] == server.demo_store["obra"]["id"]
