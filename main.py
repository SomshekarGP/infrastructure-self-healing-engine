from monitors.cpu import CPUMonitor
from monitors.memory import MemoryMonitor
from monitors.disk import DiskMonitor
from engine.monitoring import MonitoringEngine
import time

def main():

    monitors = [
    CPUMonitor(75, 90),
    MemoryMonitor(80, 95),
    DiskMonitor("D:\\", 85, 95),
    DiskMonitor("Z:\\", 85, 95),
    DiskMonitor("C:\\", 80, 90)
    ]
    engine = MonitoringEngine(monitors)

    start = time.perf_counter()
    results = engine.run_concurrent()
    end = time.perf_counter()
    duration = end - start
    

    for result in results:
        if result.status == "ERROR":
            print(f"{result.name} Status: {result.status}")
            print(f"Error: {result.error}\n")
        else:
            print(f"{result.name} Usage: {result.usage}")
            print(f"{result.name} Status: {result.status}\n")

    print(f"Total execution time: {duration:.4f} seconds")


if __name__ == "__main__":
    main()