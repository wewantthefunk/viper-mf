"""
COBOL lexer for the PROCEDURE DIVISION.

Splits PROCEDURE DIVISION code into the words the statement translators work
with (lex_lines; a subscript may start on the next line):

- literals stay whole, spaces and periods included: 'A. B', and a doubled
  quote inside one ('IT''S'); "double-quoted" literals are written with single
  quotes; X'..' and other prefixed literals keep their prefix;
- a data name with a subscript or reference modification is one word, written
  without spaces: T (I + 1) -> T(I+1), A(I, J) -> A(I,J), B (1 : 2) -> B(1:2);
  a relative subscript I - 1 is written I+-1, so that it cannot be read as the
  data name I-1;
- a parenthesis that does not follow a data name (IF (A = B), COMPUTE X = (A + B))
  is a word of its own;
- a period that ends a sentence is a word of its own ("."); a period inside a
  number (1.5) is not;
- commas and semicolons between words are separators, and are dropped.

The result does not depend on a line's leading spaces.
"""
from typing import List

# words after which "(" starts a parenthesized expression, not a subscript
_NOT_DATA_NAMES = {
    "IF", "AND", "OR", "NOT", "UNTIL", "WHEN", "=", "<", ">", "<=", ">=", "<>",
    "+", "-", "*", "/", "**", "(", "EVALUATE", "COMPUTE", "GIVING", "ROUNDED",
    "THAN", "EQUAL", "GREATER", "LESS", "ALSO", "IS", "ARE",
}


def _read_literal(text: str, i: int):
    """The literal starting at text[i] (a quote), as written with single quotes,
    and the index after it. An unterminated literal runs to the end of the line."""
    quote = text[i]
    j = i + 1
    chars = []
    while j < len(text) and text[j] != "\n":
        c = text[j]
        if c == quote:
            if j + 1 < len(text) and text[j + 1] == quote:
                chars.append(quote)
                j += 2
                continue
            j += 1
            break
        chars.append(c)
        j += 1
    body = "".join(chars)
    if quote == '"':
        body = body.replace("'", "''")
    return "'" + body + "'", j


def _normalize_subscript(inner: str) -> str:
    """The text inside a subscript's parentheses, without spaces: I + 1 -> I+1,
    I - 1 -> I+-1, I, J -> I,J, 1 : 2 -> 1:2. Literals inside are kept as written."""
    out = []
    i = 0
    words = []
    while i < len(inner):
        c = inner[i]
        if c in "'\"":
            literal, i = _read_literal(inner, i)
            words.append(literal)
            continue
        if c.isspace():
            i += 1
            continue
        if c in ",:":
            words.append(c)
            i += 1
            continue
        j = i
        while j < len(inner) and not inner[j].isspace() and inner[j] not in ",:'\"":
            j += 1
        words.append(inner[i:j])
        i = j
    k = 0
    while k < len(words):
        w = words[k]
        if w in ("+", "-") and k + 1 < len(words):
            out.append("+" if w == "+" else "+-")
            out.append(words[k + 1])
            k += 2
            continue
        out.append(w)
        k += 1
    return "".join(out)


def _matching_paren(text: str, i: int) -> int:
    """The index of the ")" matching the "(" at text[i] (literals skipped)."""
    depth = 0
    j = i
    while j < len(text):
        c = text[j]
        if c in "'\"":
            _, j = _read_literal(text, j)
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return -1


def lex_lines(lines) -> List[tuple]:
    """(word, line number) for lines given as (text, line number): the text
    is columns 8-72."""
    text = ""
    starts = []
    for line_text, number in lines:
        starts.append((len(text), number))
        text += line_text + "\n"

    def line_of(offset):
        number = starts[0][1] if starts else None
        for start, n in starts:
            if start > offset:
                break
            number = n
        return number

    return [(word, line_of(offset)) for word, offset in _lex(text)]


def lex_line(text: str) -> List[str]:
    """The words of one line of PROCEDURE DIVISION code (columns 8-72)."""
    return [word for word, _ in _lex(text)]


def data_entry_words(lines: List[str]) -> List[str]:
    """The words of a DATA DIVISION entry (its lines), as the PROCEDURE
    DIVISION lexer splits them, except that a PICTURE character-string is
    one word, as written: PIC S9(3)V99, PIC X(10), PIC ZZ,ZZ9.99."""
    return [word for word, _ in _lex("\n".join(lines), pictures=True)]


def _lex(text: str, pictures: bool = False) -> List[tuple]:
    """(word, offset of its first character). pictures: a word after PIC or
    PICTURE [IS] is a PICTURE character-string, read up to a space (a
    period that ends the entry is not part of it)."""
    words: List[tuple] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
            continue
        if pictures and _after_picture(words):
            j = i
            while j < n and not text[j].isspace():
                j += 1
            picture = text[i:j]
            if picture.endswith(".") and len(picture) > 1:
                words.append((picture[:-1], i))
                words.append((".", j - 1))
            else:
                words.append((picture, i))
            i = j
            continue
        if c in ",;" and (i + 1 == n or text[i + 1].isspace()):
            i += 1
            continue
        if c in "'\"":
            start = i
            literal, i = _read_literal(text, i)
            words.append((literal, start))
            continue
        if c == ".":
            words.append((".", i))
            i += 1
            continue
        if c in "()":
            words.append((c, i))
            i += 1
            continue
        # a word: up to a space, a parenthesis, a quote, or a sentence-ending period
        j = i
        while j < n:
            d = text[j]
            if d.isspace() or d in "()":
                break
            if d in "'\"":
                # a prefixed literal: X'..', N'..', Z'..'
                literal, j = _read_literal(text, j)
                break
            if d == "." and (j + 1 == n or text[j + 1].isspace()):
                break
            if d in ",;" and (j + 1 == n or text[j + 1].isspace()):
                break
            j += 1
        word = text[i:j]
        words.append((word, i))
        i = j
        # a subscript or reference modification: "(" right after a data name,
        # or after spaces; a reference modification can follow a subscript:
        # T(I)(1:2)
        if word.upper() in _NOT_DATA_NAMES or _is_number(word) or word == ".":
            continue
        groups = 0
        while True:
            k = i
            while k < n and text[k].isspace():
                k += 1
            if k >= n or text[k] != "(":
                break
            close = _matching_paren(text, k)
            if close == -1:
                break
            inner = text[k + 1:close]
            if "(" in inner or (groups == 1 and ":" not in inner) or groups == 2:
                break
            words[-1] = (words[-1][0] + "(" + _normalize_subscript(inner) + ")", words[-1][1])
            i = close + 1
            groups += 1
    return words


def _after_picture(words) -> bool:
    last = [w.upper() for w, _ in words[-2:]]
    return bool(last) and (last[-1] in ("PIC", "PICTURE") or last == ["PIC", "IS"] or last == ["PICTURE", "IS"])


def _is_number(word: str) -> bool:
    return word.lstrip("+-").replace(".", "", 1).isdigit()
