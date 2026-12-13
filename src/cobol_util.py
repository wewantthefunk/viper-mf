from util import *
from cobol_lexicon import *
from cobol_source import LINE_NUMBER_MARKER

def _open_literal(text: str) -> bool:
    """Whether text ends inside a literal (a quote not yet closed)."""
    quote = None
    for c in text:
        if quote is None and c in "'\"":
            quote = c
        elif c == quote:
            quote = None
    return quote is not None


def _squeeze_parentheses(text: str) -> str:
    """No spaces before a "(" that follows a word (T (1) -> T(1)), except
    after a verb or comparison operator (IF (A = B) stays), and none right
    after a "(". Literals are left as they are."""
    out = []
    quote = None
    i = 0
    while i < len(text):
        c = text[i]
        if quote is not None:
            out.append(c)
            if c == quote:
                quote = None
            i += 1
            continue
        if c in "'\"":
            quote = c
            out.append(c)
            i += 1
            continue
        if c == OPEN_PARENS:
            before = "".join(out).rstrip()
            previous = before.split(SPACE)[-1] if before else EMPTY_STRING
            spaced = len(before) < len(out)
            out = list(before)
            if spaced and (previous in COBOL_VERB_LIST or previous in COBOL_COMPARISON_OPERATORS):
                out.append(SPACE)
            out.append(c)
            i += 1
            while i < len(text) and text[i] == SPACE:
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def prep_source(r_lines: list, track_debug_lines = True):
    """The source as the translator reads it: columns 8-72 (a 7-space
    margin), no comment lines, continuation lines joined to the line they
    continue (a continued literal keeps its spaces through column 72), no
    spaces before a subscript's "(", and PROCEDURE DIVISION lines tagged with
    their line number."""
    entries = []    # [line number, raw line, area (columns 8-72)]
    for count, rl in enumerate(r_lines, start=1):
        rl = rl.replace(NEWLINE, EMPTY_STRING)
        if len(rl) < 7 or rl.strip().startswith("CBL "):
            continue
        if rl[6] in (COBOL_COMMENT, "/") or rl[7:] == EMPTY_STRING:
            continue
        area = rl[7:72]
        if rl[6] == "-" and entries:
            previous = entries[-1]
            continued = area.lstrip()
            if _open_literal(previous[2]):
                # the literal runs to column 72, and goes on after the
                # continuation line's quote
                previous[2] = previous[2].ljust(65) + continued[1:]
            else:
                previous[2] = previous[2].rstrip() + continued
            continue
        entries.append([count, rl, area])

    start_tracking_line_number = False
    raw_lines = []
    for count, rl, area in entries:
        if " PROCEDURE DIVISION" in rl and track_debug_lines:
            start_tracking_line_number = True
        line = area.rstrip()
        t_line = line.split(SPACE, 1)
        l = pad(7) + t_line[0] + SPACE
        if len(t_line) > 1:
            l = l + _squeeze_parentheses(t_line[1])
        if start_tracking_line_number:
            if " PROCEDURE DIVISION" not in rl:
                l = l + LINE_NUMBER_MARKER + str(count)
            else:
                l = rl
        raw_lines.append(l)

    return raw_lines
