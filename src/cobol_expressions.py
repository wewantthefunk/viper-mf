"""
COBOL conditions and arithmetic expressions -> Python.

Works on the words from cobol_lexer (literals whole, subscripts part of their
data name, parentheses and periods words of their own).

Conditions:
- relations, with every operator spelling (=, EQUAL TO, GREATER THAN OR EQUAL
  TO, NOT <, ...), translated to the runtime's Compare(left, op, right), which
  applies COBOL's comparison rules;
- abbreviated combined relations: A = 1 OR 2, A > 1 AND < 5, A NOT = 1 OR 2,
  A = ('1' OR '2');
- class conditions (NUMERIC, ALPHABETIC, ALPHABETIC-LOWER, ALPHABETIC-UPPER) and
  sign conditions (POSITIVE, NEGATIVE, ZERO);
- condition names (level 88), NOT, AND, OR and parentheses.

Arithmetic expressions (+ - * / **, unary signs, parentheses) are written as
Python arithmetic on the operands' values. A quotient keeps as many decimal
places as the operand (or COMPUTE target) with the most (IBM's rule for
intermediate results): Divide(a, b, places) truncates to that, so
(YY / 4) * 4 = YY tests for a multiple of 4, as in COBOL.
"""
from typing import List, Optional, Tuple

from cobol_lexicon import SELF_REFERENCE, VARIABLES_LIST_NAME

RELATION_SYMBOLS = {"=": "=", ">": ">", "<": "<", ">=": ">=", "<=": "<=", "<>": "<>"}
NEGATED = {"=": "<>", "<>": "=", ">": "<=", "<": ">=", ">=": "<", "<=": ">"}
CLASSES = ("NUMERIC", "ALPHABETIC", "ALPHABETIC-LOWER", "ALPHABETIC-UPPER")
SIGNS = ("POSITIVE", "NEGATIVE", "ZERO")
FIGURATIVES = {
    "SPACE": "SPACES", "SPACES": "SPACES",
    "ZERO": "ZEROS", "ZEROS": "ZEROS", "ZEROES": "ZEROS",
    "LOW-VALUE": "LOW_VALUES", "LOW-VALUES": "LOW_VALUES",
    "HIGH-VALUE": "HIGH_VALUES", "HIGH-VALUES": "HIGH_VALUES",
    "QUOTE": "QUOTES", "QUOTES": "QUOTES",
}
ARITHMETIC = ("+", "-", "*", "/", "**")
# words that end an operand
STOP_WORDS = {"AND", "OR", "NOT", "IS", "THAN", "TO", "EQUAL", "GREATER", "LESS",
              ")", ".", "THEN", *RELATION_SYMBOLS, *CLASSES, "POSITIVE", "NEGATIVE"}


class ExpressionError(ValueError):
    pass


def python_string(cobol_literal: str) -> str:
    """'IT''S' -> a Python string literal."""
    return repr(cobol_literal[1:-1].replace("''", "'"))


def python_number(word: str) -> str:
    """+4 -> 4, 007 -> 7, -1.50 -> -1.50."""
    sign = "-" if word.startswith("-") else ""
    digits = word.lstrip("+-")
    whole, _, fraction = digits.partition(".")
    whole = whole.lstrip("0") or "0"
    return sign + whole + ("." + fraction if fraction else "")


def is_number(word: str) -> bool:
    return word.lstrip("+-").replace(".", "", 1).isdigit()


class ExpressionTranslator:
    def __init__(self, program_name: str, condition_names=(), class_definitions=None, decimal_places=None):
        self.program_name = program_name
        self.decimal_places = decimal_places or {}
        """Data name -> decimal places in its PICTURE."""
        self.places = 0
        """The most decimal places of any operand: a quotient keeps that many."""
        self.class_definitions = class_definitions or {}
        """SPECIAL-NAMES CLASS name -> its characters."""
        self.condition_names = set(condition_names)
        """Level-88 names: OR FLAG-ON is a condition, not an abbreviated object."""
        self.words: List[str] = []
        self.pos = 0

    # -- word access
    def peek(self, offset: int = 0) -> Optional[str]:
        i = self.pos + offset
        return self.words[i] if i < len(self.words) else None

    def take(self) -> str:
        if self.pos >= len(self.words):
            raise ExpressionError("unexpected end of " + " ".join(self.words))
        word = self.words[self.pos]
        self.pos += 1
        return word

    def expect(self, word: str) -> None:
        if self.take() != word:
            raise ExpressionError("expected " + word + " in " + " ".join(self.words))

    def start(self, words: List[str], places: int = 0) -> None:
        self.words = [w for w in words if w != "."]
        self.pos = 0
        self.places = places
        for word in self.words:
            if is_number(word):
                self.places = max(self.places, len(word.partition(".")[2]))
            else:
                self.places = max(self.places, self.decimal_places.get(word.split("(")[0], 0))

    def finish(self) -> None:
        if self.pos != len(self.words):
            raise ExpressionError("cannot translate '" + " ".join(self.words[self.pos:]) + "' in " + " ".join(self.words))

    # -- entry points
    def condition(self, words: List[str]) -> str:
        self.start(words)
        result = self.or_condition(None)
        self.finish()
        return result

    def arithmetic(self, words: List[str], places: int = 0) -> str:
        """places: the decimal places of the receiving item(s)."""
        self.start(words, places)
        result = self.expression()
        self.finish()
        return result

    # -- operands
    def value(self, word: str) -> str:
        """A single operand's Python value."""
        if word.startswith("'"):
            return python_string(word)
        if word.startswith("X'"):
            return "Hex_Literal('" + word[2:-1] + "')"
        if is_number(word):
            if "." in word:
                return "Decimal('" + python_number(word) + "')"
            return python_number(word)
        if word in FIGURATIVES:
            return FIGURATIVES[word]
        from cobol_verb_process import memory_area_for
        return "Get_Variable_Value(" + memory_area_for(self.program_name, word.split("(")[0]) + "," + SELF_REFERENCE \
            + VARIABLES_LIST_NAME + ",'" + word + "','" + word + "')"

    def atom(self) -> str:
        word = self.take()
        if word == "(":
            inner = self.expression()
            self.expect(")")
            return "(" + inner + ")"
        if word == "ALL":
            literal = self.take()
            return "Figurative(" + python_string(literal) + ")"
        if word == "LENGTH" and self.peek() == "OF":
            self.take()
            return "Get_Variable_Length(" + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + self.take() + "')"
        if word == "FUNCTION":
            return "Exec_Function('" + self.program_name + "','" + self.take() + "')"
        if word in STOP_WORDS or word in ARITHMETIC:
            raise ExpressionError("expected an operand, found " + word + " in " + " ".join(self.words))
        return self.value(word)

    def factor(self) -> str:
        if self.peek() in ("+", "-"):
            sign = self.take()
            return sign + self.factor()
        base = self.atom()
        if self.peek() == "**":
            self.take()
            return base + " ** " + self.factor()
        return base

    def term(self) -> str:
        result = self.factor()
        while self.peek() in ("*", "/"):
            if self.take() == "*":
                result += " * " + self.factor()
            else:
                result = "Divide(" + result + ", " + self.factor() + ", " + str(self.places) + ")"
        return result

    def expression(self) -> str:
        result = self.term()
        while self.peek() in ("+", "-"):
            result += " " + self.take() + " " + self.term()
        return result

    # -- conditions
    def relation_operator(self) -> Optional[str]:
        """The relational operator at the current word (with its NOT), or None
        (nothing taken)."""
        start = self.pos
        negated = False
        if self.peek() == "IS":
            self.take()
        if self.peek() == "NOT":
            self.take()
            negated = True
        word = self.peek()
        operator = None
        if word in RELATION_SYMBOLS:
            self.take()
            operator = RELATION_SYMBOLS[word]
        elif word in ("EQUAL", "GREATER", "LESS"):
            self.take()
            if word == "EQUAL":
                operator = "="
                if self.peek() == "TO":
                    self.take()
            else:
                operator = ">" if word == "GREATER" else "<"
                if self.peek() == "THAN":
                    self.take()
                if self.peek() == "OR" and self.peek(1) == "EQUAL":
                    self.take()
                    self.take()
                    operator += "="
                    if self.peek() == "TO":
                        self.take()
        if operator is None:
            self.pos = start
            return None
        return NEGATED[operator] if negated else operator

    def or_condition(self, relation) -> str:
        """relation: the last (subject, operator), for abbreviated relations."""
        result, relation = self.and_condition(relation)
        while self.peek() == "OR":
            self.take()
            right, relation = self.and_condition(relation)
            result += " or " + right
        return result

    def and_condition(self, relation) -> Tuple[str, tuple]:
        result, relation = self.not_condition(relation)
        while self.peek() == "AND":
            self.take()
            right, relation = self.not_condition(relation)
            result = result + " and " + right
        return result, relation

    def not_condition(self, relation) -> Tuple[str, tuple]:
        abbreviated = self.abbreviated(relation)
        if abbreviated is not None:
            return abbreviated
        if self.peek() == "NOT":
            self.take()
            inner, relation = self.not_condition(relation)
            return "not " + inner, relation
        return self.primary(relation)

    def abbreviated(self, relation):
        """An abbreviated relation (subject, or subject and operator, left
        out), or None."""
        if relation is None:
            return None
        start = self.pos
        subject, operator = relation
        new_operator = self.relation_operator()
        if new_operator is not None:
            return self.relation_object(subject, new_operator)
        negated = False
        if self.peek() == "NOT":
            self.take()
            negated = True
        try:
            self.object_words_ahead()
        except ExpressionError:
            self.pos = start
            return None
        # an operand on its own: not the subject of a new relation
        save = self.pos
        try:
            self.expression()
        except ExpressionError:
            self.pos = start
            return None
        follows = self.peek()
        self.pos = save
        if follows is not None and follows not in ("AND", "OR", ")"):
            self.pos = start
            return None
        if self.peek() in self.condition_names:
            self.pos = start
            return None
        return self.relation_object(subject, NEGATED[operator] if negated else operator)

    def object_words_ahead(self) -> None:
        if self.peek() is None or self.peek() in STOP_WORDS:
            raise ExpressionError("no operand")

    def relation_object(self, subject: str, operator: str):
        """The object of a relation; a parenthesized list (A = ('1' OR '2'))
        compares the subject with each."""
        if self.peek() == "(" and self.parenthesized_object_list():
            self.take()
            parts = []
            joiners = []
            relation = (subject, operator)
            first, relation = self.list_member(relation)
            parts.append(first)
            while self.peek() in ("AND", "OR"):
                joiners.append(" " + self.take().lower() + " ")
                part, relation = self.list_member(relation)
                parts.append(part)
            self.expect(")")
            text = parts[0]
            for joiner, part in zip(joiners, parts[1:]):
                text += joiner + part
            return "(" + text + ")", (subject, operator)
        obj = self.expression()
        return self.compare(subject, operator, obj), (subject, operator)

    def list_member(self, relation):
        subject, operator = relation
        new_operator = self.relation_operator()
        if new_operator is not None:
            operator = new_operator
        return self.compare(subject, operator, self.expression()), (subject, operator)

    def parenthesized_object_list(self) -> bool:
        """Whether the "(" at the current word holds objects joined by AND/OR."""
        depth = 0
        i = self.pos
        while i < len(self.words):
            word = self.words[i]
            if word == "(":
                depth += 1
            elif word == ")":
                depth -= 1
                if depth == 0:
                    return False
            elif depth == 1 and word in ("AND", "OR"):
                return True
            i += 1
        return False

    @staticmethod
    def compare(subject: str, operator: str, obj: str) -> str:
        return "Compare(" + subject + ", '" + operator + "', " + obj + ")"

    def primary(self, relation):
        if self.peek() == "(":
            start = self.pos
            try:
                self.take()
                inner = self.or_condition(None)
                self.expect(")")
                if self.peek() not in RELATION_SYMBOLS and self.peek() not in ARITHMETIC \
                        and self.peek() not in ("IS", "NOT", "EQUAL", "GREATER", "LESS", *CLASSES, *SIGNS):
                    return "(" + inner + ")", relation
            except ExpressionError:
                pass
            self.pos = start
        return self.simple_condition()

    def simple_condition(self):
        subject = self.expression()
        start = self.pos
        operator = self.relation_operator()
        if operator is not None:
            return self.relation_object(subject, operator)
        negated = False
        if self.peek() == "IS":
            self.take()
        if self.peek() == "NOT":
            self.take()
            negated = True
        word = self.peek()
        prefix = "not " if negated else ""
        if word in CLASSES:
            self.take()
            return prefix + "Is_Class(" + subject + ", '" + word + "')", None
        if word in SIGNS:
            self.take()
            return prefix + "Sign_Is(" + subject + ", '" + word + "')", None
        if word in self.class_definitions:
            self.take()
            return prefix + "Is_In_Class(" + subject + ", " + repr(self.class_definitions[word]) + ")", None
        self.pos = start
        # a condition name (level 88)
        return subject, None
