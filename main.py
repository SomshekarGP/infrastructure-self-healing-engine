from monitors.cpu import CPUMonitor
from monitors.memory import MemoryMonitor
from monitors.disk import DiskMonitor
from engine.monitoring import MonitoringEngine
import platform

def main():

    monitors = [
    CPUMonitor(75, 90),
    MemoryMonitor(80, 95),
    ]
    os_name = platform.system()

    if os_name == "Windows":
        monitors.append(DiskMonitor("D:\\", 85, 90))
        monitors.append(DiskMonitor("C:\\", 80, 90))
    elif os_name == "Linux":
        monitors.append(DiskMonitor("/", 80, 90))

    engine = MonitoringEngine(monitors, max_workers=5)

    try:
        engine.run_forever()
    except KeyboardInterrupt:
        print("Monitoring Engine Stopped.")


if __name__ == "__main__":
    main()