"""
Tests for COPY statement handling (prep_copybook in src/cobol_util.py).

The question these pin down: which source lines belong to a COPY statement?
Only the lines up to the period that ends it (cobol_source.entry_length). A
REPLACING further down the program, or the lines after a complete one-line
COPY, must not be touched.

Run from the project root:

    python -m unittest tests.test_copybook -v
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
FIXTURE_COPYBOOKS = Path(__file__).resolve().parent / "fixtures" / "copybooks"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cobol_util import prep_copybook  # noqa: E402
from cobol_source import entry_length  # noqa: E402
from translation_model import LexicalInfo  # noqa: E402


class TestCopyStatementExtent(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # prep_copybook reads copybooks/ and writes scratch files in the current directory
        cls._orig_cwd = os.getcwd()
        cls._tmp = tempfile.TemporaryDirectory(prefix="viper_copybook_")
        workdir = Path(cls._tmp.name)
        shutil.copytree(PROJECT_ROOT / "copybooks", workdir / "copybooks")
        for copybook in FIXTURE_COPYBOOKS.glob("*.CPY"):
            shutil.copy(copybook, workdir / "copybooks" / copybook.name)
        os.chdir(workdir)

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls._orig_cwd)
        cls._tmp.cleanup()

    def _copy(self, lines):
        """The copybook text for the COPY statement that starts lines, given the
        lines its entry is read with (as the translator reads it)."""
        length = entry_length(lines)
        statement = lines[0].strip()[len("COPY "):]
        result = prep_copybook(LexicalInfo(), statement, lines[1:length])
        self.assertIsNotNone(result, "copybook not found")
        return "\n".join(result[0]), length

    def test_one_line_copy_replacing_reads_no_following_lines(self):
        text, length = self._copy([
            "       COPY TFXREPL REPLACING ==:PFX:== BY ==ONE==.",
            "       01 WS-X PIC X.",
            "       COPY TFXREPL",
            "           REPLACING ==:PFX:== BY ==TWO==.",
        ])
        self.assertEqual(1, length)
        self.assertIn("ONE-REC", text)
        self.assertNotIn("TWO", text)

    def test_multi_line_copy_replacing_reads_its_replacing_line(self):
        text, length = self._copy([
            "       COPY TFXREPL",
            "           REPLACING ==:PFX:== BY ==TWO==.",
            "       01 WS-AFTER PIC X.",
        ])
        self.assertEqual(2, length)
        self.assertIn("TWO-REC", text)

    def test_copy_without_its_period_ends_before_the_next_data_entry(self):
        """A REPLACING later in the program belongs to another statement."""
        text, length = self._copy([
            "       COPY TFXPLAIN",
            "       01 WS-X PIC X.",
            "       COPY TFXREPL REPLACING ==:PFX:== BY ==ONE==.",
        ])
        self.assertEqual(1, length)
        self.assertIn("PLAIN-REC", text)

    def test_eib_copybook_without_following_lines(self):
        """The EIB copybook is inserted with no source lines after it."""
        result = prep_copybook(LexicalInfo(), "EIB", [])
        self.assertIn("EIBAID", "\n".join(result[0]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
