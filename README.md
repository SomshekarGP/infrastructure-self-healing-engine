# Infrastructure Monitoring and Self-Healing Engine

A Python learning project for local infrastructure monitoring and eventual controlled self-healing. The current engine performs read-only monitoring; recovery actions are not implemented.

## Implemented features

- CPU, memory and filesystem utilization using psutil.
- Abstract monitor interface, configurable validated thresholds and read-only public threshold properties.
- Structured frozen dataclass results with UTC timestamps and explicit ERROR status for expected OS collection failures and ordinary unexpected worker exceptions.
- Dependency injection and modular architecture.
- Concurrent collection with ThreadPoolExecutor and as_completed; configurable positive worker count (default 5).
- Continuous fixed-delay monitoring with a validated positive finite interval (default 5 seconds).
- Graceful Ctrl+C shutdown and Future-to-monitor mapping for worker-level fault isolation.
- Controlled sequential versus concurrent performance benchmark.

## Project structure

```text
main.py                  # Real monitoring entry point
benchmark.py             # Simulated workload and timing comparison
monitors/                # BaseMonitor, CPU, memory and disk collectors
engine/monitoring.py     # collect(), run_concurrent(), run_forever()
schemas/monitoring.py    # MonitoringResult
requirements.txt
PROJECT_HANDBOOK.md
```

## Setup and execution

Python 3.10+ is required for the type syntax. From the project root on Windows:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py             # Press Ctrl+C to stop
python benchmark.py
```

Configure disk paths and thresholds in main.py for your machine. A nonexistent drive is useful for fault testing but should be removed from normal configuration. Results may appear in completion order rather than configuration order. Windows drive paths must be changed for Linux (for example `/`); automatic OS-aware path selection is not implemented. Configure the engine with `MonitoringEngine(monitors, interval=5.0, max_workers=5)`. The interval is a delay after each cycle, not the total cycle period.

## Benchmark results

User-reported local measurements:

| Workload | Sequential mean | Concurrent mean | Speedup |
|---|---:|---:|---:|
| Real monitors (3 runs each) | 1.0022 s | 1.0022 s | 1.00x |
| Five simulated one-second waits (Day 2, 2 runs each) | 5.0025 s | 1.0023 s | 4.99x |
| Five simulated one-second waits (Day 3 regression, 1 run) | 5.0030 s | 1.0036 s | 4.99x |

The controlled workload showed approximately 79.96% lower elapsed time. Both result-count assertions passed. This is not a general production performance guarantee; the real workload is dominated by CPU sampling. Sequential execution is implemented in benchmark.py rather than the engine.

## Day 3 manual verification

- Interval validation: 12/12 checks; worker configuration: 10/10 checks.
- Fault isolation: 7/7 checks, including four continuous cycles with a deliberately failing monitor (12 results, 8 healthy, 4 ERROR).
- Graceful shutdown: 6/6 checks.
- Concurrency regression run completed at approximately 4.99x speedup for simulated waits.

These are user-reported manual checks, not an automated test suite.

## Roadmap and limitations

Rule evaluation, controlled recovery, network and database collectors, logging, configuration and automated regression tests are planned. Ordinary worker exceptions are isolated, but hung workers, submission failures and errors in the exception handler are not covered. Full tracebacks are not recorded; Ctrl+C may wait for active tasks. Measurement validation and practical configuration upper bounds remain pending. No self-healing or remote monitoring is implemented.

See [PROJECT_HANDBOOK.md](PROJECT_HANDBOOK.md) for design decisions, concept explanations, debugging history and verification evidence.
