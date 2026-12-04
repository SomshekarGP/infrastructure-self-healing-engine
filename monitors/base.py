from abc import ABC, abstractmethod
from schemas.enums import MonitorStatus

class BaseMonitor(ABC):

    def __init__(self, warning: float, critical: float) -> None:
        if not (0 <= warning < critical <= 100):
            raise ValueError(
                "Thresholds must satisfy 0 <= warning < critical <= 100"
                )
        
        self._warning = warning
        self._critical = critical

    @property
    def warning(self) -> float:
        return self._warning

    @property
    def critical(self) -> float:
        return self._critical

    @abstractmethod
    def get_usage(self) -> float:
        pass

    def status(self, usage: float) -> MonitorStatus:

        if usage < self.warning:
            return MonitorStatus.HEALTHY
        elif usage < self.critical:
            return MonitorStatus.WARNING
        else:
            return MonitorStatus.CRITICAL