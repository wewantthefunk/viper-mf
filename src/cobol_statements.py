"""
Tokens of ENVIRONMENT and DATA DIVISION entries spread over several lines.

The driver reads each entry whole (cobol_source.entry_length); these functions
join the tokens of the entry's other lines to those of its first line. The
PROCEDURE DIVISION is parsed separately, as a whole, by cobol_procedure.py.
"""
from typing import List

from cobol_lexicon import (
    CLASS_KEYWORD, COBOL_COMMENT, COBOL_CONTINUATION_CHAR, EMPTY_STRING, NEWLINE,
    PERIOD, SINGLE_QUOTE, SPACE, SYMBOLIC_KEYWORD,
)
from string_util import parse_line_tokens


def continue_data_entry(line: str, tokens: List[str], following_raw: List[str]) -> None:
    """Append the tokens of a DATA DIVISION entry's other lines to `tokens`.

    Joins continued literals (a "-" in the indicator column).
    """
    if line.endswith(PERIOD):
        return

    for nl in following_raw:
        if nl[7:].startswith(COBOL_COMMENT):
            continue
        nlt = parse_line_tokens(nl[7:].replace(NEWLINE, EMPTY_STRING), SPACE, EMPTY_STRING, True)

        if len(nlt) == 0:
            continue

        if nlt[len(nlt) - 1].endswith(PERIOD) and nlt[len(nlt) - 1] != PERIOD:
            nlt[len(nlt) - 1] = nlt[len(nlt) - 1][0:len(nlt[len(nlt) - 1]) - 1]
            nlt.append(PERIOD)

        skip_next = False
        count = 0
        for t in nlt:
            if skip_next:
                count = count + 1
                skip_next = False
                continue

            if t.startswith(COBOL_CONTINUATION_CHAR):
                skip_next = True
                literal = nlt[count + 1]
                if literal.startswith(SINGLE_QUOTE):
                    literal = nlt[count + 1][1:]
                tokens[len(tokens) - 1] = tokens[len(tokens) - 1] + literal
            else:
                tokens.append(t)

            count = count + 1

        if PERIOD in nlt:
            break


def gather_select_tokens(tokens: List[str], following_raw: List[str]) -> None:
    """Append the tokens of a SELECT entry's following lines, up to its period.

    The following lines are not consumed: on their own they produce no output.
    """
    if tokens[len(tokens) - 1] == PERIOD:
        return
    for next_line in following_raw:
        nl_tokens = parse_line_tokens(next_line, SPACE, EMPTY_STRING, True)
        if nl_tokens[len(nl_tokens) - 1].endswith(PERIOD) and nl_tokens[len(nl_tokens) - 1] != PERIOD:
            nl_tokens[len(nl_tokens) - 1] = nl_tokens[len(nl_tokens) - 1][0:len(nl_tokens[len(nl_tokens) - 1]) - 1]
            nl_tokens.append(PERIOD)
        for nl_token in nl_tokens:
            if nl_token != PERIOD:
                tokens.append(nl_token)
            else:
                return


def gather_special_names_tokens(tokens: List[str], following_raw: List[str]) -> None:
    """Append the tokens of a CLASS or SYMBOLIC entry's following lines, up to a
    period or the next CLASS/SYMBOLIC keyword. The lines are not consumed."""
    for next_line in following_raw:
        nl_tokens = parse_line_tokens(next_line, SPACE, EMPTY_STRING, True)
        for nl_token in nl_tokens:
            if nl_token != PERIOD and nl_token not in [CLASS_KEYWORD, SYMBOLIC_KEYWORD]:
                tokens.append(nl_token)
            else:
                return
