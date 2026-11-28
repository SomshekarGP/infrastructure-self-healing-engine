import psutil
from .base import BaseMonitor

class CPUMonitor(BaseMonitor):
    name = "CPU"

    def get_usage(self) -> float:
        return psutil.cpu_percent(interval=1)