"""Report hardware visible to this process without changing the narration device."""

from importlib.util import find_spec
import os
from pathlib import Path
import platform
import re


def detect_hardware(sysfs=Path("/sys/class/drm")):
    adapters = []
    vendors = {"0x1002": "AMD", "0x10de": "NVIDIA", "0x8086": "Intel", "0x1af4": "Virtio",
               "0x1414": "Microsoft"}
    for card in sorted(sysfs.glob("card*")):
        if not re.fullmatch(r"card\d+", card.name):
            continue
        try:
            vendor = (card / "device/vendor").read_text().strip()
            device = (card / "device/device").read_text().strip()
        except OSError:
            continue
        adapters.append(f"{vendors.get(vendor, vendor)} {device}")
    runtime = []
    if find_spec("onnxruntime"):
        try:
            import onnxruntime
            runtime = onnxruntime.get_available_providers()
        except (ImportError, OSError, RuntimeError):
            pass
    logical_cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count()
    return {"architecture": platform.machine(), "logicalCpus": logical_cpus or 1,
            "platform": platform.system(), "adapters": adapters, "runtime": runtime}
