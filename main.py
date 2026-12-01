from monitors.cpu import CPUMonitor
from monitors.memory import MemoryMonitor
from monitors.disk import DiskMonitor
from engine.monitoring import MonitoringEngine

def main():

    monitors = [
    CPUMonitor(75, 90),
    MemoryMonitor(80, 95),
    DiskMonitor("D:\\", 85, 95),
    DiskMonitor("Z:\\", 85, 95),
    DiskMonitor("C:\\", 80, 90)
    ]
    engine = MonitoringEngine(monitors, max_workers=5)
    engine.max_workers = 10

    try:
        engine.run_forever()
    except KeyboardInterrupt:
        print("Monitoring Engine Stopped.")


if __name__ == "__main__":
    main()