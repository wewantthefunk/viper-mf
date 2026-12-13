"""
DATA DIVISION: entries -> tree of data items -> Add_Variable calls.

Each data description entry (its words, from all its lines, split by
cobol_lexer.data_entry_words) becomes a DataItem, placed in the tree by
its level number: an item belongs to the nearest item before it with a lower
level number, a level 88 to the item before it, and levels 01 and 77 start a
new record.

What the runtime (dependencies/cobol_variable.Add_Variable) is told about an
item follows from the tree:
- parent: the group the item belongs to (the item itself for a record, the
  conditional variable for a level 88);
- usage (COMP, COMP-3, ...): the item's own, or else the nearest group's;
- redefines: what the item, or the nearest group above it, REDEFINES;
- FILLER and unnamed items get a name of their own, FILLER__<n>, which no
  COBOL name can clash with (the runtime keeps one item per name).

Initial values (VALUE / VALUES, THRU ranges for level 88) are recorded as MOVE
statements, run when the program starts (context.var_init_list).
"""
from dataclasses import dataclass, field
from typing import List, Optional

from cobol_lexicon import (
    ALL_KEYWORD, BINARY_KEYWORD, COBOL_COMMENT, COBOL_VERB_MOVE, COMP_1_KEYWORD,
    COMP_2_KEYWORD, COMP_3_KEYWORD, COMP_4_KEYWORD, COMP_5_KEYWORD, COMP_KEYWORD,
    COMP_FIELD_TYPES, EMPTY_STRING, HEX_PREFIX, INDEXED_CLAUSE,
    INIT_ALL_PREFIX, IS_KEYWORD, NEWLINE, NUMERIC_DATATYPE,
    NUMERIC_SIGNED_DATATYPE, OCCURS_CLAUSE, PERIOD, PIC_CLAUSE, POINTER_CLAUSE,
    REDEFINES_KEYWORD, SELF_REFERENCE, SINGLE_QUOTE, THRU_KEYWORD, TO_KEYWORD,
    VALUE_CLAUSE, VALUES_CLAUSE, ALPHANUMERIC_DATA_TYPE, COMMA, DASH, BY_KEYWORD,
    MEMORY, EIB_MEMORY, EIB_VARIABLE_LIST, ZERO,
)

FILLER = "FILLER"
LEVEL_88 = "88"
THROUGH_KEYWORD = "THROUGH"
ARE_KEYWORD = "ARE"
SYNC_KEYWORDS = ("SYNC", "SYNCHRONIZED")
USAGE_KEYWORDS = (COMP_KEYWORD, BINARY_KEYWORD, COMP_1_KEYWORD, COMP_2_KEYWORD,
                  COMP_3_KEYWORD, COMP_4_KEYWORD, COMP_5_KEYWORD)
# words that can follow the level number where the name would be
CLAUSE_WORDS = {PIC_CLAUSE, "PICTURE", VALUE_CLAUSE, VALUES_CLAUSE, OCCURS_CLAUSE,
                REDEFINES_KEYWORD, POINTER_CLAUSE, "USAGE", INDEXED_CLAUSE,
                *SYNC_KEYWORDS, *USAGE_KEYWORDS, *COMP_FIELD_TYPES}


@dataclass
class DataItem:
    level: str
    """As written (77 is recorded as 01)."""
    name: str
    tokens: List[str]
    """The entry's words, without the period."""
    parent: Optional["DataItem"] = None
    children: List["DataItem"] = field(default_factory=list)

    @property
    def level_number(self) -> int:
        return int(self.level)

    def clause(self, keyword: str) -> Optional[str]:
        """The word after keyword (after IS too), or None."""
        if keyword not in self.tokens:
            return None
        i = self.tokens.index(keyword) + 1
        if i < len(self.tokens) and self.tokens[i] == IS_KEYWORD:
            i += 1
        return self.tokens[i] if i < len(self.tokens) else None

    @property
    def own_usage(self) -> str:
        for word in (COMP_3_KEYWORD, COMP_5_KEYWORD, COMP_1_KEYWORD, COMP_2_KEYWORD, COMP_4_KEYWORD):
            if word in self.tokens:
                return word
        if COMP_KEYWORD in self.tokens or BINARY_KEYWORD in self.tokens:
            return COMP_KEYWORD
        return EMPTY_STRING

    @property
    def usage(self) -> str:
        """USAGE applies to every item in a group."""
        item = self
        while item is not None:
            if item.own_usage:
                return item.own_usage
            item = item.parent
        return EMPTY_STRING

    @property
    def redefined(self) -> str:
        """What this item, or the nearest group above it, redefines."""
        item = self
        while item is not None:
            target = item.clause(REDEFINES_KEYWORD)
            if target is not None:
                return target
            item = item.parent
        return EMPTY_STRING

    @property
    def parent_name(self) -> str:
        return self.parent.name if self.parent is not None else self.name


def entry_words(tokens: List[str]) -> List[str]:
    """The entry's words without periods (a period may be attached to the last
    word or be a word of its own)."""
    words = []
    for t in tokens:
        if t == PERIOD:
            continue
        if t.endswith(PERIOD) and not (t.startswith(SINGLE_QUOTE) and t.count(SINGLE_QUOTE) % 2 == 1):
            t = t[:-1]
        if t != EMPTY_STRING:
            words.append(t)
    return words


class DataDivision:
    """The data items of one variable list (_DataDivisionVars, or EIBList for
    the EIB copybook), added in source order."""

    def __init__(self, program_name: str, context, writer, is_eib=False):
        self.program_name = program_name
        self.context = context
        self.writer = writer
        self.is_eib = is_eib
        self.records: List[DataItem] = []
        self.open_items: List[DataItem] = []
        """The current item and the groups it belongs to, outermost first."""

    def decimal_places(self) -> dict:
        """Data name -> the number of decimal places in its PICTURE."""
        from cobol_line_process import get_data_info
        places = {}
        def walk(items):
            for item in items:
                info = get_data_info(item.tokens)
                places[item.name] = int(info[2]) if len(info) > 2 else 0
                walk(item.children)
        walk(self.records)
        return places

    def text_items(self) -> set:
        """The alphanumeric items: PIC X or A, and groups (a group is
        alphanumeric, whatever its items are)."""
        from cobol_line_process import parse_picture
        names = set()
        def walk(items):
            for item in items:
                picture = item.clause("PIC") or item.clause("PICTURE")
                if item.children and picture is None:
                    names.add(item.name)
                elif picture is not None:
                    parsed = parse_picture(picture)
                    if parsed is not None and parsed[0] in ("X", "A"):
                        names.add(item.name)
                walk(item.children)
        walk(self.records)
        return names

    def condition_names(self) -> List[str]:
        """The names of all level-88 items."""
        names = []
        def walk(items):
            for item in items:
                if item.level == LEVEL_88:
                    names.append(item.name)
                walk(item.children)
        walk(self.records)
        return names

    def new_section(self) -> None:
        self.open_items = []

    # -- building the tree
    def add_entry(self, tokens: List[str]) -> Optional[DataItem]:
        words = entry_words(tokens)
        if not words or not words[0].isdigit():
            return None
        level = "01" if words[0] == "77" else words[0]
        if len(words) > 1 and words[1] not in CLAUSE_WORDS and words[1] != FILLER:
            name = words[1]
        else:
            name = FILLER + self.context.next_generated_name()
        item = DataItem(level, name, words)
        if level == LEVEL_88:
            while self.open_items and self.open_items[-1].level == LEVEL_88:
                self.open_items.pop()
        elif level == "01":
            self.open_items = []
        else:
            while self.open_items and self.open_items[-1].level_number >= item.level_number:
                self.open_items.pop()
        if self.open_items:
            item.parent = self.open_items[-1]
            item.parent.children.append(item)
        else:
            self.records.append(item)
        self.open_items.append(item)
        self.emit(item)
        return item

    # -- output
    def emit(self, item: DataItem) -> None:
        from cobol_line_process import get_data_info
        data_info = get_data_info(item.tokens)
        while len(data_info) < 4:
            data_info.append([ALPHANUMERIC_DATA_TYPE, 0, 0, EMPTY_STRING][len(data_info)])
        data_type, length, decimals, usage = data_info

        display_mask = EMPTY_STRING
        if "Z" in data_type or COMMA in data_type:
            display_mask = data_type
            data_type = NUMERIC_SIGNED_DATATYPE if data_type.startswith(DASH) or data_type.endswith(DASH) else NUMERIC_DATATYPE

        if data_type != ALPHANUMERIC_DATA_TYPE and item.usage:
            usage = item.usage

        occurs = 0
        if OCCURS_CLAUSE in item.tokens:
            i = item.tokens.index(OCCURS_CLAUSE)
            occurs = int(item.tokens[i + 1])
            if i + 3 < len(item.tokens) and item.tokens[i + 2] == TO_KEYWORD:
                occurs = int(item.tokens[i + 3])

        index = EMPTY_STRING
        if INDEXED_CLAUSE in item.tokens:
            i = item.tokens.index(INDEXED_CLAUSE) + 1
            if item.tokens[i] == BY_KEYWORD:
                i += 1
            index = item.tokens[i]
            self.context.lexical_info.index_variables.append([index, index, "01", "_DataDivisionVars"])

        memory = SELF_REFERENCE + self.program_name + MEMORY
        variables = "_DataDivisionVars"
        if self.is_eib:
            memory = SELF_REFERENCE + EIB_MEMORY
            variables = EIB_VARIABLE_LIST
        is_top_redefines = str(REDEFINES_KEYWORD in item.tokens)
        self.writer.write(self.writer.indent(2) + SELF_REFERENCE + variables + " = Add_Variable(" + memory + "," + SELF_REFERENCE + variables
            + ",'" + item.name + "', " + str(length) + ", '" + data_type + "','" + item.parent_name + "','" + item.redefined + "',"
            + str(occurs) + "," + str(decimals) + ",'" + usage + "','" + item.level + "','" + index + "'," + is_top_redefines
            + ",'" + display_mask + "')[0]" + NEWLINE)

        for value in self.initial_values(item, length):
            self.context.var_init_list.append([COBOL_VERB_MOVE, value, EMPTY_STRING, item.name])

    def initial_values(self, item: DataItem, length: int) -> List[str]:
        """The values of the VALUE / VALUES clause, as MOVE operands; a level 88
        THRU range gives every value in the range."""
        words = item.tokens
        if VALUE_CLAUSE in words:
            i = words.index(VALUE_CLAUSE) + 1
        elif VALUES_CLAUSE in words:
            i = words.index(VALUES_CLAUSE) + 1
        else:
            return []
        if i < len(words) and words[i] in (IS_KEYWORD, ARE_KEYWORD):
            i += 1
        values = []
        while i < len(words):
            word = words[i]
            if word in SYNC_KEYWORDS or word in COMP_FIELD_TYPES or word.startswith(COBOL_COMMENT):
                pass
            elif word == ALL_KEYWORD and i + 1 < len(words):
                text = words[i + 1].replace(SINGLE_QUOTE, EMPTY_STRING)
                if length > 0:
                    values.append(SINGLE_QUOTE + (text * length)[:length] + SINGLE_QUOTE)
                else:
                    values.append(SINGLE_QUOTE + INIT_ALL_PREFIX + text + SINGLE_QUOTE)
                i += 1
            elif word in (THRU_KEYWORD, THROUGH_KEYWORD) and values and i + 1 < len(words):
                values.pop()
                values.extend(range_values(words[i - 1], words[i + 1]))
                i += 1
            else:
                values.append(literal_value(word))
            i += 1
        return values


def literal_value(word: str) -> str:
    """A VALUE literal as a MOVE operand."""
    if word.startswith("X'"):
        return SINGLE_QUOTE + HEX_PREFIX + word[2:]
    return word


def range_values(low: str, high: str) -> List[str]:
    """Every value from low through high: hex (X'00' THRU X'1F'), numbers, or
    text ending in digits ('A01' THRU 'A10')."""
    if low.startswith("X'"):
        start = int(low[2:].replace(SINGLE_QUOTE, EMPTY_STRING), 16)
        end = int(high[2:].replace(SINGLE_QUOTE, EMPTY_STRING), 16)
        width = len(low[2:].replace(SINGLE_QUOTE, EMPTY_STRING))
        return [SINGLE_QUOTE + HEX_PREFIX + format(v, "X").zfill(width) + SINGLE_QUOTE for v in range(start, end + 1)]
    low_text = low.replace(SINGLE_QUOTE, EMPTY_STRING)
    high_text = high.replace(SINGLE_QUOTE, EMPTY_STRING)
    if low_text.isdigit() and high_text.isdigit():
        quote = SINGLE_QUOTE if low.startswith(SINGLE_QUOTE) else EMPTY_STRING
        return [quote + str(v).zfill(len(low_text) if quote else 0) + quote for v in range(int(low_text), int(high_text) + 1)]
    digits = len(low_text) - len(low_text.rstrip("0123456789"))
    prefix = low_text[:len(low_text) - digits]
    start = int(low_text[len(prefix):])
    end = int(high_text[len(prefix):])
    return [SINGLE_QUOTE + prefix + str(v).zfill(digits) + SINGLE_QUOTE for v in range(start, end + 1)]
