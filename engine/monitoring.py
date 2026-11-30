from monitors.base import BaseMonitor
from schemas.monitoring import MonitoringResult
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

class MonitoringEngine:

    def __init__(self, monitors: list[BaseMonitor]) -> None:
        self.monitors = monitors

    def collect(self, monitor: BaseMonitor) -> MonitoringResult:
        
        try:
            usage = monitor.get_usage()

        except OSError as e:
            return MonitoringResult(
                name=monitor.name, 
                usage=None,
                status="ERROR",
                timestamp=datetime.now(timezone.utc),
                error=str(e)
                )
        
        status = monitor.status(usage)
        return MonitoringResult(
            name=monitor.name,
            usage=usage,
            status=monitor.status(usage),
            timestamp=datetime.now(timezone.utc)
        )

    def run_concurrent(self) -> list[MonitoringResult]:

        results = []
        futures = []

        with ThreadPoolExecutor(max_workers=5) as executor:

            for monitor in self.monitors:
                future = executor.submit(self.collect, monitor)
                futures.append(future)

            for future in as_completed(futures):
                result = future.result()
                results.append(result)

        return results