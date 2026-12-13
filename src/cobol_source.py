"""
Source lines for the Cobra translator, and a reader that moves through them.

prep_source() (cobol_util.py) prepares the COBOL text: it drops comments, columns
1-6 and 73+, and tags each PROCEDURE DIVISION line with its line number as a
"^^^<number>" suffix. This module turns those prepared lines into SourceLine
objects, so the translator works with the text and the line number separately.

Before the PROCEDURE DIVISION, the driver reads one entry at a time: the lines
through the one ending with a period (entry_length). The PROCEDURE DIVISION body
is handed to cobol_procedure.py whole.
"""
import re
from dataclasses import dataclass
from typing import List, Optional


LINE_NUMBER_MARKER = "^^^"


@dataclass(frozen=True)
class SourceLine:
    text: str
    """The prepared line, without the line-number marker."""

    number: Optional[str] = None
    """The COBOL source line number. Only PROCEDURE DIVISION lines have one."""

    @property
    def raw(self) -> str:
        """The line as prep_source() produced it, with the "^^^<number>" marker.
        The legacy lookahead code (statement assembly, COPY ... REPLACING) still
        reads these, and its results depend on the marker being there."""
        if self.number is None:
            return self.text
        return self.text + LINE_NUMBER_MARKER + self.number


_HEADER = re.compile(r"^[A-Z0-9-]+ (DIVISION|SECTION)\b")
_LEVEL_NUMBER = re.compile(r"^\d\d? ")


def entry_length(texts: List[str], start: int = 0) -> int:
    """How many lines, from texts[start], make up one ENVIRONMENT or DATA
    DIVISION entry: through the line that ends with a period. An entry missing
    its period ends before the next division or section header."""
    if start < len(texts) and texts[start].strip() == "":
        return 1
    is_copy = texts[start].strip().startswith("COPY ") if start < len(texts) else False
    i = start
    while i < len(texts):
        text = texts[i].strip()
        if i > start and _HEADER.match(text):
            return i - start
        if i > start and is_copy and _LEVEL_NUMBER.match(text):
            # a COPY written without its period ends before the next data entry
            return i - start
        if text.endswith("."):
            return i - start + 1
        i += 1
    return max(1, len(texts) - start)


def to_source_lines(prepared_lines: List[str]) -> List[SourceLine]:
    """Split prep_source() output into text and line number."""
    lines = []
    for prepared in prepared_lines:
        parts = prepared.split(LINE_NUMBER_MARKER)
        number = parts[1] if len(parts) > 1 else None
        lines.append(SourceLine(parts[0], number))
    return lines


class LineReader:
    """Moves forward through a list of SourceLines."""

    def __init__(self, lines: List[SourceLine]):
        self._lines = list(lines)
        self._pos = 0

    def at_end(self) -> bool:
        return self._pos >= len(self._lines)

    def current(self) -> SourceLine:
        return self._lines[self._pos]

    def entry(self) -> List[SourceLine]:
        """The current ENVIRONMENT or DATA DIVISION entry's lines (see entry_length)."""
        rest = self._lines[self._pos:]
        return rest[:entry_length([line.text for line in rest])]

    def advance(self, count: int = 1) -> List[SourceLine]:
        """Move forward `count` lines and return the lines passed over."""
        passed = self._lines[self._pos:self._pos + count]
        self._pos += count
        return passed
