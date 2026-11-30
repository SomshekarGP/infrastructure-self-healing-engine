# Infrastructure Monitoring and Self-Healing Engine
Project 02 | Days 1–2 | Revision 2.0 | 1 December 2026

**Reading note:** Sections 1–22 preserve Day 1 history. Sections 23–33 describe the current Day 2 architecture and supersede earlier scope statements.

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
