"""NVML fallback tests; fake bindings and temporary sysfs, no hardware."""
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from nextuxlinq.nvidia_metrics import NvidiaReading, read_nvidia_metrics
from nextuxlinq.system_metrics import LinuxMetricReader, LinuxSystemMetricsProvider, MetricReason


class FakeError(Exception):
    pass


@pytest.fixture
def nv(monkeypatch):
    calls = []
    def record(name, result=None):
        def method(*args):
            calls.append((name, args))
            return result
        return method
    fake = SimpleNamespace(
        NVMLError=FakeError, NVML_TEMPERATURE_GPU=0,
        nvmlInit=record("init"), nvmlShutdown=record("shutdown"),
        nvmlDeviceGetHandleByPciBusId=record("pci", "handle"),
        nvmlDeviceGetUtilizationRates=record("usage", SimpleNamespace(gpu=100)),
        nvmlDeviceGetMemoryInfo=record("memory", SimpleNamespace(total=1000, used=250)),
        nvmlDeviceGetTemperature=record("temp", 44), calls=calls,
    )
    monkeypatch.setitem(sys.modules, "pynvml", fake)
    return fake


def make_card(root: Path, index=1, vendor="0x10de", primary=True):
    device = root / f"0000:2{index}:00.0"
    device.mkdir(parents=True)
    card = root / "drm" / f"card{index}"
    card.mkdir(parents=True)
    (card / "device").symlink_to(device, target_is_directory=True)
    (device / "vendor").write_text(vendor)
    (device / "boot_vga").write_text("1" if primary else "0")
    return device


def test_nvml_matches_selected_pci_and_keeps_true_values(tmp_path, nv):
    make_card(tmp_path, index=0, vendor="0x1002", primary=False)
    make_card(tmp_path, index=1)
    reader = LinuxMetricReader(drm_root=tmp_path / "drm")
    data = reader.gpu_telemetry()
    assert data.usage == "100"
    assert LinuxSystemMetricsProvider._gpu_memory_percentage(data) == 25
    assert LinuxSystemMetricsProvider._gpu_temperature(data.temperatures) == 44
    assert ("pci", ("0000:21:00.0",)) in nv.calls
    assert nv.calls[-1] == ("shutdown", ())


def test_nvml_missing_dependency_is_safe(monkeypatch):
    monkeypatch.setitem(sys.modules, "pynvml", None)
    assert read_nvidia_metrics("0000:2d:00.0", usage=True, memory=True, temperature=True) == NvidiaReading()


@pytest.mark.parametrize("vendor", ["0x1002", "0x8086"])
def test_non_nvidia_never_uses_nvml(tmp_path, nv, vendor):
    make_card(tmp_path, vendor=vendor)
    assert LinuxMetricReader(drm_root=tmp_path / "drm").gpu_telemetry().usage is None
    assert nv.calls == []


def test_ambiguous_gpu_never_uses_nvml(tmp_path, nv):
    make_card(tmp_path, index=0, primary=False)
    make_card(tmp_path, index=1, primary=False)
    data = LinuxMetricReader(drm_root=tmp_path / "drm").gpu_telemetry()
    assert data.selection_reason is MetricReason.AMBIGUOUS_SOURCE
    assert nv.calls == []


def test_sysfs_preferred_and_only_missing_metrics_queried(tmp_path, nv):
    device = make_card(tmp_path)
    (device / "gpu_busy_percent").write_text("73")
    (device / "mem_info_vram_total").write_text("2000")
    (device / "mem_info_vram_used").write_text("500")
    data = LinuxMetricReader(drm_root=tmp_path / "drm").gpu_telemetry()
    assert data.usage == "73"
    assert data.memory_total == "2000"
    assert data.memory_used == "500"
    assert LinuxSystemMetricsProvider._gpu_temperature(data.temperatures) == 44
    assert [name for name, _ in nv.calls] == ["init", "pci", "temp", "shutdown"]


def test_complete_sysfs_does_not_use_nvml(tmp_path, nv):
    device = make_card(tmp_path)
    (device / "gpu_busy_percent").write_text("73")
    (device / "mem_info_vram_total").write_text("2000")
    (device / "mem_info_vram_used").write_text("500")
    hwmon = device / "hwmon" / "hwmon0"
    hwmon.mkdir(parents=True)
    (hwmon / "temp1_input").write_text("62000")
    (hwmon / "temp1_label").write_text("edge")
    data = LinuxMetricReader(drm_root=tmp_path / "drm").gpu_telemetry()
    assert LinuxSystemMetricsProvider._gpu_temperature(data.temperatures) == 62
    assert nv.calls == []


def test_partial_sysfs_memory_uses_complete_nvml_pair(tmp_path, nv):
    device = make_card(tmp_path)
    (device / "mem_info_vram_total").write_text("2000")
    data = LinuxMetricReader(drm_root=tmp_path / "drm").gpu_telemetry()
    assert (data.memory_total, data.memory_used) == ("1000", "250")


def test_suspended_gpu_skipped(tmp_path, nv):
    device = make_card(tmp_path)
    (device / "power").mkdir()
    (device / "power" / "runtime_status").write_text("suspended")
    assert LinuxMetricReader(drm_root=tmp_path / "drm").gpu_telemetry().usage is None
    assert nv.calls == []


def fail(*args):
    raise FakeError("mock driver failure")


def test_init_failure_does_not_shutdown(nv):
    nv.nvmlInit = fail
    assert read_nvidia_metrics("0000:2d:00.0", usage=True, memory=True, temperature=True) == NvidiaReading()
    assert nv.calls == []


def test_lookup_failure_balances_init(nv):
    nv.nvmlDeviceGetHandleByPciBusId = fail
    assert read_nvidia_metrics("0000:2d:00.0", usage=True, memory=True, temperature=True) == NvidiaReading()
    assert nv.calls[-1] == ("shutdown", ())


def test_partial_driver_failure_does_not_hide_other_metrics(nv):
    nv.nvmlDeviceGetTemperature = fail
    result = read_nvidia_metrics("0000:2d:00.0", usage=True, memory=True, temperature=True)
    assert result == NvidiaReading("100", "1000", "250", None)
    assert nv.calls[-1] == ("shutdown", ())


def test_invalid_values_and_invalid_pci(nv):
    nv.nvmlDeviceGetUtilizationRates = lambda handle: SimpleNamespace(gpu=101)
    nv.nvmlDeviceGetMemoryInfo = lambda handle: SimpleNamespace(total=0, used=1)
    nv.nvmlDeviceGetTemperature = lambda *args: 999
    assert read_nvidia_metrics("0000:2d:00.0", usage=True, memory=True, temperature=True) == NvidiaReading()
    nv.calls.clear()
    assert read_nvidia_metrics("not-pci", usage=True, memory=True, temperature=True) == NvidiaReading()
    assert nv.calls == []
