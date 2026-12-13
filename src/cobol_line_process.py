import re
from cobol_lexicon import *
from util import *
from cobol_verb_process import translate_simple_statement
from cobol_util import prep_copybook
from cobol_source import SourceLine, LineReader
from cobol_statements import (
    continue_data_entry,
    gather_select_tokens, gather_special_names_tokens,
)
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
    tokens = parse_line_tokens(line, SPACE, EMPTY_STRING, True)

    if line == FILE_CONTROL_SECTION:
        current_section = FILE_CONTROL_SECTION
        current_line.current_section = current_section
        if current_section not in current_line.sections_list:
            current_line.sections_list.append(current_section)
        writer.write("# " + current_section + NEWLINE)
    elif tokens[0] == SELECT_KEYWORD:
        create_file_variable(tokens, name, next_few_lines, current_section, writer)
    elif line == INPUT_OUTPUT_SECTION:
        current_section = INPUT_OUTPUT_SECTION
        current_line.current_section = current_section
        writer.write("# " + current_section + NEWLINE)
    elif line == CONFIGURATION_SECTION:
        current_section = CONFIGURATION_SECTION
        current_line.current_section = current_section
        writer.write("# " + current_section + NEWLINE)
    elif line == SPECIAL_NAMES_SECTION:
        current_section = SPECIAL_NAMES_SECTION
        current_line.current_section = current_section
        if current_section not in current_line.sections_list:
            current_line.sections_list.append(current_section)
        writer.write("# " + current_section + NEWLINE)
    elif tokens[0] in (CLASS_KEYWORD, SYMBOLIC_KEYWORD):
        # one SPECIAL-NAMES sentence can hold several CLASS and SYMBOLIC clauses,
        # each starting a line
        clause_lines = [line] + [l.strip() for l in next_few_lines]
        for i, clause_line in enumerate(clause_lines):
            clause_tokens = parse_line_tokens(clause_line, SPACE, EMPTY_STRING, True)
            if not clause_tokens:
                continue
            if clause_tokens[0] == CLASS_KEYWORD:
                create_class_variable(clause_tokens, name, clause_lines[i + 1:], current_section, writer, context)
            elif clause_tokens[0] == SYMBOLIC_KEYWORD:
                create_symbolic_variable(clause_tokens, name, clause_lines[i + 1:], current_section, current_line, context.args, writer, context)

    return [line, current_line, name, current_section, next_few_lines, context.args]

def create_symbolic_variable(tokens, name: str, next_few_lines, current_section: str, current_line: LexicalInfo, args, writer: CodeWriter, context: TranslationContext = None):
    count = 0
    skip = False
    skip2 = False
    gather_special_names_tokens(tokens, next_few_lines)
    for token in tokens:
        if count == 0 or skip:
            count = count + 1
            skip = False
            continue
        if skip2:
            count = count + 1
            skip = True
            skip2 = False
            continue
        if token == CHARACTERS_KEYWORD or token == PERIOD:
            count = count + 1
            continue
        
        symbol_name = token
        offset = 0
        if tokens[count + 1] == IS_KEYWORD:
            offset = 1
            skip2 = True
        else:
            skip = True

        value = int(tokens[count + 1 + offset]) - 1

        create_variable("01 " + symbol_name + SPACE + "PIC X(1) VALUE X'" + hex(value).upper()[2:] + "'.", current_line, name, current_section, [], args, False, writer, context)

        count = count + 1

def create_class_variable(tokens, name: str, next_few_lines, current_section: str, writer: CodeWriter, context: TranslationContext):
    gather_special_names_tokens(tokens, next_few_lines)

    val = tokens[2].replace(SINGLE_QUOTE, EMPTY_STRING)
    writer.write(writer.indent(2) + "result = Add_Variable(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + "_DataDivisionVars,'" + tokens[1] + "', " \
         + str(len(val)) + ", '" + "X" + "','" + EMPTY_STRING + "','" + EMPTY_STRING + "')" + NEWLINE)
    writer.write(writer.indent(2) + SELF_REFERENCE + "_DataDivisionVars = result[0]" + NEWLINE)
    writer.write(writer.indent(2) + SELF_REFERENCE + name + MEMORY + " = result[1]" + NEWLINE)

    value = EMPTY_STRING

    for x in range(2, len(tokens)):
        if tokens[x] == PERIOD:
            break
        if tokens[x] == SPACE_KEYWORD or tokens[x] == SPACES_KEYWORD:
            value = value + SPACE
        elif tokens[x] == LOW_VALUES_KEYWORD:
            value = value + "\x00"
        elif tokens[x] == HIGH_VALUES_KEYWORD:
            value = value + "\xFF"
        elif tokens[x] == ZERO_KEYWORD or tokens[x] == ZEROS_KEYWORD:
            value = value + ZERO
        else:
            value = value + tokens[x].replace(SINGLE_QUOTE, EMPTY_STRING)

    context.var_init_list.append([COBOL_VERB_MOVE, SINGLE_QUOTE + value + SINGLE_QUOTE, EMPTY_STRING, tokens[1]])
    context.class_definitions[tokens[1]] = class_characters(tokens[2:])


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

def create_file_variable(tokens, name: str, next_few_lines, current_section: str, writer: CodeWriter):
    gather_select_tokens(tokens, next_few_lines)

    count = 0
    assign = EMPTY_STRING
    organization = EMPTY_STRING
    access = EMPTY_STRING
    record_key = EMPTY_STRING
    file_status = EMPTY_STRING
    for token in tokens:
        if token == ASSIGN_KEYWORD:
            assign = tokens[count + 1]
            if tokens[count + 1] == TO_KEYWORD:
                assign = tokens[count + 2]
        elif token == ORGANIZATION_KEYWORD or token == ORGANISATION_KEYWORD:
            organization = tokens[count + 1]
            if tokens[count + 1] == IS_KEYWORD:
                organization = tokens[count + 2]
                if tokens[count + 2] == LINE_KEYWORD:
                    organization = tokens[count + 2] + tokens[count + 3]
            elif organization == LINE_KEYWORD:
                organization = organization + SPACE + tokens[count + 2]
        elif token == ACCESS_KEYWORD:
            access = tokens[count + 1]
            if tokens[count + 1] == IS_KEYWORD:
                access = tokens[count + 2]
        elif token == RECORD_KEYWORD and tokens[count + 1] == KEY_KEYWORD:
            record_key = tokens[count + 2]
            if tokens[count + 2] == IS_KEYWORD:
                record_key = tokens[count + 3]
        elif (token == FILE_KEYWORD and tokens[count + 1] == STATUS_KEYWORD): 
            file_status = tokens[count + 2]
            if tokens[count + 2] == IS_KEYWORD:
                file_status = tokens[count + 3]
        elif token == STATUS_KEYWORD:
            file_status = tokens[count + 1]
            if tokens[count + 1] == IS_KEYWORD:
                file_status = tokens[count + 2]
        count = count + 1

    if assign.startswith("S-"):
        assign = assign[len("S-"):]

    writer.write(writer.indent(2) + "result = Add_File_Variable(" + SELF_REFERENCE + "_FILE_CONTROLVars, '" + tokens[1] + "','" + assign \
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
        tokens = parse_line_tokens(line, SPACE, EMPTY_STRING, True)
        if line.startswith(FD_KEYWORD) or line.startswith(SD_KEYWORD):
            context.data_division_file_record = tokens[1]
            if line.startswith(SD_KEYWORD):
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

    tokens = parse_line_tokens(line, SPACE, EMPTY_STRING, False)
    if len(tokens) == 0 or tokens[0].isnumeric() == False:
        return

    continue_data_entry(line, tokens, next_few_lines)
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
    level = context.lexical_info.level
    context.lexical_info.level = 2
    for vil in context.var_init_list:
        translate_simple_statement(vil, name, 2, context.args, context.lexical_info, writer, context)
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
    result = prep_copybook(current_line, copybook, next_few_lines)
    if result is None:
        return

    lines = result[0]

    copybook_name = result[1]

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