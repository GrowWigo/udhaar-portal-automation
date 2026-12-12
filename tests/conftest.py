import sys
sys.path.insert(0, "src")
import pytest
from udhaar import config


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    monkeypatch.setenv("SETTINGS_PATH", str(tmp_path / "settings.json"))
    for k in ("SETTINGS_BACKEND", "SEND_LOG_BACKEND", "SOURCE", "ADMIN_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    config.set_overlay({})
    yield
    config.set_overlay({})
