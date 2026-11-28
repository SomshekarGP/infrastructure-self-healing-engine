# Infrastructure Monitoring and Self-Healing Engine

A modular Python-based infrastructure monitoring engine designed to detect resource utilization issues and eventually perform automated recovery operations.

## Implemented Features

- Real-time CPU, memory and disk utilization monitoring
- Configurable warning and critical thresholds
- Resource health classification
- Abstract monitoring interface
- Read-only threshold properties
- Fail-fast configuration validation
- Fault isolation for individual monitoring failures
- Modular and extensible architecture
- Import-safe application entry point

## Technology Stack

- Python
- psutil
- Object-Oriented Programming
- Git and GitHub

## Project Structure

```text
infrastructure_engine/
├── monitors/
│   ├── __init__.py
│   ├── base.py
│   ├── cpu.py
│   ├── memory.py
│   └── disk.py
├── main.py
├── requirements.txt
├── PROJECT_HANDBOOK.md
├── README.md
└── .gitignore
```

## Installation

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Usage

Configure the disk paths and resource thresholds in `main.py` according to your environment.

Run the monitoring engine:

```bash
python main.py
```

## Engineering Principles

- Separation of Concerns
- Open/Closed Principle
- Encapsulation
- Polymorphism
- DRY
- Fail-Fast Design
- Fault Isolation

## Development Roadmap

- [x] Project setup
- [x] System resource monitoring
- [x] Advanced OOP and modular architecture
- [ ] Concurrent monitoring
- [ ] Monitoring rule engine
- [ ] Automated self-healing
- [ ] Resilience and recovery strategies
- [ ] Logging and configuration management
- [ ] Automated testing
- [ ] Final integration

## Documentation

Refer to `PROJECT_HANDBOOK.md` for detailed architectural explanations, implementation decisions, Python concepts and development progress.

## Project Status

Under active development. The foundational monitoring engine is implemented. Automated recovery and continuous concurrent monitoring are planned for subsequent development phases.