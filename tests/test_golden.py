"""
Golden-snapshot tests for the Cobra translator.

These tests catch any change in behavior while the translator is being redesigned.

1. Translation snapshots: every examples/*.cbl is converted and the generated
   Python must match tests/golden/translate/<source-stem>.py.golden exactly.
2. Run snapshots: every converted batch program is executed and its console
   output must match tests/golden/run/<PROGRAM-ID>.txt exactly.

The run snapshots record CURRENT behavior, including the few examples that
currently end in an error. They catch changes; they do not say what is correct.

All work happens in a temporary copy of examples/, copybooks/ and dependencies/,
so the converter's leftover files (temp_cpybook.txt, *_copybook.txt, ...) never
touch the repository.

Regenerate the snapshots after an intended change:

    VIPER_UPDATE_GOLDEN=1 python -m unittest tests.test_golden

then review the changes with `git diff tests/golden`.

Run from the project root:

    python -m unittest tests.test_golden -v
"""
import io
import contextlib
import os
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
RUN_GOLDEN_DIR = GOLDEN_DIR / "run"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

UPDATE = os.environ.get("VIPER_UPDATE_GOLDEN") == "1"

# Support programs that examples CALL; converted first, as cobra_dependencies.sh does.
DEPENDENCY_SOURCES = ["CEE3ABD.cbl", "CEE3AB2.cbl", "RANDSTR.cbl", "GETDSNS.cbl", "FILESTAT.cbl"]

# Programs that are not run, with the reason.
RUN_EXCLUDED = {
    "HELLOW15": "displays the current date and time",
    "HELLOW82": "sorts records built from RANDSTR random strings",
    "MENUMAP": "CICS program, needs the Krait emulator",
}
RUN_EXCLUDED_PREFIXES = ("CICS",)  # CICS programs need the Krait emulator

RUN_TIMEOUT_SECONDS = 20
WORKDIR_PLACEHOLDER = "<WORKDIR>"


def _convert_quietly(source: str, target_dir: str) -> None:
    from parse_cobol_file import parse_cobol_file
    with contextlib.redirect_stdout(io.StringIO()):
        parse_cobol_file(source, target_dir, "")


def _clean_env() -> dict:
    """A minimal environment, so DD assignments set in the user's shell can't leak in."""
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONHASHSEED": "0", "PYTHONIOENCODING": "utf-8"}
    for key in ("HOME", "LANG", "SYSTEMROOT", "TEMP", "TMP"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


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


class GoldenTestBase(unittest.TestCase):
    maxDiff = 4000

    @classmethod
    def setUpClass(cls):
        cls._orig_cwd = os.getcwd()
        cls._tmp = tempfile.TemporaryDirectory(prefix="viper_golden_")
        cls.workdir = Path(cls._tmp.name)
        for folder in ("examples", "copybooks", "dependencies", "DATA"):
            shutil.copytree(PROJECT_ROOT / folder, cls.workdir / folder)
        os.chdir(cls.workdir)

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls._orig_cwd)
        cls._tmp.cleanup()

    @staticmethod
    def example_sources():
        return sorted(Path("examples").glob("*.cbl"))


class TestTranslationSnapshots(GoldenTestBase):
    """The generated Python for every example matches its snapshot exactly."""

    def test_translation_matches_snapshot(self):
        sources = self.example_sources()
        self.assertTrue(sources, "No examples found")
        for source in sources:
            with self.subTest(example=source.name):
                out_dir = self.workdir / "out" / source.stem
                out_dir.mkdir(parents=True, exist_ok=True)
                _convert_quietly(source.as_posix(), str(out_dir) + os.sep)
                produced = [p for p in out_dir.glob("*.py") if p.name != "cobol_variable.py"]
                self.assertEqual(1, len(produced), f"Expected one program from {source.name}, got {produced}")
                actual = produced[0].read_bytes()
                _compare_or_update(self, TRANSLATE_GOLDEN_DIR / (source.stem + ".py.golden"), actual)

    def test_no_stale_snapshots(self):
        """Every translation snapshot belongs to an example that still exists."""
        stems = {s.stem for s in self.example_sources()}
        for golden in sorted(TRANSLATE_GOLDEN_DIR.glob("*.py.golden")):
            with self.subTest(snapshot=golden.name):
                self.assertIn(golden.name[: -len(".py.golden")], stems,
                              f"{golden.name} has no matching example; delete it")


class TestRunSnapshots(GoldenTestBase):
    """Every converted batch program prints exactly what its snapshot says."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.converted = cls.workdir / "converted"
        cls.converted.mkdir()
        target = str(cls.converted) + os.sep
        # Data files some examples read
        for data_file in (PROJECT_ROOT / "converted").glob("*.txt.*"):
            shutil.copy(data_file, cls.converted / data_file.name)
        for dep in DEPENDENCY_SOURCES:
            _convert_quietly("dependencies/" + dep, target)
        for source in cls.example_sources():
            _convert_quietly(source.as_posix(), target)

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
                try:
                    result = subprocess.run(
                        [sys.executable, program + ".py"],
                        cwd=str(self.converted),
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=RUN_TIMEOUT_SECONDS,
                        env=_clean_env(),
                    )
                    output = result.stdout + result.stderr + f"[exit code {result.returncode}]\n"
                except subprocess.TimeoutExpired:
                    output = f"[timed out after {RUN_TIMEOUT_SECONDS}s]\n"
                output = output.replace(str(self.workdir), WORKDIR_PLACEHOLDER)
                _compare_or_update(self, RUN_GOLDEN_DIR / (program + ".txt"), output.encode("utf-8"))

    def test_no_stale_snapshots(self):
        """Every run snapshot belongs to a program that is still run."""
        programs = set(self._example_programs())
        for golden in sorted(RUN_GOLDEN_DIR.glob("*.txt")):
            with self.subTest(snapshot=golden.name):
                self.assertIn(golden.stem, programs, f"{golden.name} has no matching program; delete it")


if __name__ == "__main__":
    unittest.main(verbosity=2)
