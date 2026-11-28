from monitors.cpu import CPUMonitor
from monitors.memory import MemoryMonitor
from monitors.disk import DiskMonitor


def main():
    monitors = [CPUMonitor(75, 90),
                MemoryMonitor(80, 95),
                DiskMonitor("D:\\", 85, 95),
                DiskMonitor("Z:\\", 85, 95),
                DiskMonitor("C:\\", 80, 90),
                ]

    for monitor in monitors:
        try:
            usage = monitor.get_usage()
        except OSError as e:
            print(f"{monitor.name}: {e}\n")
            continue
        status = monitor.status(usage)
        print(
            f"{monitor.name} Usage: {usage}%\n"
            f"{monitor.name} Status: {status}\n"
        )

if __name__ == "__main__":
    main()