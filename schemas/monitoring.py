from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen=True)
class MonitoringResult:
    name: str
    usage: float | None
    status: str
    timestamp: datetime
    error: str | None = None

