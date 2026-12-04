from enum import Enum


class MonitorStatus(Enum):

    HEALTHY = "HEALTHY"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    ERROR = "ERROR"

class IncidentType(Enum):

    RESOURCE_CRITICAL = "RESOURCE_CRITICAL"
    MONITORING_FAILURE = "MONITORING_FAILURE"

class IncidentStatus(Enum):

    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
