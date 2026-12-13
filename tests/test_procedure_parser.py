"""Tests of the PROCEDURE DIVISION parser (src/cobol_procedure.py): how source
words are grouped into paragraphs, statements and scopes."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cobol_procedure import (  # noqa: E402
    AtEndStatement, ArithmeticStatement, EvaluateStatement, IfStatement, InlinePerform, Paragraph,
    SearchStatement, Statement, parse_procedure, tokenize_procedure_lines,
)
from cobol_source import SourceLine  # noqa: E402


def parse(*lines):
    source = [SourceLine("      " + line, str(n)) for n, line in enumerate(lines, start=1)]
    return parse_procedure(tokenize_procedure_lines(source))


def words(statement):
    tokens = statement.head if isinstance(statement, ArithmeticStatement) else statement.tokens
    return " ".join(t.text for t in tokens)


class TestProcedureParser(unittest.TestCase):
    def test_paragraph_headers(self):
        nodes = parse(" MAIN-PARA.", "     DISPLAY 'X'.", " NEXT-PARA.", "     EXIT.")
        self.assertEqual([type(n) for n in nodes], [Paragraph, Statement, Paragraph, Statement])
        self.assertEqual(words(nodes[2]), "NEXT-PARA .")

    def test_statements_end_at_the_next_verb(self):
        nodes = parse("     MOVE 1", "       TO WS-A", "     DISPLAY WS-A.")
        self.assertEqual([words(n) for n in nodes], ["MOVE 1 TO WS-A", "DISPLAY WS-A ."])

    def test_period_closes_the_if(self):
        nodes = parse("     IF WS-A = 1", "        DISPLAY 'IN'.", "     DISPLAY 'OUT'.")
        self.assertIsInstance(nodes[0], IfStatement)
        self.assertEqual([words(s) for s in nodes[0].then], ["DISPLAY 'IN' ."])
        self.assertEqual(nodes[0].end, [])
        self.assertEqual(words(nodes[1]), "DISPLAY 'OUT' .")

    def test_else_belongs_to_the_nearest_if_and_a_period_closes_both(self):
        nodes = parse("     IF A = 1", "        IF B = 1", "           DISPLAY '1'",
                      "        ELSE", "           DISPLAY '2'", "     ELSE",
                      "        DISPLAY '3'.", "     DISPLAY '4'.")
        outer = nodes[0]
        inner = outer.then[0]
        self.assertEqual([words(s) for s in inner.then], ["DISPLAY '1'"])
        self.assertEqual([words(s) for s in inner.otherwise], ["DISPLAY '2'"])
        self.assertEqual([words(s) for s in outer.otherwise], ["DISPLAY '3' ."])
        self.assertEqual(words(nodes[1]), "DISPLAY '4' .")

    def test_one_line_if(self):
        nodes = parse("     IF A = 1 DISPLAY 'Y' END-IF", "     DISPLAY 'N'.")
        self.assertEqual(" ".join(t.text for t in nodes[0].condition), "IF A = 1")
        self.assertEqual([t.text for t in nodes[0].end], ["END-IF"])
        self.assertEqual(words(nodes[1]), "DISPLAY 'N' .")

    def test_evaluate(self):
        nodes = parse("     EVALUATE TRUE", "        WHEN A = 1", "        WHEN A = 2",
                      "           DISPLAY '1 OR 2'", "        WHEN OTHER",
                      "           CONTINUE", "     END-EVALUATE.")
        node = nodes[0]
        self.assertIsInstance(node, EvaluateStatement)
        self.assertEqual([" ".join(t.text for t in w.tokens) for w in node.whens],
                         ["WHEN A = 1", "WHEN A = 2", "WHEN OTHER"])
        self.assertEqual(node.whens[0].body, [])
        self.assertEqual([t.text for t in node.end], ["END-EVALUATE", "."])

    def test_inline_and_out_of_line_perform(self):
        nodes = parse("     PERFORM UNTIL A > 3", "        ADD 1 TO A", "     END-PERFORM",
                      "     PERFORM PARA-1 THRU PARA-1-EXIT.")
        self.assertIsInstance(nodes[0], InlinePerform)
        self.assertEqual([words(s) for s in nodes[0].body], ["ADD 1 TO A"])
        self.assertEqual(words(nodes[1]), "PERFORM PARA-1 THRU PARA-1-EXIT .")

    def test_exec_is_one_statement(self):
        nodes = parse("     EXEC CICS RETURN", "          TRANSID('X')", "     END-EXEC.")
        self.assertEqual(words(nodes[0]), "EXEC CICS RETURN TRANSID('X') END-EXEC .")

    def test_read_at_end_ends_at_a_conditional_statement(self):
        nodes = parse("     READ IN-FILE", "        AT END MOVE 'Y' TO EOF",
                      "     IF EOF = 'N'", "        DISPLAY REC", "     END-IF.")
        self.assertIsInstance(nodes[0], AtEndStatement)
        self.assertEqual([words(s) for s in nodes[0].at_end], ["MOVE 'Y' TO EOF"])
        self.assertIsInstance(nodes[1], IfStatement)

    def test_search_end_without_at(self):
        nodes = parse("     SEARCH TBL", "        END SET IDX TO 1",
                      "        WHEN KEY(IDX) = 'A'", "           CONTINUE", "     END-SEARCH.")
        node = nodes[0]
        self.assertIsInstance(node, SearchStatement)
        self.assertEqual([words(s) for s in node.at_end], ["SET IDX TO 1"])
        self.assertEqual(len(node.whens), 1)

    def test_comment_needs_star_in_column_7(self):
        nodes = parse("     COMPUTE A =", "           B", "         * 2", "*    DISPLAY 'C'.", "     .")
        self.assertEqual(words(nodes[0]), "COMPUTE A = B * 2 .")

    def test_compute_size_error_phrases(self):
        nodes = parse("     COMPUTE A ROUNDED = B / C",
                      "        ON SIZE ERROR DISPLAY 'E' MOVE 0 TO A",
                      "        NOT ON SIZE ERROR DISPLAY 'OK'",
                      "     END-COMPUTE",
                      "     DISPLAY 'NEXT'.")
        self.assertEqual([type(n) for n in nodes], [ArithmeticStatement, Statement])
        self.assertEqual(words(nodes[0]), "COMPUTE A ROUNDED = B / C")
        self.assertEqual([words(n) for n in nodes[0].on_size_error], ["DISPLAY 'E'", "MOVE 0 TO A"])
        self.assertEqual([words(n) for n in nodes[0].not_on_size_error], ["DISPLAY 'OK'"])
        self.assertTrue(nodes[0].size_error_phrase)


if __name__ == "__main__":
    unittest.main()
