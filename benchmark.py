import time

from monitors.base import BaseMonitor
from engine.monitoring import MonitoringEngine


class FakeMonitor(BaseMonitor):

    def __init__(
        self,
        name: str,
        delay: float,
        warning: float, 
        critical: float
    ) -> None:
        super().__init__(warning, critical)
        self.name = name
        self.delay = delay


    def get_usage(self) -> float:
        time.sleep(self.delay)
        return 85.0


def main():
    monitors = [
        FakeMonitor("Fake CPU", 1, 75, 90),
        FakeMonitor("Fake Memory", 1, 75, 90),
        FakeMonitor("Fake Disk", 1, 75, 90),
        FakeMonitor("Fake Network", 1, 75, 90),
        FakeMonitor("Fake Database", 1, 75, 90)
    ]

    engine = MonitoringEngine(monitors)
    seq_results = []
    # Measure sequential execution
    start = time.perf_counter()
    for monitor in monitors:
        seq_results.append(engine.collect(monitor))
    end = time.perf_counter()
    sequential_duration = end - start


    # Measure concurrent execution
    start = time.perf_counter()
    concurrent_results = engine.run_concurrent()
    end = time.perf_counter()
    concurrent_duration = end - start

    # Print both execution times
    print(f"Sequential execution time: {sequential_duration:.4f} seconds")
    print(f"Concurrent execution time: {concurrent_duration:.4f} seconds")
    
    assert len(seq_results) == len(monitors)
    assert len(concurrent_results) == len(monitors)


if __name__ == "__main__":
    main()

