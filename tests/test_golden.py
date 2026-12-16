"""
Golden-snapshot tests for the Cobra (COBOL) and Boa (JCL) translators.

These tests catch any change in behavior while the translator is being redesigned.

1. Translation snapshots: every examples/*.cbl is converted and the generated
   Python must match tests/golden/translate/<source-stem>.py.golden exactly.
   Test-only fixtures (tests/fixtures/cobol/*.cbl, copybooks in
   tests/fixtures/copybooks/) cover paths the examples don't, and must match
   tests/golden/translate_fixtures/<source-stem>.py.golden.
2. JCL translation snapshots: every examples/*.jcl (and fixture .jcl) is converted by Boa and the
   generated job must match tests/golden/translate_jcl/<source-stem>.py.golden.
3. Run snapshots: every converted batch program (examples and fixtures) is run
   on its own (no DDs set) and its console output must match
   tests/golden/run/<PROGRAM-ID>.txt. A printed "expected value" must equal
   the "actual value" on the next line. Regenerating snapshots does not
   waive that check.
4. Job snapshots: every converted JCL job is run, as `strike.sh <JOB>_jcl` would,
   in a fresh copy of the workspace. Its console output (which includes the JES
   log) plus every file it creates, changes or deletes must match
   tests/golden/jobs/<source-stem>.txt.

Run and job snapshots record CURRENT behavior, including examples that currently
end in an error. They catch changes; they do not say what is correct.

To keep runs repeatable:
- Python's random generator is seeded (RANDSTR, FUNCTION RANDOM) through a
  sitecustomize.py on PYTHONPATH, so programs still run as `python3 X.py`.
- The environment is minimal, so DD variables set in your shell can't leak in.
- Temporary paths, JES timestamps and job start/end/duration are masked.

All work happens in temporary directories, so the converter's leftover files
(temp_cpybook.txt, *_copybook.txt, JES2/OUTPUT, ...) never touch the repository.

Regenerate the snapshots after an intended change:

    VIPER_UPDATE_GOLDEN=1 python -m unittest tests.test_golden

then review the changes with `git diff tests/golden`.

Run from the project root:

    python -m unittest tests.test_golden -v
"""
import contextlib
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
TRANSLATE_GOLDEN_DIR = GOLDEN_DIR / "translate"
TRANSLATE_JCL_GOLDEN_DIR = GOLDEN_DIR / "translate_jcl"
TRANSLATE_FIXTURES_GOLDEN_DIR = GOLDEN_DIR / "translate_fixtures"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
RUN_GOLDEN_DIR = GOLDEN_DIR / "run"
JOB_GOLDEN_DIR = GOLDEN_DIR / "jobs"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

UPDATE = os.environ.get("VIPER_UPDATE_GOLDEN") == "1"

# Support programs that examples CALL; converted first, as cobra_dependencies.sh does.
DEPENDENCY_SOURCES = ["CEE3ABD.cbl", "CEE3AB2.cbl", "RANDSTR.cbl", "GETDSNS.cbl", "FILESTAT.cbl"]

# Programs that are not run, with the reason.
RUN_EXCLUDED = {
    "HELLOW15": "displays the current date and time",
    "HELLOW52": "displays the current date (ACCEPT FROM DATE)",
    "MENUMAP": "CICS program, needs the Krait emulator",
}
RUN_EXCLUDED_PREFIXES = ("CICS",)  # CICS programs need the Krait emulator

# Programs whose stand-alone run is expected to end with a non-zero exit code,
# with the reason. Run on its own, a program with no input file, an unset DD or
# no caller abends, as it does on an IBM mainframe; that is correct behaviour.
# Every other program must exit with 0, so a new abend fails the test even
# when the snapshots are regenerated with VIPER_UPDATE_GOLDEN=1.
RUN_EXPECTED_EXIT_CODES = {
    "FIZZBUZZ": (12, "needs its JCL PARM (fizzbuzz.jcl job)"),
    "HELLOW81": (12, "subprogram, needs the address HELLOW80 passes"),
    "HELLOW83": (12, "needs its WORKFILE/OUTPUTFILE DDs (hellow83_sort_2.jcl job)"),
    "LKGBSUB": (12, "subprogram, needs the numeric argument its caller passes"),
    "LKRCSUB": (12, "subprogram, needs the numeric argument its caller passes"),
    "LKSUB": (12, "subprogram, needs the numeric argument its caller passes"),
    "LKABEND": (12, "opens a file with no DD and no FILE STATUS: U4038 on purpose"),
    "LKS806": (12, "dynamic CALL of a program that does not exist: S806 on purpose"),
    "LKFSTAT": (12, "CLOSE of a file that isn't open, with no FILE STATUS: U4038 on purpose"),
    "LKRC": (4, "sets RETURN-CODE 4 on purpose"),
    "LKRCMAIN": (16, "returns its subprogram's RETURN-CODE 16 on purpose"),
}

# Jobs expected to end with a non-zero highest return code, with the reason.
JOB_EXPECTED_RETURN_CODES = {
    "hellow83_sort_2": (8, "IDCAMS DELETE of a dataset that doesn't exist yet returns 8"),
    "return_code_job": (16, "tests RETURN-CODE through a job on purpose"),
    "abend_job": ("ABEND=U4038", "step 2 abends (U4038) on purpose; step 3 is not run"),
    "cond_job": ("ABEND=U4038", "step 2 abends; COND=EVEN and COND=ONLY steps still run"),
    "s806_job": ("ABEND=S806", "step 2 CALLs a program that does not exist; step 3 is not run"),
}

_EXIT_CODE = re.compile(r"\[exit code (-?\d+)\]\n?$")
_HIGHEST_RETURN_CODE = re.compile(r"^Highest Return Code: (\S+)$", re.MULTILINE)
_EXPECTED_VALUE = re.compile(
    r"^(?:expecting|expected)\s+value(?:\s+is|\s+of)?\s*:?\s*(.*)$", re.IGNORECASE)
_ACTUAL_VALUE = re.compile(r"^actual\s+value(?:\s+is)?\s*:?\s*(.*)$", re.IGNORECASE)
_EXPECTED_ACTUAL_BRACKETS = re.compile(
    r"expected\s*\[(.*?)\]\s*actual\s*\[(.*?)\]", re.IGNORECASE)
_NOTE_LINE = re.compile(r"^\(note:", re.IGNORECASE)
_DATE_PICTURE = re.compile(r"^[YMDHms]+$", re.IGNORECASE)
_INTEGER_TEXT = re.compile(r"^[+-]?\d+$")

# These examples print an "expected value" that is a hex or raw-byte picture.
# DISPLAY of COMP and COMP-3 uses the settled form instead, so those pairs
# are not compared. A new disagreement in any other program fails the run.
DISPLAY_VALUE_UNCHECKED = {
    "HELLOW54", "HELLOW55", "HELLOW56", "HELLOW57", "HELLOW58", "HELLOW60",
}

# Data files in the repository's converted/ folder (the indexed test file).
# Jobs run from the project root, so they are placed in the job's root as well.
DATA_FILE_GLOB = "*.txt.*"

# Input files at the project root that example JCL names by a plain DSN
# (HELLOW79: DSN=test-records.txt).
ROOT_DATA_FILES = ["test-records.txt"]

RUN_TIMEOUT_SECONDS = 20
RANDOM_SEED = 1234
WORKDIR_PLACEHOLDER = "<WORKDIR>"

_JES_TIMESTAMP = re.compile(r"\d{2}-[A-Z][a-z]{2}-\d{4}-\d{2}-\d{2}-\d{2}")
_JOB_TIMES = re.compile(r"^(\s*(?:Start|End|Duration): ).*$", re.MULTILINE)


def _convert_quietly(source: str, target_dir: str) -> None:
    from parse_cobol_file import parse_cobol_file
    with contextlib.redirect_stdout(io.StringIO()):
        parse_cobol_file(source, target_dir, "")


def _convert_jcl(source: str, target_dir: str, cwd: Path) -> None:
    """Run Boa as boa.sh does, as a script."""
    result = subprocess.run(
        [sys.executable, str(SRC_DIR / "parse_jcl_file.py"), source, target_dir],
        cwd=str(cwd), capture_output=True, text=True, timeout=RUN_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Boa failed on {source}:\n{result.stdout}{result.stderr}")


def _clean_env(seed_dir: Path) -> dict:
    """A minimal environment, so DD assignments set in the user's shell can't leak in.
    seed_dir holds a sitecustomize.py that seeds Python's random generator."""
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONHASHSEED": "0",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": str(seed_dir),
    }
    for key in ("HOME", "LANG", "SYSTEMROOT", "TEMP", "TMP"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _write_seed_module(seed_dir: Path) -> None:
    seed_dir.mkdir(parents=True, exist_ok=True)
    (seed_dir / "sitecustomize.py").write_text(
        "# Written by tests/test_golden.py: makes RANDSTR and FUNCTION RANDOM repeatable.\n"
        f"import random\nrandom.seed({RANDOM_SEED})\n",
        encoding="utf-8",
    )


def _run_python(script: str, cwd: Path, seed_dir: Path) -> str:
    """Run a converted program or job and return stdout + stderr + exit code."""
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
            env=_clean_env(seed_dir),
        )
        return result.stdout + result.stderr + f"[exit code {result.returncode}]\n"
    except subprocess.TimeoutExpired:
        return f"[timed out after {RUN_TIMEOUT_SECONDS}s]\n"


def _same_displayed_value(expected: str, actual: str) -> bool:
    """True when the printed actual value satisfies the expected text.

    Trailing spaces are ignored. A picture such as YYYYMMDD is a format, not
    a literal. 00 and 0 are the same integer; other text must match exactly.
    """
    if expected == actual:
        return True
    if _DATE_PICTURE.match(expected):
        return True
    if _INTEGER_TEXT.match(expected) and _INTEGER_TEXT.match(actual):
        return int(expected) == int(actual)
    return False


def _display_value_mismatches(output: str):
    """Pairs of (expected, actual) where a program printed both and they differ.

    Trailing spaces are ignored, so a PIC X field that is longer than the
    literal in the expected line still matches. Spaces inside the value count.
    """
    mismatches = []
    lines = output.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        brackets = _EXPECTED_ACTUAL_BRACKETS.search(line)
        if brackets:
            expected = brackets.group(1).rstrip()
            actual = brackets.group(2).rstrip()
            if not _same_displayed_value(expected, actual):
                mismatches.append((expected, actual))
            i += 1
            continue
        expected_match = _EXPECTED_VALUE.match(line)
        if expected_match:
            j = i + 1
            while j < len(lines) and _NOTE_LINE.match(lines[j].strip()):
                j += 1
            if j < len(lines):
                actual_match = _ACTUAL_VALUE.match(lines[j].strip())
                if actual_match:
                    expected = expected_match.group(1).rstrip()
                    actual = actual_match.group(1).rstrip()
                    if not _same_displayed_value(expected, actual):
                        mismatches.append((expected, actual))
                    i = j + 1
                    continue
        i += 1
    return mismatches


def _mask(text: str, workdir: Path) -> str:
    text = text.replace(str(workdir), WORKDIR_PLACEHOLDER)
    text = _JES_TIMESTAMP.sub("<TIMESTAMP>", text)
    return _JOB_TIMES.sub(r"\1<TIME>", text)


def _compare_or_update(test: unittest.TestCase, golden_path: Path, actual: bytes) -> None:
    """Compare raw bytes, so line endings and odd characters in the output also count."""
    if UPDATE or not golden_path.exists():
        if not UPDATE:
            test.fail(f"Missing snapshot {golden_path.relative_to(PROJECT_ROOT)}; "
                      "run with VIPER_UPDATE_GOLDEN=1 to create it")
        golden_path.parent.mkdir(parents=True, exist_ok=True)
        golden_path.write_bytes(actual)
        return
    expected = golden_path.read_bytes()
    if expected != actual:
        test.assertEqual(expected.decode("utf-8", "replace"), actual.decode("utf-8", "replace"),
                         f"Output differs from {golden_path.relative_to(PROJECT_ROOT)}")
        test.fail(f"Output differs from {golden_path.relative_to(PROJECT_ROOT)} (bytes only)")


def _check_no_stale(test: unittest.TestCase, golden_dir: Path, suffix: str, expected_keys) -> None:
    expected_keys = set(expected_keys)
    for golden in sorted(golden_dir.glob("*" + suffix)):
        with test.subTest(snapshot=golden.name):
            test.assertIn(golden.name[: -len(suffix)], expected_keys,
                          f"{golden.name} has no matching example; delete it")


def _file_hashes(root: Path) -> dict:
    """Hash every file under root, skipping JES output (already in the console log)."""
    hashes = {}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel.startswith("JES2/") or "__pycache__" in rel:
            continue
        hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def _describe_file_changes(root: Path, before: dict, after: dict) -> str:
    lines = []
    for rel in sorted(set(before) | set(after)):
        if rel not in after:
            lines.append(f"=== deleted: {rel}\n")
        elif rel not in before or before[rel] != after[rel]:
            status = "created" if rel not in before else "changed"
            content = (root / rel).read_bytes().decode("utf-8", "replace")
            if content and not content.endswith("\n"):
                content += "\n[no newline at end of file]\n"
            lines.append(f"=== {status}: {rel}\n{content}")
    return "".join(lines) if lines else "=== no files created, changed or deleted\n"


class GoldenTestBase(unittest.TestCase):
    maxDiff = 4000

    @classmethod
    def setUpClass(cls):
        cls._orig_cwd = os.getcwd()
        cls._tmp = tempfile.TemporaryDirectory(prefix="viper_golden_")
        cls.workdir = Path(cls._tmp.name)
        for folder in ("examples", "copybooks", "dependencies", "DATA"):
            shutil.copytree(PROJECT_ROOT / folder, cls.workdir / folder)
        shutil.copytree(FIXTURES_DIR / "cobol", cls.workdir / "fixtures")
        for copybook in (FIXTURES_DIR / "copybooks").glob("*.CPY"):
            shutil.copy(copybook, cls.workdir / "copybooks" / copybook.name)
        cls.seed_dir = cls.workdir / "_seed"
        _write_seed_module(cls.seed_dir)
        os.chdir(cls.workdir)

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls._orig_cwd)
        cls._tmp.cleanup()

    @staticmethod
    def example_sources():
        return sorted(Path("examples").glob("*.cbl"))

    @staticmethod
    def fixture_sources():
        return sorted(Path("fixtures").glob("*.cbl"))

    @staticmethod
    def jcl_sources():
        return sorted(Path("examples").glob("*.jcl")) + sorted(Path("fixtures").glob("*.jcl"))

    @classmethod
    def build_converted(cls) -> Path:
        """Convert dependencies and all examples into converted/, as the helper scripts do."""
        converted = cls.workdir / "converted"
        converted.mkdir()
        target = str(converted) + os.sep
        for data_file in (PROJECT_ROOT / "converted").glob(DATA_FILE_GLOB):
            shutil.copy(data_file, converted / data_file.name)
        for dep in DEPENDENCY_SOURCES:
            _convert_quietly("dependencies/" + dep, target)
        for source in cls.example_sources() + cls.fixture_sources():
            _convert_quietly(source.as_posix(), target)
        return converted


class TestTranslationSnapshots(GoldenTestBase):
    """The generated Python for every example matches its snapshot exactly."""

    def _check_translations(self, sources, golden_dir: Path, out_name: str):
        self.assertTrue(sources, "No sources found")
        for source in sources:
            with self.subTest(source=source.as_posix()):
                out_dir = self.workdir / out_name / source.stem
                out_dir.mkdir(parents=True, exist_ok=True)
                _convert_quietly(source.as_posix(), str(out_dir) + os.sep)
                produced = [p for p in out_dir.glob("*.py") if p.name != "cobol_variable.py"]
                self.assertEqual(1, len(produced), f"Expected one program from {source.name}, got {produced}")
                _compare_or_update(self, golden_dir / (source.stem + ".py.golden"), produced[0].read_bytes())

    def test_translation_matches_snapshot(self):
        self._check_translations(self.example_sources(), TRANSLATE_GOLDEN_DIR, "out")

    def test_fixture_translation_matches_snapshot(self):
        self._check_translations(self.fixture_sources(), TRANSLATE_FIXTURES_GOLDEN_DIR, "out_fixtures")

    def test_jcl_translation_matches_snapshot(self):
        sources = self.jcl_sources()
        self.assertTrue(sources, "No JCL examples found")
        for source in sources:
            with self.subTest(example=source.name):
                out_dir = self.workdir / "out_jcl" / source.stem
                out_dir.mkdir(parents=True, exist_ok=True)
                _convert_jcl(source.as_posix(), out_dir.relative_to(self.workdir).as_posix() + "/", self.workdir)
                produced = list(out_dir.glob("*_jcl.py"))
                self.assertEqual(1, len(produced), f"Expected one job from {source.name}, got {produced}")
                _compare_or_update(self, TRANSLATE_JCL_GOLDEN_DIR / (source.stem + ".py.golden"),
                                   produced[0].read_bytes())

    def test_no_stale_snapshots(self):
        """Every translation snapshot belongs to an example that still exists."""
        _check_no_stale(self, TRANSLATE_GOLDEN_DIR, ".py.golden", (s.stem for s in self.example_sources()))
        _check_no_stale(self, TRANSLATE_JCL_GOLDEN_DIR, ".py.golden", (s.stem for s in self.jcl_sources()))
        _check_no_stale(self, TRANSLATE_FIXTURES_GOLDEN_DIR, ".py.golden", (s.stem for s in self.fixture_sources()))


class TestRunSnapshots(GoldenTestBase):
    """Every converted batch program, run on its own, prints exactly what its snapshot says."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.converted = cls.build_converted()

    @staticmethod
    def _is_excluded(program: str) -> bool:
        return program in RUN_EXCLUDED or program.startswith(RUN_EXCLUDED_PREFIXES)

    def _example_programs(self):
        dependency_programs = {Path(d).stem for d in DEPENDENCY_SOURCES}
        programs = sorted(p.stem for p in self.converted.glob("*.py")
                          if p.name != "cobol_variable.py")
        return [p for p in programs if p not in dependency_programs and not self._is_excluded(p)]

    def test_run_output_matches_snapshot(self):
        programs = self._example_programs()
        self.assertTrue(programs, "No programs converted")
        for program in programs:
            with self.subTest(program=program):
                output = _run_python(program + ".py", self.converted, self.seed_dir)
                expected_code, reason = RUN_EXPECTED_EXIT_CODES.get(program, (0, "should run cleanly"))
                self.assertEqual(expected_code, int(_EXIT_CODE.search(output).group(1)),
                                 f"{program} exit code ({reason}):\n{output}")
                if program not in DISPLAY_VALUE_UNCHECKED:
                    mismatches = _display_value_mismatches(output)
                    self.assertEqual(
                        [], mismatches,
                        f"{program} printed an actual value that differs from its expected value:\n"
                        + "\n".join(f"  expected {expected!r}, actual {actual!r}"
                                    for expected, actual in mismatches))
                _compare_or_update(self, RUN_GOLDEN_DIR / (program + ".txt"),
                                   _mask(output, self.workdir).encode("utf-8"))

    def test_no_stale_snapshots(self):
        """Every run snapshot belongs to a program that is still run."""
        _check_no_stale(self, RUN_GOLDEN_DIR, ".txt", self._example_programs())

    def test_expected_exit_codes_name_programs_that_run(self):
        self.assertEqual([], sorted(set(RUN_EXPECTED_EXIT_CODES) - set(self._example_programs())))


class TestJobSnapshots(GoldenTestBase):
    """Every JCL job, run as strike.sh runs it, prints and writes exactly what its snapshot says."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        converted = cls.build_converted()
        cls.job_names = {}
        for source in cls.jcl_sources():
            before = set(converted.glob("*_jcl.py"))
            _convert_jcl(source.as_posix(), "converted/", cls.workdir)
            new = set(converted.glob("*_jcl.py")) - before
            if len(new) == 1:
                cls.job_names[source.stem] = new.pop().stem
        # The pristine workspace each job starts from: converted programs, input data,
        # and the repository's data files at the root (strike.sh runs from the root).
        cls.job_base = cls.workdir / "_job_base"
        cls.job_base.mkdir()
        shutil.copytree(converted, cls.job_base / "converted")
        shutil.copytree(cls.workdir / "DATA", cls.job_base / "DATA")
        for data_file in (PROJECT_ROOT / "converted").glob(DATA_FILE_GLOB):
            shutil.copy(data_file, cls.job_base / data_file.name)
        for name in ROOT_DATA_FILES:
            shutil.copy(PROJECT_ROOT / name, cls.job_base / name)

    def test_every_jcl_example_converts_to_one_job(self):
        for source in self.jcl_sources():
            with self.subTest(example=source.name):
                self.assertIn(source.stem, self.job_names,
                              f"{source.name} did not produce exactly one new *_jcl.py "
                              "(missing, or same JOB name as another example)")

    def test_job_output_matches_snapshot(self):
        self.assertTrue(self.job_names, "No JCL jobs converted")
        for stem, job in sorted(self.job_names.items()):
            with self.subTest(job=job, example=stem + ".jcl"):
                job_dir = self.workdir / "jobs" / stem
                shutil.copytree(self.job_base, job_dir)
                before = _file_hashes(job_dir)
                output = _run_python("converted/" + job + ".py", job_dir, self.seed_dir)
                after = _file_hashes(job_dir)
                expected_code, reason = JOB_EXPECTED_RETURN_CODES.get(stem, (0, "should run cleanly"))
                highest = _HIGHEST_RETURN_CODE.search(output)
                self.assertEqual(str(expected_code), highest.group(1) if highest else None,
                                 f"{stem} highest return code ({reason}):\n{output}")
                self.assertEqual(0, int(_EXIT_CODE.search(output).group(1)), f"{stem} job runner failed:\n{output}")
                report = (
                    "### console\n" + output
                    + "### files\n" + _describe_file_changes(job_dir, before, after)
                )
                _compare_or_update(self, JOB_GOLDEN_DIR / (stem + ".txt"),
                                   _mask(report, job_dir).encode("utf-8"))

    def test_expected_return_codes_name_jobs(self):
        self.assertEqual([], sorted(set(JOB_EXPECTED_RETURN_CODES) - set(self.job_names)))

    def test_no_stale_snapshots(self):
        """Every job snapshot belongs to a JCL example that still exists."""
        _check_no_stale(self, JOB_GOLDEN_DIR, ".txt", (s.stem for s in self.jcl_sources()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
