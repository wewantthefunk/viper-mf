"""
Tests for COPY statement handling (prep_copybook in src/cobol_util.py).

The question these pin down: which source lines belong to a COPY statement?
Only the lines up to the period that ends it. A REPLACING further down the
program, or the lines after a complete one-line COPY, must not be touched.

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

    def _copy(self, statement: str, following):
        result = prep_copybook(LexicalInfo(), statement, following)
        self.assertIsNotNone(result, "copybook not found")
        lines, _path, lines_used = result
        return "\n".join(lines), lines_used

    def test_one_line_copy_replacing_uses_no_following_lines(self):
        text, used = self._copy("TFXREPL REPLACING ==:PFX:== BY ==ONE==.", [
            "       01 WS-X PIC X.",
            "       COPY TFXREPL",
            "           REPLACING ==:PFX:== BY ==TWO==.",
        ])
        self.assertEqual(0, used)
        self.assertIn("ONE-REC", text)
        self.assertNotIn("TWO", text)

    def test_multi_line_copy_replacing_uses_its_replacing_line(self):
        text, used = self._copy("TFXREPL", [
            "           REPLACING ==:PFX:== BY ==TWO==.",
            "       01 WS-AFTER PIC X.",
        ])
        self.assertEqual(1, used)
        self.assertIn("TWO-REC", text)

    def test_replacing_after_the_copy_statement_ends_is_ignored(self):
        """A COPY written without its period ends at the next line that has one;
        a REPLACING later in the program belongs to another statement."""
        text, used = self._copy("TFXPLAIN", [
            "       01 WS-X PIC X.",
            "       COPY TFXREPL REPLACING ==:PFX:== BY ==ONE==.",
        ])
        self.assertEqual(0, used)
        self.assertIn("PLAIN-REC", text)

    def test_line_number_markers_do_not_hide_the_end_of_the_statement(self):
        """Procedure division lines carry a ^^^<line number> marker; a period before
        the marker still ends the statement."""
        text, used = self._copy("TFXPLAIN", [
            "           DISPLAY WS-X.^^^12",
            "           INSPECT WS-X REPLACING ALL 'A' BY 'B'.^^^13",
        ])
        self.assertEqual(0, used)
        self.assertIn("PLAIN-REC", text)

    def test_eib_copybook_without_following_lines(self):
        """The EIB copybook is inserted with no source lines after it."""
        text, used = self._copy("EIB", [])
        self.assertEqual(0, used)
        self.assertIn("EIBAID", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
