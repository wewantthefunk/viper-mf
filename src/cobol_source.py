"""
Source lines for the Cobra translator, and a reader that moves through them.

prep_source() (cobol_util.py) prepares the COBOL text: it drops comments, columns
1-6 and 73+, and tags each PROCEDURE DIVISION line with its line number as a
"^^^<number>" suffix. This module turns those prepared lines into SourceLine
objects, so the translator works with the text and the line number separately.

The driver reads one line at a time from a LineReader. A handler that needs more
than one line for a statement (a data entry or procedure statement spread over
several lines) says how many of the following lines it used, and the driver moves
past them. There are no skip counters or "resume at this text" markers.
"""
from dataclasses import dataclass
from typing import List, Optional

from cobol_lexicon import LINES_AHEAD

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

    def following(self, limit: int = LINES_AHEAD) -> List[SourceLine]:
        """The lines after the current one, at most `limit` of them."""
        return self._lines[self._pos + 1:self._pos + 1 + limit]

    def following_raw(self, limit: int = LINES_AHEAD) -> List[str]:
        """The raw text (with line-number markers) of the lines after the current one."""
        return [line.raw for line in self.following(limit)]

    def advance(self, count: int = 1) -> List[SourceLine]:
        """Move forward `count` lines and return the lines passed over."""
        passed = self._lines[self._pos:self._pos + count]
        self._pos += count
        return passed
