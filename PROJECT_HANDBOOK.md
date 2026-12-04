# Infrastructure Monitoring and Self-Healing Engine
Project 02 | Days 1–4 | Revision 4.0 | 5 December 2026

**Reading note:** Sections 1–22 preserve Day 1 history; sections 23–33 preserve Day 2 history. Sections 34–48 preserve Day 3 history. Sections 49–63 describe the current Day 4 checkpoint and supersede earlier scope statements.

## 1. Purpose and scope
Build a local resource monitoring engine that can eventually detect incidents and execute controlled recovery actions. Current scope is read-only CPU, memory and filesystem capacity monitoring. Recovery, remote monitoring, scheduling and concurrency are not implemented. The initial thresholds are teaching defaults, not production recommendations.

## 2. Environment and data flow
Windows workspace: `D:\infrastructure_engine`. Use a virtual environment and install `psutil` with `python -m pip install psutil`. The standard-library `abc` module needs no installation. Run `python main.py` from the activated environment.

Flow: monitor objects -> collect one measurement -> classify that same measurement -> report. If collection raises an expected OS error, report the failure and skip classification. The current loop runs sequentially once.

## 3. Resource collection with psutil
`psutil` exposes operating-system resource statistics through a Python interface. `cpu_percent(interval=1)` samples CPU activity over approximately one second; the calling thread waits. CPU utilization measures busy time, not storage or memory capacity. `virtual_memory()` returns a named tuple with fields such as total, available and percent. Available memory estimates what can be used without swapping; free memory alone excludes reclaimable memory. `disk_usage(path)` returns total, used, free and percent for the filesystem containing the path. This measures capacity, not disk I/O throughput. On Windows use paths such as `"C:\\"`; on Linux use `/` or other mounted paths. Different paths can refer to the same filesystem.

A named tuple supports named attribute access as well as tuple indexing. Using `.percent` is clearer than relying on a numeric index. All three collectors expose a float utilization percentage. Collect once and reuse the result: calling a collector again for classification can produce a different measurement.

## 4. Blocking, concurrency and the GIL
A blocking call prevents the calling thread from progressing until it returns. The CPU sample waits for its interval; memory and disk queries are generally quick synchronous calls, not asynchronous APIs. Independent waiting operations may overlap using threads. For example, 100 independent one-second waits take about 100 seconds sequentially, but can overlap with a bounded thread pool. Actual performance depends on resources and scheduling. In ordinary GIL-enabled CPython, only one thread executes Python bytecode at a time, but blocking waits can release the GIL. Threads therefore help many I/O-bound workloads, not necessarily CPU-bound Python computation. Concurrency has not yet been implemented. Local psutil calls do not monitor remote machines.

## 5. Object-oriented architecture
A class defines behavior and attributes; an instance represents a particular object. CPUMonitor and MemoryMonitor expose a common get_usage method. BaseMonitor holds shared status logic. Inheritance allows subclasses to reuse that logic; polymorphism allows the loop to call the same interface without checking concrete types. This avoids repeated if/elif type dispatch. DRY means avoiding duplicated knowledge; the Open/Closed Principle favors adding new monitor implementations without modifying the orchestration loop. The list of configured monitors still needs updating.

Method resolution order (MRO) determines where Python looks for inherited methods. For CPUMonitor the relevant order is CPUMonitor, BaseMonitor, ABC, object. If an attribute cannot be resolved, Python normally raises AttributeError. Instance attributes generally shadow ordinary class attributes: assigning cpu1.name does not change cpu2.name or CPUMonitor.name. CPU and memory names can be shared class attributes; disk names and paths belong to individual instances because each represents a filesystem.

`__init__` initializes an instance after creation. `self` refers to that instance. `super()` delegates to the next implementation in the MRO, not necessarily a single direct parent. In revision 0.1 no parent state needed initialization. With configurable thresholds, DiskMonitor must delegate to the parent constructor.

## 6. Abstract base classes and contracts
`ABC` and `@abstractmethod` define an abstract contract. BaseMonitor cannot be instantiated while abstract methods remain unimplemented. A subclass may inherit a concrete implementation or provide one itself. The experiment with incomplete DiskMonitor produced TypeError at instantiation, before the monitoring loop started. This is fail-fast validation of structure, not proof that the implementation returns a valid number. Type hints communicate intent and support static tooling; Python does not enforce them automatically. Shared status remains concrete because all current monitors use the same policy.

## 7. Original classification and boundaries (revision 0.1)
Below 60 is HEALTHY; 60 through values below 80 are WARNING; 80 and above are CRITICAL. Test 59.9, 60, 79.9 and 80. A failed measurement is not zero utilization and must not be classified. Future work should validate finite values in the range 0 to 100 and configure thresholds per resource. Current status logic does not do that validation.

## 8. Exceptions and fault isolation
`raise` signals an exception; `except` catches matching exceptions. OSError includes subclasses such as FileNotFoundError and PermissionError. Exception catches most ordinary application exceptions, but not KeyboardInterrupt or SystemExit. Catching OSError here targets expected OS failures without concealing unrelated bugs such as a misspelled attribute. Other psutil-specific errors may need explicit handling later.

A try block around the entire loop exits that loop when an exception occurs. A try block inside each iteration allows subsequent monitors to run. `except OSError as e` binds the exception object for reporting. Returning 0.0 on failure would falsely indicate a healthy resource. A failed assignment leaves the old variable binding intact; Python for loops do not create a new scope. If no earlier assignment exists, reading usage at module scope raises NameError. `continue` skips classification and reporting of stale utilization and advances to the next monitor. An alternative is a try/except/else structure, with successful processing in else. Keep the protected block narrow so programming bugs remain visible.

## 9. Original reference implementation — Reference implementation
The following incorporates the latest submitted code and review suggestions; it has not been run on the user's machine.

```python
import psutil
from abc import ABC, abstractmethod

class BaseMonitor(ABC):
    @abstractmethod
    def get_usage(self) -> float:
        pass

    def status(self, usage: float) -> str:
        if usage < 60:
            return "HEALTHY"
        elif usage < 80:
            return "WARNING"
        return "CRITICAL"

class CPUMonitor(BaseMonitor):
    name = "CPU"

    def get_usage(self) -> float:
        return psutil.cpu_percent(interval=1)

class MemoryMonitor(BaseMonitor):
    name = "Memory"

    def get_usage(self) -> float:
        return psutil.virtual_memory().percent

class DiskMonitor(BaseMonitor):
    def __init__(self, path: str) -> None:
        self.path = path
        self.name = f"Disk {path}"

    def get_usage(self) -> float:
        return psutil.disk_usage(self.path).percent

monitors = [CPUMonitor(), MemoryMonitor(),
            DiskMonitor("D:\\"), DiskMonitor("Z:\\"),
            DiskMonitor("C:\\")]

for monitor in monitors:
    try:
        usage = monitor.get_usage()
    except OSError as e:
        print(f"{monitor.name} Status: ERROR")
        print(f"Error: {e}\n")
        continue
    status = monitor.status(usage)
    print(f"{monitor.name} Usage: {usage}%\n"
          f"{monitor.name} Status: {status}\n")
```

## 10. Verification and debugging
Confirmed by user traceback: incomplete DiskMonitor cannot be instantiated because get_usage is abstract. Fault isolation was subsequently verified on Windows; see section 13. To verify runtime behavior, place a nonexistent drive between valid drives and check that the last valid drive reports successfully. Confirm the chosen drive is actually absent. Test a failure as the first monitor as well. Check that errors never include stale utilization. Boundary tests and automated tests remain pending. Remove the deliberately invalid drive from normal configuration after testing.

## 11. Interview revision
**Why use polymorphism?** A common interface lets the caller work with different implementations without branching on their types.

**Why ABC rather than just a parent method?** It prevents instantiation of incomplete concrete subclasses; it does not validate their behavior.

**Why instance paths?** Each disk object maintains independent configuration.

**Why not always call super?** It is needed when cooperative parent initialization or behavior is required; the current parent has no custom initialization.

**Why catch OSError instead of Exception?** Handle expected OS failures specifically and expose unrelated bugs.

**Why put try/except inside the loop?** An exception exits its enclosing try block; per-iteration handling preserves later work.

**Why continue?** It prevents use of a stale or uninitialized usage variable after failed collection.

**Why not return zero?** Zero is a valid measurement and would misrepresent unknown utilization as healthy.

## 12. Progress and next steps
Day 1: environment, resource collectors, inheritance, polymorphism, ABC and fault isolation implemented; runtime fault isolation verified. Configurable thresholds and validation are in progress; see sections 13–16. Next: modular architecture, structured results, concurrency, rule engine, controlled recovery, logging/configuration, tests and integration. These are planned, not completed. Update this handbook after each development session with code changes, observed results and explanations. Keep the Markdown file as the version-controlled source and regenerate the PDF for revision.


## 13. Runtime evidence — fault isolation
User-reported Windows run: CPU 21.0% HEALTHY; memory 82.4% CRITICAL; D drive 67.9% WARNING; Z drive WinError 3 (path not found); C drive 73.3% WARNING. Four successful checks, one handled failure, zero skipped. The C drive result after Z proves continuation for this run. The error was printed without an explicit ERROR status label; adding that label is a presentation improvement. First-monitor failure and automated regression tests remain pending.

## 14. Configurable thresholds and constructor inheritance
Hardcoded thresholds couple configuration to classification. Store warning and critical as instance attributes instead. CPU and memory inherit BaseMonitor.__init__ because they define no constructor. DiskMonitor overrides it, so it must call super().__init__(warning, critical). super follows the MRO and operates on the same disk instance, not a separate parent object. Directly assigning the two attributes in DiskMonitor works initially but duplicates logic and bypasses any parent validation. Calling BaseMonitor.__init__(self, warning, critical) also works in this simple hierarchy but is less cooperative with multiple inheritance.

Constructor parameters are local names; self.warning and self.critical persist on the instance. In status(usage), self refers to the calling object and usage is a local parameter. Calling status repeatedly does not reinitialize thresholds. With CPU thresholds 75 and 90, 75 is WARNING and 90 is CRITICAL. With memory thresholds 80 and 95, 92 is WARNING while the CPU would be CRITICAL. Missing the final return causes implicit None, despite the str annotation. Type hints do not enforce types at runtime.

## 15. Fail-fast validation and chained comparisons
The proposed invariant is 0 <= warning < critical <= 100. A chained comparison is equivalent here to three comparisons joined by and, with short-circuit evaluation and each intermediate operand evaluated once. Negate the valid condition with not to reject invalid configurations. Raise ValueError before assigning attributes. Printing an error alone does not interrupt initialization; execution would continue and store invalid values. Reversed thresholds make WARNING unreachable because the first branch accepts every usage below the higher warning threshold. Equal thresholds also eliminate the warning interval. Boundary pair (0, 100) is valid but no valid usage is HEALTHY; validity is not the same as operational suitability.

Fail-fast rejects invalid startup configuration; fault isolation handles expected runtime collection errors independently. The monitoring loop cannot catch a constructor ValueError because the constructor runs outside its try block and ValueError is not an OSError. Even a broader handler inside the loop would not catch startup errors. Validation currently concerns numeric threshold values, not explicit type enforcement or measurement validation. Mutable public attributes could bypass initialization checks later; revisit if configuration becomes mutable.

Reference target (not a claim that the full local file has been verified):
```python
class BaseMonitor(ABC):
    def __init__(self, warning: float, critical: float) -> None:
        if not (0 <= warning < critical <= 100):
            raise ValueError("Thresholds must satisfy 0 <= warning < critical <= 100")
        self.warning = warning
        self.critical = critical

    @abstractmethod
    def get_usage(self) -> float:
        pass

    def status(self, usage: float) -> str:
        if usage < self.warning:
            return "HEALTHY"
        elif usage < self.critical:
            return "WARNING"
        return "CRITICAL"

class DiskMonitor(BaseMonitor):
    def __init__(self, path: str, warning: float, critical: float) -> None:
        super().__init__(warning, critical)
        self.path = path
        self.name = f"Disk {path}"

    def get_usage(self) -> float:
        return psutil.disk_usage(self.path).percent
```
CPU and memory collectors and the per-monitor exception boundary remain unchanged. Configure each instance with its own thresholds; remove the nonexistent drive after fault testing.

## 16. Validation evidence and next milestone
User traceback confirms CPUMonitor(90, 60) raises ValueError in BaseMonitor.__init__ (line 8). Remaining independent tests: (75,90) accept; (-10,80) reject; (75,110) reject; (80,80) reject; (0,100) accept; (75.5,90.5) accept. Verify DiskMonitor rejects reversed thresholds via super and run the valid configured monitor list. Full updated source and those results have not been supplied. Next milestone: modular architecture, separating reusable monitor definitions from application orchestration. No concurrency or recovery has been implemented yet.


## 17. Final validation evidence (supersedes pending items in section 16)
User-reported runtime results: CPU reversed (90,60), negative (-10,80), above maximum (75,110), and equal (80,80) thresholds all raised ValueError. Valid CPU pairs (75,90), (0,100), and (75.5,90.5) printed their assigned values. DiskMonitor with (90,60) raised ValueError through super().__init__. A successful disk reading of 67.9% HEALTHY was also reported; the exact valid pair (85,95) was assumed, not independently shown. Thus eight exact configurations are confirmed and one disk success is conditional on that assumption.

## 18. Encapsulation and object invariants
An invariant is a condition intended to hold throughout an object's valid lifetime. Constructor validation alone did not prevent cpu.warning = 110; the user observed 110. Public attributes permit direct assignment. A single underscore signals internal use, not enforced privacy. Double underscores trigger name mangling, not security. Read-only properties preserve public access syntax while rejecting ordinary assignment. We chose read-only thresholds because runtime reconfiguration is not required yet. Direct writes to _warning remain possible; this is not absolute immutability. A setter could validate changes, but updating two related thresholds may require an atomic pair update instead.

The built-in @property decorator turns a getter into attribute-style access. Returning self.warning from the warning getter calls the same getter again until RecursionError. Return self._warning instead. Without a setter, cpu.warning = 110 raises AttributeError. The status method need not change because self.warning now invokes the getter.

User-submitted BaseMonitor implementation (move to monitors/base.py):
```python
from abc import ABC, abstractmethod

class BaseMonitor(ABC):
    def __init__(self, warning: float, critical: float) -> None:
        if not (0 <= warning < critical <= 100):
            raise ValueError("Thresholds must satisfy 0 <= warning < critical <= 100")
        self._warning = warning
        self._critical = critical

    @property
    def warning(self) -> float:
        return self._warning

    @property
    def critical(self) -> float:
        return self._critical

    @abstractmethod
    def get_usage(self) -> float:
        pass

    def status(self, usage: float) -> str:
        if usage < self.warning:
            return "HEALTHY"
        elif usage < self.critical:
            return "WARNING"
        else:
            return "CRITICAL"
```
Eight user-reported tests passed: getters return 75 and 90; assignment to either public property raises AttributeError; status(74.9) HEALTHY, status(75) WARNING, status(89.9) WARNING, status(90) CRITICAL. These are manual tests, not an automated test suite.

## 19. Modular architecture and imports
A module is a reusable unit of Python code, commonly a .py file. A regular package uses __init__.py; ours is empty. Separation of concerns keeps metric collection in concrete classes, classification and validation in BaseMonitor, and orchestration in main.py. Refactoring changes structure without intentionally changing behavior.
```text
infrastructure_engine/
    main.py
    monitors/
        __init__.py
        base.py
        cpu.py
        memory.py
        disk.py
```
Use absolute imports from main.py (from monitors.cpu import CPUMonitor) and relative imports within monitors (from .base import BaseMonitor). Each concrete module imports psutil directly; base.py only requires abc. An import binds a name in the importing module's namespace, not every module's namespace. The first successful import executes top-level code, including class and function definitions, but not ordinary function bodies unless called. Python caches module objects in sys.modules, so repeated imports normally reuse the same object within a process. Explicit reloads and new processes differ. Avoid top-level metric collection because it causes import side effects.

## 20. Debugging circular imports
Observed error: ImportError: cannot import name 'CPUMonitor' from partially initialized module 'monitors.cpu' (most likely due to a circular import). Root cause: main.py imported monitors.cpu, whose first line was from main import psutil. Running main.py directly names it __main__; importing main then starts loading it under the name main, which tries to import the still-initializing cpu module. Fix: use import psutil and from .base import BaseMonitor in cpu.py. Dependencies now point from main to concrete monitors and from concrete monitors to base and psutil, never back to main. Separate namespaces can reference the same cached psutil object.

## 21. Entry point and final integration
__name__ is __main__ when main.py runs directly and main when imported normally. Move both monitor construction and the loop into main() so imports do not initialize configurations or start collection. Reference entry-point pattern:
```python
from monitors.cpu import CPUMonitor
from monitors.memory import MemoryMonitor
from monitors.disk import DiskMonitor

def main() -> None:
    # Construct monitors and run the existing per-monitor loop here.
    ...

if __name__ == "__main__":
    main()
```
User reported all four integration tests passed: python main.py executes monitoring; python -c "import main" produces no monitoring output; python -c "from monitors.cpu import CPUMonitor" produces no monitoring output; invalid disk path does not prevent subsequent monitors running. Full final local source was not supplied, so these are user-reported results, not independent source verification. Remove the intentionally invalid drive from normal configuration after testing.

## 22. Interview revision and next session
Explain why a constructor raises rather than prints an error (printing continues initialization); why super matters in an overridden constructor (shared validation); why OSError cannot catch startup ValueError (type and location); why properties preserve the public interface; why self.warning in its getter recurses; why imports execute top-level code once normally; why each module imports its own dependencies; and why the main guard protects object construction as well as execution.

Day 1 planned scope is complete. Next proposed session: structured monitoring results, then periodic collection and bounded concurrency. Automated regression tests, configuration files, logging, recovery actions, remote monitoring and production deployment remain future work. No self-healing actions have been implemented.

# Day 2 — Structured results and concurrent orchestration

## 23. Current scope and architecture (supersedes earlier scope statements)
Day 2, completed 1 December 2026 local time, adds structured results and bounded concurrent collection. Day 1 sections above are retained as historical records; their earlier pending items and reference implementations are not the current architecture. The engine runs one cycle, locally, with up to five worker threads. Sequential execution is retained only in benchmark.py, by the user's choice. Continuous cycles, graceful shutdown, rule evaluation, recovery, remote monitoring, logging and automated tests remain future work.

```text
main.py (real monitors)       benchmark.py (FakeMonitor)
          |                            |
          +-------- inject list -------+
                       |
              MonitoringEngine
              /              \
      run_concurrent()       collect(monitor)
              |                    |
      submit collect tasks    get_usage() -> status()
              |                    |
          Future objects <--- MonitoringResult
              |
        as_completed() -> result() -> list of results
```

```text
infrastructure_engine/
    main.py
    benchmark.py
    monitors/       # base.py, cpu.py, memory.py, disk.py
    engine/         # __init__.py, monitoring.py
    schemas/        # __init__.py, monitoring.py
    requirements.txt
    README.md
    PROJECT_HANDBOOK.md
```

Main is the composition root: it constructs dependencies and displays results. Concrete monitors collect metrics; BaseMonitor validates thresholds and classifies them. The engine orchestrates calls and handles expected collection failures. The schema defines the shared result contract. The benchmark supplies simulated monitors without modifying production classes.

## 24. Dataclasses, identity and immutable snapshots
A dictionary is flexible but offers no fixed constructor contract. A regular class can define a contract but requires repetitive initialization. The standard-library dataclasses module generates __init__, __repr__ and field-based __eq__ by default. Type annotations do not validate values at runtime. Two independently created instances with equal fields compare equal with ==, but is checks whether they are the same object. Assigning result3 = result1 creates an alias, not a copy. Mutating a shared result could make its usage inconsistent with its status and corrupt historical snapshots.

```python
# schemas/monitoring.py
from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen=True)
class MonitoringResult:
    name: str
    usage: float | None
    status: str
    timestamp: datetime
    error: str | None = None
```

Frozen dataclasses reject ordinary field assignment with FrozenInstanceError (a subclass of AttributeError). Their generated initializer uses object.__setattr__ internally. Freezing is shallow: a mutable list field could still be modified, and deliberate low-level assignment can bypass the guard. Our fields are immutable values. Each collection creates a new result, not a new monitor. This reduces shared mutable state but does not prove the entire engine thread-safe. The union syntax requires Python 3.10+. Nullable does not mean optional at construction: error is omittable because it has a default. Non-default fields must precede default fields here. ERROR with usage=None means collection failed; CRITICAL means a measurement succeeded and exceeded its threshold. Never substitute zero for a failed measurement.

## 25. Time and freshness
The datetime module provides datetime, timezone and timedelta. datetime.now(timezone.utc) returns an aware UTC timestamp; datetime.now() normally returns naive local time. Subtracting naive and aware timestamps raises TypeError. UTC makes distributed records easier to compare, assuming clocks are synchronized. astimezone converts an aware timestamp to another zone. A timedelta's seconds attribute is only its normalized seconds component (0 through 86399); total_seconds() includes days and fractions. A result aged 24 hours and 30 seconds has seconds=30 but total_seconds()=86430. Future recovery decisions must consider freshness and clock skew; no freshness policy has been implemented.

For elapsed performance measurements use time.perf_counter(), a monotonic high-resolution clock, rather than wall-clock timestamps. Subtract start from end to obtain elapsed seconds. The format specifier .4f prints four decimal places. Keep display and setup outside the measured interval.

## 26. Dependency injection and method composition
MonitoringEngine receives a list of monitor objects from its caller. It depends on BaseMonitor's interface rather than constructing CPU or disk objects internally. Adding a new subclass requires caller configuration, not changes to collection logic. Dependency injection is a technique supporting loose coupling and the dependency inversion principle; they are not identical concepts. The annotation list[BaseMonitor] describes expected objects but does not enforce the type at runtime. The engine stores a reference to the list, not a copy. Do not mutate the list or monitor configuration during a cycle.

Calling self.collect(monitor) resolves the concrete monitor's get_usage at runtime, then uses inherited status. The self inside status is the actual concrete monitor instance. collect returns a new MonitoringResult, independent of the monitor. The name attribute is currently a convention, not an enforced abstract member. A test double can implement get_usage with a predictable value and reuse all threshold logic.

## 27. Collection implementation and failure isolation
Reference reconstruction from reviewed code and user-reported behavior; the complete final local engine file was not supplied.

```python
# engine/monitoring.py
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from monitors.base import BaseMonitor
from schemas.monitoring import MonitoringResult

class MonitoringEngine:
    def __init__(self, monitors: list[BaseMonitor]) -> None:
        self.monitors = monitors

    def collect(self, monitor: BaseMonitor) -> MonitoringResult:
        try:
            usage = monitor.get_usage()
        except OSError as e:
            return MonitoringResult(
                name=monitor.name, usage=None, status="ERROR",
                timestamp=datetime.now(timezone.utc), error=str(e)
            )
        status = monitor.status(usage)
        return MonitoringResult(
            name=monitor.name, usage=usage, status=status,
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
```

The narrow try block handles expected OSError failures. A failed assignment to usage leaves it unbound in this call; accessing it raises UnboundLocalError. Do not call get_usage again in the handler: the same failure may recur and escape, with implicit exception chaining. monitor.status without parentheses is a bound method, not a status string. Return the same result type on success and failure. The sequential run method originally composed collect in a loop; the user subsequently removed it. list.append mutates a list and returns None, so returning append inside a loop is incorrect and stops the loop early.

## 28. Threads, processes and the GIL
A process normally has its own virtual address space; threads within it share memory but have separate execution stacks and frames. The OS schedules threads on logical CPUs; threads are not permanently tied to one core. Processes generally cost more to create and communicate across. In conventional GIL-enabled CPython, one thread per interpreter executes Python bytecode at a time. Blocking I/O and sleep can release the GIL. Pure Python CPU-heavy tasks often benefit from multiprocessing instead; native extensions and free-threaded builds can behave differently. CPU monitoring is wait-bound here because cpu_percent(interval=1) waits for sampling, even though it measures CPU activity.

A race condition occurs when correctness depends on timing of concurrent operations. A read-modify-write counter can lose updates if two threads read the same old value before either writes. Exact reproduction depends on implementation and scheduling. A shared threading.Lock used with `with lock:` protects a critical section and releases the lock even on exceptions. Locks are not needed merely because multiple calls use the same local variable name: each collect invocation has its own local frame. self is shared, however, and self.usage would introduce shared mutable state. Local references can also point to shared objects. Our main thread alone appends results; workers return fresh frozen snapshots. Avoid claiming complete thread safety without testing shared dependencies.

## 29. Thread pools, Future objects and context managers
concurrent.futures is a standard-library module; no installation is required. ThreadPoolExecutor(max_workers=5) manages up to five reusable workers. submit(self.collect, monitor) passes a callable and its argument; submit(self.collect(monitor)) would execute the method immediately in the caller and pass its return value incorrectly. submit returns a Future representing the eventual outcome. done() checks completion or cancellation; running() checks execution; result() waits if necessary and returns the value or re-raises the worker exception; exception() retrieves a worker exception, waiting if necessary; cancel() attempts to cancel a task that has not started.

Submit all tasks before waiting. Calling result() immediately after each submit serializes the workload even with five available workers. For N equal independent waiting tasks of duration d and W workers, ideal elapsed time is ceil(N/W)*d. Ten two-second tasks with three workers take about eight seconds, not seven. Actual scheduling adds overhead.

```text
Five one-second tasks (idealized)
Sequential: [1][2][3][4][5]  5 seconds
Concurrent: [1]             1 second
            [2]
            [3]
            [4]
            [5]
```

Iterating over the futures list retrieves results in submission order, even if later tasks finish earlier. as_completed yields completed futures without preserving submission order; already-completed or tied tasks have no guaranteed relative order. With CPU=5s, memory=1s, disk=2s, ordinary iteration retrieves CPU first at 5s; as_completed can retrieve memory at 1s and disk at 2s. Both finish around 5s. Our run_concurrent still returns only after all tasks finish, so immediate alert processing is not implemented. The executor context manager calls shutdown(wait=True) on exit, including exceptional exits. It waits for pending work; it does not forcibly terminate a stuck thread. Unexpected worker exceptions currently propagate through result() and may prevent returning the complete list. Timeouts and resilience remain future work.

## 30. Controlled benchmark and test doubles
The following reflects the user's submitted benchmark plus the subsequently confirmed count assertions. FakeMonitor inherits validation and classification; calling super().__init__(warning, critical) automatically binds self. Passing self explicitly to this bound method would cause TypeError. Assigning self.warning directly raises AttributeError because the property has no setter. Assigning _warning directly bypasses validation. time.sleep suspends the calling thread, simulating independent waits without network or database dependencies.

```python
# benchmark.py
import time
from monitors.base import BaseMonitor
from engine.monitoring import MonitoringEngine

class FakeMonitor(BaseMonitor):
    def __init__(self, name: str, delay: float,
                 warning: float, critical: float) -> None:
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
    start = time.perf_counter()
    for monitor in monitors:
        seq_results.append(engine.collect(monitor))
    sequential_duration = time.perf_counter() - start

    start = time.perf_counter()
    concurrent_results = engine.run_concurrent()
    concurrent_duration = time.perf_counter() - start

    assert len(seq_results) == len(monitors)
    assert len(concurrent_results) == len(monitors)
    print(f"Sequential execution time: {sequential_duration:.4f} seconds")
    print(f"Concurrent execution time: {concurrent_duration:.4f} seconds")

if __name__ == "__main__":
    main()
```

Assertions raise AssertionError if false and can be disabled with Python optimization. Use them for test checks, not essential production validation. Equal result counts do not prove equal contents. Comparing entire result lists with == is unsuitable because timestamps differ and completion order can differ. Frozen controls assignment, eq controls value equality. A future test should compare sorted tuples of (name, usage, status, error), excluding timestamps, and verify timestamps separately. Fake Network and Fake Database are labels only, not implemented production collectors.

## 31. Runtime evidence and benchmark interpretation
All timings and test outcomes below are user-reported, not independently executed against the local repository.

| Workload | Sequential (s) | Concurrent (s) |
|---|---:|---:|
| Real monitors run 1 | 1.0040 | 1.0024 |
| Real monitors run 2 | 1.0014 | 1.0024 |
| Real monitors run 3 | 1.0011 | 1.0018 |
| Real average (rounded) | 1.0022 | 1.0022 |
| Fake monitors run 1 | 5.0027 | 1.0020 |
| Fake monitors run 2 | 5.0023 | 1.0026 |
| Fake average | 5.0025 | 1.0023 |

Speedup = sequential/concurrent = 4.99x for the controlled workload. Time reduction = (1 - concurrent/sequential)*100 = 79.96%. Real monitors show no meaningful speedup because the one-second CPU sample dominates. Two controlled trials demonstrate overlap, not a statistically comprehensive performance study. User confirmed both result-count assertions passed on the second controlled run.

Additional evidence: frozen assignment raised FrozenInstanceError; structured CPU result returned HEALTHY and invalid Z drive returned ERROR with usage=None and WinError 3; sequential integration returned five results, including valid C after invalid Z. User marked six concurrent integration checks passed (count, expected disk failure, continuation, result type, timing, possible ordering change). FakeMonitor returned 85.0/WARNING and rejected reversed thresholds with ValueError. Full automated suite and content equivalence checks remain pending.

## 32. Interview revision and mistakes to remember
- Why use a frozen dataclass? Stable structured snapshots with generated constructor, repr and equality; not runtime validation or deep immutability.
- Why use UTC timestamps and perf_counter separately? Wall-clock event chronology versus monotonic elapsed duration.
- Why dependency injection? Substitute real and fake implementations without changing orchestration.
- Why does super().__init__ omit self? Bound method already receives the instance; parent validation is reused.
- Why threads for CPU monitoring? Sampling waits, rather than pure Python computation.
- Why not immediately call future.result after submit? It blocks submission of later tasks.
- Why as_completed? Retrieve ready futures without waiting behind a slow earlier submission; output order is not guaranteed.
- Why a context manager? Guaranteed executor shutdown on normal and exceptional exits, with waiting for pending tasks.
- Why no lock around local usage? Separate invocation frames; shared mutable objects still require care.
- Why not compare full result lists? Timestamps and ordering can differ; equality is not identity.
- Why separate benchmark.py? Keep synthetic workloads outside production entry point while reusing collect.

## 33. Next session and limitations
Revised Day 2 development scope complete. Documentation and Git commit are wrap-up tasks. Day 3 starts with continuous monitoring cycles and graceful shutdown, then broader resilience as appropriate. Fixed five-worker limit, missing measurement validation, lack of worker timeouts, expected-error-only handling, absence of automated tests and no self-healing actions are explicit limitations. Remove the deliberately invalid Z drive from normal configuration after fault testing. Update this living handbook after each session; distinguish observed evidence from reference code and planned features.

# Day 3 — Continuous monitoring, configuration and resilience

## 34. Current scope and architecture
Day 3 (2 December 2026 local time) completes continuous local monitoring, configurable intervals and worker counts, Ctrl+C shutdown and ordinary worker exception isolation. Sections 1–33 are historical; this section and the following sections supersede their earlier scope statements. No recovery actions, remote monitoring or rule engine have been implemented.

```text
main() — constructs monitors and engine once; catches KeyboardInterrupt
  MonitoringEngine.run_forever()
    while True:
      run_concurrent() — new bounded executor per cycle
        submit collect(monitor) for each configured monitor
        Future -> monitor dictionary
        as_completed -> future.result()
          success: existing MonitoringResult
          ordinary exception: new ERROR MonitoringResult
        append exactly one result per completed Future
        return complete list
      display results
      sleep(interval)
```

The engine currently owns both lifecycle and console presentation; this is a deliberate teaching-stage compromise. Later separate reporting from orchestration. The caller owns application shutdown policy. BaseMonitor and MonitoringResult contracts are unchanged.

## 35. Continuous loops, object lifetime and scheduling
`while True` repeats until interrupted or an exception escapes. Construct monitors and engine once outside the loop. Each call to get_usage samples again; thresholds persist but usage is not cached. Five monitor instances across ten complete cycles produce fifty result snapshots, not fifty monitor instances. Calling run_forever recursively from within its own loop adds stack frames and eventually risks RecursionError; iteration avoids that growth. A cycle collects all results before displaying them. `time.sleep(self.interval)` suspends the calling thread after processing; this is fixed-delay scheduling, not fixed-rate scheduling. With a one-second CPU sample and five-second sleep, cycle starts are roughly six seconds apart plus overhead. The executor is recreated each cycle, so worker reuse is within a cycle, not across cycles. No overlap between cycles is intended.

## 36. Configuration, defaults and read-only properties
The constructor receives `interval: float = 5.0` and `max_workers: int = 5`. Defaults preserve compatibility with benchmark.py. Use keyword arguments to avoid accidentally passing a worker count as the interval: `MonitoringEngine(monitors, interval=0.5, max_workers=2)`. Validate before storing attributes. A positive fractional interval is valid; zero is rejected by project policy even though sleep(0) is legal. Worker count must be a positive integer, independent of monitor count. A pool with a limit of 100 and five tasks need not create 100 threads; threads are started as needed and idle threads can be reused. Twenty independent two-second tasks with five workers take roughly eight seconds in ideal conditions.

The getters interval and max_workers expose internal `_interval` and `_max_workers` without setters. They reject ordinary public assignment with AttributeError. Direct underscore assignment can bypass the guard, so this is encapsulation by convention, not absolute immutability. Define properties at class scope, not inside __init__. The engine still holds a reference to the caller's monitor list; do not mutate it during collection.

## 37. Type checks, short-circuiting and finite numbers
`isinstance(interval, (int, float))` accepts either type. bool is a subclass of int, so explicitly reject bool for both configuration parameters. `isinstance(max_workers, int)` returns a boolean, not the worker count; comparing that boolean to zero does not validate the count. `and` stops evaluating at the first false operand, so type checks must precede numeric operations. The standard-library math module requires no installation. `math.isfinite(x)` rejects positive and negative infinity and NaN. NaN is unordered: `nan > 0`, `nan < 0` and `nan == nan` are all false. The old `not (0 < interval)` rejected NaN with ValueError but accepted True and positive infinity; strings and None raised TypeError. The new policy consistently raises ValueError for the twelve tested invalid/valid cases as appropriate. Extremely large integers may still raise OverflowError during conversion in isfinite; large finite values can exceed platform sleep limits. Practical upper bounds remain future work.

## 38. Graceful shutdown and exception hierarchy
KeyboardInterrupt derives directly from BaseException, not Exception. Catching Exception therefore does not swallow Ctrl+C. The application entry point catches KeyboardInterrupt around run_forever and prints a shutdown message. The executor context manager waits for submitted work on exit; shutdown can be delayed by active tasks. This is not cancellation, a timeout mechanism or a guarantee of immediate termination. SystemExit is also outside Exception. Avoid catching BaseException merely to keep monitoring running.

## 39. Future-to-monitor mapping and object references
A Future is hashable and can serve as a dictionary key. `futures[future] = monitor` stores a reference to an existing monitor, not a copy or a new instance. `monitor = futures[future]` retrieves that reference. Iterating a dictionary yields keys, so `as_completed(futures)` receives Future objects. The Future does not expose a public monitor attribute. The mapping is needed even if the task fails before producing a result. Indexing rather than get is intentional: a missing key indicates a broken internal invariant. Completion order is not guaranteed. Only the orchestration thread writes the dictionary and result list in this implementation.

## 40. Exception propagation and layered fault isolation
`collect()` catches OSError around get_usage only, converting expected collection failures to ERROR with usage=None. A RuntimeError from get_usage escapes collect and is stored by the executor in its Future. Calling future.result() re-raises it in the caller thread. The new narrow `except Exception` around result() converts ordinary unexpected worker failures into an ERROR snapshot and continues. It does not cover submission failures, failures in the handler itself, or indefinitely blocked workers. `monitor.name` is still a convention, not an enforced abstract contract. Broad worker-boundary handling can hide programming bugs unless diagnostics are recorded; currently only str(e) is retained, not the exception type or traceback. Logging is planned.

Returning an exception object is not raising it. `return RuntimeError("...")` returns a normal object that later causes a TypeError during numeric classification; `raise RuntimeError("...")` signals the intended failure. Similarly, returning None violates the annotated float contract without immediately raising. Annotations are not runtime enforcement.

## 41. Assignment, return and collection invariants
`collect()` processes one monitor and can return immediately on OSError. `run_concurrent()` processes all monitors and must assign an ERROR result rather than return it from the exception handler. Both success and failure branches assign `result`; append once after the try/except. If a failed assignment leaves a previous result bound, appending it creates a stale duplicate; if no binding exists, UnboundLocalError occurs. For loops do not create a new local scope. A return inside the collection loop terminates collection early even though the executor waits for submitted tasks. Missing return implicitly returns None despite the list annotation. The invariant for a normally completed cycle is one result per submitted monitor, including ordinary worker failures. Count equality alone does not prove correct content.

## 42. Current engine reference
The following combines the full Day 3 engine source supplied in chat with the later reviewed interval validation and message correction. It is a reference reconstruction, not a fresh read of the local repository. The return is placed outside the executor context for clarity; the submitted version returned inside the context but outside the loop, which also triggers context cleanup.

```python
from monitors.base import BaseMonitor
from schemas.monitoring import MonitoringResult
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import math

class MonitoringEngine:
    def __init__(self, monitors: list[BaseMonitor],
                 interval: float = 5.0, max_workers: int = 5) -> None:
        if not (isinstance(interval, (int, float))
                and not isinstance(interval, bool)
                and math.isfinite(interval) and 0 < interval):
            raise ValueError("Interval must be a positive finite number")
        if not (isinstance(max_workers, int)
                and not isinstance(max_workers, bool) and 0 < max_workers):
            raise ValueError("max_workers must be a positive integer")
        self.monitors = monitors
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
            return MonitoringResult(name=monitor.name, usage=None,
                status="ERROR", timestamp=datetime.now(timezone.utc), error=str(e))
        status = monitor.status(usage)
        return MonitoringResult(name=monitor.name, usage=usage,
            status=status, timestamp=datetime.now(timezone.utc))

    def run_concurrent(self) -> list[MonitoringResult]:
        results = []
        futures = {}
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            for monitor in self.monitors:
                future = executor.submit(self.collect, monitor)
                futures[future] = monitor
            for future in as_completed(futures):
                monitor = futures[future]
                try:
                    result = future.result()
                except Exception as e:
                    result = MonitoringResult(name=monitor.name, usage=None,
                        status="ERROR", timestamp=datetime.now(timezone.utc), error=str(e))
                results.append(result)
        return results

    def run_forever(self) -> None:
        while True:
            results = self.run_concurrent()
            for result in results:
                if result.status == "ERROR":
                    print(f"{result.name} Status: {result.status}")
                    print(f"Error: {result.error}\n")
                else:
                    print(f"{result.name} Usage: {result.usage}")
                    print(f"{result.name} Status: {result.status}\n")
            time.sleep(self.interval)
```

## 43. Entry point and controlled failure demonstration
Reference entry point (Windows paths and teaching thresholds; Z is deliberately invalid):

```python
from monitors.cpu import CPUMonitor
from monitors.memory import MemoryMonitor
from monitors.disk import DiskMonitor
from engine.monitoring import MonitoringEngine

def main():
    monitors = [CPUMonitor(75, 90), MemoryMonitor(80, 95),
                DiskMonitor("D:\\", 85, 95), DiskMonitor("Z:\\", 85, 95),
                DiskMonitor("C:\\", 80, 90)]
    engine = MonitoringEngine(monitors, interval=5.0)
    try:
        engine.run_forever()
    except KeyboardInterrupt:
        print("Monitoring Engine Stopped.")

if __name__ == "__main__":
    main()
```

Temporary fault_isolation_demo.py uses a test double:

```python
from monitors.base import BaseMonitor
from monitors.cpu import CPUMonitor
from monitors.memory import MemoryMonitor
from engine.monitoring import MonitoringEngine

class FailingMonitor(BaseMonitor):
    name = "Failing Monitor"
    def get_usage(self) -> float:
        raise RuntimeError("Simulated monitor failure")

def main():
    engine = MonitoringEngine([CPUMonitor(75, 90), MemoryMonitor(80, 95),
                               FailingMonitor(70, 90)])
    for result in engine.run_concurrent():
        print(result)
    # For the separate continuous test, replace the for loop with:
    # try:
    #     engine.run_forever()
    # except KeyboardInterrupt:
    #     print("Monitoring Engine Stopped.")

if __name__ == "__main__":
    main()
```

This is a manual test harness, not a production monitor. Keep it out of the normal entry point. Retaining it in version control as a demonstration or ignoring it as a temporary file is a repository policy choice; the session proposed ignoring it until automated tests are introduced.

## 44. Debugging history and lessons
- Recursive run_forever call removed: the while loop already repeats.
- Return inside as_completed loop caused one result per cycle; moving it outside restored all five results.
- Constructor-only validation allowed public reassignment; class-level read-only properties added.
- Worker validation initially compared the boolean result of isinstance to zero and later inverted the bool exclusion; corrected using type, exclusion and range checks. Explicit keyword arguments avoid confusing interval with max_workers; the exact cause of an initially inconsistent test was not confirmed.
- Future mapping initially confused insertion and lookup; corrected to futures[future] = monitor.
- Appending inside except and again afterward could duplicate stale results or raise UnboundLocalError; assigning result in both branches fixed this.
- Returning an ERROR object inside run_concurrent would terminate the cycle; use assignment and one final list return.
- Returning None, a number or a RuntimeError object did not directly raise the intended RuntimeError; use raise.
- The first fault-isolation run showed an uncaught RuntimeError even though the subsequently supplied source had a matching handler. Saving/rerunning resolved it; an unsaved file was suspected but not proven. `inspect.getsource(MonitoringEngine.run_concurrent)` was proposed to inspect the imported method if needed. inspect is a standard-library introspection module; the command was not reported as executed.

## 45. Manual validation evidence
All results are user-reported, not independently executed against the repository. Day 3 revision score: 41/50 (82%). Continuous real monitoring: 12 cycles, 60 results, 48 healthy and 12 expected invalid-Z errors in the reported run. Graceful shutdown: six cycles, 30 results, 24 healthy and six expected errors, shutdown message without traceback. Six shutdown checks reported passed. Worker configuration: ten checks reported passed (1, 5, 100 accepted; 0, -5, 2.5, string, True, False rejected; public assignment rejected).

Single-cycle deliberate RuntimeError test: Memory 63.4 HEALTHY, Failing Monitor ERROR with usage=None and error='Simulated monitor failure', CPU 13.6 HEALTHY. UTC timestamps were present. Three results returned. Continuous failure test:

| Cycle | CPU % | Memory % | Failing Monitor |
|---|---:|---:|---|
| 1 | 29.7 | 63.1 | ERROR |
| 2 | 6.7 | 63.5 | ERROR |
| 3 | 5.1 | 63.2 | ERROR |
| 4 | 3.0 | 63.2 | ERROR |

Four cycles, twelve results, eight healthy measurements and four isolated failures; Ctrl+C shutdown message observed. Seven fault-isolation checks passed. These tests do not establish resilience to hung threads or all possible exceptions.

Final interval checklist: all twelve reported passed. Accepted: 5, 5.0, 0.5. ValueError: 0, -5, True, False, "5", positive infinity, negative infinity, NaN, None. Earlier ordinary interval tests included default, 10, 0.5 and 60. No automated test suite yet.

## 46. Regression benchmark
| Controlled five one-second waits | Sequential (s) | Concurrent (s) |
|---|---:|---:|
| Day 2 mean (two trials) | 5.0025 | 1.0023 |
| Day 3 regression run | 5.0030 | 1.0036 |

Day 3 speedup = 5.0030 / 1.0036 = approximately 4.99x; elapsed reduction = approximately 79.94%. No noticeable regression in this single timing run. The benchmark previously included result-count assertions; the reported run finished without an assertion traceback. Full content equivalence and statistical performance analysis remain pending. This is simulated waiting, not a general CPU-bound speedup.

## 47. Portability and next milestones
A Google Cloud Shell Linux run before the Day 3 changes reported all three Windows disk paths as ERROR while CPU and memory succeeded. This is expected for hardcoded Windows paths. Platform-aware configuration is not yet implemented. For future work, platform.system() identifies the OS (Windows/Linux); platform.release() describes its release, not its OS family. Alternatively configure paths explicitly or discover mounted filesystems with psutil.disk_partitions, with appropriate filtering. This is a proposed improvement, not a completed feature.

Next proposed session: rule engine and incident evaluation, then controlled self-healing with safety constraints. Other backlog: network/database collectors, finite measurement validation, enforce monitor identity contract, configuration files, logging with traceback, bounded operation timeouts, automated tests, separation of reporting and orchestration, freshness/cooldown policies, and deployment. No recovery action should be triggered solely by a failed measurement. Day 3 coding scope is complete; documentation and Git commit/push remain wrap-up tasks.

## 48. Interview revision
- Why instantiate monitors once? Configuration persists while each get_usage call samples fresh data.
- Fixed delay vs fixed rate? Delay starts after work completes; fixed rate targets scheduled start times.
- Why reject bool explicitly? bool subclasses int; True otherwise behaves like 1.
- Why type checks before isfinite? Short-circuiting avoids invalid numeric operations on unsupported values.
- Why reject infinity? It is not a usable finite sleep duration.
- Why does except Exception not catch Ctrl+C? KeyboardInterrupt derives from BaseException outside Exception.
- What does submit return? A Future, not the task result.
- What does future.result do on worker failure? Re-raises the stored exception in the calling thread.
- Why map Future to monitor? Preserve identity even when no successful result exists.
- Does dictionary insertion copy the monitor? No, it stores a reference.
- Why assign rather than return in the worker handler? The method must collect every monitor's result before returning the list.
- Why distinguish ERROR from CRITICAL? Unknown measurement is not a measured threshold breach.
- Why can a broad worker handler be risky? It can hide programming errors without traceback logging and observability.
- Does graceful shutdown cancel active workers? No; context cleanup waits for submitted work.
- What does the benchmark prove? Independent simulated waits overlap; it does not establish general production speedup.

# Day 4 — Cross-platform monitoring, enums and incident lifecycle

## 49. Current scope and architecture
Day 4 (5 December 2026 local time) completes OS-aware disk configuration, defensive list copying, enum-based monitoring statuses and a validated immutable Incident model. Sections 1–48 are historical. The rule engine has been designed but not implemented or integrated. Monitoring remains read-only.

```text
main.py -> OS-specific monitor configuration
        -> MonitoringEngine -> concurrent collect -> MonitoringResult
                                                   |
                                      planned RuleEngine
                                                   |
                                      Incident (model implemented)
                                                   |
                                      future controlled recovery
```

New modules: `schemas/enums.py` and `schemas/incident.py`. `engine/rules.py` is planned, not confirmed created. All new imports are standard library; no new dependency is required.

## 50. Platform-aware configuration
`platform.system()` returns the OS family (Windows, Linux, Darwin); `platform.release()` returns the OS release and `platform.machine()` identifies the machine architecture. Do not pass a disk path to system(). Use equality (`==`) rather than identity (`is`) to compare strings: equal strings need not be the same object. The composition root main.py selects paths; DiskMonitor remains responsible only for collecting usage for its supplied path. This keeps the engine platform-independent.

Reference configuration reconstructed from the submitted code and subsequent correction:

```python
import platform
from monitors.cpu import CPUMonitor
from monitors.memory import MemoryMonitor
from monitors.disk import DiskMonitor
from engine.monitoring import MonitoringEngine

def main():
    monitors = [CPUMonitor(75, 90), MemoryMonitor(80, 95)]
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
```

The intentionally invalid Z drive is removed from normal configuration. The last submitted D drive critical threshold was 90 rather than the previous 95; confirm whether intentional. Windows still assumes C and D exist; Linux monitors only root. Other OS families receive CPU and memory only in this reference. Automatic mount discovery is deferred. Eight portability checks were reported passed across Windows and Linux; exact final source was not independently read.

## 51. Aliasing, shallow copying and defensive copying
Assignment `self.monitors = monitors` stores the same list reference. Appending to the caller's list before the first cycle affects every subsequent cycle. The new `self.monitors = monitors.copy()` creates an independent outer list while retaining references to the same monitor objects. This protects against caller-side append/clear, not changes to a monitor's path or configuration. A property without a setter does not prevent mutation of a returned list. Deep copying recursively copies supported nested objects and is not necessary for this ownership policy; some resources cannot be deep-copied safely.

```python
a = [[10, 20], [30, 40]]
b = a.copy()
a[0].append(50)
a.append([60, 70])
# a: [[10, 20, 50], [30, 40], [60, 70]]
# b: [[10, 20, 50], [30, 40]]
# a is b: False; a[0] is b[0]: True
```

In our engine, changing a shared DiskMonitor.path affects both lists; appending a CPU monitor to the original list does not affect the copied list. The engine's own public list is still mutable; avoid concurrent modifications.

## 52. Enumerations and the internal status contract
The standard-library `enum.Enum` defines named members with controlled values. Regular Enum members are not equal to their underlying strings. `.name` is the member name, `.value` is its stored value. `MonitorStatus.CRITICAL` retrieves a member; `MonitorStatus["CRITICAL"]` looks up a name; `MonitorStatus("CRITICAL")` looks up a value. Invalid attribute/name/value lookups raise AttributeError/KeyError/ValueError respectively. Unlike regular Enum, StrEnum has string behavior; we chose regular Enum for explicit separation.

Reference enum definitions (exact final file not re-read):

```python
from enum import Enum

class MonitorStatus(Enum):
    HEALTHY = "HEALTHY"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    ERROR = "ERROR"

class IncidentType(Enum):
    RESOURCE_CRITICAL = "RESOURCE_CRITICAL"
    MONITORING_FAILURE = "MONITORING_FAILURE"

class IncidentStatus(Enum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
```

Keep enum members inside business logic and convert to `.value` at display or serialization boundaries. This prevents accidental mixing of strings and members. A type annotation alone does not enforce the contract.

## 53. Migrating classification and structured results
`BaseMonitor.status` now returns MonitorStatus members, not strings:

```python
def status(self, usage: float) -> MonitorStatus:
    if usage < self.warning:
        return MonitorStatus.HEALTHY
    elif usage < self.critical:
        return MonitorStatus.WARNING
    return MonitorStatus.CRITICAL
```

Import MonitorStatus from schemas.enums. The frozen MonitoringResult retains name, usage, timestamp and optional error fields, changes `status: MonitorStatus`, and adds a post-init type check:

```python
def __post_init__(self) -> None:
    if not isinstance(self.status, MonitorStatus):
        raise TypeError("Status must be a MonitorStatus enum member.")
```

The message above is illustrative. `__post_init__` runs after the generated dataclass initializer; it is suitable for runtime validation. `from enums import MonitorStatus` incorrectly searches for a top-level module; use `from schemas.enums import MonitorStatus` or a relative import within schemas. Eight enum validation checks were reported passed: four members accepted, string, member.value, integer and None rejected. Usage range, timestamp type and status/usage consistency are not yet enforced by this schema.

## 54. Engine migration and exception boundaries
The Day 3 reference engine in section 42 is superseded by these changes: import MonitorStatus; copy the monitor list; construct ERROR results using MonitorStatus.ERROR in both collect and the future handler; pass the member returned by monitor.status directly to successful results; compare against MonitorStatus.ERROR; print result.status.value in both presentation branches. All other Day 3 scheduling and configuration behavior remains unchanged in the reviewed implementation.

Using `.value` internally would cause MonitoringResult.__post_init__ to reject the string. If collect raises TypeError, future.result re-raises it; if the handler constructs another invalid result, that handler's exception escapes rather than being caught by the same except. The user corrected the five enum migration locations and reported all eight implementation checks and ten integration checks passed, including controlled failure isolation, graceful shutdown and benchmark count assertions. Exact new benchmark timings were not supplied; approximately five seconds sequential and one second concurrent were reported.

## 55. Observation versus incident
A MonitoringResult represents one observation; an Incident represents a detected problem with a lifecycle. Multiple observations may produce one incident. We chose a frozen dataclass for stable snapshots, and `dataclasses.replace()` for transitions rather than mutating fields. The new object represents the same logical incident when its UUID is preserved. A new independent incident gets a new UUID. Retaining old snapshots or persisting incident history requires additional storage; replace alone does not create a history database.

## 56. UUIDs and default factories
`uuid.UUID` is the identifier type; `uuid.uuid4()` generates a random version-4 UUID. Its 128-bit representation includes version and variant bits; collisions are extremely unlikely, not impossible. `str(identifier)` produces its textual representation; the UUID object is not equal to that string. `UUID(text)` parses a valid UUID string.

`field(default_factory=uuid4)` passes a callable, invoked when a constructor needs a default. `uuid4()` evaluated directly as a field default would reuse the same value. `field(default_factory=uuid4())` passes a UUID rather than a callable and fails when the factory is needed. An explicit identifier bypasses the factory. replace passes existing init fields to the new constructor, so it preserves the UUID unless explicitly overridden.

`field(default_factory=lambda: datetime.now(timezone.utc))` similarly evaluates the clock per instance. A lambda is an anonymous expression-based function; this one accepts no arguments. It is equivalent to a named zero-argument function returning the UTC timestamp. Calling datetime.now at class definition instead would freeze the default time at import.

## 57. Immutable lifecycle and replace
`replace(incident, status=IncidentStatus.RESOLVED, resolved_at=timestamp)` creates a new object, invokes its generated constructor and post-init validation, and preserves unspecified fields. It is shallow, not a deep copy. Rebinding a variable is allowed even when its object is frozen. Direct field assignment raises FrozenInstanceError (an AttributeError subclass). Two different objects can compare equal if all dataclass fields match; `replace(incident)` normally creates a distinct but equal object. Failed replacement leaves the original unchanged. The future rule engine must update its stored reference when resolving an incident.

## 58. Incident validation and timezone awareness
TypeError signals an incompatible type; ValueError signals an unacceptable value or field combination of otherwise acceptable types. Optional datetime means datetime or None; None is a value, type(None) is its class. `isinstance(value, (datetime, type(None)))` is an alternative to a guarded check. `isinstance(value, None)` is invalid. Use `is None` and `is not None` for singleton checks.

Validation order: types first, timezone awareness second, lifecycle third. This avoids calling datetime methods on strings or None and avoids naive/aware ordering errors. `dt.utcoffset` is a bound method; `dt.utcoffset()` returns an offset or None. `resolved_at is not None and resolved_at.utcoffset() is None` short-circuits for OPEN incidents. Reversing operands attempts to call a method on None and raises AttributeError. UTC defaults are aware. The model accepts other aware zones; same-tzinfo daylight-saving fold comparisons can be ambiguous, so normalize to UTC for robust future chronological comparisons or explicitly restrict timestamps to UTC. Random UUIDs are not chronological; sort by timestamps instead.

## 59. Incident reference implementation
Based on the full user-submitted class and subsequently reported corrected exception messages. Formatting is normalized; this is not a fresh repository read.

```python
from dataclasses import dataclass, field
from uuid import UUID, uuid4
from datetime import datetime, timezone
from schemas.enums import IncidentType, IncidentStatus

@dataclass(frozen=True)
class Incident:
    monitor_name: str
    incident_type: IncidentType
    status: IncidentStatus = IncidentStatus.OPEN
    incident_id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: datetime | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.monitor_name, str):
            raise TypeError("Monitor name must be a string type.")
        if not isinstance(self.incident_type, IncidentType):
            raise TypeError("Incident type must be an IncidentType enum member.")
        if not isinstance(self.status, IncidentStatus):
            raise TypeError("Incident status must be an IncidentStatus enum member.")
        if not isinstance(self.incident_id, UUID):
            raise TypeError("Incident id must be a UUID object.")
        if not isinstance(self.created_at, datetime):
            raise TypeError("Created At must be a datetime object.")
        if self.resolved_at is not None and not isinstance(self.resolved_at, datetime):
            raise TypeError("Resolved At must be a datetime object or None.")
        if self.created_at.utcoffset() is None:
            raise ValueError("Created At must be a TimeZone-aware datetime.")
        if self.resolved_at is not None and self.resolved_at.utcoffset() is None:
            raise ValueError("Resolved At must be a timezone-aware datetime.")
        if self.status == IncidentStatus.OPEN and self.resolved_at is not None:
            raise ValueError("OPEN incidents cannot have a resolution timestamp.")
        if self.status == IncidentStatus.RESOLVED and self.resolved_at is None:
            raise ValueError("RESOLVED incidents must have a resolution timestamp.")
        if self.status == IncidentStatus.RESOLVED and self.resolved_at < self.created_at:
            raise ValueError("Resolution cannot precede creation.")
```

Required fields precede default fields. `status: IncidentStatus = IncidentStatus.OPEN` distinguishes the type annotation from the default value. `resolved_at: datetime | None = None` is both nullable and omittable. OPEN requires no resolution timestamp; RESOLVED requires one no earlier than creation. Equal timestamps are permitted. Blank monitor names remain accepted.

## 60. Testing techniques and evidence
Use `assert` for temporary test checks, not essential runtime validation: optimized execution may disable assertions. In `try/except/else`, else executes when the try block finishes without an exception. Raise AssertionError in else when an expected exception was not raised. Dictionary unpacking dynamically supplies keyword arguments: `replace(incident, **{"status": "OPEN"})` is equivalent to `replace(incident, status="OPEN")`. `timedelta(seconds=10)` represents a duration; subtract it from created_at to create a deterministic invalid resolution timestamp. Isolate each rule by keeping other inputs valid.

All eight Incident testing stages passed according to user reports and terminal output:

| Stage | Evidence |
|---|---|
| Normal creation | Seven reported checks: CPU, type, OPEN, UUID, aware UTC, None resolution, no exception |
| UUID uniqueness | Two independently generated distinct IDs for identical monitor/type |
| Immutability | FrozenInstanceError caught |
| Field types | Six invalid fields rejected with TypeError |
| Timezone | Naive creation and resolution rejected with ValueError |
| Lifecycle | OPEN with timestamp, RESOLVED without timestamp, earlier resolution rejected |
| Valid resolution | Later and equal timestamps accepted |
| Preservation | UUID and creation timestamp preserved, distinct object, original OPEN unchanged |

Example negative test:

```python
from dataclasses import replace
from datetime import timedelta
try:
    replace(incident, status=IncidentStatus.RESOLVED,
            resolved_at=incident.created_at - timedelta(seconds=10))
except ValueError as e:
    print(f"PASS: {e}")
else:
    raise AssertionError("Earlier resolution accepted")
```

Example positive transition:

```python
resolved = replace(incident, status=IncidentStatus.RESOLVED,
                   resolved_at=incident.created_at + timedelta(seconds=10))
assert resolved.incident_id == incident.incident_id
assert resolved.created_at == incident.created_at
assert resolved is not incident
assert incident.status == IncidentStatus.OPEN
assert incident.resolved_at is None
```

Temporary enum_validation_demo.py and incident_validation_demo.py are intended to be ignored; permanent pytest tests are future work. The reported tests are not exhaustive or independently rerun here.

## 61. Planned RuleEngine — agreed detection rules
The rule engine is stateful, unlike per-observation classification. Instantiate it once, outside the monitoring loop. Maintain independent critical_counts and error_counts dictionaries keyed by monitor name, and active_incidents keyed by `(monitor_name, incident_type)`. Tuple keys are hashable when their elements are hashable; a list is not hashable. Distinct incident types can coexist for one monitor.

| Observation | Critical count | Error count |
|---|---|---|
| HEALTHY | Reset | Reset |
| WARNING | Reset | Reset |
| CRITICAL | Increment | Reset |
| ERROR | Preserve | Increment |

Create a RESOURCE_CRITICAL incident after three critical observations without an intervening valid noncritical observation; ERROR does not reset the critical count, so this is not strictly three consecutive cycles. Create a MONITORING_FAILURE incident after three consecutive errors. Reset the relevant count after incident creation, and check active incidents before creating another. Duplicate suppression reset behavior still needs a decision. A failed observation is not proof of resource overload. Preserving counts through long gaps may make evidence stale; freshness policy is needed before any recovery action. Monitor names must be unique for this keying scheme; enforcement is pending.

Example: CRITICAL, CRITICAL, HEALTHY, CRITICAL, CRITICAL yields no incident. CRITICAL, ERROR, CRITICAL, CRITICAL can trigger a resource incident under the agreed preservation policy. Do not interpret this as permission to perform recovery. Resolution policy is open: resolve a resource incident on WARNING (no longer critical) or only on HEALTHY? Also finalize monitoring-failure resolution, duplicate counter reset, and lifecycle event reporting before implementation. No rules.py implementation has been verified.

## 62. Interview revision and debugging lessons
- Why use platform.system instead of release? OS family versus release version.
- Why use == for OS names? Value equality, not object identity.
- Why copy the monitor list? Prevent caller-side structural mutation while sharing existing monitor objects.
- Does a shallow copy copy nested objects? No; nested references are shared.
- Why use Enum internally? Controlled status vocabulary and explicit boundary conversion.
- Does a type annotation enforce runtime types? No; post-init validation does.
- Why default_factory instead of calling uuid4 in the declaration? Generate a fresh default per instance.
- Why preserve UUID on replace? Logical incident identity survives object replacement.
- Why is replace not mutation? It constructs and validates a new object; the original stays intact.
- Why guard None before calling utcoffset? Short-circuit evaluation prevents AttributeError.
- Why validate timezone before chronological comparisons? Avoid naive/aware comparison failures.
- Why use separate counters per monitor and incident type? Avoid combining unrelated failures.
- Why preserve critical count on ERROR? No valid reading disproves criticality; this is a chosen policy with freshness risks.
- Why not catch BaseException to keep the loop running? It can swallow shutdown signals.

Day 4 revision score: 37.5/50 (75%), excluding follow-up exercises. Main learning gaps were shallow-copy reference semantics, enum member versus value, and validation order; follow-up exercises addressed these. Common corrected mistakes included passing a path to platform.system, comparing strings with is, assigning a read-only property, using .value internally, importing enums as a top-level module, using None as isinstance's second argument, and comparing the utcoffset method rather than calling it.

## 63. Checkpoint and next session
Completed: portability, defensive copying, enum migration, Incident model and all eight manual Incident test stages. Rule architecture discussion is complete only for the agreed detection rules; resolution remains undecided. Resume with Step 6: finalize resolution policy, implement RuleEngine counters and deduplication, test deterministic sequences, then integrate with monitoring. No recovery, persistence, network/database collectors, remote monitoring, production logging or automated test suite yet. Existing worker timeout, measurement validation, monitor identity and configuration upper-bound limitations remain. Git status showed five modified tracked files and two new schema files; unstaged diff summary 31 insertions and 16 deletions excludes untracked files. Documentation update, staged review, commit and push are pending at this checkpoint.
