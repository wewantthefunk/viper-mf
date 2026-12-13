"""Tests of ENVIRONMENT DIVISION entries (src/cobol_line_process.py): SELECT
clauses in their different spellings, and SPECIAL-NAMES CLASS clauses."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cobol_lexer import lex_line  # noqa: E402
from cobol_line_process import class_characters, create_file_variable  # noqa: E402


class _Writer:
    def __init__(self):
        self.lines = []

    def indent(self, n):
        return ""

    def write(self, text):
        self.lines.append(text)


def add_file_arguments(select):
    writer = _Writer()
    create_file_variable(lex_line(select), "P", writer)
    line = [l for l in writer.lines if "Add_File_Variable" in l][0]
    return line.split("_FILE_CONTROLVars, ")[1].strip()


class TestSelect(unittest.TestCase):
    def test_organization_is_line_sequential(self):
        self.assertEqual(add_file_arguments(
            "SELECT IN-FILE ASSIGN TO INFILE ORGANIZATION IS LINE SEQUENTIAL FILE STATUS IS WS-ST."),
            "'IN-FILE','INFILE','LINE SEQUENTIAL','','','WS-ST')")

    def test_optional_literal_assign_and_bare_status(self):
        self.assertEqual(add_file_arguments(
            "SELECT OPTIONAL F2 ASSIGN 'data.txt' ORGANIZATION LINE SEQUENTIAL STATUS WS-ST."),
            "'F2','data.txt','LINE SEQUENTIAL','','','WS-ST')")

    def test_indexed_access_mode_and_record_key(self):
        self.assertEqual(add_file_arguments(
            "SELECT F3 ASSIGN TO S-F3 ORGANIZATION IS INDEXED ACCESS MODE IS RANDOM "
            "RECORD KEY IS F3-KEY FILE STATUS F3-ST."),
            "'F3','F3','INDEXED','RANDOM','F3-KEY','F3-ST')")

    def test_organization_word_left_out(self):
        self.assertEqual(add_file_arguments("SELECT F4 ASSIGN TO F4 LINE SEQUENTIAL."),
                         "'F4','F4','LINE SEQUENTIAL','','','')")


class TestClass(unittest.TestCase):
    def test_literals_ranges_and_figuratives(self):
        self.assertEqual(class_characters(lex_line("IS '0' THRU '3' 'AB' SPACE LOW-VALUES")),
                         "0123AB \x00")


if __name__ == "__main__":
    unittest.main()
