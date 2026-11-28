import psutil
from .base import BaseMonitor

class DiskMonitor(BaseMonitor):

    def __init__(self, path: str, warning: float, critical: float) -> None:
        super().__init__(warning, critical)

        self.path = path
        self.name = f"Disk {path}"

    def get_usage(self) -> float:
        return psutil.disk_usage(self.path).percent