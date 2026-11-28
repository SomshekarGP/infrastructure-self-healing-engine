import psutil
from .base import BaseMonitor

class MemoryMonitor(BaseMonitor):
    name = "Memory"
    
    def get_usage(self) -> float:
        return psutil.virtual_memory().percent