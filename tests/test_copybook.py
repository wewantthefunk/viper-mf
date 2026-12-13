"""
Tests for COPY statement handling (src/cobol_copy.py).

Which source lines belong to a COPY statement? Only the lines up to the period
that ends it (cobol_source.entry_length). A REPLACING further down the
program, or the lines after a complete one-line COPY, must not be touched.

And REPLACING follows COBOL's rules: whole text words only, pseudo-text that
matches across line breaks, colon tags, LEADING and TRAILING.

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

from cobol_copy import apply_replacements, expand_copy, parse_copy_statement  # noqa: E402
from cobol_source import entry_length  # noqa: E402


class TestCopyStatementExtent(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # copybooks are found relative to the current directory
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
        result = expand_copy(parse_copy_statement("\n".join(lines[:length])))
        self.assertIsNotNone(result, "copybook not found")
        return "\n".join(result[1]), length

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
        result = expand_copy(parse_copy_statement("COPY EIB"))
        self.assertIn("EIBAID", "\n".join(result[1]))


class TestReplacing(unittest.TestCase):

    def replace(self, statement, text):
        return apply_replacements(text, parse_copy_statement(statement).replacements)

    def test_whole_words_only(self):
        self.assertEqual(self.replace("COPY X REPLACING ==CODE== BY ==KEY==.",
                                      "05 CODE PIC X. 05 CODE-2 PIC X. 05 ZIPCODE PIC X."),
                         "05 KEY PIC X. 05 CODE-2 PIC X. 05 ZIPCODE PIC X.")

    def test_pseudo_text_matches_across_lines(self):
        self.assertEqual(self.replace("COPY X REPLACING ==PIC X(10)== BY ==PIC X(20)==.",
                                      "05 A PIC\n      X(10)."),
                         "05 A PIC X(20).")

    def test_colon_tag(self):
        self.assertEqual(self.replace("COPY X REPLACING ==:PFX:== BY ==WS==.",
                                      "01 :PFX:-REC. 05 :PFX:-NAME PIC X."),
                         "01 WS-REC. 05 WS-NAME PIC X.")

    def test_leading_and_trailing(self):
        self.assertEqual(self.replace("COPY X REPLACING LEADING ==OLD-== BY ==NEW-== TRAILING ==-IN== BY ==-OUT==.",
                                      "05 OLD-NAME. 05 GOLD-NAME. 05 REC-IN."),
                         "05 NEW-NAME. 05 GOLD-NAME. 05 REC-OUT.")

    def test_literal_and_word_operands(self):
        self.assertEqual(self.replace("COPY X REPLACING 'A B' BY 'C' NAME BY OTHER.",
                                      "05 NAME PIC X(3) VALUE 'A B'. 05 NAMES PIC X."),
                         "05 OTHER PIC X(3) VALUE 'C'. 05 NAMES PIC X.")

    def test_replaced_text_is_not_matched_again(self):
        self.assertEqual(self.replace("COPY X REPLACING ==A== BY ==B== ==B== BY ==C==.", "A B"), "B C")

    def test_of_library_and_suppress(self):
        statement = parse_copy_statement("COPY MEMBER OF LIB SUPPRESS REPLACING ==X== BY ==Y==.")
        self.assertEqual((statement.name, statement.library, len(statement.replacements)), ("MEMBER", "LIB", 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
