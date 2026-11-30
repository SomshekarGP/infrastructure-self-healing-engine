# Infrastructure Monitoring and Self-Healing Engine

A Python learning project for local infrastructure monitoring and eventual controlled self-healing. The current engine performs read-only monitoring; recovery actions are not implemented.

## Implemented features

- CPU, memory and filesystem utilization using psutil.
- Abstract monitor interface, configurable validated thresholds and read-only public threshold properties.
- Structured frozen dataclass results with UTC timestamps and explicit ERROR status for expected OS collection failures.
- Dependency injection and modular architecture.
- Concurrent collection with ThreadPoolExecutor (up to five workers) and as_completed.
- Controlled sequential versus concurrent performance benchmark.

## Project structure

```text
main.py                  # Real monitoring entry point
benchmark.py             # Simulated workload and timing comparison
monitors/                # BaseMonitor, CPU, memory and disk collectors
engine/monitoring.py     # collect() and run_concurrent()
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
python main.py
python benchmark.py
```

Configure disk paths and thresholds in main.py for your machine. A nonexistent drive is useful for fault testing but should be removed from normal configuration. Results may appear in completion order rather than configuration order.

## Benchmark results

User-reported local measurements:

| Workload | Sequential mean | Concurrent mean | Speedup |
|---|---:|---:|---:|
| Real monitors (3 runs each) | 1.0022 s | 1.0022 s | 1.00x |
| Five simulated one-second waits (2 runs each) | 5.0025 s | 1.0023 s | 4.99x |

The controlled workload showed approximately 79.96% lower elapsed time. Both result-count assertions passed. This is not a general production performance guarantee; the real workload is dominated by CPU sampling. Sequential execution is implemented in benchmark.py rather than the engine.

## Roadmap and limitations

Continuous monitoring, graceful shutdown, configurable worker count, broader error resilience, network and database collectors, rule evaluation, controlled recovery, logging, configuration and automated regression tests are planned. Unexpected worker exceptions can still propagate. No production self-healing or remote monitoring is implemented.

See [PROJECT_HANDBOOK.md](PROJECT_HANDBOOK.md) for design decisions, concept explanations, debugging history and verification evidence.
