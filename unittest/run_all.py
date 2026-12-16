"""Convert and run every COBOL program and JCL job.

Used by unittest/test_all.sh. Work happens in a temporary copy of the
workspace, so the repository's converted/ folder is left alone.

Batch programs run as `python3 PROGRAM.py`. CICS programs run the way Krait
starts them: main() is called with a caller that provides the CICS services
the program uses (queues, maps, RETURN). Exit codes that the golden tests
already expect (a program that abends on purpose) are accepted here too.
A printed "expected value" must equal the "actual value" beside it.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.test_golden import (  # noqa: E402
    DATA_FILE_GLOB,
    DEPENDENCY_SOURCES,
    JOB_EXPECTED_RETURN_CODES,
    ROOT_DATA_FILES,
    DISPLAY_VALUE_UNCHECKED,
    RUN_EXPECTED_EXIT_CODES,
    RUN_TIMEOUT_SECONDS,
    _HIGHEST_RETURN_CODE,
    _EXIT_CODE,
    _display_value_mismatches,
    _clean_env,
    _convert_jcl,
    _convert_quietly,
    _write_seed_module,
)

FIXTURES = ROOT / "tests" / "fixtures"

# ACCEPT FROM SYSIN reads this variable before it reads the terminal.
PROGRAM_ENV = {
    "HELLOW52": {"SYSIN": "sysin_val"},
}

# Programs the golden run list does not include. MENUMAP calls CMNDATCV,
# which is not one of the examples, so the CALL abends S806.
EXTRA_EXIT_CODES = {
    "MENUMAP": 12,
}

# A caller with the CICS services a program uses when it is not under the
# Krait window. Queue names are stored with their trailing spaces removed,
# because a PIC X item is padded.
CICS_DRIVER = r'''
import importlib
import sys
from cobol_variable import RunUnitAbend, StopRun

program = sys.argv[1]
module = importlib.import_module(program)
program_class = getattr(module, program + "Class")

NORMAL = 0
QIDERR = 44

class Region:
    def __init__(self):
        self.queues = []

    def writeq(self, name, item):
        name = str(name).strip()
        for queue in self.queues:
            if queue[0] == name:
                queue[1].append(item)
                return [0, len(queue[1]) - 1, NORMAL]
        self.queues.append([name, [item]])
        return [0, 0, NORMAL]

    def readq(self, name, item=0):
        name = str(name).strip()
        for queue in self.queues:
            if queue[0] == name:
                if queue[1]:
                    return [queue[1].pop(item), NORMAL]
                return ["", 26]
        return ["", QIDERR]

    def build_map(self, calling_tran, map_name, data, map_only, data_only):
        return 0

    def receive_control(self, final_control=False, tran_id=""):
        return

    def terminate_on_callback(self):
        return

    def print_out(self, val, end_l):
        print(val, end=end_l)
        return

    def __getattr__(self, name):
        def respond(*args, **kwargs):
            return 0
        return respond

obj = program_class()
try:
    obj.main(Region())
except SystemExit as stop:
    sys.exit(0 if stop.code is None else int(stop.code))
except StopRun as stop:
    sys.exit(min(int(stop.return_code), 255))
except RunUnitAbend as abend:
    sys.exit(12 if abend.return_code is None else int(abend.return_code))
sys.exit(int(obj.get_return_code()))
'''


def _sources(folder: Path, suffix: str):
    return sorted(folder.glob("*" + suffix))


def _run(script: str, cwd: Path, seed: Path, pythonpath: str, extra_env=None) -> str:
    env = _clean_env(seed)
    env["PYTHONPATH"] = pythonpath
    if extra_env:
        env.update(extra_env)
    try:
        result = subprocess.run(
            [sys.executable, script],
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=RUN_TIMEOUT_SECONDS,
            env=env,
        )
        return result.stdout + result.stderr + f"[exit code {result.returncode}]\n"
    except subprocess.TimeoutExpired:
        return f"[timed out after {RUN_TIMEOUT_SECONDS}s]\n[exit code 124]\n"


def _is_cics(program_path: Path) -> bool:
    return "self.is_batch = False" in program_path.read_text(encoding="utf-8", errors="replace")


def _prepare(work: Path) -> None:
    for folder in ("examples", "copybooks", "dependencies", "DATA"):
        shutil.copytree(ROOT / folder, work / folder)
    shutil.copytree(FIXTURES / "cobol", work / "fixtures")
    for copybook in (FIXTURES / "copybooks").glob("*.CPY"):
        shutil.copy(copybook, work / "copybooks" / copybook.name)
    converted = work / "converted"
    converted.mkdir()
    for data_file in (ROOT / "converted").glob(DATA_FILE_GLOB):
        shutil.copy(data_file, converted / data_file.name)
    for name in ROOT_DATA_FILES:
        shutil.copy(ROOT / name, work / name)


def _convert_cobol(work: Path, failures: list) -> Path:
    converted = work / "converted"
    target = str(converted) + os.sep
    os.chdir(work)
    sources = [work / "dependencies" / name for name in DEPENDENCY_SOURCES]
    sources += _sources(work / "examples", ".cbl")
    sources += _sources(work / "fixtures", ".cbl")
    for source in sources:
        before = set(converted.glob("*.py"))
        try:
            _convert_quietly(source.relative_to(work).as_posix(), target)
        except Exception as error:
            failures.append(f"convert {source.name}: {error}")
            continue
        produced = [p for p in set(converted.glob("*.py")) - before if p.name != "cobol_variable.py"]
        if len(produced) != 1:
            failures.append(f"convert {source.name}: expected one program, got {[p.name for p in produced]}")
        else:
            print(f"converted {source.name} -> {produced[0].name}")
    return converted


def _convert_jobs(work: Path, failures: list) -> dict:
    converted = work / "converted"
    jobs = {}
    sources = _sources(work / "examples", ".jcl") + _sources(work / "fixtures", ".jcl")
    for source in sources:
        before = set(converted.glob("*_jcl.py"))
        try:
            _convert_jcl(source.relative_to(work).as_posix(), "converted/", work)
        except Exception as error:
            failures.append(f"convert {source.name}: {error}")
            continue
        produced = list(set(converted.glob("*_jcl.py")) - before)
        if len(produced) != 1:
            failures.append(f"convert {source.name}: expected one job, got {[p.name for p in produced]}")
        else:
            jobs[source.stem] = produced[0].stem
            print(f"converted {source.name} -> {produced[0].name}")
    return jobs


def _check(label: str, output: str, expected, failures: list) -> None:
    match = _EXIT_CODE.search(output)
    code = int(match.group(1)) if match else None
    problems = []
    if code != expected:
        problems.append(f"exit {code}, expected {expected}")
    if label not in DISPLAY_VALUE_UNCHECKED:
        for shown, produced in _display_value_mismatches(output):
            problems.append(f"expected {shown!r}, actual {produced!r}")
    if problems:
        tail = "\n".join(output.strip().splitlines()[-8:])
        failures.append(f"{label}: " + "; ".join(problems) + "\n" + tail)
        print(f"FAIL {label} ({'; '.join(problems)})")
    else:
        print(f"ok   {label}")


def main() -> int:
    failures = []
    work = Path(tempfile.mkdtemp(prefix="viper_test_all_"))
    base = None
    original = os.getcwd()
    try:
        _prepare(work)
        seed = work / "_seed"
        _write_seed_module(seed)
        converted = _convert_cobol(work, failures)
        jobs = _convert_jobs(work, failures)
        driver = work / "_cics_driver.py"
        driver.write_text(CICS_DRIVER, encoding="utf-8")

        dependency_programs = {Path(name).stem for name in DEPENDENCY_SOURCES}
        programs = sorted(
            p for p in converted.glob("*.py")
            if p.name != "cobol_variable.py" and not p.name.endswith("_jcl.py")
            and p.stem not in dependency_programs
        )
        pythonpath = str(converted) + os.pathsep + str(seed)
        for program in programs:
            if program.stem in EXTRA_EXIT_CODES:
                expected = EXTRA_EXIT_CODES[program.stem]
            else:
                expected, _reason = RUN_EXPECTED_EXIT_CODES.get(program.stem, (0, "should run cleanly"))
            if _is_cics(program):
                output = _run_cics(driver, program.stem, work, seed, pythonpath)
            else:
                output = _run(program.name, converted, seed, str(seed), PROGRAM_ENV.get(program.stem))
            _check(program.stem, output, expected, failures)

        base = Path(tempfile.mkdtemp(prefix="viper_job_base_"))
        shutil.copytree(
            work, base, dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("_seed", "_cics_driver.py"),
        )
        for stem, job in sorted(jobs.items()):
            job_dir = work / "jobs" / stem
            if job_dir.exists():
                shutil.rmtree(job_dir)
            shutil.copytree(base, job_dir)
            output = _run("converted/" + job + ".py", job_dir, seed, str(seed))
            match = _EXIT_CODE.search(output)
            runner = int(match.group(1)) if match else None
            highest = _HIGHEST_RETURN_CODE.search(output)
            expected, _reason = JOB_EXPECTED_RETURN_CODES.get(stem, (0, "should run cleanly"))
            got = highest.group(1) if highest else None
            if runner != 0 or got != str(expected):
                tail = "\n".join(output.strip().splitlines()[-12:])
                failures.append(
                    f"{stem}: runner exit {runner}, highest return code {got}, expected {expected}\n{tail}"
                )
                print(f"FAIL {stem} (return {got}, expected {expected})")
            else:
                print(f"ok   {stem}")
    finally:
        os.chdir(original)
        shutil.rmtree(work, ignore_errors=True)
        if base is not None:
            shutil.rmtree(base, ignore_errors=True)

    print("")
    if failures:
        print(f"{len(failures)} failure(s):")
        for item in failures:
            print(item)
            print("---")
        return 1
    print("every program and job ran with its expected result")
    return 0


def _run_cics(driver: Path, program: str, cwd: Path, seed: Path, pythonpath: str) -> str:
    env = _clean_env(seed)
    env["PYTHONPATH"] = pythonpath
    try:
        result = subprocess.run(
            [sys.executable, str(driver), program],
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=RUN_TIMEOUT_SECONDS,
            env=env,
        )
        return result.stdout + result.stderr + f"[exit code {result.returncode}]\n"
    except subprocess.TimeoutExpired:
        return f"[timed out after {RUN_TIMEOUT_SECONDS}s]\n[exit code 124]\n"


if __name__ == "__main__":
    sys.exit(main())
