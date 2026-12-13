import re
from cobol_lexicon import *
from util import *
from cobol_verb_process import process_verb
from cobol_util import prep_copybook
from cobol_source import SourceLine, LineReader
from cobol_statements import (
    assemble_procedure_statement, continue_data_entry,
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
    elif tokens[0] == CLASS_KEYWORD:
        create_class_variable(tokens, name, next_few_lines, current_section, writer, context)
    elif tokens[0] == SYMBOLIC_KEYWORD:
        create_symbolic_variable(tokens, name, next_few_lines, current_section, current_line, context.args, writer, context)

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
    """Translate one DATA DIVISION line. Returns [line, section, name, current_line, consumed],
    where consumed is how many of next_few_lines belonged to this line's entry."""
    consumed = 0
    if line in DATA_DIVISION_SECTIONS:
        current_section = line
        current_line.first_line_section = True
        current_line.highest_ws_level = 99
        context.data_division_var_stack = []
        context.data_division_level_stack = []
        context.data_division_cascade_stack = []
        writer.write("# " + current_section + NEWLINE)
    else:
        tokens = parse_line_tokens(line, SPACE, EMPTY_STRING, True)
        if line.startswith(FD_KEYWORD) or line.startswith(SD_KEYWORD):
            context.data_division_file_record = tokens[1]
            if line.startswith(SD_KEYWORD):
                context.data_division_file_record = context.data_division_file_record + SORT_IDENTIFIER
        elif line.startswith(COPYBOOK_KEYWORD):
            consumed = insert_copybook(writer, line.replace(COPYBOOK_KEYWORD, EMPTY_STRING).strip(), current_line, name, current_section, next_few_lines, context)
        else:
            if line[0:2].isnumeric() == False:
                return [line, current_section, name, current_line, consumed]

            if '01  PARAMETERS.' in line:
                x = 0

            consumed = create_variable(line, current_line, name, current_section, next_few_lines, context.args, False, writer, context)

            if context.data_division_file_record != EMPTY_STRING and tokens[0].isnumeric():
                fr = tokens[1]
                if len(context.data_division_var_stack) > 0:
                    fr = context.data_division_var_stack[0]
                writer.write("# this is where we will associate the record " + tokens[1] + " to the file " + context.data_division_file_record + NEWLINE)
                writer.write(writer.indent(2) + "self._FILE_CONTROLVars = Set_File_Record(self._FILE_CONTROLVars, '" + context.data_division_file_record + "','" + fr + "')" + NEWLINE)
                context.data_division_file_record = EMPTY_STRING

    return [line, current_section, name, current_line, consumed]

def process_procedure_division_line(line: str, name: str, current_line: LexicalInfo, next_few_lines, context: TranslationContext, writer: CodeWriter):
    """Translate the PROCEDURE DIVISION statement starting at `line`. next_few_lines are
    the raw lines after it. Returns [consumed, level], where consumed is how many of
    next_few_lines belonged to the statement."""
    level = current_line.level
    statement = assemble_procedure_statement(line, next_few_lines, current_line)

    if statement.single_line:
        writer.write(writer.indent(level) + SELF_REFERENCE + "debug_line = '" + current_line.current_line_number + "'" + NEWLINE)
        level = process_verb(statement.tokens, name, True, level, context.args, current_line, next_few_lines, writer, context)
    elif statement.complete:
        if statement.tokens[0] != COBOL_VERB_WHEN and current_line.is_evaluating == False:
            writer.write(writer.indent(level) + SELF_REFERENCE + "debug_line = '" + current_line.current_line_number + "'" + NEWLINE)
        level = process_verb(statement.tokens, name, True, level, context.args, current_line, next_few_lines, writer, context)

    return [statement.consumed, level]

def check_ignore_verbs(ignore_verbs, v: str):
    if len(ignore_verbs) == 0:
        return True

    return v in ignore_verbs

def create_variable(line: str, current_line: LexicalInfo, name: str, current_section: str, next_few_lines, args, is_eib=False, writer: CodeWriter = None, context: TranslationContext = None):
    if context is None:
        raise ValueError("create_variable requires context")

    tokens = parse_line_tokens(line, SPACE, EMPTY_STRING, False)
    if len(tokens) == 0:
        return 0

    if tokens[0].isnumeric() == False:
        return 0
    
    # convert level 77 variables to level 01 variables
    # they are just level 01 variables with no children
    if tokens[0] == "77":
        tokens[0] = "01"

    cascade_data_type = current_line.cascade_data_type
    hard_cascade_type = False

    if COMP_3_KEYWORD in tokens:
        cascade_data_type = COMP_3_KEYWORD
        hard_cascade_type = True
    elif COMP_KEYWORD in tokens or BINARY_KEYWORD in tokens:
        cascade_data_type = COMP_KEYWORD
        hard_cascade_type = True
    elif COMP_5_KEYWORD in tokens:
        cascade_data_type = COMP_5_KEYWORD
        hard_cascade_type = True

    consumed = continue_data_entry(line, tokens, next_few_lines)

    if len(tokens) < 1:
        return consumed
    if len(tokens) < 2:
        tokens.append(context.next_generated_name())
        if tokens[0] == "01":
            cascade_data_type = EMPTY_STRING

    if VALUE_CLAUSE == tokens[1] or OCCURS_CLAUSE == tokens[1]:
        tokens.insert(1, context.next_generated_name())

    is_top_redefines = 'False'
    if REDEFINES_KEYWORD in tokens:
        is_top_redefines = 'True'
        if tokens[1] == REDEFINES_KEYWORD:
            tokens.insert(1, REDEFINES_KEYWORD + context.next_generated_name())
        current_line.redefines = tokens[tokens.index(REDEFINES_KEYWORD) + 1]
        current_line.redefines_level = tokens[0]
        if current_line.redefines not in context.data_division_redefines_stack:
            context.data_division_redefines_stack.append(current_line.redefines)
    elif int(tokens[0]) <= int(current_line.redefines_level):
        if len(context.data_division_redefines_stack) > 0:
            context.data_division_redefines_stack.pop()
        if len(context.data_division_redefines_stack) > 0:
            current_line.redefines = context.data_division_redefines_stack[len(context.data_division_redefines_stack) - 1]
        else:
            current_line.redefines = EMPTY_STRING
        current_line.redefines_level = tokens[0]
        if not hard_cascade_type:
            current_line.cascade_data_type = EMPTY_STRING
            current_line.cascade_init_value = EMPTY_STRING
            cascade_data_type = EMPTY_STRING
            if len(context.data_division_cascade_stack) > 0:
                context.data_division_cascade_stack.pop()
    tokens[1] = tokens[1].replace(PERIOD, EMPTY_STRING)
    tokens[0] = tokens[0].replace(PERIOD, EMPTY_STRING)

    occurs_length = 0
    index_var = EMPTY_STRING

    if len(tokens) == 2 or (PIC_CLAUSE not in tokens and POINTER_CLAUSE not in tokens):  
        new_level = tokens[0]
        while len(context.data_division_level_stack) > 0 and int(new_level) <= int(context.data_division_level_stack[len(context.data_division_level_stack) - 1]):
                context.data_division_level_stack.pop()
                context.data_division_var_stack.pop()
                if len(context.data_division_cascade_stack) > 0:
                    context.data_division_cascade_stack.pop()

        if len(context.data_division_cascade_stack) > 0:
            if context.data_division_cascade_stack[len(context.data_division_cascade_stack) - 1] != cascade_data_type and cascade_data_type not in tokens:
                cascade_data_type = context.data_division_cascade_stack[len(context.data_division_cascade_stack) - 1]

        if len(context.data_division_var_stack) == 0:
            context.data_division_level_stack.append(tokens[0])
            context.data_division_var_stack.append(tokens[1])
            context.data_division_cascade_stack.append(cascade_data_type)
            current_line.highest_var_name = context.data_division_var_stack[len(context.data_division_var_stack) - 1]
            current_line.highest_ws_level = int(context.data_division_level_stack[len(context.data_division_level_stack) - 1])
            
        if current_line.highest_var_name == EMPTY_STRING:
            current_line.highest_ws_level = int(tokens[0])
            current_line.highest_var_name = tokens[1] 
            if (tokens[1] not in context.data_division_var_stack):
                context.data_division_var_stack.append(tokens[1])
                context.data_division_level_stack.append(tokens[0])
                context.data_division_cascade_stack.append(cascade_data_type)
        elif int(tokens[0]) == int(context.data_division_level_stack[len(context.data_division_level_stack) - 1]):
            if len(context.data_division_var_stack) > 0:
                context.data_division_var_stack.pop()
            if len(context.data_division_level_stack) > 0:
                context.data_division_level_stack.pop()
            if len(context.data_division_cascade_stack) > 0:
                context.data_division_cascade_stack.pop()
            if len(context.data_division_var_stack) == 0:
                context.data_division_level_stack.append(tokens[0])
                context.data_division_var_stack.append(tokens[1])
                context.data_division_cascade_stack.append(cascade_data_type)
            current_line.highest_var_name = context.data_division_var_stack[len(context.data_division_var_stack) - 1]
            current_line.highest_ws_level = int(context.data_division_level_stack[len(context.data_division_level_stack) - 1])
            cascade_data_type = context.data_division_cascade_stack[len(context.data_division_cascade_stack) - 1]
            if tokens[1] not in context.data_division_var_stack:
                context.data_division_level_stack.append(tokens[0])
                context.data_division_var_stack.append(tokens[1])
                context.data_division_cascade_stack.append(cascade_data_type)
        elif len(context.data_division_var_stack) > 0:            
            if len(context.data_division_var_stack) == 0:
                context.data_division_var_stack.append(tokens[1])
                context.data_division_level_stack.append(tokens[0])
                context.data_division_cascade_stack.append(cascade_data_type)
            current_line.highest_var_name = context.data_division_var_stack[len(context.data_division_var_stack) - 1]
            current_line.highest_ws_level = int(context.data_division_level_stack[len(context.data_division_level_stack) - 1])
            
            if (tokens[1] not in context.data_division_var_stack):
                context.data_division_var_stack.append(tokens[1])
                context.data_division_level_stack.append(tokens[0])
                context.data_division_cascade_stack.append(cascade_data_type)

            cascade_data_type = context.data_division_cascade_stack[len(context.data_division_cascade_stack) - 1]

    elif current_line.highest_ws_level < int(tokens[0]):
        if len(context.data_division_var_stack) > 0:
            current_line.highest_var_name = context.data_division_var_stack[len(context.data_division_var_stack) - 1]
            current_line.highest_ws_level = int(tokens[0])
        context.data_division_var_stack.append(tokens[1])
        context.data_division_level_stack.append(tokens[0])
        context.data_division_cascade_stack.append(cascade_data_type)
    else:
        while len(context.data_division_var_stack) > 0:
            if int(context.data_division_level_stack[len(context.data_division_level_stack) - 1]) >= int(tokens[0]):
                if len(context.data_division_var_stack) > 0:
                    context.data_division_var_stack.pop()
                if len(context.data_division_level_stack) > 0:
                    context.data_division_level_stack.pop()
                if len(context.data_division_cascade_stack) > 0:
                    context.data_division_cascade_stack.pop()

                if len(context.data_division_var_stack) > 0:
                    current_line.highest_var_name = context.data_division_var_stack[len(context.data_division_var_stack) - 1]
                    if len(context.data_division_cascade_stack) > 0:
                        current_line.cascade_data_type = context.data_division_cascade_stack[len(context.data_division_cascade_stack) - 1]
                    
                    if hard_cascade_type:
                        current_line.cascade_data_type = cascade_data_type
                        context.data_division_cascade_stack.append(cascade_data_type)
                    else:
                        cascade_data_type = current_line.cascade_data_type
                else:
                    current_line.cascade_data_type = EMPTY_STRING
                    cascade_data_type = EMPTY_STRING
            else:
                break
        if len(context.data_division_var_stack) > 0:
            if current_line.highest_ws_level < int(tokens[0]):
                current_line.highest_var_name = context.data_division_var_stack[len(context.data_division_var_stack) - 1]
                current_line.highest_ws_level = int(context.data_division_level_stack[len(context.data_division_level_stack) - 1])
            context.data_division_level_stack.append(tokens[0])
            context.data_division_var_stack.append(tokens[1])
            context.data_division_cascade_stack.append(cascade_data_type)
        else:
            context.data_division_level_stack.append(tokens[0])
            context.data_division_var_stack.append(tokens[1])
            context.data_division_cascade_stack.append(cascade_data_type)
            current_line.highest_var_name = context.data_division_var_stack[len(context.data_division_var_stack) - 1]
            current_line.highest_ws_level = int(context.data_division_level_stack[len(context.data_division_level_stack) - 1])
    
    data_info = get_data_info(tokens)
    if len(data_info) < 1:
        data_info.append(ALPHANUMERIC_DATA_TYPE)
    if len(data_info) < 2:
        data_info.append(0)
    if len(data_info) < 3:
        data_info.append(0)
    if len(data_info) < 4:
        data_info.append(EMPTY_STRING)

    display_mask = EMPTY_STRING
    if "Z" in data_info[0] or COMMA in data_info[0]:
        display_mask = data_info[0]
        if data_info[0].startswith(DASH) or data_info[0].endswith(DASH):
            data_info[0] = NUMERIC_SIGNED_DATATYPE
        else:
            data_info[0] = NUMERIC_DATATYPE

    if cascade_data_type == COMP_KEYWORD and data_info[0] != ALPHANUMERIC_DATA_TYPE:
        data_info[3] = COMP_KEYWORD
    elif (data_info[3] == COMP_1_KEYWORD or cascade_data_type == COMP_1_KEYWORD) and data_info[0] != ALPHANUMERIC_DATA_TYPE:
        data_info[3] = COMP_1_KEYWORD
    elif (data_info[3] == COMP_2_KEYWORD or cascade_data_type == COMP_2_KEYWORD) and data_info[0] != ALPHANUMERIC_DATA_TYPE:
        data_info[3] = COMP_2_KEYWORD
    elif (data_info[3] == COMP_3_KEYWORD or cascade_data_type == COMP_3_KEYWORD) and data_info[0] != ALPHANUMERIC_DATA_TYPE:
        data_info[3] = COMP_3_KEYWORD
    elif (data_info[3] == COMP_4_KEYWORD or cascade_data_type == COMP_4_KEYWORD) and data_info[0] != ALPHANUMERIC_DATA_TYPE:
        data_info[3] = COMP_4_KEYWORD
    elif (data_info[3] == COMP_5_KEYWORD or cascade_data_type == COMP_5_KEYWORD) and data_info[0] != ALPHANUMERIC_DATA_TYPE:
        data_info[3] = COMP_5_KEYWORD

    if INDEXED_CLAUSE in tokens:
        i = tokens.index(INDEXED_CLAUSE) + 1
        if BY_KEYWORD in tokens:
            i = i + 1
        current_line.index_variables.append([tokens[i], tokens[i], "01", "_DataDivisionVars"])
        index_var = tokens[i]

    if OCCURS_CLAUSE in tokens:
        i = tokens.index(OCCURS_CLAUSE)
        occurs_length = int(tokens[i + 1])
        if len(tokens) >= i + 2:
            if tokens[i + 2] == TO_KEYWORD:
                occurs_length = int(tokens[i + 3])

    v_name = tokens[1]
    pic_clause_override = False
    if v_name == PIC_CLAUSE or v_name == "SYNC" or v_name in COMP_FIELD_TYPES:
        current_line.highest_var_name_subs = current_line.highest_var_name_subs + 1
        v_name = current_line.highest_var_name + "-SUB-" + str(current_line.highest_var_name_subs)
        pic_clause_override = True
    
    memory_name = SELF_REFERENCE + name + MEMORY
    variable_list = "_DataDivisionVars"
    if is_eib:
        memory_name = SELF_REFERENCE + EIB_MEMORY
        variable_list = EIB_VARIABLE_LIST
    writer.write(writer.indent(2) + SELF_REFERENCE + variable_list + " = Add_Variable(" + memory_name + "," + SELF_REFERENCE + variable_list + ",'" + v_name + "', " \
         + str(data_info[1]) + ", '" + data_info[0] + "','" + current_line.highest_var_name + "','" + current_line.redefines + "'," + str(occurs_length) + "," \
            + str(data_info[2]) + ",'" + data_info[3] + "','" + tokens[0] + "','" + index_var + "'," + is_top_redefines \
            + ",'" + display_mask + "')[0]" + NEWLINE)
    
    if pic_clause_override:
        current_line.highest_var_name = v_name
        context.data_division_var_stack[len(context.data_division_var_stack) - 1] = v_name

    if VALUE_CLAUSE in tokens or VALUES_CLAUSE in tokens or current_line.cascade_init_value != EMPTY_STRING:
        if current_line.cascade_init_value != EMPTY_STRING and tokens[0] != '88':
            value_index = 0
            init_val = current_line.cascade_init_value
        else:
            i = -1
            if VALUE_CLAUSE in tokens:
                i = tokens.index(VALUE_CLAUSE)
            elif VALUES_CLAUSE in tokens:
                i = tokens.index(VALUES_CLAUSE)
            value_index = i + 1
        if tokens[value_index] == IS_KEYWORD:
            value_index = tokens.index(VALUE_CLAUSE) + 2
        if value_index == len(tokens) - 1:
            init_val = tokens[value_index]
            context.var_init_list.append([COBOL_VERB_MOVE, init_val, EMPTY_STRING, v_name])
        else:
            for x in range(value_index, len(tokens) - 1):
                init_val = tokens[value_index].strip()
                if init_val.endswith(PERIOD):
                    init_val = init_val[0:len(init_val) - 1]
                if init_val.startswith(COBOL_COMMENT):
                    continue
                if init_val.startswith("X'"):
                    init_val = init_val.replace("X'", SINGLE_QUOTE + HEX_PREFIX)
                if init_val == LOW_VALUES_KEYWORD:
                    init_val = SINGLE_QUOTE + HEX_PREFIX + '00' + SINGLE_QUOTE
                if init_val == HIGH_VALUES_KEYWORD:
                    init_val = SINGLE_QUOTE + HEX_PREFIX + 'FF' + SINGLE_QUOTE
                if init_val == ALL_KEYWORD:
                    if int(data_info[1]) > 0:
                        init_val = SINGLE_QUOTE + pad_char(int(data_info[1]), tokens[value_index + 1].replace(SINGLE_QUOTE, EMPTY_STRING)) + SINGLE_QUOTE
                    else:
                        init_val = SINGLE_QUOTE + INIT_ALL_PREFIX + tokens[value_index + 1].replace(SINGLE_QUOTE, EMPTY_STRING) + SINGLE_QUOTE
                if init_val == THRU_KEYWORD:
                    is_hex = False
                    is_char = False
                    char_prefix = EMPTY_STRING
                    char_pad_len = 0
                    if tokens[value_index - 1].startswith("X'"):
                        val = int("0x" + tokens[value_index - 1].replace("X", EMPTY_STRING).replace(SINGLE_QUOTE, EMPTY_STRING), 16)
                        end = int("0x" + tokens[value_index + 1].replace("X", EMPTY_STRING).replace(SINGLE_QUOTE, EMPTY_STRING), 16)
                        is_hex = True
                    elif not tokens[value_index - 1].replace(SINGLE_QUOTE, EMPTY_STRING).isnumeric():
                        last_letter_index = find_pos_last_letter(tokens[value_index - 1].replace(SINGLE_QUOTE, EMPTY_STRING))
                        val = int(tokens[value_index - 1].replace(SINGLE_QUOTE, EMPTY_STRING)[last_letter_index:])
                        last_letter_index = find_pos_last_letter(tokens[value_index + 1].replace(SINGLE_QUOTE, EMPTY_STRING))
                        end = int(tokens[value_index + 1].replace(SINGLE_QUOTE, EMPTY_STRING)[last_letter_index:])
                        char_prefix = tokens[value_index + 1].replace(SINGLE_QUOTE, EMPTY_STRING)[0:last_letter_index]
                        char_pad_len = len(tokens[value_index - 1].replace(SINGLE_QUOTE, EMPTY_STRING)) - len(char_prefix) 
                        is_char = True
                    else:
                        val = int(tokens[value_index - 1].replace(SINGLE_QUOTE, EMPTY_STRING)) + 1
                        end = int(tokens[value_index + 1].replace(SINGLE_QUOTE, EMPTY_STRING))
                    while val < end:
                        if is_hex:
                            context.var_init_list.append([COBOL_VERB_MOVE, SINGLE_QUOTE + HEX_PREFIX + hex(val)[2:].upper() + SINGLE_QUOTE, EMPTY_STRING, v_name])
                        elif is_char:
                            context.var_init_list.append([COBOL_VERB_MOVE, SINGLE_QUOTE + char_prefix + pad_char(char_pad_len - len(str(val)), ZERO) + str(val) + SINGLE_QUOTE, EMPTY_STRING, v_name])
                        else:
                            context.var_init_list.append([COBOL_VERB_MOVE, SINGLE_QUOTE + str(val) + SINGLE_QUOTE, EMPTY_STRING, v_name])
                        
                        val = val + 1
                elif init_val == "SYNC" or init_val in COMP_FIELD_TYPES:
                    x = 0
                else:
                    context.var_init_list.append([COBOL_VERB_MOVE, init_val, EMPTY_STRING, v_name])
                value_index = value_index + 1

    if len(tokens) == 2:
        current_line.highest_var_name = tokens[1]
        current_line.highest_ws_level = int(tokens[0])

    current_line.cascade_data_type = cascade_data_type

    return consumed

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
        process_verb(vil, name, True, 2, context.args, context.lexical_info, [], writer, context)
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

_REPEATED_NUMERIC_PICTURE = re.compile(r"^(S?)(9+)(?:V(9+))?$")
_REPEATED_TEXT_PICTURE = re.compile(r"^(X+|A+)$")


def normalize_repeated_picture(picture: str):
    """[type, length, decimals] for a picture written with repeated symbols
    (99, S999V99, XXX), as for its parenthesized form (9(2), S9(3)V99, X(3));
    None for any other picture."""
    picture = picture.replace(PERIOD, EMPTY_STRING)
    match = _REPEATED_NUMERIC_PICTURE.match(picture)
    if match:
        decimals = len(match.group(3) or EMPTY_STRING)
        return [match.group(1) + "9", len(match.group(2)) + decimals, decimals]
    match = _REPEATED_TEXT_PICTURE.match(picture)
    if match:
        return [picture[0], len(picture), 0]
    return None


def get_type_length(tokens, count: int):
    length = 1
    repeated = normalize_repeated_picture(tokens[count + 1])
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
    if repeated is not None:
        type_length[0], length, decimal_length = repeated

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
    """Insert a copybook's data entries. next_few_lines are the raw lines after the
    COPY statement. Returns how many of them the COPY statement used (a REPLACING
    clause spread over several lines)."""
    result = prep_copybook(current_line, copybook, next_few_lines)
    if result is None:
        return 0

    lines = result[0]

    copybook_name = result[1]

    is_eib = False
    if copybook == EIB_COPYBOOK:
        is_eib = True

    if len(lines) > 0:
        writer.write("# Inserted Copybook: " + copybook_name + NEWLINE)

    reader = LineReader([SourceLine(line) for line in lines])
    while not reader.at_end():
        line = reader.current().text
        consumed = create_variable(line, current_line, name, current_section, reader.following_raw(), context.args, is_eib, writer, context)
        reader.advance(1 + consumed)
    writer.write(NEWLINE)
    writer.write(NEWLINE)

    if is_eib:
        writer.write(writer.indent(2) + "result = Allocate_Memory(self.EIBList,self.EIBMemory)\n")
        writer.write(writer.indent(2) + "self.EIBList = result[0]\n")
        writer.write(writer.indent(2) + "self.EIBMemory = result[1]\n")

    return result[2]