"""Optional read-only NVIDIA telemetry for an already selected PCI device."""
from dataclasses import dataclass
import re


@dataclass(frozen=True, slots=True)
class NvidiaReading:
    usage: str | None = None
    memory_total: str | None = None
    memory_used: str | None = None
    temperature: str | None = None


def read_nvidia_metrics(
    pci: str, *, usage: bool, memory: bool, temperature: bool,
) -> NvidiaReading:
    """Query only missing metrics; never select by NVML enumeration index."""
    empty = NvidiaReading()
    if not (usage or memory or temperature):
        return empty
    if re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]", pci) is None:
        return empty
    try:
        import pynvml as nv
    except (ImportError, OSError):
        return empty
    errors = (nv.NVMLError, OSError, AttributeError, TypeError, ValueError, OverflowError)
    try:
        nv.nvmlInit()
    except errors:
        return empty
    try:
        try:
            handle = nv.nvmlDeviceGetHandleByPciBusId(pci)
        except errors:
            return empty
        gpu_usage = total = used = gpu_temp = None
        if usage:
            try:
                value = nv.nvmlDeviceGetUtilizationRates(handle).gpu
                if type(value) is int and 0 <= value <= 100:
                    gpu_usage = str(value)
            except errors:
                pass
        if memory:
            try:
                info = nv.nvmlDeviceGetMemoryInfo(handle)
                if (type(info.total) is int and type(info.used) is int
                        and info.total > 0 and 0 <= info.used <= info.total):
                    total, used = str(info.total), str(info.used)
            except errors:
                pass
        if temperature:
            try:
                value = nv.nvmlDeviceGetTemperature(handle, nv.NVML_TEMPERATURE_GPU)
                if type(value) is int and -20 <= value <= 150:
                    gpu_temp = str(value)
            except errors:
                pass
        return NvidiaReading(gpu_usage, total, used, gpu_temp)
    finally:
        try:
            nv.nvmlShutdown()
        except errors:
            pass
