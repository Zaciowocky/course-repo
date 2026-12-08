"""生产模式启动前检查：配置不对时服务直接起不来。"""
import pytest

import app as svc


@pytest.fixture()
def prod(monkeypatch):
    monkeypatch.setattr(svc, "ENV", "production")
    monkeypatch.setattr(svc, "DSN", "postgresql://u:p@db/course")
    monkeypatch.setattr(svc, "ADMIN_PASSWORD", "A-Long-Enough-Pass#2026")
    return monkeypatch


def test_development_skips_checks(monkeypatch):
    monkeypatch.setattr(svc, "ENV", "development")
    monkeypatch.setattr(svc, "DSN", None)
    monkeypatch.setattr(svc, "ADMIN_PASSWORD", svc.DEFAULT_ADMIN_PASSWORD)
    svc.check_production_config()


def test_production_ok(prod):
    svc.check_production_config()


def test_production_rejects_sqlite(prod):
    prod.setattr(svc, "DSN", None)
    with pytest.raises(RuntimeError, match="COURSE_MCP_DSN"):
        svc.check_production_config()


def test_production_rejects_default_password(prod):
    prod.setattr(svc, "ADMIN_PASSWORD", svc.DEFAULT_ADMIN_PASSWORD)
    with pytest.raises(RuntimeError, match="默认值"):
        svc.check_production_config()


def test_production_rejects_short_password(prod):
    prod.setattr(svc, "ADMIN_PASSWORD", "Short#2026")
    with pytest.raises(RuntimeError, match="12 位"):
        svc.check_production_config()
