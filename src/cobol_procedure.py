"""
PROCEDURE DIVISION: source -> statement tree -> Python.

The whole PROCEDURE DIVISION is read into tokens (each with its source line
number), parsed into a tree of paragraphs and statements, and then emitted.

Parsing follows COBOL's scope rules: IF, EVALUATE, inline PERFORM and SEARCH
contain statements, and end at their END-xxx keyword or at the period that
ends the sentence (a period closes every scope still open).

Emitting is, for now, a bridge to the original verb code (cobol_verb_process):
the tree is walked and each statement is handed to process_verb as the token
list the original line-by-line reader produced, block ends included. Where the
source closed a scope with a period, an END-xxx is supplied, so process_verb
always sees balanced blocks. Statements move from this bridge to their own
emitters one at a time.
"""
from dataclasses import dataclass, field
from typing import List, Optional

from cobol_lexicon import (
    COBOL_COMMENT, COBOL_RETURN_KEYWORD, COBOL_VERB_ELSE, COBOL_VERB_EVALUATE,
    COBOL_VERB_EVALUATE_END, COBOL_VERB_EXEC_END, COBOL_VERB_IF, COBOL_VERB_IF_END,
    COBOL_VERB_LIST, COBOL_VERB_PERFORM, COBOL_VERB_PERFORM_END, COBOL_VERB_READ,
    COBOL_VERB_READ_END, COBOL_VERB_SEARCH, COBOL_VERB_WHEN, EMPTY_STRING,
    END_RETURN_KEYWORD, EXEC_KEYWORD, NEWLINE, NOT_KEYWORD, PERIOD,
    PYTHON_TO_COBOL_VERBS, SELF_REFERENCE, SPACE,
)
from string_util import parse_line_tokens

END_SEARCH = "END-SEARCH"
AT_KEYWORD = "AT"
END_KEYWORD = "END"
NEXT_KEYWORD = "NEXT"
SENTENCE_KEYWORD = "SENTENCE"

# Words that end the statement before them without starting one.
SCOPE_WORDS = {
    COBOL_VERB_ELSE, COBOL_VERB_WHEN, COBOL_VERB_IF_END, COBOL_VERB_EVALUATE_END,
    COBOL_VERB_PERFORM_END, COBOL_VERB_READ_END, END_SEARCH, COBOL_VERB_EXEC_END,
    END_RETURN_KEYWORD,
}


@dataclass(frozen=True)
class Token:
    text: str
    line: str
    """Source line number (as prep_source numbered it)."""


@dataclass
class Statement:
    """A statement the verb code translates as a whole (MOVE, DISPLAY, ...)."""
    tokens: List[Token]


@dataclass
class Paragraph:
    """A paragraph header: NAME ."""
    tokens: List[Token]


@dataclass
class IfStatement:
    condition: List[Token]
    """IF and its condition."""
    then: list = field(default_factory=list)
    else_token: Optional[Token] = None
    otherwise: list = field(default_factory=list)
    end: List[Token] = field(default_factory=list)
    """END-IF (and a period right after it); empty when a period closed the IF."""


@dataclass
class WhenClause:
    tokens: List[Token]
    """WHEN and its condition (WHEN OTHER included)."""
    body: list = field(default_factory=list)


@dataclass
class EvaluateStatement:
    head: List[Token]
    whens: List[WhenClause] = field(default_factory=list)
    end: List[Token] = field(default_factory=list)


@dataclass
class InlinePerform:
    """PERFORM [UNTIL ... | VARYING ... | n TIMES] statements END-PERFORM."""
    head: List[Token]
    body: list = field(default_factory=list)
    end: List[Token] = field(default_factory=list)


@dataclass
class AtEndStatement:
    """READ or RETURN with AT END / NOT AT END phrases."""
    head: List[Token]
    at_end: list = field(default_factory=list)
    not_at_end: list = field(default_factory=list)
    end: List[Token] = field(default_factory=list)


@dataclass
class SearchStatement:
    head: List[Token]
    """SEARCH [ALL] table [VARYING index]."""
    at_end: list = field(default_factory=list)
    whens: List[WhenClause] = field(default_factory=list)
    end: List[Token] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Reading the source

def tokenize_procedure_lines(source_lines) -> List[Token]:
    """Tokens of the PROCEDURE DIVISION body (the lines after its header)."""
    tokens = []
    for source_line in source_lines:
        # A comment has * in the indicator column (7); a line like "     * 2" is
        # code.
        if source_line.text[6:7] == COBOL_COMMENT:
            continue
        text = source_line.text[6:].replace(NEWLINE, EMPTY_STRING).rstrip()
        if text.strip() == EMPTY_STRING:
            continue
        # The tokenizer's results depend on leading spaces (literals and
        # parentheses). The original reader stripped a statement's first line
        # and kept them on its continuation lines; so does this.
        first_word = text.split()[0].rstrip(PERIOD)
        if first_word in COBOL_VERB_LIST or first_word in SCOPE_WORDS or first_word == COBOL_RETURN_KEYWORD \
                or first_word in PYTHON_TO_COBOL_VERBS or text.strip().endswith(PERIOD) and len(text.split()) == 1:
            text = text.strip()
        number = source_line.number if source_line.number is not None else "0"
        for t in parse_line_tokens(text, SPACE, EMPTY_STRING, True):
            tokens.append(Token(t, number))
    return tokens


# ---------------------------------------------------------------------------
# Parsing

class ProcedureParser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    # -- token access
    def peek(self, offset=0) -> Optional[str]:
        i = self.pos + offset
        return self.tokens[i].text if i < len(self.tokens) else None

    def take(self) -> Token:
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def at_end(self) -> bool:
        return self.pos >= len(self.tokens)

    def starts_statement(self, offset=0) -> bool:
        word = self.peek(offset)
        if word is None or word in SCOPE_WORDS:
            return False
        if word == NEXT_KEYWORD:
            return self.peek(offset + 1) == SENTENCE_KEYWORD
        return word in COBOL_VERB_LIST or word == COBOL_RETURN_KEYWORD or word in PYTHON_TO_COBOL_VERBS

    def ends_statement(self) -> bool:
        word = self.peek()
        return (word is None or word == PERIOD or word in SCOPE_WORDS or self.starts_statement()
                or self.at_end_phrase(0) or (word == NOT_KEYWORD and self.at_end_phrase(1)))

    def take_period(self, into: List[Token]) -> None:
        """A period right after a statement goes with it, as the old reader had it.
        It is left in place too: it still has to close the open scopes."""
        if self.peek() == PERIOD:
            into.append(self.tokens[self.pos])

    # -- procedure division
    def parse(self) -> list:
        items = []
        while not self.at_end():
            if self.peek() == PERIOD:
                self.take()
            elif self.is_paragraph_header():
                items.append(Paragraph([self.take(), self.take()]))
            else:
                items.extend(self.statements(set()))
                if not self.at_end() and self.peek() != PERIOD:
                    # a scope word with nothing open (END-IF without IF, ...):
                    # handed on as it is
                    items.append(Statement([self.take()]))
        return items

    def is_paragraph_header(self) -> bool:
        return (self.peek(1) == PERIOD
                and not self.starts_statement()
                and self.peek() not in SCOPE_WORDS
                and (self.pos == 0 or self.tokens[self.pos - 1].text == PERIOD))

    def statements(self, stop_words, imperative_only=False) -> list:
        """Statements up to a word in stop_words or a period (neither is taken).
        imperative_only: an AT END phrase holds only imperative statements, so a
        conditional statement (IF, EVALUATE) ends it."""
        result = []
        while not self.at_end():
            word = self.peek()
            if word == PERIOD or word in stop_words:
                break
            if imperative_only and word in (COBOL_VERB_IF, COBOL_VERB_EVALUATE):
                break
            if word in SCOPE_WORDS:
                break
            result.append(self.statement())
        return result

    def statement(self):
        word = self.peek()
        if word == COBOL_VERB_IF:
            return self.if_statement()
        if word == COBOL_VERB_EVALUATE:
            return self.evaluate_statement()
        if word == COBOL_VERB_PERFORM and self.is_inline_perform():
            return self.inline_perform()
        if word == COBOL_VERB_SEARCH:
            return self.search_statement()
        if word == COBOL_VERB_READ or word == COBOL_RETURN_KEYWORD:
            return self.at_end_statement()
        if word == EXEC_KEYWORD:
            return self.exec_statement()
        return self.simple_statement()

    def simple_statement(self) -> Statement:
        tokens = [self.take()]
        while not self.ends_statement():
            tokens.append(self.take())
        self.take_period(tokens)
        return Statement(tokens)

    def exec_statement(self) -> Statement:
        """EXEC ... END-EXEC is one statement, whatever words are inside."""
        tokens = [self.take()]
        while not self.at_end() and self.peek() != PERIOD:
            token = self.take()
            tokens.append(token)
            if token.text == COBOL_VERB_EXEC_END:
                break
        self.take_period(tokens)
        return Statement(tokens)

    def condition(self, tokens: List[Token]) -> List[Token]:
        """The words of a condition: up to the first statement or scope word."""
        while not self.at_end() and not self.ends_statement():
            tokens.append(self.take())
        return tokens

    def end_of_scope(self, end_word: str) -> List[Token]:
        if self.peek() != end_word:
            return []
        end = [self.take()]
        self.take_period(end)
        return end

    def if_statement(self) -> IfStatement:
        node = IfStatement(self.condition([self.take()]))
        node.then = self.statements({COBOL_VERB_ELSE, COBOL_VERB_IF_END})
        if self.peek() == COBOL_VERB_ELSE:
            node.else_token = self.take()
            node.otherwise = self.statements({COBOL_VERB_IF_END})
        node.end = self.end_of_scope(COBOL_VERB_IF_END)
        return node

    def evaluate_statement(self) -> EvaluateStatement:
        node = EvaluateStatement(self.condition([self.take()]))
        while self.peek() == COBOL_VERB_WHEN:
            when = WhenClause(self.condition([self.take()]))
            when.body = self.statements({COBOL_VERB_WHEN, COBOL_VERB_EVALUATE_END})
            node.whens.append(when)
        node.end = self.end_of_scope(COBOL_VERB_EVALUATE_END)
        return node

    def is_inline_perform(self) -> bool:
        """PERFORM followed by a paragraph name is out of line; PERFORM UNTIL,
        VARYING, WITH TEST and n TIMES followed by statements are inline."""
        second = self.peek(1)
        if second in ("UNTIL", "VARYING", "WITH", "TEST", "FOREVER"):
            return True
        return self.peek(2) == "TIMES" and self.starts_statement(3)

    def inline_perform(self) -> InlinePerform:
        node = InlinePerform(self.condition([self.take()]))
        node.body = self.statements({COBOL_VERB_PERFORM_END})
        node.end = self.end_of_scope(COBOL_VERB_PERFORM_END)
        return node

    def at_end_statement(self) -> AtEndStatement:
        end_word = COBOL_VERB_READ_END if self.peek() == COBOL_VERB_READ else END_RETURN_KEYWORD
        node = AtEndStatement([self.take()])
        while not self.ends_statement() and not self.at_end_phrase(0):
            node.head.append(self.take())
        while True:
            if self.at_end_phrase(0):
                self.take_phrase(node.head, self.at_end_phrase(0))
                node.at_end = self.statements({NOT_KEYWORD, end_word}, imperative_only=True)
            elif self.peek() == NOT_KEYWORD and self.at_end_phrase(1):
                self.take_phrase([], 1 + self.at_end_phrase(1))
                node.not_at_end = self.statements({end_word}, imperative_only=True)
            else:
                break
        node.end = self.end_of_scope(end_word)
        if not node.end and not node.at_end and not node.not_at_end:
            self.take_period(node.head)
        return node

    def at_end_phrase(self, offset: int) -> int:
        """How many words the AT END phrase starting at offset has: 2 for AT END,
        1 for END (AT is optional), 0 when there is none."""
        if self.peek(offset) == AT_KEYWORD and self.peek(offset + 1) == END_KEYWORD:
            return 2
        return 1 if self.peek(offset) == END_KEYWORD else 0

    def take_phrase(self, into: List[Token], count: int) -> None:
        for _ in range(count):
            into.append(self.take())

    def search_statement(self) -> SearchStatement:
        node = SearchStatement([self.take()])
        while not self.ends_statement() and not self.at_end_phrase(0):
            node.head.append(self.take())
        if self.at_end_phrase(0):
            self.take_phrase(node.head, self.at_end_phrase(0))
            node.at_end = self.statements({COBOL_VERB_WHEN}, imperative_only=True)
        while self.peek() == COBOL_VERB_WHEN:
            when = WhenClause(self.condition([self.take()]))
            when.body = self.statements({COBOL_VERB_WHEN, END_SEARCH})
            node.whens.append(when)
        node.end = self.end_of_scope(END_SEARCH)
        return node


def parse_procedure(tokens: List[Token]) -> list:
    return ProcedureParser(tokens).parse()


# ---------------------------------------------------------------------------
# Emitting (bridge to the original verb code)

def flatten(statements) -> List[Token]:
    """The tokens of simple statements, one after another (how the original
    reader handed AT END phrases to the verb code)."""
    tokens = []
    for s in statements:
        if isinstance(s, Statement):
            tokens.extend(t for t in s.tokens if t.text != PERIOD)
        else:
            raise NotImplementedError("only simple statements in an AT END phrase: " + str(s))
    return tokens


class BridgeEmitter:
    def __init__(self, name, context, writer):
        from cobol_verb_process import process_verb
        self.process_verb = process_verb
        self.name = name
        self.context = context
        self.writer = writer
        self.current_line = context.lexical_info

    def call(self, tokens: List[Token], level: int, from_source=True) -> int:
        """Hand one statement to the original verb code. from_source=False for the
        END-xxx supplied where a period closed a scope (no line of its own)."""
        texts = [t.text for t in tokens]
        if from_source:
            self.current_line.current_line_number = tokens[0].line
            if texts[0] != COBOL_VERB_WHEN and not self.current_line.is_evaluating:
                self.writer.write(self.writer.indent(level) + SELF_REFERENCE + "debug_line = '" + tokens[0].line + "'" + NEWLINE)
        return self.process_verb(texts, self.name, True, level, self.context.args, self.current_line, [], self.writer, self.context)

    def close(self, end: List[Token], end_word: str, level: int) -> int:
        if end:
            return self.call(end, level)
        return self.call([Token(end_word, EMPTY_STRING)], level, from_source=False)

    def emit_all(self, nodes, level: int) -> int:
        for node in nodes:
            level = self.emit(node, level)
        return level

    def emit(self, node, level: int) -> int:
        if isinstance(node, (Statement, Paragraph)):
            return self.call(node.tokens, level)
        if isinstance(node, IfStatement):
            level = self.call(node.condition, level)
            level = self.emit_all(node.then, level)
            if node.else_token is not None:
                level = self.call([node.else_token], level)
                level = self.emit_all(node.otherwise, level)
            return self.close(node.end, COBOL_VERB_IF_END, level)
        if isinstance(node, EvaluateStatement):
            level = self.call(node.head, level)
            for when in node.whens:
                level = self.call(when.tokens, level)
                level = self.emit_all(when.body, level)
            return self.close(node.end, COBOL_VERB_EVALUATE_END, level)
        if isinstance(node, InlinePerform):
            body = node.body
            head = node.head
            if body and isinstance(body[0], AtEndStatement) and body[0].head[0].text == COBOL_RETURN_KEYWORD:
                # PERFORM UNTIL ... RETURN file AT END ...: the verb code builds the
                # loop and the AT END branch from one token list; NOT AT END
                # statements follow as the loop body
                ret = body[0]
                head = head + ret.head + flatten(ret.at_end)
                body = ret.not_at_end + body[1:]
            level = self.call(head, level)
            level = self.emit_all(body, level)
            return self.close(node.end, COBOL_VERB_PERFORM_END, level)
        if isinstance(node, AtEndStatement):
            # the verb code handles the AT END phrase itself; NOT AT END
            # statements are translated after it (unconditionally, as before)
            level = self.call(node.head + flatten(node.at_end), level)
            level = self.emit_all(node.not_at_end, level)
            if node.end:
                level = self.call(node.end, level)
            return level
        if isinstance(node, SearchStatement):
            if not node.whens:
                return self.call(node.head + flatten(node.at_end), level)
            first = node.whens[0]
            level = self.call(node.head + flatten(node.at_end) + first.tokens, level)
            level = self.emit_all(first.body, level)
            for when in node.whens[1:]:
                level = self.call(when.tokens, level)
                level = self.emit_all(when.body, level)
            return self.close(node.end, END_SEARCH, level)
        raise TypeError("unknown procedure node " + type(node).__name__)


def translate_procedure_division(source_lines, name, context, writer) -> int:
    """Translate the PROCEDURE DIVISION body; returns the level reached."""
    tokens = tokenize_procedure_lines(source_lines)
    nodes = parse_procedure(tokens)
    current_line = context.lexical_info
    level = BridgeEmitter(name, context, writer).emit_all(nodes, current_line.level)
    if tokens:
        current_line.current_line_number = tokens[-1].line
    return level
