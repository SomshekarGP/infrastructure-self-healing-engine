from dataclasses import dataclass
from datetime import datetime
from schemas.enums import MonitorStatus

@dataclass(frozen=True)
class MonitoringResult:
    name: str
    usage: float | None
    status: MonitorStatus
    timestamp: datetime
    error: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.status, MonitorStatus):
            raise TypeError(
                "Status must be a MonitorStatus enum member."
                ) 
