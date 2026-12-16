import re
from cobol_lexicon import *
from util import *
from cobol_verb_process import process_move_verb
from cobol_copy import parse_copy_statement, expand_copy
from cobol_source import SourceLine, LineReader
from cobol_lexer import lex_lines, data_entry_words
from codegen import CodeWriter
from translation_context import TranslationContext

# Data division and var state now live on TranslationContext

def process_identification_division_line(line: str, name: str, context: TranslationContext):
    context.var_init_list = []
    context.last_cmd_display = False
    if is_valid_verb(line, COBOL_IDENTIFICATION_DIVISION_VERBS):
        if COBOL_IDENTIFICATION_DIVISION_VERBS[0] in line:
            tmp = line.replace(COBOL_IDENTIFICATION_DIVISION_VERBS[0], EMPTY_STRING, 1)
            tmp = tmp.replace(PERIOD, EMPTY_STRING)
            return tmp.strip()

    return name

def process_environment_division_line(line: str, current_section: str, name: str, current_line, next_few_lines, context: TranslationContext, writer: CodeWriter):
    """Translate one ENVIRONMENT DIVISION entry: `line` and the entry's other
    lines, next_few_lines."""
    if line in (FILE_CONTROL_SECTION, INPUT_OUTPUT_SECTION, CONFIGURATION_SECTION, SPECIAL_NAMES_SECTION):
        current_section = line
        current_line.current_section = current_section
        if line in (FILE_CONTROL_SECTION, SPECIAL_NAMES_SECTION) and current_section not in current_line.sections_list:
            current_line.sections_list.append(current_section)
        writer.write("# " + current_section + NEWLINE)
        return [line, current_line, name, current_section, next_few_lines, context.args]

    words = [w for w, _ in lex_lines([(text.split("^^^")[0], None) for text in [line] + list(next_few_lines)])]
    if words and words[0] == SELECT_KEYWORD:
        create_file_variable(words, name, writer)
    else:
        # SPECIAL-NAMES clauses: CLASS and SYMBOLIC are translated, the
        # others (C01 IS ..., DECIMAL-POINT IS COMMA, ...) have no effect here
        clause = []
        for word in words + [PERIOD]:
            if word in (CLASS_KEYWORD, SYMBOLIC_KEYWORD, PERIOD) and clause:
                if clause[0] == CLASS_KEYWORD and len(clause) > 2:
                    context.class_definitions[clause[1]] = class_characters(clause[2:])
                elif clause[0] == SYMBOLIC_KEYWORD:
                    create_symbolic_variables(clause, name, current_section, current_line, writer, context)
                clause = []
            if word != PERIOD:
                clause.append(word)

    return [line, current_line, name, current_section, next_few_lines, context.args]

def create_symbolic_variables(clause, name: str, current_section: str, current_line: LexicalInfo, writer: CodeWriter, context: TranslationContext):
    """SYMBOLIC [CHARACTERS] name [IS] n name [IS] n ..., or
    SYMBOLIC name name ARE n n: each name a one-character item holding the
    character at ordinal position n (1-based)."""
    words = [w for w in clause[1:] if w != CHARACTERS_KEYWORD]
    names = []
    numbers = []
    if "ARE" in words:
        cut = words.index("ARE")
        names, numbers = words[:cut], words[cut + 1:]
    else:
        words = [w for w in words if w != IS_KEYWORD]
        names, numbers = words[0::2], words[1::2]
    for symbol, number in zip(names, numbers):
        value = int(number) - 1
        create_variable("01 " + symbol + SPACE + "PIC X(1) VALUE X'" + hex(value).upper()[2:].rjust(2, "0") + "'.", current_line, name, current_section, [], context.args, False, writer, context)

def class_characters(words) -> str:
    """The characters of a SPECIAL-NAMES CLASS: its literals, figurative
    constants and THRU ranges ('A' THRU 'I')."""
    chars = []
    previous = None
    i = 0
    words = [w for w in words if w not in (PERIOD, IS_KEYWORD)]
    while i < len(words):
        word = words[i]
        if word in (THRU_KEYWORD, "THROUGH") and previous is not None and i + 1 < len(words):
            end = words[i + 1].replace(SINGLE_QUOTE, EMPTY_STRING)
            if end:
                chars.extend(chr(c) for c in range(ord(previous) + 1, ord(end[0]) + 1))
            i += 2
            continue
        if word in (SPACE_KEYWORD, SPACES_KEYWORD):
            text = SPACE
        elif word in (ZERO_KEYWORD, ZEROS_KEYWORD):
            text = ZERO
        elif word == LOW_VALUES_KEYWORD:
            text = "\x00"
        elif word == HIGH_VALUES_KEYWORD:
            text = "\xff"
        else:
            text = word[1:-1] if word.startswith(SINGLE_QUOTE) and len(word) > 1 else word
        chars.extend(text)
        previous = text[-1] if text else previous
        i += 1
    return EMPTY_STRING.join(dict.fromkeys(chars))

def create_file_variable(words, name: str, writer: CodeWriter):
    """SELECT [OPTIONAL] file ASSIGN [TO] name [[ORGANIZATION [IS]] [LINE]
    SEQUENTIAL | INDEXED | RELATIVE] [ACCESS [MODE] [IS] mode]
    [RECORD KEY [IS] name] [[FILE] STATUS [IS] name]."""
    words = [w for w in words if w != PERIOD]
    file_name = words[2] if words[1] == "OPTIONAL" else words[1]
    assign = organization = access = record_key = file_status = EMPTY_STRING
    noise = (IS_KEYWORD, TO_KEYWORD, "MODE")

    def after(i):
        """The first word after words[i] that is not IS, TO or MODE."""
        i += 1
        while i < len(words) and words[i] in noise:
            i += 1
        return (words[i], i) if i < len(words) else (EMPTY_STRING, i)

    i = 0
    while i < len(words):
        word = words[i]
        if word == ASSIGN_KEYWORD:
            assign, i = after(i)
            if assign[:1] == SINGLE_QUOTE:
                assign = assign[1:-1]
        elif word in (ORGANIZATION_KEYWORD, ORGANISATION_KEYWORD):
            organization, i = after(i)
            if organization in (LINE_KEYWORD, "RECORD") and i + 1 < len(words):
                i += 1
                organization = organization + SPACE + words[i]
        elif word in ("SEQUENTIAL", "INDEXED", "RELATIVE") and organization == EMPTY_STRING:
            organization = word
        elif word == LINE_KEYWORD and i + 1 < len(words) and words[i + 1] == "SEQUENTIAL" and organization == EMPTY_STRING:
            organization = LINE_KEYWORD + " SEQUENTIAL"
            i += 1
        elif word == ACCESS_KEYWORD:
            access, i = after(i)
        elif word == RECORD_KEYWORD and i + 1 < len(words) and words[i + 1] == KEY_KEYWORD:
            record_key, i = after(i + 1)
        elif word == STATUS_KEYWORD:
            file_status, i = after(i)
        i += 1

    if organization == "RECORD SEQUENTIAL":
        organization = "SEQUENTIAL"
    if assign.startswith("S-"):
        assign = assign[len("S-"):]

    writer.write(writer.indent(2) + "result = Add_File_Variable(" + SELF_REFERENCE + "_FILE_CONTROLVars, '" + file_name + "','" + assign \
        + "','" + organization + "','" + access + "','" + record_key + "','" + file_status + "')" + NEWLINE)
    writer.write(writer.indent(2) + SELF_REFERENCE + "_FILE_CONTROLVars = result" + NEWLINE)

def process_data_division_line(line: str, current_section: str, name: str, current_line: LexicalInfo, next_few_lines, context: TranslationContext, writer: CodeWriter):
    """Translate one DATA DIVISION entry (`line` and the entry's other lines,
    next_few_lines). Returns [line, section, name, current_line]."""
    if line in DATA_DIVISION_SECTIONS:
        current_section = line
        data_division_for(name, context, writer).new_section()
        writer.write("# " + current_section + NEWLINE)
    else:
        words = line.replace(PERIOD, SPACE).split()
        if words[0] in (FD_KEYWORD, SD_KEYWORD):
            context.data_division_file_record = words[1]
            if words[0] == SD_KEYWORD:
                context.data_division_file_record = context.data_division_file_record + SORT_IDENTIFIER
        elif line.startswith(COPYBOOK_KEYWORD):
            insert_copybook(writer, line.replace(COPYBOOK_KEYWORD, EMPTY_STRING).strip(), current_line, name, current_section, next_few_lines, context)
        else:
            if line[0:2].isnumeric() == False:
                return [line, current_section, name, current_line]

            create_variable(line, current_line, name, current_section, next_few_lines, context.args, False, writer, context)

    return [line, current_section, name, current_line]

def data_division_for(name: str, context: TranslationContext, writer: CodeWriter, is_eib=False):
    """The program's data items (or, is_eib, the EIB copybook's)."""
    from cobol_data import DataDivision
    if is_eib:
        if context.eib_data_division is None:
            context.eib_data_division = DataDivision(name, context, writer, True)
        return context.eib_data_division
    if context.data_division is None:
        context.data_division = DataDivision(name, context, writer)
    return context.data_division

def create_variable(line: str, current_line: LexicalInfo, name: str, current_section: str, next_few_lines, args, is_eib=False, writer: CodeWriter = None, context: TranslationContext = None):
    """Translate the data description entry `line` (next_few_lines: the
    entry's other lines)."""
    if context is None:
        raise ValueError("create_variable requires context")

    tokens = [w for w in data_entry_words([line] + [l.split("^^^")[0] for l in next_few_lines]) if w != PERIOD]
    if len(tokens) == 0 or tokens[0].isnumeric() == False:
        return

    data_division = data_division_for(name, context, writer, is_eib)
    data_division.writer = writer
    item = data_division.add_entry(tokens)

    if item is not None and not is_eib and context.data_division_file_record != EMPTY_STRING:
        writer.write("# this is where we will associate the record " + item.name + " to the file " + context.data_division_file_record + NEWLINE)
        writer.write(writer.indent(2) + "self._FILE_CONTROLVars = Set_File_Record(self._FILE_CONTROLVars, '" + context.data_division_file_record + "','" + item.name + "')" + NEWLINE)
        context.data_division_file_record = EMPTY_STRING

def create_index_variables(vars, name: str, writer: CodeWriter):
    for var in vars:
        writer.write(writer.indent(2) + SELF_REFERENCE + var[3] + " = Add_Variable(" + SELF_REFERENCE + name + MEMORY + "," + SELF_REFERENCE + var[3] + ",'" + var[0] + "', " \
            + "10, '9','" + var[1] + "','',0,0,'','" + var[2] + "')[0]" + NEWLINE)

def allocate_variables(current_line: LexicalInfo, name: str, writer: CodeWriter):
    writer.write(writer.indent(2) + "result = Allocate_Memory(" + SELF_REFERENCE + "_DataDivisionVars," + SELF_REFERENCE + name + MEMORY + ")" + NEWLINE)
    writer.write(writer.indent(2) + SELF_REFERENCE + "_DataDivisionVars" + SPACE + EQUALS + SPACE + "result[0]" + NEWLINE)
    writer.write(writer.indent(2) + SELF_REFERENCE + name + MEMORY + SPACE + EQUALS + SPACE + "result[1]" + NEWLINE)

def init_vars(name: str, context: TranslationContext, writer: CodeWriter):
    """VALUE clauses, emitted as MOVE statements once the data division is known.
    These are not procedure statements, so they do not go through the statement tree."""
    text_items = context.data_division.text_items() if context.data_division is not None else frozenset()
    level = context.lexical_info.level
    context.lexical_info.level = 2
    for vil in context.var_init_list:
        process_move_verb(vil, name, True, 2, writer, text_items)
    context.lexical_info.level = level

def is_valid_verb(line: str, verb_list):
    for verb in verb_list:
        if line.startswith(verb):
            return True

    return False

def get_data_info(tokens):
    info = [ALPHANUMERIC_DATA_TYPE, 0]
    count = 0
    for t in tokens:
        if (t == PIC_CLAUSE):
            info = get_type_length(tokens, count)
            break
        elif (t == POINTER_CLAUSE):
            info = [POINTER_DATATYPE, 0, 0, EMPTY_STRING]
        count = count + 1

    return info

_PICTURE_SYMBOL = re.compile(r"([SV9XA])(?:\((\d+)\))?")


def parse_picture(picture: str):
    """[type, length, decimals] for a numeric picture (S, 9 and V, written
    9(3)V99, 999V99 or 9(3)V9(2)) or a text picture (X or A); None for an
    edited picture (Z, comma, ...). length counts every digit; decimals the
    digits after V."""
    picture = picture.upper().rstrip(PERIOD)
    symbols = []
    pos = 0
    while pos < len(picture):
        match = _PICTURE_SYMBOL.match(picture, pos)
        if match is None:
            return None
        symbols.append((match.group(1), int(match.group(2) or 1)))
        pos = match.end()
    kinds = {symbol for symbol, _ in symbols}
    if kinds and kinds <= {"X", "A"}:
        return [symbols[0][0], sum(n for _, n in symbols), 0]
    if not kinds or not kinds <= {"S", "9", "V"} or "9" not in kinds:
        return None
    if symbols[0][0] == "S":
        symbols = symbols[1:]
    if [s for s, _ in symbols].count("V") > 1 or any(s == "S" for s, _ in symbols):
        return None
    digits = sum(n for symbol, n in symbols if symbol == "9")
    decimals = 0
    if "V" in kinds:
        after = [i for i, (symbol, _) in enumerate(symbols) if symbol == "V"][0]
        decimals = sum(n for symbol, n in symbols[after + 1:] if symbol == "9")
    signed = picture.startswith("S")
    return ["S9" if signed else "9", digits, decimals]


def get_type_length(tokens, count: int):
    length = 1
    parsed = parse_picture(tokens[count + 1])
    type_length = tokens[count + 1].split(OPEN_PARENS)
    decimal_length = 0
    if len(type_length) > 1:
        final_length = type_length[1].replace(CLOSE_PARENS, EMPTY_STRING).replace(PERIOD, EMPTY_STRING)
        if DECIMAL_INDICATOR in final_length:
            t = final_length.split(DECIMAL_INDICATOR)
            final_length = str(int(t[0]) + len(t[1]))
            decimal_length = len(t[1])

        length = int(final_length)
    else:
        length = len(type_length[0])
    if parsed is not None:
        type_length[0], length, decimal_length = parsed

    comp_indicator = EMPTY_STRING

    if COMP_KEYWORD in tokens:
        comp_indicator = COMP_KEYWORD
    if COMP_1_KEYWORD in tokens:
        comp_indicator = COMP_1_KEYWORD
    if COMP_2_KEYWORD in tokens:
        comp_indicator = COMP_2_KEYWORD
    if COMP_3_KEYWORD in tokens:
        comp_indicator = COMP_3_KEYWORD
    if COMP_4_KEYWORD in tokens:
        comp_indicator = COMP_4_KEYWORD
    if COMP_5_KEYWORD in tokens:
        comp_indicator = COMP_5_KEYWORD

    return [type_length[0], length, decimal_length, comp_indicator]

def insert_copybook(writer: CodeWriter, copybook, current_line: LexicalInfo, name, current_section, next_few_lines, context: TranslationContext):
    """Insert a copybook's data entries. next_few_lines are the COPY
    statement's other lines (a REPLACING clause spread over several lines)."""
    statement = parse_copy_statement("\n".join([COPYBOOK_KEYWORD + SPACE + copybook] + [l.split("^^^")[0] for l in next_few_lines]))
    result = expand_copy(statement)
    if result is None:
        print("Copybook NOT FOUND: " + statement.name)
        print("Aborting conversion!")
        return
    copybook_name, lines = result
    current_line.total_copybooks_inserted = current_line.total_copybooks_inserted + 1
    write_file(copybook_name + "_copybook.txt", NEWLINE.join(lines))
    copybook = statement.name

    is_eib = False
    if copybook == EIB_COPYBOOK:
        is_eib = True

    if len(lines) > 0:
        writer.write("# Inserted Copybook: " + copybook_name + NEWLINE)

    reader = LineReader([SourceLine(line) for line in lines])
    while not reader.at_end():
        entry = reader.entry()
        create_variable(entry[0].text, current_line, name, current_section, [l.raw for l in entry[1:]], context.args, is_eib, writer, context)
        reader.advance(len(entry))
    writer.write(NEWLINE)
    writer.write(NEWLINE)

    if is_eib:
        writer.write(writer.indent(2) + "result = Allocate_Memory(self.EIBList,self.EIBMemory)\n")
        writer.write(writer.indent(2) + "self.EIBList = result[0]\n")
        writer.write(writer.indent(2) + "self.EIBMemory = result[1]\n")