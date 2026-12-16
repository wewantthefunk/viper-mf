"""
PROCEDURE DIVISION: source -> statement tree -> Python.

The whole PROCEDURE DIVISION is read into tokens (each with its source line
number), parsed into a tree of paragraphs and statements, and then emitted.

Parsing follows COBOL's scope rules: IF, EVALUATE, inline PERFORM and SEARCH
contain statements, and end at their END-xxx keyword or at the period that
ends the sentence (a period closes every scope still open).

Control flow follows COBOL: each paragraph is a method, and the generated
_run_paragraphs(first, last) runs paragraphs in source order from `first`,
falling through from one to the next, until the end of `last` (None: the end
of the program). A paragraph method returns the paragraph a GO TO names, or
None. PERFORM A THRU B is _run_paragraphs('_A', '_B'). Statements before the
first paragraph stay in _procedure_division, which then falls into the first
paragraph.

IF and EVALUATE are emitted here as if / elif / else (conditions are
translated by the original IF code). A sentence containing NEXT SENTENCE is
wrapped in try / except NextSentence.

PERFORM (every form, VARYING ... AFTER included), GO TO, EXIT, READ, RETURN
and SEARCH are emitted here too, as is every other leaf statement: MOVE, SET,
INITIALIZE, DISPLAY, CONTINUE, OPEN, CLOSE, WRITE, CALL, INSPECT, STRING,
SORT, ACCEPT, GOBACK, STOP RUN, RELEASE and EXEC CICS. A CICS command this
translator does not know stays a comment, as before.
"""
from dataclasses import dataclass, field
from typing import List, Optional

from cobol_lexicon import (
    ADDRESS_KEYWORD, ADDRESS_OF_PREFIX, ASSEMBLER_FAKE_VERB_GET_DD, CICS_KEYWORD,
    COBOL_COMMENT, COBOL_END_BLOCK_VERBS, COBOL_RETURN_KEYWORD, COBOL_VERB_ACCEPT,
    COBOL_VERB_CALL, COBOL_VERB_CLOSE, COBOL_VERB_CONTINUE, COBOL_VERB_DISPLAY,
    COBOL_VERB_ELSE, COBOL_VERB_EVALUATE, COBOL_VERB_EVALUATE_END, COBOL_VERB_EXEC_END,
    COBOL_VERB_GOBACK, COBOL_VERB_IF, COBOL_VERB_IF_END, COBOL_VERB_INITIALIZE,
    COBOL_VERB_INSPECT, COBOL_VERB_LIST, COBOL_VERB_MOVE, COBOL_VERB_OPEN,
    COBOL_VERB_PERFORM, COBOL_VERB_PERFORM_END, COBOL_VERB_READ, COBOL_VERB_READ_END,
    COBOL_VERB_RELEASE, COBOL_VERB_SEARCH, COBOL_VERB_SET, COBOL_VERB_SORT,
    COBOL_VERB_STOP, COBOL_VERB_STRING, COBOL_VERB_WHEN, COBOL_VERB_WRITE,
    COBOL_VERB_COMPUTE, EMPTY_STRING, END_RETURN_KEYWORD, EXEC_KEYWORD, HANDLE_KEYWORD,
    INIT_VALUE, NEWLINE, NOT_KEYWORD, PERIOD, PYTHON_TO_COBOL_VERBS, RUN_KEYWORD,
    SELF_REFERENCE, SPACE, BASE_LEVEL, MEMORY, VARIABLES_LIST_NAME, THRU_KEYWORD,
    THROUGH_KEYWORD, TO_KEYWORD, UNDERSCORE, DASH,
)
from codegen import CodeWriter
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
    END_RETURN_KEYWORD, "END-COMPUTE", "END-ADD", "END-SUBTRACT", "END-MULTIPLY",
    "END-DIVIDE",
}

ARITHMETIC_VERBS = ("COMPUTE", "ADD", "SUBTRACT", "MULTIPLY", "DIVIDE")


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
class Sentence:
    """A sentence (statements up to a period) that contains NEXT SENTENCE."""
    statements: list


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
class ArithmeticStatement:
    """COMPUTE, ADD, SUBTRACT, MULTIPLY or DIVIDE, with its ON SIZE ERROR /
    NOT ON SIZE ERROR phrases."""
    head: List[Token]
    on_size_error: list = field(default_factory=list)
    not_on_size_error: list = field(default_factory=list)
    end: List[Token] = field(default_factory=list)
    size_error_phrase: bool = False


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
    """Tokens of the PROCEDURE DIVISION body (the lines after its header), by
    cobol_lexer. EXEC ... END-EXEC blocks keep the original tokenizer's words:
    the CICS translation reads its options (INTO(X), LENGTH(LENGTH OF X)) in
    that form."""
    from cobol_lexer import lex_lines
    tokens = []
    pending = []
    in_exec = False

    def flush():
        for word, number in lex_lines(pending):
            tokens.append(Token(word, number))
        pending.clear()

    for source_line in source_lines:
        # A comment has * in the indicator column (7); a line like "     * 2" is
        # code.
        if source_line.text[6:7] == COBOL_COMMENT:
            continue
        text = source_line.text[6:].replace(NEWLINE, EMPTY_STRING).rstrip()
        if text.strip() == EMPTY_STRING:
            continue
        number = source_line.number if source_line.number is not None else "0"
        if not in_exec and text.split()[0] == EXEC_KEYWORD:
            in_exec = True
        if in_exec:
            flush()
            for t in parse_line_tokens(text.strip(), SPACE, EMPTY_STRING, True):
                tokens.append(Token(t, number))
            if COBOL_VERB_EXEC_END in text:
                in_exec = False
            continue
        pending.append((text[1:] if text[:1] == SPACE else text, number))
    flush()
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
                or self.at_end_phrase(0) or (word == NOT_KEYWORD and self.at_end_phrase(1))
                or self.size_error_phrase(0) or (word == NOT_KEYWORD and self.size_error_phrase(1)))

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
                sentence = self.statements(set())
                if contains_next_sentence(sentence):
                    items.append(Sentence(sentence))
                else:
                    items.extend(sentence)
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
        if word in ARITHMETIC_VERBS:
            return self.arithmetic_statement()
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

    def arithmetic_statement(self) -> ArithmeticStatement:
        end_word = "END-" + self.peek()
        node = ArithmeticStatement([self.take()])
        while not self.ends_statement():
            node.head.append(self.take())
        while True:
            if self.size_error_phrase(0):
                node.size_error_phrase = True
                self.take_phrase([], self.size_error_phrase(0))
                node.on_size_error = self.statements({NOT_KEYWORD, end_word}, imperative_only=True)
            elif self.peek() == NOT_KEYWORD and self.size_error_phrase(1):
                node.size_error_phrase = True
                self.take_phrase([], 1 + self.size_error_phrase(1))
                node.not_on_size_error = self.statements({end_word}, imperative_only=True)
            else:
                break
        node.end = self.end_of_scope(end_word)
        if not node.end and not node.size_error_phrase:
            self.take_period(node.head)
        return node

    def size_error_phrase(self, offset: int) -> int:
        """How many words the SIZE ERROR phrase starting at offset has: 3 for
        ON SIZE ERROR, 2 for SIZE ERROR, 0 when there is none."""
        if self.peek(offset) == "ON" and self.peek(offset + 1) == "SIZE" and self.peek(offset + 2) == "ERROR":
            return 3
        return 2 if self.peek(offset) == "SIZE" and self.peek(offset + 1) == "ERROR" else 0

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


def is_next_sentence(node) -> bool:
    return isinstance(node, Statement) and [t.text for t in node.tokens[:2]] == [NEXT_KEYWORD, SENTENCE_KEYWORD]


def contains_next_sentence(nodes) -> bool:
    for node in nodes:
        if is_next_sentence(node):
            return True
        for children in child_blocks(node):
            if contains_next_sentence(children):
                return True
    return False


def child_blocks(node) -> list:
    """The statement lists inside a node."""
    if isinstance(node, IfStatement):
        return [node.then, node.otherwise]
    if isinstance(node, (EvaluateStatement, SearchStatement)):
        blocks = [w.body for w in node.whens]
        return blocks + [node.at_end] if isinstance(node, SearchStatement) else blocks
    if isinstance(node, InlinePerform):
        return [node.body]
    if isinstance(node, AtEndStatement):
        return [node.at_end, node.not_at_end]
    if isinstance(node, ArithmeticStatement):
        return [node.on_size_error, node.not_on_size_error]
    if isinstance(node, Sentence):
        return [node.statements]
    return []


def parse_procedure(tokens: List[Token]) -> list:
    return ProcedureParser(tokens).parse()


# ---------------------------------------------------------------------------
# Emitting

def paragraph_method(paragraph_name: str) -> str:
    """The Python method for a paragraph: 1000-MAIN -> _1000_MAIN."""
    return UNDERSCORE + paragraph_name.replace(PERIOD, EMPTY_STRING).replace(DASH, UNDERSCORE)


def perform_call(first: str, last: str) -> str:
    """Python that performs paragraphs first through last."""
    return SELF_REFERENCE + "_run_paragraphs('" + paragraph_method(first) + "', '" + paragraph_method(last) + "')"


def arithmetic_targets(words: List[str]):
    """The receiving items of an arithmetic statement (its words, without the
    SIZE ERROR phrases): [(item, rounded, expression words)], and DIVIDE's
    REMAINDER as (item, expression words), or None.

    COMPUTE x [ROUNDED]... = e           x = e
    ADD a b TO x [ROUNDED]...            x = x + (a + b)
    ADD a b [TO c] GIVING x...           x = a + b [+ c]
    SUBTRACT a b FROM x...               x = x - (a + b)
    SUBTRACT a FROM b GIVING x...        x = b - a
    MULTIPLY a BY x...                   x = a * x
    MULTIPLY a BY b GIVING x...          x = a * b
    DIVIDE a INTO x...                   x = x / a
    DIVIDE a INTO b GIVING x...          x = b / a
    DIVIDE a BY b GIVING x...            x = a / b
    ... REMAINDER r                      r = dividend - (dividend / divisor) * divisor,
                                         the quotient truncated as x holds it
    """
    verb = words[0]
    if "CORRESPONDING" in words or "CORR" in words:
        raise NotImplementedError(verb + " CORRESPONDING is not supported: " + " ".join(words))

    def receiving(items):
        result = []
        for item in items:
            if item == "ROUNDED":
                result[-1][1] = True
            elif item not in ("MODE", "IS", "NEAREST-AWAY-FROM-ZERO", "TRUNCATION"):
                result.append([item, False])
        return result

    def operands(items):
        """Operand words, LENGTH OF x kept together, joined with +."""
        groups = []
        i = 0
        while i < len(items):
            if items[i] == "LENGTH" and i + 1 < len(items) and items[i + 1] == "OF":
                groups.append(items[i:i + 3])
                i += 3
            else:
                groups.append([items[i]])
                i += 1
        joined = []
        for group in groups:
            joined += (["+"] if joined else []) + group
        return joined, len(groups)

    def group(expression, count):
        return ["("] + expression + [")"] if count > 1 else expression

    if verb == "COMPUTE":
        equals = words.index("=") if "=" in words else words.index("EQUAL")
        return [(t, r, words[equals + 1:]) for t, r in receiving(words[1:equals])], None

    remainder = remainder_item = None
    if "REMAINDER" in words:
        at = words.index("REMAINDER")
        remainder_item, words = words[at + 1], words[:at]
    giving = []
    if "GIVING" in words:
        at = words.index("GIVING")
        giving, words = receiving(words[at + 1:]), words[:at]
    keyword = {"ADD": "TO", "SUBTRACT": "FROM", "MULTIPLY": "BY", "DIVIDE": "INTO" if "INTO" in words else "BY"}[verb]
    if keyword in words:
        at = words.index(keyword)
        before, after = words[1:at], words[at + 1:]
    else:
        before, after = words[1:], []
    first, count = operands(before)

    targets = []
    if giving:
        second, second_count = operands([w for w in after if w != "ROUNDED"])
        if verb == "ADD":
            expression = first + (["+"] + second if second else [])
        elif verb == "SUBTRACT":
            expression = second + ["-"] + group(first, count)
        elif verb == "MULTIPLY":
            expression = first + ["*"] + second
        elif keyword == "INTO":
            expression = second + ["/"] + first
        else:
            expression = first + ["/"] + second
        targets = [(t, r, expression) for t, r in giving]
    else:
        for target, rounded in receiving(after):
            if verb == "ADD":
                expression = [target, "+"] + group(first, count)
            elif verb == "SUBTRACT":
                expression = [target, "-"] + group(first, count)
            elif verb == "MULTIPLY":
                expression = first + ["*", target]
            else:
                expression = [target, "/"] + first
            targets.append((target, rounded, expression))

    if remainder_item is not None:
        if keyword == "INTO":
            dividend, divisor = (operands([w for w in after if w != "ROUNDED"])[0] if giving else [targets[0][0]]), first
        else:
            dividend, divisor = first, operands([w for w in after if w != "ROUNDED"])[0]
        quotient = ["("] + dividend + ["/"] + divisor + [")"]
        remainder = (remainder_item, dividend + ["-"] + quotient + ["*"] + divisor, targets[0][0])
    return targets, remainder


class ProcedureEmitter:
    def __init__(self, name, context, writer):
        self.name = name
        self.context = context
        self.writer = writer
        self.current_line = context.lexical_info
        self.in_paragraph = False
        """False while translating the statements before the first paragraph."""
        self.search_count = 0

    # -- output helpers
    def write(self, level: int, text: str) -> None:
        self.writer.write(self.writer.indent(level) + text + NEWLINE)

    def flush_display(self, level: int) -> None:
        """End the line the last DISPLAY started (DISPLAY leaves it open until
        the next statement)."""
        if self.current_line.last_cmd_display:
            self.write(level, "Display_Variable(self.calling_module, " + SELF_REFERENCE + self.name + MEMORY + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'','literal',True,True)")
            self.current_line.last_cmd_display = False
            self.context.last_cmd_display = False

    def begin_statement(self, tokens: List[Token], level: int) -> None:
        """Record the statement's source line (for error reports) and end the
        line an earlier DISPLAY left open."""
        self.current_line.current_line_number = tokens[0].line
        self.write(level, SELF_REFERENCE + "debug_line = '" + tokens[0].line + "'")
        self.flush_display(level)

    def expressions(self):
        from cobol_expressions import ExpressionTranslator
        names = []
        places = {}
        if self.context.data_division is not None:
            names = self.context.data_division.condition_names()
            places = self.context.data_division.decimal_places()
        return ExpressionTranslator(self.name, names, self.context.class_definitions, places)

    def condition(self, tokens: List[Token]) -> str:
        """A COBOL condition as a Python expression."""
        return self.expressions().condition([t.text for t in tokens])

    def add_to(self, value: str, variable: str, level: int) -> None:
        """ADD value TO variable (a PERFORM VARYING step, a SEARCH VARYING item)."""
        targets, _ = arithmetic_targets(["ADD", value, "TO", variable])
        from cobol_verb_process import memory_area_for
        memory = memory_area_for(self.name, variable.split("(")[0])
        expression = self.expressions().arithmetic(targets[0][2], 0)
        self.write(level, memory + " = Set_Variable(" + memory + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + variable + "',str(" + expression + "),'" + variable + "')[1]")

    def arithmetic(self, node: ArithmeticStatement, level: int) -> int:
        """COMPUTE, ADD, SUBTRACT, MULTIPLY, DIVIDE: each receiving item set
        to its expression's value (arithmetic_targets). A plain statement is
        one Set_Variable per receiving item; ROUNDED or a SIZE ERROR phrase
        goes through Store_Computed, which rounds and checks the value fits.
        DIVIDE's REMAINDER is the dividend less the stored quotient times the
        divisor."""
        from cobol_verb_process import memory_area_for
        self.begin_statement(node.head, level)
        targets, remainder = arithmetic_targets([t.text for t in node.head if t.text != PERIOD])
        translator = self.expressions()
        variables = SELF_REFERENCE + VARIABLES_LIST_NAME
        plain = not node.size_error_phrase and not any(rounded for _, rounded, _ in targets)
        if remainder is not None:
            # from the dividend as it is before the quotient is stored
            _, expression, quotient = remainder
            value = translator.arithmetic(expression, translator.decimal_places.get(quotient.split("(")[0], 0))
            self.write(level, "remainder = " + value)
        for n, (target, rounded, expression) in enumerate(targets):
            places = translator.decimal_places.get(target.split("(")[0], 0) + (1 if rounded else 0)
            value = translator.arithmetic(expression, places)
            memory = memory_area_for(self.name, target.split("(")[0])
            if plain:
                self.write(level, memory + " = Set_Variable(" + memory + "," + variables + ",'" + target + "',str(" + value + "),'" + target + "')[1]")
                continue
            if n == 0:
                self.write(level, "computed = Computed(lambda: " + value + ")")
            else:
                self.write(level, "computed.evaluate(lambda: " + value + ")")
            self.write(level, memory + " = Store_Computed(" + memory + "," + variables + ",'" + target + "',computed," + str(rounded) + "," + str(node.size_error_phrase) + ")[1]")
        if remainder is not None:
            target = remainder[0]
            memory = memory_area_for(self.name, target.split("(")[0])
            self.write(level, memory + " = Set_Variable(" + memory + "," + variables + ",'" + target + "',str(remainder),'" + target + "')[1]")
        if node.on_size_error:
            self.write(level, "if computed.size_error:")
            self.block(node.on_size_error, level + 1)
            if node.not_on_size_error:
                self.write(level, "else:")
                self.block(node.not_on_size_error, level + 1)
        elif node.not_on_size_error:
            self.write(level, "if not computed.size_error:")
            self.block(node.not_on_size_error, level + 1)
        return level

    def operand(self, word: str) -> str:
        """A number or a variable's value."""
        from cobol_verb_process import memory_area_for
        if word.lstrip("+-").isdigit():
            return word.lstrip("+")
        return "Get_Variable_Value(" + memory_area_for(self.name, word) + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + word + "','" + word + "')"

    def text_items(self):
        if self.context.data_division is None:
            return frozenset()
        return self.context.data_division.text_items()

    def move_statement(self, node: Statement, level: int) -> int:
        """MOVE source TO target... A move onto an alphanumeric item copies the
        source's stored characters (PIC 99 holding 1 moves as 01)."""
        from cobol_verb_process import process_move_verb
        self.begin_statement(node.tokens, level)
        process_move_verb([t.text for t in node.tokens], self.name, True, level, self.writer, self.text_items())
        return level

    def set_statement(self, node: Statement, level: int) -> int:
        """SET targets TO source, including SET ADDRESS OF."""
        from cobol_verb_process import process_move_verb
        self.begin_statement(node.tokens, level)
        tokens = [t.text for t in node.tokens]
        to = tokens.index(TO_KEYWORD)
        offset = 1
        start = 1
        prefix = EMPTY_STRING
        prefix2 = EMPTY_STRING
        if ADDRESS_KEYWORD in tokens:
            prefix = ADDRESS_OF_PREFIX
            address_at = tokens.index(ADDRESS_KEYWORD) + 2
            if address_at > to:
                offset = address_at - to
            else:
                prefix = EMPTY_STRING
                prefix2 = ADDRESS_OF_PREFIX
                start = 3
        for index in range(start, to):
            source = prefix + tokens[to + offset]
            target = prefix2 + tokens[index]
            process_move_verb([COBOL_VERB_MOVE, source, TO_KEYWORD, target], self.name, True, level, self.writer)
        return level

    def initialize_statement(self, node: Statement, level: int) -> int:
        from cobol_verb_process import process_move_verb
        self.begin_statement(node.tokens, level)
        target = node.tokens[1].text
        process_move_verb([COBOL_VERB_MOVE, INIT_VALUE, TO_KEYWORD, target], self.name, True, level, self.writer)
        return level

    def display_statement(self, node: Statement, level: int) -> int:
        """DISPLAY leaves the output line open; the next statement closes it."""
        from cobol_verb_process import process_display_verb
        self.begin_statement(node.tokens, level)
        process_display_verb([t.text for t in node.tokens], self.name, level, self.writer)
        self.current_line.last_cmd_display = True
        self.context.last_cmd_display = True
        return level

    def continue_statement(self, node: Statement, level: int) -> int:
        self.begin_statement(node.tokens, level)
        self.write(level, "x = 0")
        return level

    def open_statement(self, node: Statement, level: int) -> int:
        from cobol_verb_process import process_open_verb
        self.begin_statement(node.tokens, level)
        process_open_verb(self.name, [t.text for t in node.tokens], level, self.writer)
        return level

    def close_statement(self, node: Statement, level: int) -> int:
        from cobol_verb_process import process_close_verb
        self.begin_statement(node.tokens, level)
        process_close_verb(self.name, [t.text for t in node.tokens], level, self.writer)
        return level

    def write_statement(self, node: Statement, level: int) -> int:
        from cobol_verb_process import process_write_verb
        self.begin_statement(node.tokens, level)
        process_write_verb(self.name, level, [t.text for t in node.tokens], self.writer)
        return level

    def token_texts(self, tokens: List[Token]) -> List[str]:
        return [t.text for t in tokens]

    def call_statement(self, node: Statement, level: int) -> int:
        """CALL. CALL 'P2C-TERMINATE' ends the run, the way STOP RUN does."""
        from cobol_lexicon import P2C_TERMINATE
        from cobol_verb_process import process_call_verb, process_exit_verbs
        self.begin_statement(node.tokens, level)
        tokens = self.token_texts(node.tokens)
        if P2C_TERMINATE in tokens[1]:
            tokens[0] = P2C_TERMINATE
            process_exit_verbs(level, self.name, tokens, self.current_line, self.context.args, False, self.writer)
            return level
        process_call_verb(tokens, self.name, True, level, self.context.args, self.current_line, self.writer)
        return level

    def exit_run(self, node: Statement, level: int) -> int:
        """GOBACK, or STOP RUN (recorded as one word for the exit helper)."""
        from cobol_verb_process import process_exit_verbs
        self.begin_statement(node.tokens, level)
        tokens = self.token_texts(node.tokens)
        if tokens[0] == COBOL_VERB_STOP and len(tokens) > 1 and tokens[1] == RUN_KEYWORD:
            tokens[0] = tokens[0] + SPACE + RUN_KEYWORD
        process_exit_verbs(level, self.name, tokens, self.current_line, self.context.args, False, self.writer)
        return level

    def inspect_statement(self, node: Statement, level: int) -> int:
        from cobol_verb_process import process_inspect_verb
        self.begin_statement(node.tokens, level)
        process_inspect_verb(self.token_texts(node.tokens), self.name, level, self.current_line, self.writer)
        return level

    def accept_statement(self, node: Statement, level: int) -> int:
        self.begin_statement(node.tokens, level)
        tokens = self.token_texts(node.tokens)
        accept_value = UNDERSCORE + UNDERSCORE + COBOL_VERB_ACCEPT + SPACE
        if len(tokens) > 3:
            accept_value = accept_value + tokens[3]
            if len(tokens) > 4:
                accept_value = accept_value + SPACE + tokens[4]
        memory = SELF_REFERENCE + self.name + MEMORY
        variables = SELF_REFERENCE + VARIABLES_LIST_NAME
        self.write(level, memory + " = Set_Variable(" + memory + "," + variables + ",'" + tokens[1] + "','" + accept_value + "','" + tokens[1] + "')[1]")
        return level

    def string_statement(self, node: Statement, level: int) -> int:
        from cobol_verb_process import process_string_verb
        self.begin_statement(node.tokens, level)
        process_string_verb(self.token_texts(node.tokens), level, self.name, self.current_line, self.writer)
        return level

    def sort_statement(self, node: Statement, level: int) -> int:
        from cobol_verb_process import process_sort_verb
        self.begin_statement(node.tokens, level)
        tokens = self.token_texts(node.tokens)
        process_sort_verb(tokens, level, self.name, self.current_line, self.context.args, self.writer, self.context)
        return level

    def release_statement(self, node: Statement, level: int) -> int:
        from cobol_verb_process import process_release_verb
        self.begin_statement(node.tokens, level)
        process_release_verb(self.token_texts(node.tokens), level, self.name, self.current_line, self.writer)
        return level

    def get_dd_statement(self, node: Statement, level: int) -> int:
        from cobol_verb_process import process_get_dd
        self.begin_statement(node.tokens, level)
        process_get_dd(self.token_texts(node.tokens), level, self.name, self.current_line, self.writer)
        return level

    def exec_statement_emit(self, node: Statement, level: int) -> int:
        """EXEC CICS. A command with no emitter is left as a comment, and the
        program is marked as CICS either way."""
        from cobol_lexicon import (
            CICS_VERB_ASKTIME, CICS_VERB_HANDLE_ABEND, CICS_VERB_LINK, CICS_VERB_READQ,
            CICS_VERB_RECEIVE, CICS_VERB_RETURN, CICS_VERB_SEND, CICS_VERB_WRITEQ,
            CICS_VERB_XCTL, CLASS_ERROR_FUNCTION_MEMBER, CLOSE_PARENS, COMMA, EIB_MEMORY,
            EQUALS, LABEL_KEYWORD, OPEN_PARENS,
        )
        from cobol_verb_process import (
            process_cics_link, process_cics_return, process_readq_verb, process_receive_map,
            process_send_map, process_writeq_verb,
        )
        from string_util import format
        self.begin_statement(node.tokens, level)
        tokens = self.token_texts(node.tokens)
        if not (tokens[0] == EXEC_KEYWORD and tokens[1] == CICS_KEYWORD):
            self.unknown_verb(tokens)
            return level
        self.current_line.is_cics = True
        verb = EXEC_KEYWORD + SPACE + CICS_KEYWORD + SPACE + tokens[2]
        if tokens[2] == HANDLE_KEYWORD:
            verb = verb + SPACE + tokens[3]
        if verb == CICS_VERB_ASKTIME:
            memory = SELF_REFERENCE + EIB_MEMORY
            variables = SELF_REFERENCE + VARIABLES_LIST_NAME
            self.write(level, memory + " = Set_Variable(" + memory + COMMA + variables + ",'EIBTIME',get_current_time(),'EIBTIME')[1]")
            self.write(level, memory + " = Set_Variable(" + memory + COMMA + variables + ",'EIBDATE',format_date_cyyddd(),'EIBDATE')[1]")
            if len(tokens) > 3 and tokens[3].startswith("ABSTIME"):
                abstime = tokens[3].split(OPEN_PARENS)[1].replace(CLOSE_PARENS, EMPTY_STRING)
                self.write(level, memory + " = Set_Variable(" + memory + COMMA + variables + ",'" + abstime + "',milliseconds_since_1900(),'" + abstime + "')[1]")
        elif verb == CICS_VERB_LINK or verb == CICS_VERB_XCTL:
            process_cics_link(tokens, self.name, True, level, self.context.args, self.current_line, self.writer)
            if verb == CICS_VERB_XCTL:
                self.write(level, "sys.exit(0)")
        elif verb == CICS_VERB_HANDLE_ABEND:
            for token in tokens:
                if token.startswith(LABEL_KEYWORD):
                    label = token.split(OPEN_PARENS)[1].replace(CLOSE_PARENS, EMPTY_STRING)
                    self.write(level, SELF_REFERENCE + CLASS_ERROR_FUNCTION_MEMBER + EQUALS + "lambda: " + SELF_REFERENCE + "_run_paragraphs('" + UNDERSCORE + format(label) + "', None)")
        elif verb == CICS_VERB_SEND:
            process_send_map(tokens, level, self.name, self.writer)
        elif verb == CICS_VERB_RECEIVE:
            process_receive_map(tokens, level, self.name, self.writer)
        elif verb == CICS_VERB_RETURN:
            process_cics_return(level, self.name, tokens, self.current_line, self.writer)
        elif verb == CICS_VERB_READQ:
            process_readq_verb(level, self.name, tokens, self.current_line, self.context.args, self.writer)
        elif verb == CICS_VERB_WRITEQ:
            process_writeq_verb(level, self.name, tokens, self.current_line, self.context.args, self.writer)
        else:
            self.unknown_verb(tokens)
        return level

    def unknown_statement(self, node: Statement, level: int) -> int:
        """A word this translator does not emit. An END-xxx with nothing open
        is skipped; anything else is left as a comment."""
        self.begin_statement(node.tokens, level)
        tokens = self.token_texts(node.tokens)
        if tokens[0] in COBOL_END_BLOCK_VERBS or tokens[0] == END_RETURN_KEYWORD:
            return level
        self.unknown_verb(tokens)
        return level

    def unknown_verb(self, tokens: List[str]) -> None:
        self.writer.write("# unknown verb " + str(tokens) + NEWLINE)
        self.current_line.unknown_cobol_verbs = self.current_line.unknown_cobol_verbs + 1

    def emit_all(self, nodes, level: int) -> int:
        for node in nodes:
            level = self.emit(node, level)
        return level

    # -- paragraphs
    def end_section(self, next_paragraph: Optional[str]) -> None:
        """Close the method being written: the statements before the first
        paragraph (which then fall into it), or a paragraph."""
        self.flush_display(BASE_LEVEL)
        self.write(BASE_LEVEL - 1, "except Exception as e:")
        self.write(BASE_LEVEL, SELF_REFERENCE + "_error_handler(e)")
        if not self.in_paragraph:
            self.write(BASE_LEVEL, "return")
            if next_paragraph is not None:
                self.write(BASE_LEVEL - 1, "return " + SELF_REFERENCE + "_run_paragraphs('" + next_paragraph + "', None)")
        self.writer.write(NEWLINE)
        self.current_line.needs_except_block = False

    def paragraph(self, node: Paragraph) -> int:
        method = paragraph_method(node.tokens[0].text)
        self.end_section(method)
        self.current_line.paragraph_list.append(method)
        self.current_line.last_known_paragraph = EMPTY_STRING
        self.write(BASE_LEVEL - 2, "def " + method + "(self):")
        self.write(BASE_LEVEL - 1, "try:")
        self.write(BASE_LEVEL, SELF_REFERENCE + "debug_line = '" + node.tokens[0].line + "'")
        self.in_paragraph = True
        return BASE_LEVEL

    def go_to(self, node: Statement, level: int) -> int:
        """GO TO p: a paragraph returns p to _run_paragraphs; before the first
        paragraph, the program goes on from p. GO TO p1 p2 ... DEPENDING ON x
        goes to the x-th paragraph (no jump if x is out of range)."""
        self.begin_statement(node.tokens, level)
        words = [t.text for t in node.tokens if t.text != PERIOD]
        words = words[2:] if len(words) > 1 and words[1] == "TO" else words[1:]
        depending = None
        if "DEPENDING" in words:
            i = words.index("DEPENDING")
            depending = words[i + 2] if i + 1 < len(words) and words[i + 1] == "ON" else words[i + 1]
            words = words[:i]
        targets = [paragraph_method(w) for w in words]

        def jump(target_expression):
            if self.in_paragraph:
                return "return " + target_expression
            return "return " + SELF_REFERENCE + "_run_paragraphs(" + target_expression + ", None)"

        if depending is None:
            self.write(level, jump("'" + targets[0] + "'"))
        else:
            self.write(level, "_go_to_index = int(" + self.operand(depending) + ")")
            self.write(level, "if 1 <= _go_to_index <= " + str(len(targets)) + ":")
            self.write(level + 1, jump(str(targets) + "[_go_to_index - 1]"))
        return level

    def exit_statement(self, node: Statement, level: int) -> bool:
        """EXIT does nothing; EXIT PARAGRAPH leaves the paragraph; EXIT PROGRAM
        is GOBACK. Returns False for other EXIT forms (old verb code)."""
        words = [t.text for t in node.tokens if t.text != PERIOD]
        if words == ["EXIT"]:
            self.begin_statement(node.tokens, level)
            self.write(level, "pass")
            return True
        if words == ["EXIT", "PARAGRAPH"] and self.in_paragraph:
            self.begin_statement(node.tokens, level)
            self.write(level, "return None")
            return True
        if words == ["EXIT", "PROGRAM"]:
            self.begin_statement(node.tokens, level)
            self.write(level, "raise GoBack()")
            return True
        return False

    # -- PERFORM
    def loop_head(self, words: List[str], tokens: List[Token], level: int) -> Optional[tuple]:
        """The Python loop for PERFORM's options (words after the paragraph
        names, or after PERFORM for an inline PERFORM): (head line, condition
        that ends the loop after each pass, or None). The head line is empty
        for a PERFORM without options."""
        if not words:
            return ("", None)
        if len(words) == 2 and words[1] == "TIMES":
            return ("for _ in range(int(" + self.operand(words[0]) + ")):", None)
        test_after = False
        i = 0
        if i < len(words) and words[i] == "WITH":
            i += 1
        if i + 1 < len(words) and words[i] == "TEST":
            test_after = words[i + 1] == "AFTER"
            i += 2
        if i < len(words) and words[i] == "UNTIL":
            offset = len(tokens) - len(words) + i + 1
            condition = self.condition([t for t in tokens[offset:] if t.text != PERIOD])
            if test_after:
                return ("while True:", condition)
            return ("while not (" + condition + "):", None)
        raise NotImplementedError("PERFORM " + " ".join(words))

    def write_loop_end(self, until_after: Optional[str], level: int) -> None:
        """WITH TEST AFTER: the UNTIL condition is checked after each pass."""
        if until_after is not None:
            self.write(level, "if " + until_after + ":")
            self.write(level + 1, "break")

    def out_of_line_perform(self, node: Statement, level: int) -> int:
        tokens = [t for t in node.tokens if t.text != PERIOD]
        words = [t.text for t in tokens]
        first = last = words[1]
        rest = 2
        if len(words) > 3 and words[2] in (THRU_KEYWORD, THROUGH_KEYWORD):
            last = words[3]
            rest = 4
        options = words[rest:]
        if options and options[0] == "VARYING":
            self.begin_statement(node.tokens, level)
            varying = tokens[rest:]
            self.varying_loop(varying, level, lambda inner: self.write(inner, perform_call(first, last)))
            return level
        head, until_after = self.loop_head(options, tokens, level)
        self.begin_statement(node.tokens, level)
        if head == "":
            self.write(level, perform_call(first, last))
            return level
        self.write(level, head)
        self.write(level + 1, perform_call(first, last))
        self.write_loop_end(until_after, level + 1)
        return level

    def varying_loop(self, varying: List[Token], level: int, body) -> None:
        """VARYING x FROM a BY b UNTIL c [AFTER y FROM ... UNTIL ...]...: for
        each VARYING / AFTER phrase, MOVE a TO x, then while not c: (inner
        phrases or body(level)), ADD b TO x."""
        from cobol_verb_process import process_move_verb
        phrases = [[]]
        for t in varying:
            if t.text == "AFTER" and phrases[-1]:
                phrases.append([t])
            else:
                phrases[-1].append(t)

        def loop(index: int, level: int) -> None:
            phrase = phrases[index]
            words = [t.text for t in phrase]
            variable = words[1]
            start = words[words.index("FROM") + 1]
            step = words[words.index("BY") + 1] if "BY" in words else "1"
            until = words.index("UNTIL")
            process_move_verb([COBOL_VERB_MOVE, start, "TO", variable], self.name, True, level, self.writer)
            self.write(level, "while not (" + self.condition(phrase[until + 1:]) + "):")
            if index + 1 < len(phrases):
                loop(index + 1, level + 1)
            else:
                body(level + 1)
            self.add_to(step, variable, level + 1)

        loop(0, level)

    def inline_perform(self, node: InlinePerform, level: int) -> int:
        words = [t.text for t in node.head]
        if len(words) > 1 and words[1] == "VARYING":
            self.begin_statement(node.head, level)
            self.varying_loop([t for t in node.head[1:] if t.text != PERIOD], level, lambda inner: self.perform_body(node, inner))
            return level
        head, until_after = self.loop_head(words[1:], node.head, level)
        if head == "":
            raise NotImplementedError("PERFORM " + " ".join(words[1:]))
        self.begin_statement(node.head, level)
        self.write(level, head)
        self.perform_body(node, level + 1)
        self.write_loop_end(until_after, level + 1)
        return level

    def perform_body(self, node: InlinePerform, level: int) -> None:
        self.emit_all(node.body, level)
        if node.end:
            self.current_line.current_line_number = node.end[0].line
            self.write(level, SELF_REFERENCE + "debug_line = '" + node.end[0].line + "'")
        elif not node.body:
            self.write(level, "pass")
        self.flush_display(level)

    # -- READ, RETURN, SEARCH
    def at_end_statement(self, node: AtEndStatement, level: int) -> int:
        """READ / RETURN: the record (or end of file), then the AT END or the
        NOT AT END statements."""
        self.begin_statement(node.head, level)
        words = [t.text for t in node.head if t.text not in (PERIOD, "AT", "END")]
        file_name = words[1]
        into = words[words.index("INTO") + 1] if "INTO" in words else EMPTY_STRING
        memory = SELF_REFERENCE + self.name + MEMORY
        if words[0] == COBOL_VERB_READ:
            self.write(level, "read_result = Read_File(" + memory + ",self._FILE_CONTROLVars," + SELF_REFERENCE + VARIABLES_LIST_NAME + ", '" + file_name + "','" + into + "','')")
        else:
            self.write(level, "read_result = Return_Sort_Record(" + memory + ",self._FILE_CONTROLVars," + SELF_REFERENCE + VARIABLES_LIST_NAME + ", '" + file_name + "','" + into + "')")
        self.write(level, memory + " = read_result[1]")
        if node.at_end or node.not_at_end:
            self.write(level, "if read_result[0] == True:")
            self.block(node.at_end, level + 1)
            if node.not_at_end:
                self.write(level, "else:")
                self.block(node.not_at_end, level + 1)
        return level

    def search_statement(self, node: SearchStatement, level: int) -> int:
        """SEARCH [ALL] table [VARYING x]: step the table's index (from its
        current value; from 1 for SEARCH ALL) until a WHEN condition holds, then
        run that WHEN's statements, or the AT END statements."""
        self.begin_statement(node.head, level)
        self.search_count += 1
        prefix = "_search" + str(self.search_count)
        words = [t.text for t in node.head if t.text not in (PERIOD, "AT", "END")]
        is_all = len(words) > 1 and words[1] == "ALL"
        table = words[2] if is_all else words[1]
        varying = words[words.index("VARYING") + 1] if "VARYING" in words else None
        memory = SELF_REFERENCE + self.name + MEMORY
        variables = SELF_REFERENCE + VARIABLES_LIST_NAME
        index = "Get_Variable_Value(" + memory + "," + variables + "," + prefix + "_table[0]," + prefix + "_table[0])"

        def set_index(level, value):
            self.write(level, memory + " = Set_Variable(" + memory + "," + variables + "," + prefix + "_table[0], " + value + "," + prefix + "_table[0])[1]")

        self.write(level, prefix + "_table = Search_Table_Info(" + variables + ", '" + table + "')")
        if is_all:
            self.write(level, "if " + prefix + "_table[1] > 0:")
            set_index(level + 1, "1")
        self.write(level, prefix + "_when = 0")
        self.write(level, "while " + prefix + "_when == 0 and " + prefix + "_table[1] > 0 and int(" + index + ") <= " + prefix + "_table[1]:")
        keyword = "if"
        for number, when in enumerate(node.whens, start=1):
            self.write(level + 1, keyword + " " + self.condition(when.tokens[1:]) + ":")
            self.write(level + 2, prefix + "_when = " + str(number))
            keyword = "elif"
        self.write(level + 1, "else:" if node.whens else "if True:")
        set_index(level + 2, "int(" + index + ") + 1")
        if varying is not None:
            self.add_to("1", varying, level + 2)
        self.write(level, "if " + prefix + "_when == 0:")
        self.block(node.at_end, level + 1)
        for number, when in enumerate(node.whens, start=1):
            self.write(level, "elif " + prefix + "_when == " + str(number) + ":")
            self.block(when.body, level + 1)
        return level

    # -- IF and EVALUATE
    def block(self, nodes, level: int) -> None:
        """The statements of an if/elif/else branch."""
        if not nodes:
            self.write(level, "pass")
            return
        self.emit_all(nodes, level)
        self.flush_display(level)

    def if_statement(self, node: IfStatement, level: int) -> int:
        self.begin_statement(node.condition, level)
        condition = [t for t in node.condition[1:] if t.text != "THEN"]
        self.write(level, "if " + self.condition(condition) + ":")
        self.block(node.then, level + 1)
        if node.else_token is not None:
            self.write(level, "else:")
            self.block(node.otherwise, level + 1)
        return level

    @staticmethod
    def split_also(tokens: List[Token]) -> List[List[Token]]:
        parts = [[]]
        for t in tokens:
            if t.text == "ALSO":
                parts.append([])
            else:
                parts[-1].append(t)
        return parts

    def when_object(self, subject: List[Token], obj: List[Token]) -> str:
        """One WHEN object compared with its EVALUATE subject, as Python."""
        words = [t.text for t in obj]
        subject_words = [t.text for t in subject]
        if words == ["ANY"]:
            return "True"
        if subject_words in (["TRUE"], ["FALSE"]):
            # EVALUATE TRUE: each object is a condition
            condition = self.condition(obj)
            return condition if subject_words == ["TRUE"] else "not (" + condition + ")"
        if words in (["TRUE"], ["FALSE"]):
            # the subject is a condition: is it true (or false)?
            condition = self.condition(subject)
            return condition if words == ["TRUE"] else "not (" + condition + ")"
        negate = bool(words) and words[0] == NOT_KEYWORD
        if negate:
            obj = obj[1:]
            words = words[1:]
        if THRU_KEYWORD in words or THROUGH_KEYWORD in words:
            i = words.index(THRU_KEYWORD) if THRU_KEYWORD in words else words.index(THROUGH_KEYWORD)
            low, high = obj[:i], obj[i + 1:]
            condition = "(" + self.condition(subject + [Token(">=", "")] + low) + ") and (" + self.condition(subject + [Token("<=", "")] + high) + ")"
        else:
            condition = self.condition(subject + [Token("=", "")] + obj)
        return "not (" + condition + ")" if negate else condition

    def when_condition(self, subjects: List[List[Token]], when: WhenClause) -> str:
        objects = self.split_also(when.tokens[1:])
        parts = [self.when_object(subject, obj) for subject, obj in zip(subjects, objects)]
        if len(parts) == 1:
            return parts[0]
        return " and ".join("(" + p + ")" for p in parts)

    def evaluate_statement(self, node: EvaluateStatement, level: int) -> int:
        """EVALUATE as if / elif / else. WHENs with no statements of their own
        share the next WHEN's statements."""
        self.begin_statement(node.head, level)
        subjects = self.split_also(node.head[1:])
        keyword = "if"
        pending = []
        for i, when in enumerate(node.whens):
            if [t.text for t in when.tokens[1:]] == ["OTHER"]:
                self.write(level, "else:" if keyword == "elif" else "if True:")
                self.block(when.body, level + 1)
                break
            pending.append(self.when_condition(subjects, when))
            if not when.body and i + 1 < len(node.whens):
                continue
            condition = pending[0] if len(pending) == 1 else " or ".join("(" + c + ")" for c in pending)
            self.write(level, keyword + " " + condition + ":")
            self.block(when.body, level + 1)
            keyword = "elif"
            pending = []
        return level

    def sentence(self, node: Sentence, level: int) -> int:
        """A sentence with NEXT SENTENCE in it: NEXT SENTENCE continues after it."""
        self.write(level, "try:")
        self.block(node.statements, level + 1)
        self.write(level, "except NextSentence:")
        self.write(level + 1, "pass")
        return level

    # -- statements
    def emit(self, node, level: int) -> int:
        if isinstance(node, Paragraph):
            return self.paragraph(node)
        if isinstance(node, Sentence):
            return self.sentence(node, level)
        if isinstance(node, IfStatement):
            return self.if_statement(node, level)
        if isinstance(node, EvaluateStatement):
            return self.evaluate_statement(node, level)
        if isinstance(node, Statement):
            first = node.tokens[0].text
            if is_next_sentence(node):
                self.begin_statement(node.tokens, level)
                self.write(level, "raise NextSentence()")
                return level
            if first == "GO":
                return self.go_to(node, level)
            if first == "EXIT" and self.exit_statement(node, level):
                return level
            if first == COBOL_VERB_PERFORM:
                return self.out_of_line_perform(node, level)
            if first == COBOL_VERB_MOVE:
                return self.move_statement(node, level)
            if first == COBOL_VERB_SET:
                return self.set_statement(node, level)
            if first == COBOL_VERB_INITIALIZE:
                return self.initialize_statement(node, level)
            if first == COBOL_VERB_DISPLAY:
                return self.display_statement(node, level)
            if first == COBOL_VERB_CONTINUE:
                return self.continue_statement(node, level)
            if first == COBOL_VERB_OPEN:
                return self.open_statement(node, level)
            if first == COBOL_VERB_CLOSE:
                return self.close_statement(node, level)
            if first == COBOL_VERB_WRITE:
                return self.write_statement(node, level)
            if first == COBOL_VERB_CALL:
                return self.call_statement(node, level)
            if first == COBOL_VERB_GOBACK or (first == COBOL_VERB_STOP and len(node.tokens) > 1 and node.tokens[1].text == RUN_KEYWORD):
                return self.exit_run(node, level)
            if first == COBOL_VERB_INSPECT:
                return self.inspect_statement(node, level)
            if first == COBOL_VERB_ACCEPT:
                return self.accept_statement(node, level)
            if first == COBOL_VERB_STRING:
                return self.string_statement(node, level)
            if first == COBOL_VERB_SORT:
                return self.sort_statement(node, level)
            if first == COBOL_VERB_RELEASE:
                return self.release_statement(node, level)
            if first == ASSEMBLER_FAKE_VERB_GET_DD:
                return self.get_dd_statement(node, level)
            if first == EXEC_KEYWORD:
                return self.exec_statement_emit(node, level)
            return self.unknown_statement(node, level)
        if isinstance(node, ArithmeticStatement):
            return self.arithmetic(node, level)
        if isinstance(node, InlinePerform):
            return self.inline_perform(node, level)
        if isinstance(node, AtEndStatement):
            return self.at_end_statement(node, level)
        if isinstance(node, SearchStatement):
            return self.search_statement(node, level)
        raise TypeError("unknown procedure node " + type(node).__name__)


def translate_procedure_division(source_lines, name, context, writer) -> int:
    """Translate the PROCEDURE DIVISION body; returns the level reached."""
    tokens = tokenize_procedure_lines(source_lines)
    nodes = parse_procedure(tokens)
    current_line = context.lexical_info
    emitter = ProcedureEmitter(name, context, writer)
    level = emitter.emit_all(nodes, current_line.level)
    if emitter.in_paragraph:
        emitter.end_section(None)
    if tokens:
        current_line.current_line_number = tokens[-1].line
    return level
