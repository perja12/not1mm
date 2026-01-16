import pytest

pytest.importorskip("PyQt6")

import not1mm.fsutils as fsutils
from not1mm import bandmap, rtc_service, vfo, logwindow, checkwindow, dxcc_tracker


def test_rtc_service_missing_config_returns_empty_dict(monkeypatch, tmp_path):
    config_path = tmp_path / "not1mm.json"
    monkeypatch.setattr(fsutils, "CONFIG_FILE", config_path)
    service = rtc_service.RTCService.__new__(rtc_service.RTCService)
    assert service.get_settings() == {}


def test_bandmap_corrupt_config_returns_empty_dict(monkeypatch, tmp_path):
    config_path = tmp_path / "not1mm.json"
    config_path.write_text("{not valid json", encoding="utf-8")
    monkeypatch.setattr(fsutils, "CONFIG_FILE", config_path)
    window = bandmap.BandMapWindow.__new__(bandmap.BandMapWindow)
    assert window.get_settings() == {}


def test_vfo_missing_config_sets_empty_pref(monkeypatch, tmp_path):
    config_path = tmp_path / "not1mm.json"
    monkeypatch.setattr(fsutils, "CONFIG_FILE", config_path)
    window = vfo.VfoWindow.__new__(vfo.VfoWindow)
    window.load_pref()
    assert window.pref == {}


@pytest.mark.parametrize(
    "window_cls",
    [logwindow.LogWindow, checkwindow.CheckWindow, dxcc_tracker.DXCCWindow],
)
def test_window_corrupt_config_sets_empty_pref(monkeypatch, tmp_path, window_cls):
    config_path = tmp_path / "not1mm.json"
    config_path.write_text("{not valid json", encoding="utf-8")
    monkeypatch.setattr(fsutils, "CONFIG_FILE", config_path)
    window = window_cls.__new__(window_cls)
    window.load_pref()
    assert window.pref == {}
