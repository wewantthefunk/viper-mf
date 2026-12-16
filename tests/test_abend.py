"""The messages a generated program prints when it abends."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dependencies"))

from cobol_variable import Abend_Report, Data_Exception, File_Abend, Program_Not_Found  # noqa: E402


class TestAbendReport(unittest.TestCase):
    def test_data_exception(self):
        self.assertEqual(
            ["CEE3207S The system detected a data exception (System Completion Code=0C7).",
             "         From compile unit PGM at entry point PGM at statement 30."],
            Abend_Report(Data_Exception(), "PGM", "30", "pgm.cbl"))

    def test_no_statement_yet(self):
        self.assertEqual("         From compile unit PGM at entry point PGM.",
                         Abend_Report(Data_Exception(), "PGM", "0", "pgm.cbl")[1])

    def test_missing_dd_without_file_status(self):
        self.assertEqual(
            ["IEC130I INDD DD STATEMENT MISSING",
             "IGZ0035S There was an unsuccessful OPEN of file IN-FILE in program PGM. "
             "Neither FILE STATUS nor an ERROR declarative were specified. The status code was 35.",
             "         From compile unit PGM at entry point PGM at statement 12.",
             "CEE3250C The system or user abend U4038 R=00000000 was issued."],
            Abend_Report(File_Abend("IGZ0035S", "There was an unsuccessful OPEN of", "IN-FILE", "35", "INDD"),
                         "PGM", "12", "pgm.cbl"))

    def test_missing_called_program(self):
        self.assertEqual(
            ["CEE3501S The module NOSUCHPG was not found.",
             "         From compile unit PGM at entry point PGM at statement 8."],
            Abend_Report(Program_Not_Found("NOSUCHPG  "), "PGM", "8", "pgm.cbl"))

    def test_internal_error_keeps_python_location(self):
        try:
            None + "x"
        except TypeError as e:
            report = Abend_Report(e, "PGM", "7", "examples/pgm.cbl", sys.exc_info()[2])
        self.assertTrue(report[0].startswith("VIPR0001S viper-mf internal error: TypeError: "), report[0])
        self.assertIn("(test_abend.py line ", report[0])
        self.assertEqual("         From compile unit PGM at entry point PGM at statement 7 of examples/pgm.cbl.", report[1])


if __name__ == "__main__":
    unittest.main()
