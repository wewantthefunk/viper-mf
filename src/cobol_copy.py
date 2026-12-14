"""
COPY statements: reading the statement, finding the copybook, and applying
REPLACING the way COBOL does.

COPY name [OF|IN library] [SUPPRESS]
     [REPLACING [LEADING|TRAILING] operand BY operand ...] .

An operand is pseudo-text (==...==, which may span lines), a literal, or a
word. Replacement works on text words, never on parts of them: the
copybook's text is split into text words and separators, and each operand
matches a sequence of whole text words, whatever spaces or line breaks lie
between them. Two exceptions, as in IBM Enterprise COBOL:

- a colon-delimited tag (:PFX:) is a text word of its own, so
  ==:PFX:== BY ==WS== turns :PFX:-NAME into WS-NAME;
- LEADING / TRAILING replace the start / end of a text word.

The copybook's comment lines, sequence area (columns 1-6) and columns 73+
are dropped before replacing.
"""
import os
import re
from dataclasses import dataclass, field
from os.path import exists
from typing import List, Optional

from cobol_lexicon import COPYBOOK_EXT, COPYBOOK_FOLDER


class CopyError(Exception):
    pass


@dataclass
class Replacement:
    old: List[str]
    """The text words to find."""
    new: str
    """The text they are replaced by."""
    mode: str = ""
    """'', 'LEADING' or 'TRAILING'."""


@dataclass
class CopyStatement:
    name: str
    library: str = ""
    replacements: List[Replacement] = field(default_factory=list)


# -- the COPY statement

_STATEMENT_WORD = re.compile(r"==.*?==|'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|[^\s.]+(?:\.[^\s.]+)*|\.", re.S)


def parse_copy_statement(text: str) -> CopyStatement:
    """The COPY statement in text (its lines joined with newlines)."""
    words = _STATEMENT_WORD.findall(text)
    if not words or words[0].upper() != "COPY" or len(words) < 2:
        raise CopyError("not a COPY statement: " + text.strip())
    statement = CopyStatement(_unquote(words[1]))
    i = 2
    if i + 1 < len(words) and words[i].upper() in ("OF", "IN"):
        statement.library = _unquote(words[i + 1])
        i += 2
    if i < len(words) and words[i].upper() == "SUPPRESS":
        i += 1
    if i < len(words) and words[i].upper() == "REPLACING":
        i += 1
        while i < len(words) and words[i] != ".":
            mode = ""
            if words[i].upper() in ("LEADING", "TRAILING"):
                mode = words[i].upper()
                i += 1
            if i + 2 >= len(words) or words[i + 1].upper() != "BY":
                raise CopyError("cannot read the REPLACING phrase in: " + text.strip())
            old = _operand_words(words[i])
            if not old:
                raise CopyError("empty REPLACING operand in: " + text.strip())
            statement.replacements.append(Replacement(old, _operand_text(words[i + 2]), mode))
            i += 3
    return statement


def _unquote(word: str) -> str:
    return word[1:-1] if word[:1] in "'\"" and len(word) > 1 else word


def _operand_text(operand: str) -> str:
    if operand.startswith("==") and operand.endswith("==") and len(operand) >= 4:
        return " ".join(text_words(operand[2:-2]))
    return operand


def _operand_words(operand: str) -> List[str]:
    if operand.startswith("==") and operand.endswith("==") and len(operand) >= 4:
        return text_words(operand[2:-2])
    return [operand]


# -- text words

# a literal, a colon tag, or a run of other characters; separators are spaces
# and a period, comma or semicolon followed by a space or the end
_TEXT_WORD = re.compile(r"'(?:[^']|'')*'?|\"(?:[^\"]|\"\")*\"?|:[A-Za-z0-9-]+:|(?:[^\s:'\".,;]|[.,;](?=\S)|:(?![A-Za-z0-9-]+:))+|[.,;]")


def split_text(text: str):
    """text as [(is_word, piece)], the pieces joining back to text."""
    pieces = []
    pos = 0
    for match in _TEXT_WORD.finditer(text):
        if match.start() > pos:
            pieces.append((False, text[pos:match.start()]))
        piece = match.group(0)
        pieces.append((piece not in (".", ",", ";"), piece))
        pos = match.end()
    if pos < len(text):
        pieces.append((False, text[pos:]))
    return pieces


def text_words(text: str) -> List[str]:
    return [piece for is_word, piece in split_text(text) if is_word]


def apply_replacements(text: str, replacements: List[Replacement]) -> str:
    """text with REPLACING applied: at each text word, the first replacement
    that matches there is made, and matching goes on after the words it
    replaced (a replacement's result is not matched again)."""
    if not replacements:
        return text
    pieces = split_text(text)
    word_at = [i for i, (is_word, _) in enumerate(pieces) if is_word]
    out = []
    pos = 0          # index into pieces
    w = 0            # index into word_at
    while w < len(word_at):
        index = word_at[w]
        out.extend(piece for _, piece in pieces[pos:index])
        word = pieces[index][1]
        done = False
        for r in replacements:
            if r.mode == "LEADING" and word.upper().startswith(r.old[0].upper()):
                out.append(r.new + word[len(r.old[0]):])
                done, used = True, 1
            elif r.mode == "TRAILING" and word.upper().endswith(r.old[0].upper()):
                out.append(word[:len(word) - len(r.old[0])] + r.new)
                done, used = True, 1
            elif not r.mode and _matches(pieces, word_at, w, r.old):
                out.append(r.new)
                done, used = True, len(r.old)
            if done:
                break
        if not done:
            out.append(word)
            used = 1
        pos = word_at[w + used - 1] + 1
        w += used
    out.extend(piece for _, piece in pieces[pos:])
    return "".join(out)


def _matches(pieces, word_at, w, old: List[str]) -> bool:
    if w + len(old) > len(word_at):
        return False
    for k, expected in enumerate(old):
        actual = pieces[word_at[w + k]][1]
        literal = expected[:1] in "'\""
        if (actual if literal else actual.upper()) != (expected if literal else expected.upper()):
            return False
        if k > 0:
            # only separators between the matched words (no period or comma)
            between = pieces[word_at[w + k - 1] + 1:word_at[w + k]]
            if any(piece.strip() for _, piece in between):
                return False
    return True


# -- the copybook

_PROJECT_COPYBOOKS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), COPYBOOK_FOLDER)


def find_copybook(name: str) -> Optional[str]:
    """The copybook's path: name, name.CPY, copybooks/name.CPY or
    copybooks/name, the first that exists, looked for from the current
    directory, then in the project's own copybooks/ folder (so that the
    translator finds them when run from src/, as unittest/test_all.sh does)."""
    for folder in (COPYBOOK_FOLDER, _PROJECT_COPYBOOKS):
        for path in (name, name + COPYBOOK_EXT, folder + name + COPYBOOK_EXT, folder + name):
            if exists(path):
                return path
    return None


def copybook_text(path: str) -> str:
    """The copybook's columns 7-72, without comment lines."""
    with open(path, encoding="utf-8", errors="replace") as f:
        raw = f.read().splitlines()
    lines = []
    for line in raw:
        indicator = line[6:7]
        if indicator in ("*", "/"):
            continue
        lines.append(line[7:72])
    return "\n".join(lines)


def expand_copy(statement: CopyStatement) -> Optional[List[str]]:
    """[path, lines]: the copybook's lines with REPLACING applied, each
    written as '       <text>' (blank lines dropped); None if the copybook is
    not found."""
    path = find_copybook(statement.name)
    if path is None:
        return None
    text = apply_replacements(copybook_text(path), statement.replacements)
    return [path, ["       " + line.strip() for line in text.split("\n") if line.strip()]]
