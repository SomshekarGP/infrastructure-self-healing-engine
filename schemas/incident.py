from dataclasses import dataclass, field
from uuid import UUID, uuid4
from datetime import datetime, timezone
from schemas.enums import IncidentType, IncidentStatus


@dataclass(frozen=True)
class Incident:
    monitor_name: str
    incident_type: IncidentType
    status: IncidentStatus = IncidentStatus.OPEN
    incident_id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: 
                                 datetime.now(timezone.utc))
    resolved_at: datetime | None = None


    def __post_init__(self) -> None:
        if not isinstance(self.monitor_name, str):
            raise TypeError(
                "Monitor name must be a string type."
            )

        if not isinstance(self.incident_type, IncidentType):
            raise TypeError(
                "Incident type must be an IncidentType enum member."
            )

        if not isinstance(self.status, IncidentStatus):
            raise TypeError(
                "Incident status must be an IncidentStatus enum member."
            )

        if not isinstance(self.incident_id, UUID):
            raise TypeError(
                "Incident id must be a UUID object."
            )

        if not isinstance(self.created_at, datetime):
            raise TypeError(
                "Created At must be a datetime object."
            )

        if self.resolved_at is not None and not isinstance(self.resolved_at, datetime):
            raise TypeError(
                "Resolved At must be a datetime object or None."
            )

        if self.created_at.utcoffset() is None:
            raise ValueError(
                "Created At must be a TimeZone-aware datetime."
            )

        if self.resolved_at is not None and self.resolved_at.utcoffset() is None:
            raise ValueError(
                "Resolved At must be a timezone-aware datetime."
            )

        if self.status == IncidentStatus.OPEN and self.resolved_at is not None:
            raise ValueError(
                "OPEN incidents cannot have a resolution timestamp."
            )

        if self.status == IncidentStatus.RESOLVED and self.resolved_at is None:
            raise ValueError(
                "RESOLVED incidents must have a resolution timestamp."
            )

        if self.status == IncidentStatus.RESOLVED and self.resolved_at < self.created_at:
            raise ValueError(
                "Resolution cannot precede creation."
            )