from monitors.base import BaseMonitor
from schemas.monitoring import MonitoringResult
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from schemas.enums import MonitorStatus
import time
import math

class MonitoringEngine:

    def __init__(self, monitors: list[BaseMonitor], 
                interval: float = 5.0,
                max_workers: int = 5) -> None:
        if not (isinstance(interval, (int, float))
                and not isinstance(interval, bool)
                and math.isfinite(interval)
                and (0 < interval)):
            raise ValueError(
                "Interval must be a positive finite number"
            )

        if not (isinstance(max_workers, int) 
                and not isinstance(max_workers, bool)
                and 0 < max_workers):
            raise ValueError(
                "max_workers must be a positive integer"
            ) 
        
        self.monitors = monitors.copy()
        self._interval = interval
        self._max_workers = max_workers

    @property
    def interval(self) -> float:
        return self._interval

    @property
    def max_workers(self) -> int:
        return self._max_workers

    def collect(self, monitor: BaseMonitor) -> MonitoringResult:
        
        try:
            usage = monitor.get_usage()

        except OSError as e:
            return MonitoringResult(
                name=monitor.name, 
                usage=None,
                status=MonitorStatus.ERROR,
                timestamp=datetime.now(timezone.utc),
                error=str(e)
                )
        
        status = monitor.status(usage)
        return MonitoringResult(
            name=monitor.name,
            usage=usage,
            status=status,
            timestamp=datetime.now(timezone.utc)
        )

    def run_concurrent(self) -> list[MonitoringResult]:

        results = []
        futures = dict()

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:

            for monitor in self.monitors:
                future = executor.submit(self.collect, monitor)
                futures[future] = monitor

            for future in as_completed(futures):
                monitor = futures[future]
                try: 
                    result = future.result()
                except Exception as e:
                     result = MonitoringResult(
                        name=monitor.name, 
                        usage=None,
                        status=MonitorStatus.ERROR,
                        timestamp=datetime.now(timezone.utc),
                        error=str(e)
                        )
                results.append(result)

            return results

    def run_forever(self) -> None:

        while True:
            results = self.run_concurrent()

            for result in results:
                if result.status == MonitorStatus.ERROR:
                    print(f"{result.name} Status: {result.status.value}")
                    print(f"Error: {result.error}\n")
                else:
                    print(f"{result.name} Usage: {result.usage}")
                    print(f"{result.name} Status: {result.status.value}\n")

            time.sleep(self.interval)

