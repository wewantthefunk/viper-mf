from cobol_lexicon import *
from util import *
from codegen import CodeWriter
from translation_context import TranslationContext
from decimal import Decimal


def _handle_move(tokens, name, indent, level, args, current_line, next_few_lines, writer, context):
    text_items = context.data_division.text_items() if context.data_division is not None else set()
    process_move_verb(tokens, name, indent, level, writer, text_items)
    context.last_cmd_display = False
    current_line.last_cmd_display = False
    return level


def _handle_display(tokens, name, indent, level, args, current_line, next_few_lines, writer, context):
    process_display_verb(tokens, name, level, writer)
    context.last_cmd_display = True
    current_line.last_cmd_display = True
    return level


VERB_REGISTRY = {
    COBOL_VERB_MOVE: _handle_move,
    COBOL_VERB_DISPLAY: _handle_display,
}


def translate_simple_statement(tokens, name: str, level: int, args, current_line: LexicalInfo, writer: CodeWriter, context: TranslationContext):
    """Translate one statement that contains no other statements (MOVE, CALL,
    SET, ...). Statements with scopes, paragraphs and control flow are
    translated by cobol_procedure."""
    indent = True

    if current_line.last_cmd_display == True:
        writer.write(writer.indent(level) + "Display_Variable(self.calling_module, " + SELF_REFERENCE + name + MEMORY + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'','literal',True,True)" + NEWLINE)
        context.last_cmd_display = False
        current_line.last_cmd_display = False

    if tokens[0] == COBOL_VERB_CALL and P2C_TERMINATE in tokens[1]:
        tokens[0] = P2C_TERMINATE

    verb = tokens[0]

    if tokens[0] == EXEC_KEYWORD and tokens[1] == CICS_KEYWORD:
        verb = EXEC_KEYWORD + SPACE + CICS_KEYWORD + SPACE + tokens[2]
        if tokens[2] == HANDLE_KEYWORD:
            verb = verb + SPACE + tokens[3]
        current_line.is_cics = True

    if verb == STOP_KEYWORD:
        if len(tokens) > 1:
            if tokens[1] == RUN_KEYWORD:
                tokens[0] = tokens[0] + SPACE + RUN_KEYWORD

    if verb in VERB_REGISTRY:
        return VERB_REGISTRY[verb](tokens, name, indent, level, args, current_line, [], writer, context)

    if verb in COBOL_END_BLOCK_VERBS or verb == END_RETURN_KEYWORD:
        # an END-xxx with nothing open (scopes are handled by cobol_procedure)
        pass
    elif verb == COBOL_VERB_SET:
        ind = tokens.index(TO_KEYWORD)

        offset = 1
        start = 1
        prefix = EMPTY_STRING
        prefix2 = EMPTY_STRING

        if ADDRESS_KEYWORD in tokens:
            prefix = ADDRESS_OF_PREFIX
            prefix2 = EMPTY_STRING
            x = tokens.index(ADDRESS_KEYWORD) + 2
            if x > ind:
                offset = x - ind
            else:
                prefix = EMPTY_STRING
                prefix2 = ADDRESS_OF_PREFIX
                start = 3

        for x in range(start, ind):
            process_move_verb([COBOL_VERB_MOVE, prefix + tokens[ind + offset], TO_KEYWORD, prefix2 + tokens[x]], name, indent, level, writer)
    elif verb == COBOL_VERB_GOBACK or tokens[0] == COBOL_VERB_STOPRUN or tokens[0] == P2C_TERMINATE:
        process_exit_verbs(level, name, tokens, current_line, args, False, writer)
        
    elif verb == COBOL_VERB_INSPECT:
        process_inspect_verb(tokens, name, level, current_line, writer)
    elif verb == COBOL_VERB_CONTINUE:
        writer.write( writer.indent(level) + "x = 0" + NEWLINE)
    elif verb == COBOL_VERB_OPEN:
        process_open_verb(name, tokens, level, writer)
    elif verb == COBOL_VERB_CLOSE:
        process_close_verb(name, tokens, level, writer)
    elif verb == COBOL_VERB_WRITE:
        process_write_verb(name, level, tokens, writer)
    elif verb == COBOL_VERB_CALL:
        process_call_verb(tokens, name, indent, level, args, current_line, writer)
    elif verb == COBOL_VERB_INITIALIZE:
        process_move_verb([COBOL_VERB_MOVE, INIT_VALUE, TO_KEYWORD, tokens[1]], name, indent, level, writer)
    elif verb == COBOL_VERB_ACCEPT:
        accept_value = UNDERSCORE + UNDERSCORE + COBOL_VERB_ACCEPT + SPACE
        if len(tokens) > 2:
            if len(tokens) > 3:
                accept_value = accept_value + tokens[3]
                if len(tokens) > 4:
                    accept_value = accept_value + SPACE + tokens[4]
            else:
                x = 0

        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Set_Variable(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + tokens[1] + "','" + accept_value + "','" + tokens[1] + "')[1]" + NEWLINE)
    elif verb == CICS_VERB_ASKTIME:
        writer.write( writer.indent(level) + SELF_REFERENCE + EIB_MEMORY + " = Set_Variable(" + SELF_REFERENCE + EIB_MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'EIBTIME',get_current_time(),'EIBTIME')[1]" + NEWLINE)
        writer.write( writer.indent(level) + SELF_REFERENCE + EIB_MEMORY + " = Set_Variable(" + SELF_REFERENCE + EIB_MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'EIBDATE',format_date_cyyddd(),'EIBDATE')[1]" + NEWLINE)
        if len(tokens) > 3:
            if tokens[3].startswith("ABSTIME"):
                s = tokens[3].split(OPEN_PARENS)
                writer.write( writer.indent(level) + SELF_REFERENCE + EIB_MEMORY + " = Set_Variable(" + SELF_REFERENCE + EIB_MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + s[1].replace(CLOSE_PARENS, EMPTY_STRING) + "',milliseconds_since_1900(),'" + s[1].replace(CLOSE_PARENS, EMPTY_STRING) + "')[1]" + NEWLINE)
    elif verb == CICS_VERB_LINK or verb == CICS_VERB_XCTL:
        process_cics_link(tokens, name, indent, level, args, current_line, writer)
        if verb == CICS_VERB_XCTL:
            # add a program quit here because XCTL doesn't return control to the calling program.
            # we will emulate this behavior by quitting the program on return
            writer.write( writer.indent(level) + "sys.exit(0)" + NEWLINE)
    elif verb == CICS_VERB_HANDLE_ABEND:
        for token in tokens:
            if token.startswith(LABEL_KEYWORD):
                s = token.split(OPEN_PARENS)

                # an abend continues the program at the label, as a GO TO would
                writer.write( writer.indent(level) + SELF_REFERENCE + CLASS_ERROR_FUNCTION_MEMBER + EQUALS + "lambda: " + SELF_REFERENCE + "_run_paragraphs('" + UNDERSCORE + format(s[1].replace(CLOSE_PARENS, EMPTY_STRING)) + "', None)" + NEWLINE)
    elif verb == CICS_VERB_SEND:
        process_send_map(tokens, level, name, writer)
    elif verb == CICS_VERB_RECEIVE:
        process_receive_map(tokens, level, name, writer)
    elif verb == CICS_VERB_RETURN:
        process_cics_return(level, name, tokens, current_line, writer)
    elif verb == CICS_VERB_READQ:
        process_readq_verb(level, name, tokens, current_line, args, writer)
    elif verb == CICS_VERB_WRITEQ:
        process_writeq_verb(level, name, tokens, current_line, args, writer)
    elif verb == COBOL_VERB_STRING:
        process_string_verb(tokens, level, name, current_line, writer)
    elif verb == COBOL_VERB_SORT:
        process_sort_verb(tokens, level, name, current_line, args, writer, context)
    elif verb == COBOL_VERB_RELEASE:
        process_release_verb(tokens, level, name, current_line, writer)
    elif verb == ASSEMBLER_FAKE_VERB_GET_DD:
        process_get_dd(tokens, level, name, current_line, writer)
    else:
        writer.write( "# unknown verb " + str(tokens) + NEWLINE)
        current_line.unknown_cobol_verbs = current_line.unknown_cobol_verbs + 1

    return level

def process_open_verb(name: str, tokens: list, level: int, writer: CodeWriter):
    current_open_type = tokens[1]
    for x in range(2,len(tokens)):
        if tokens[x] in COBOL_OPEN_KEYWORDS:
            current_open_type = tokens[x]
            continue
        elif tokens[x] == PERIOD:
            continue

        if tokens[x].endswith(PERIOD):
            tokens[x] = tokens[x][0:len(tokens) - 1]

        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Open_File(" + SELF_REFERENCE + name + MEMORY +"," + SELF_REFERENCE + VARIABLES_LIST_NAME + ", self._FILE_CONTROLVars, '" + tokens[x] + "','" + current_open_type + "')" + NEWLINE)

def process_close_verb(name: str, tokens: list, level: int, writer: CodeWriter):
    current_open_type = tokens[1]
    for x in range(1,len(tokens)):
        if tokens[x] == PERIOD:
            continue
        elif tokens[x] in COBOL_VERB_LIST:
            break

        if tokens[x].endswith(PERIOD):
            tokens[x] = tokens[x][0:len(tokens) - 1]

        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Close_File(self._FILE_CONTROLVars, '" + tokens[x] + "', " + SELF_REFERENCE + name + MEMORY + ", " + SELF_REFERENCE + VARIABLES_LIST_NAME + ")" + NEWLINE)

def process_cics_return(level: int, name: str, tokens: list, current_line: LexicalInfo, writer: CodeWriter):
    func_params = "(True)"
    trans_id = SINGLE_QUOTE + EMPTY_STRING + SINGLE_QUOTE
    for t in tokens:
        if t.startswith("TRANSID"):
            trans_id = t[t.index(OPEN_PARENS) + 1:].rstrip(CLOSE_PARENS)
            if not trans_id.startswith(SINGLE_QUOTE):
                trans_id = "Get_Variable_Value(" + memory_area_for(name, trans_id) + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + trans_id + "','" + trans_id + "')"
            func_params = "(False, " + trans_id  + ")"
    writer.write( writer.indent(level) + SELF_REFERENCE + CALLING_MODULE_MEMBER + PERIOD + RETURN_CONTROL_METHOD + func_params + NEWLINE)
    writer.write( writer.indent(level) + "sys.exit(0)" + NEWLINE)
    #process_exit_verbs(level, name, [COBOL_VERB_GOBACK], current_line, args)

def process_writeq_verb(level: int, name: str, tokens, current_line: LexicalInfo, args, writer: CodeWriter):
    queue = EMPTY_STRING
    data = EMPTY_STRING
    resp = EMPTY_STRING
    for token in tokens:
        if token.startswith(QUEUE_KEYWORD):
            t = token.split(OPEN_PARENS)
            queue = t[1].replace(CLOSE_PARENS, EMPTY_STRING)
            if not queue.startswith(SINGLE_QUOTE):
                queue = "Get_Variable_Value(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + queue + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + queue + SINGLE_QUOTE + CLOSE_PARENS
        elif token.startswith(FROM_KEYWORD):
            t = token.split(OPEN_PARENS)
            data = t[1].replace(CLOSE_PARENS, EMPTY_STRING)
            if not data.startswith(SINGLE_QUOTE):
                data = "Get_Variable_Value(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + data + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + data + SINGLE_QUOTE + CLOSE_PARENS    
        elif token.startswith(RESP_KEYWORD):
            t = token.split(OPEN_PARENS)
            resp = t[1].replace(CLOSE_PARENS, EMPTY_STRING)

    writer.write( writer.indent(level) + "r = self.calling_module.writeq(" + queue + COMMA + data + CLOSE_PARENS + NEWLINE)
    
    if resp != EMPTY_STRING:
        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Set_Variable(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + resp + SINGLE_QUOTE + COMMA + "r[1],'" + resp + SINGLE_QUOTE + CLOSE_PARENS + "[1]" + NEWLINE)

    return

def process_readq_verb(level: int, name: str, tokens, current_line: LexicalInfo, args, writer: CodeWriter):
    queue = EMPTY_STRING
    item = "1"
    into = EMPTY_STRING
    resp = EMPTY_STRING
    for token in tokens:
        if token.startswith(QUEUE_KEYWORD):
            t = token.split(OPEN_PARENS)
            queue = t[1].replace(CLOSE_PARENS, EMPTY_STRING)
            if not queue.startswith(SINGLE_QUOTE):
                queue = "Get_Variable_Value(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + queue + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + queue + SINGLE_QUOTE + CLOSE_PARENS
        elif token.startswith(ITEM_KEYWORD):
            t = token.split(OPEN_PARENS)
            item = t[1].replace(CLOSE_PARENS, EMPTY_STRING)
            if not item.isnumeric():
                item = "Get_Variable_Value(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + item + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + item + SINGLE_QUOTE + CLOSE_PARENS
            item = item + " - 1"
        elif token.startswith(INTO_KEYWORD):
            t = token.split(OPEN_PARENS)
            into = t[1].replace(CLOSE_PARENS, EMPTY_STRING)
        elif token.startswith(RESP_KEYWORD):
            t = token.split(OPEN_PARENS)
            resp = t[1].replace(CLOSE_PARENS, EMPTY_STRING)

    writer.write( writer.indent(level) + "r = self.calling_module.readq(" + queue + COMMA + item + CLOSE_PARENS + NEWLINE)

    if into != EMPTY_STRING:
        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Set_Variable(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + into + SINGLE_QUOTE + COMMA + "r[0],'" + into + SINGLE_QUOTE + CLOSE_PARENS + "[1]" + NEWLINE)
    
    if resp != EMPTY_STRING:
        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Set_Variable(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + resp + SINGLE_QUOTE + COMMA + "r[1],'" + resp + SINGLE_QUOTE + CLOSE_PARENS + "[1]" + NEWLINE)
    
    return

def process_get_dd(tokens, level: int, name: str, current_line: LexicalInfo, writer: CodeWriter):
    writer.write( writer.indent(level) + "result = self.calling_module.get_dd_value(Get_Variable_Value(self.GETDSNSMemory,self.variables_list,'" + tokens[1] + "','" + tokens[1] + "'))" + NEWLINE)
    process_move_verb([COBOL_VERB_MOVE, '1', TO_KEYWORD, tokens[3]], name, True, level, writer)
    writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + EQUALS + "Set_Variable(" + SELF_REFERENCE + name + MEMORY + COMMA \
                + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + tokens[2] + OPEN_PARENS + tokens[3] + CLOSE_PARENS + SINGLE_QUOTE + COMMA + "result" \
                + COMMA + SINGLE_QUOTE + tokens[2] + OPEN_PARENS + tokens[3] + CLOSE_PARENS  + SINGLE_QUOTE + CLOSE_PARENS + OPEN_BRACKET + '1' + CLOSE_BRACKET + NEWLINE) 
    return

def process_write_verb(name, level, tokens, writer: CodeWriter):
    if FROM_KEYWORD not in tokens:
        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Write_File(self._FILE_CONTROLVars," + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SELF_REFERENCE + name + MEMORY + COMMA + " '" + tokens[1] + "')" + NEWLINE)
    else:
        idx = tokens.index(FROM_KEYWORD)
        process_move_verb([COBOL_VERB_MOVE, tokens[idx + 1], TO_KEYWORD, tokens[1]], name, True, level, writer)
        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Write_File(self._FILE_CONTROLVars," + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SELF_REFERENCE + name + MEMORY + COMMA + " '" + tokens[1] + "')" + NEWLINE)

def process_release_verb(tokens, level: int, name: str, current_line: LexicalInfo, writer: CodeWriter):
    writer.write( writer.indent(level) + "Append_Data_To_File(self._FILE_CONTROLVars, '" + tokens[1] + "', Get_Variable_Value(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + tokens[1] + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + tokens[1] + SINGLE_QUOTE + CLOSE_PARENS + CLOSE_PARENS + NEWLINE)
    return

def process_sort_verb(tokens, level: int, name: str, current_line: LexicalInfo, args, writer: CodeWriter, context: TranslationContext):
    input_index = 0
    output_index = 0
    end_of_key_index = 0
    thru_tokens = []

    ascending = True

    if tokens[2] == DESCENDING_KEYWORD:
        ascending = False

    if OUTPUT_KEYWORD in tokens:
        output_index = tokens.index(OUTPUT_KEYWORD)

    if INPUT_KEYWORD in tokens:
        input_index = tokens.index(INPUT_KEYWORD)
        end_of_key_index = input_index
        if tokens[input_index + 1] == PROCEDURE_KEYWORD:
            input_index = input_index + 1
        if tokens[input_index + 1] == IS_KEYWORD:
            input_index = input_index + 1

        if THRU_KEYWORD in tokens:
            end_index = output_index
            if output_index < input_index:
                end_index = len(tokens)
            thru_index = tokens.index(THRU_KEYWORD, input_index, end_index)
            thru_tokens.append(THRU_KEYWORD)
            thru_tokens.append(tokens[thru_index + 1])

        from cobol_procedure import perform_call
        writer.write(writer.indent(level) + perform_call(tokens[input_index + 1], thru_tokens[1] if thru_tokens else tokens[input_index + 1]) + NEWLINE)

        writer.write( writer.indent(level) + "# sort the records\n")
        key_fields = OPEN_BRACKET
        for x in range(3,end_of_key_index):
            if x > 3:
                key_fields = key_fields + COMMA
            key_fields = key_fields + SINGLE_QUOTE + tokens[x] + SINGLE_QUOTE
        key_fields = key_fields + CLOSE_BRACKET
        writer.write( writer.indent(level) + "key_fields = " + key_fields + NEWLINE)
        writer.write( writer.indent(level) + "Sort_File(self._FILE_CONTROLVars,self." + VARIABLES_LIST_NAME + ",'" + tokens[1] + SINGLE_QUOTE + COMMA + "key_fields)\n")


        if OUTPUT_KEYWORD in tokens:
            thru_tokens = []
            output_index = tokens.index(OUTPUT_KEYWORD)
            if tokens[output_index + 1] == PROCEDURE_KEYWORD:
                output_index = output_index + 1
            if tokens[output_index + 1] == IS_KEYWORD:
                output_index = output_index + 1

            if THRU_KEYWORD in tokens:
                thru_index = tokens.index(THRU_KEYWORD, output_index)
                thru_tokens.append(THRU_KEYWORD)
                thru_tokens.append(tokens[thru_index + 1])

            writer.write(writer.indent(level) + perform_call(tokens[output_index + 1], thru_tokens[1] if thru_tokens else tokens[output_index + 1]) + NEWLINE)
    elif USING_KEYWORD in tokens:
        using_index = tokens.index(USING_KEYWORD)
        giving_index = tokens.index(GIVING_KEYWORD)
        writer.write( writer.indent(level) + "Open_File(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SELF_REFERENCE + "_FILE_CONTROLVars,'" + tokens[using_index + 1] + "','INPUT',True)" + NEWLINE)
        writer.write( writer.indent(level) + "Open_File(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SELF_REFERENCE + "_FILE_CONTROLVars,'" + tokens[giving_index + 1] + "','OUTPUT',True)" + NEWLINE)
        writer.write( writer.indent(level) + "work_rec = Get_Sort_Record_Name(self._FILE_CONTROLVars,'" + tokens[using_index + 1] + "')\n")
        writer.write( writer.indent(level) + "out_rec = Get_Sort_Record_Name(self._FILE_CONTROLVars,'" + tokens[giving_index + 1] + "')\n")
        writer.write( writer.indent(level) + "sort_rec = Get_Sort_Record_Name(self._FILE_CONTROLVars,'" + tokens[1] + "')\n")
        writer.write( writer.indent(level) + "seof = False\n")
        writer.write( writer.indent(level) + "while not seof:" + NEWLINE) 
        writer.write( writer.indent(level + 1) + "r_res = Read_File(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + "_FILE_CONTROLVars" + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + tokens[using_index + 1] + SINGLE_QUOTE + CLOSE_PARENS + NEWLINE)
        writer.write( writer.indent(level + 1) + "seof = r_res[0]\n")
        writer.write( writer.indent(level + 1) + "if seof:\n")
        writer.write( writer.indent(level + 2) + "break\n")
        writer.write( writer.indent(level + 1) + "self." + name + MEMORY + "= r_res[1]\n")
        writer.write( writer.indent(level + 1) + "Append_Data_To_File(self._FILE_CONTROLVars,sort_rec,Get_Variable_Value(self." + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ",work_rec,work_rec))\n")
        writer.write( writer.indent(level) + "Sort_File(self._FILE_CONTROLVars,self." + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + tokens[1] + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + tokens[3] + "')" + NEWLINE)
        writer.write( writer.indent(level) + "sort_array = Get_Sort_Array(" + SELF_REFERENCE + "_FILE_CONTROLVars,'" + tokens[1] + "')" + NEWLINE)
        writer.write( writer.indent(level) + "for rec in sort_array:\n")
        writer.write( writer.indent(level + 1) + "self." + name + MEMORY + " = Set_Variable(self." + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ", out_rec, rec, out_rec)[1]\n")
        writer.write( writer.indent(level + 1) + "self." + name + MEMORY + " = Write_File(self._FILE_CONTROLVars,self." + VARIABLES_LIST_NAME + COMMA + SELF_REFERENCE + name + MEMORY  + ",out_rec)\n")
        writer.write( writer.indent(level) + "Close_File(" + SELF_REFERENCE + "_FILE_CONTROLVars,'" + tokens[using_index + 1] + "')" + NEWLINE)
        writer.write( writer.indent(level) + "Close_File(" + SELF_REFERENCE + "_FILE_CONTROLVars,'" + tokens[giving_index + 1] + "')" + NEWLINE)

    return 

def process_string_verb(tokens, level: int, name: str, current_line: LexicalInfo, writer: CodeWriter):

    into_index = tokens.index(INTO_KEYWORD)

    target = tokens[into_index + 1]

    string_list = EMPTY_STRING

    indices = [i for i, x in enumerate(tokens) if x == DELIMITED_KEYWORD]

    for x in range(0, len(indices)):
        start_at = 1
        end_at = indices[x]
        if tokens[end_at + 1] == BY_KEYWORD:
            end_at = end_at + 1
        for y in range(start_at, end_at):
            if y > start_at:
                string_list = string_list + COMMA
            var_name = DOUBLE_QUOTE + tokens[y] + DOUBLE_QUOTE
            delim_by = tokens[end_at + 1]
            if tokens[y].startswith(SINGLE_QUOTE):
                var_name = tokens[y]
                delim_by = 'LITERAL'

            string_list = string_list + OPEN_BRACKET + var_name + COMMA + DOUBLE_QUOTE + delim_by + DOUBLE_QUOTE + CLOSE_BRACKET

    build_string_func = "Build_String(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA \
        + DOUBLE_QUOTE + target + DOUBLE_QUOTE + COMMA + OPEN_BRACKET + string_list + CLOSE_BRACKET + CLOSE_PARENS
    writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + SPACE + EQUALS + SPACE + build_string_func + NEWLINE)
    writer.write( writer.indent(level) + "x = 0" + NEWLINE)
    return

def memory_area_for(name: str, variable: str) -> str:
    """The memory a variable lives in: the EIB, the special registers
    (RETURN-CODE, SORT-RETURN) or the program's own memory."""
    if variable in EIB_VARIABLES:
        return SELF_REFERENCE + EIB_MEMORY
    if variable in SPECIAL_REGISTERS_VARIABLES:
        return SELF_REFERENCE + "SPECIALREGISTERSMemory"
    return SELF_REFERENCE + name + MEMORY


def using_values_expression(name: str, args) -> str:
    """The Python list of the program's PROCEDURE DIVISION USING values, which a
    program hands back to its caller (BY REFERENCE)."""
    result = OPEN_BRACKET
    c = 0
    for a in args:
        if c > 3:
            result = result + COMMA + SPACE
        if c > 2:
            memory_area = SELF_REFERENCE + name + MEMORY
            if a in EIB_VARIABLES:
                memory_area = SELF_REFERENCE + EIB_MEMORY
            elif a in SPECIAL_REGISTERS_VARIABLES:
                memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
            result = result + "Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + a + "','" + a + "')"
        c = c + 1
    return result + CLOSE_BRACKET


def process_exit_verbs(level: int, name: str, tokens, current_line: LexicalInfo, args, skip_except_block=False, writer: CodeWriter = None):
    """STOP RUN, GOBACK and EXIT statements. Also used, with skip_except_block=True,
    to end a paragraph or a GO TO: those return from the paragraph."""
    is_statement = not skip_except_block
    raises = is_statement and tokens[0] in [P2C_TERMINATE, COBOL_VERB_STOPRUN, COBOL_VERB_GOBACK]
    if tokens[0] == P2C_TERMINATE or (len(tokens) > 1 and tokens[0] == STOP_KEYWORD + SPACE + RUN_KEYWORD):
        writer.write( writer.indent(level) + "#inform calling module that termination has happened" + NEWLINE)
        writer.write( writer.indent(level) + SELF_REFERENCE + "calling_module.terminate_on_callback()" + NEWLINE)

    if raises and tokens[0] == COBOL_VERB_GOBACK:
        # return from the program: unwinds every PERFORM up to this program's main()
        writer.write( writer.indent(level) + "raise GoBack()" + NEWLINE)
    elif raises:
        # end the run unit: unwinds every PERFORM and CALL up to whatever started the run
        writer.write( writer.indent(level) + "raise StopRun(" + using_values_expression(name, args) + ", self.get_return_code())" + NEWLINE)
    else:
        t_level = level
        if current_line.last_known_paragraph != EMPTY_STRING:
            t_level = t_level + 1
            writer.write( writer.indent(level) + "if fallthru:" + NEWLINE)
            writer.write( writer.indent(level + 1) + "self.fallthrough('" + current_line.last_known_paragraph + SINGLE_QUOTE + CLOSE_PARENS + NEWLINE)
            writer.write( writer.indent(level) + "else:" + NEWLINE)
        writer.write( writer.indent(t_level) + "return")

        if tokens[0] == COBOL_VERB_GOBACK or tokens[0] == COBOL_VERB_STOPRUN or tokens[0] == P2C_TERMINATE:
            level = BASE_LEVEL
            writer.write( SPACE + using_values_expression(name, args))

        writer.write( NEWLINE)

    # A raise can sit anywhere (inside an IF, say): the try block it is in stays
    # open, and the next paragraph header or the class footer closes it.
    if not skip_except_block and not raises:
        writer.write( writer.indent(level - 1) + PYTHON_EXCEPT_STATEMENT + NEWLINE)
        writer.write( writer.indent(level) + SELF_REFERENCE + MAIN_ERROR_FUNCTION + OPEN_PARENS + "e" + CLOSE_PARENS + NEWLINE)
        current_line.needs_except_block = False

    return

def process_receive_map(tokens, level: int, name: str, writer: CodeWriter):
    set_result_statements = EMPTY_STRING
    map_name = EMPTY_STRING
    map_name_get = EMPTY_STRING
    into_statement = EMPTY_STRING
    for token in tokens:
        if token.startswith("MAP"):
            s = token.split(OPEN_PARENS)
            map_name = s[1].replace(CLOSE_PARENS, EMPTY_STRING)[:len(s[1].replace(CLOSE_PARENS, EMPTY_STRING)) - 1] + 'I' + SINGLE_QUOTE
            if map_name.startswith(SINGLE_QUOTE) == False:
                memory_area = SELF_REFERENCE + name + MEMORY
                if map_name in EIB_VARIABLES:
                    memory_area = SELF_REFERENCE + EIB_MEMORY
                elif map_name in SPECIAL_REGISTERS_VARIABLES:
                    memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
                map_name_get = "Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + map_name + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + map_name + SINGLE_QUOTE + CLOSE_PARENS + PLUS_SIGN + "'I'"
            else:
                map_name_get = map_name
        elif token.startswith("INTO"):
            s = token.split(OPEN_PARENS)
            response_name = s[1].replace(CLOSE_PARENS, EMPTY_STRING).strip()
            memory_area = SELF_REFERENCE + name + MEMORY
            if response_name in EIB_VARIABLES:
                memory_area = SELF_REFERENCE + EIB_MEMORY
            elif response_name in SPECIAL_REGISTERS_VARIABLES:
                memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
            if map_name.replace(SINGLE_QUOTE, EMPTY_STRING).strip() != response_name:
                into_statement = memory_area + " = Set_Variable(" + memory_area + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + response_name + "', Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + map_name + COMMA + map_name + ") ,'" + response_name + "')[1]" + NEWLINE
        elif token.startswith("RESP"):
            s = token.split(OPEN_PARENS)
            response_name = s[1].replace(CLOSE_PARENS, EMPTY_STRING)
            memory_area = SELF_REFERENCE + name + MEMORY
            if response_name in EIB_VARIABLES:
                memory_area = SELF_REFERENCE + EIB_MEMORY
            elif response_name in SPECIAL_REGISTERS_VARIABLES:
                memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
            set_result_statements = memory_area + " = Set_Variable(" + memory_area + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + response_name + "', result ,'" + response_name + "')[1]" + NEWLINE
    writer.write( writer.indent(level) + "if " + SELF_REFERENCE + CALLING_MODULE_MEMBER + " != None:" + NEWLINE)
    writer.write( writer.indent(level + 1) + SELF_REFERENCE + name + MEMORY + SPACE + EQUALS + SPACE + "Get_All_Variables(self, " + SELF_REFERENCE + CALLING_MODULE_MEMBER + COMMA + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + map_name_get + CLOSE_PARENS + NEWLINE)
    if set_result_statements != EMPTY_STRING:
        writer.write( writer.indent(level + 1) + "result = 0" + NEWLINE) 
        writer.write( writer.indent(level + 1) + set_result_statements)     
    if into_statement != EMPTY_STRING:
           writer.write( writer.indent(level + 1) + into_statement)  
    return
    

def process_send_map(tokens, level: int, name: str, writer: CodeWriter):
    map_name = EMPTY_STRING
    map_only = 'False'
    data_only = 'False'
    data = "''"
    set_result_statements = EMPTY_STRING
    for token in tokens:
        if token.startswith("TEXT"):
            map_name = "'text'"
        elif token.startswith("MAP"):
            s = token.split(OPEN_PARENS)
            map_name = s[1].replace(CLOSE_PARENS, EMPTY_STRING)
            if map_name.startswith(SINGLE_QUOTE) == False:
                memory_area = SELF_REFERENCE + name + MEMORY
                if map_name in EIB_VARIABLES:
                    memory_area = SELF_REFERENCE + EIB_MEMORY
                elif map_name in SPECIAL_REGISTERS_VARIABLES:
                    memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
                map_name = "Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + map_name + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + map_name + SINGLE_QUOTE + CLOSE_PARENS
        elif token == "MAPONLY":
            map_only = 'True'
        elif token == "DATAONLY":
            data_only = 'True'
        elif token.startswith("RESP"):
            s = token.split(OPEN_PARENS)
            response_name = s[1].replace(CLOSE_PARENS, EMPTY_STRING)
            memory_area = SELF_REFERENCE + name + MEMORY
            if response_name in EIB_VARIABLES:
                memory_area = SELF_REFERENCE + EIB_MEMORY
            elif response_name in SPECIAL_REGISTERS_VARIABLES:
                memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
            set_result_statements = memory_area + " = Set_Variable(" + memory_area + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + response_name + "', result ,'" + response_name + "')[1]" + NEWLINE
        elif token.startswith("FROM"):
            s = token.split(OPEN_PARENS)
            memory_area = SELF_REFERENCE + name + MEMORY
            if s[1].replace(CLOSE_PARENS, EMPTY_STRING) in EIB_VARIABLES:
                memory_area = SELF_REFERENCE + EIB_MEMORY
            elif s[1].replace(CLOSE_PARENS, EMPTY_STRING) in SPECIAL_REGISTERS_VARIABLES:
                memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
            data = "Get_Variable_Value(" + memory_area+ COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + s[1].replace(CLOSE_PARENS, EMPTY_STRING) + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + s[1].replace(CLOSE_PARENS, EMPTY_STRING) + SINGLE_QUOTE + CLOSE_PARENS

    writer.write( writer.indent(level) + "if " + SELF_REFERENCE + CALLING_MODULE_MEMBER + " != None:" + NEWLINE)
    writer.write( writer.indent(level + 1) + "result = " + SELF_REFERENCE + CALLING_MODULE_MEMBER +".build_map(self," + map_name + COMMA + data + COMMA + map_only + COMMA + data_only + CLOSE_PARENS + NEWLINE)
    if set_result_statements != EMPTY_STRING:
        writer.write( writer.indent(level + 1) + set_result_statements)
    return

def write_return_code_copy(called_object: str, level: int, writer: CodeWriter):
    """RETURN-CODE belongs to the run unit: after a CALL the caller has the
    value the called program left in it."""
    writer.write( writer.indent(level) + SELF_REFERENCE + "SPECIALREGISTERSMemory = Set_Variable(" + SELF_REFERENCE + "SPECIALREGISTERSMemory," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'RETURN-CODE', " + called_object + ".get_return_code(),'RETURN-CODE')[1]" + NEWLINE)


def process_call_verb(tokens, name: str, indent: bool, level: int, args, current_line: LexicalInfo, writer: CodeWriter):
    if tokens[len(tokens) - 1] != PERIOD:
        tokens.append(PERIOD)
    using_args = EMPTY_STRING
    comm_area_args = SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + OPEN_BRACKET
    params = []
    all_params = []
    quoted = EMPTY_STRING
    pass_by_content = False

    if (len(tokens) > 2 and tokens[2] == USING_KEYWORD):
        start = 3
        if tokens[3] == CONTENT_KEYWORD:
            start = 4
            pass_by_content = True
        for x in range(start,len(tokens) - 1):
            params = parse_line_tokens(tokens[x], COMMA, EMPTY_STRING, False)
            all_params.extend(params)
            param_count = 0
            if x > start:
                using_args = using_args + COMMA
                comm_area_args = comm_area_args + COMMA
            for param in params:
                if param_count > 0:
                    using_args = using_args + COMMA
                    comm_area_args = comm_area_args + COMMA
                param_count = param_count + 1
                if tokens[3] == CONTENT_KEYWORD:
                    if param.startswith("X'"):
                        param = param.replace("X'", "'" + HEX_PREFIX)
                    using_args = using_args + param
                    comm_area_args = OPEN_BRACKET
                else:
                    memory_area = SELF_REFERENCE + name + MEMORY
                    if param in EIB_VARIABLES:
                        memory_area = SELF_REFERENCE + EIB_MEMORY
                    elif param in SPECIAL_REGISTERS_VARIABLES:
                        memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
                    using_args = using_args + quoted + "Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + param + "','" + param + "',True)" + quoted
                    comm_area_args = comm_area_args + SINGLE_QUOTE + param + SINGLE_QUOTE

    called_program = tokens[1].replace(SINGLE_QUOTE, EMPTY_STRING)

    writer.write( writer.indent(level) + "call_result = None" + NEWLINE)
    
    if tokens[1].startswith(SINGLE_QUOTE):   
        mod_name = tokens[1].replace(SINGLE_QUOTE, EMPTY_STRING)
        if mod_name not in current_line.import_statement:     
            current_line.import_statement.append(mod_name)
        comm_area_args = comm_area_args + CLOSE_BRACKET + COMMA + SINGLE_QUOTE + called_program + SINGLE_QUOTE
        writer.write( writer.indent(level) + called_program + "_obj = " + called_program + "Class()" + NEWLINE)
        writer.write( writer.indent(level) + SELF_REFERENCE + EIB_MEMORY + " = Build_Comm_Area" + OPEN_PARENS + SINGLE_QUOTE + \
            called_program + SINGLE_QUOTE + COMMA + OPEN_BRACKET + using_args + CLOSE_BRACKET + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + \
                SELF_REFERENCE + EIB_MEMORY + COMMA + "Get_Variable_Value(" + SELF_REFERENCE + EIB_MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + \
                COMMA + "'EIBTERM'" + COMMA + "'EIBTERM'" + CLOSE_PARENS + COMMA + "Get_Variable_Value(" + SELF_REFERENCE + EIB_MEMORY + COMMA + SELF_REFERENCE + \
                VARIABLES_LIST_NAME + COMMA + "'EIBTRANS'" + COMMA + "'EIBTRANS'" + CLOSE_PARENS + CLOSE_PARENS + NEWLINE)
        writer.write( writer.indent(level) + "sig_args = inspect.signature(" + called_program + "_obj.main)" + NEWLINE)
        writer.write( writer.indent(level) + "cargs = Translate_Arguments" + OPEN_PARENS + "str(sig_args)" + COMMA + OPEN_BRACKET + using_args + CLOSE_BRACKET + CLOSE_PARENS + NEWLINE)
        if using_args == EMPTY_STRING:
            using_args = "None"
        writer.write( writer.indent(level) + "if cargs != '':" + NEWLINE)
        writer.write( writer.indent(level + 1) + "call_result = " + called_program + "_obj.main" + OPEN_PARENS + "self," + using_args + CLOSE_PARENS + NEWLINE)
        writer.write( writer.indent(level) + "else:" + NEWLINE)
        writer.write( writer.indent(level + 1) + "call_result = " + called_program + "_obj.main" + OPEN_PARENS + "self" + CLOSE_PARENS + NEWLINE)
        writer.write( writer.indent(level) + "if self.terminate:" + NEWLINE)
        writer.write( writer.indent(level + 1) + SELF_REFERENCE + "calling_module.terminate_on_callback()" + NEWLINE)
        writer.write( writer.indent(level + 1) + "return" + NEWLINE)
        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Retrieve_Comm_Area" + OPEN_PARENS + comm_area_args + CLOSE_PARENS + NEWLINE)
        write_return_code_copy(called_program + "_obj", level, writer)
    else:
        comm_area_args = comm_area_args + CLOSE_BRACKET + COMMA + "module_name"
        memory_area = SELF_REFERENCE + name + MEMORY
        if tokens[1] in EIB_VARIABLES:
            memory_area = SELF_REFERENCE + EIB_MEMORY
        elif tokens[1] in SPECIAL_REGISTERS_VARIABLES:
            memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
        writer.write( writer.indent(level) + "module_name = Get_Variable_Value(" + memory_area + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + tokens[1] + "','" + tokens[1] + "')" + NEWLINE)
        writer.write( writer.indent(level) + SELF_REFERENCE + EIB_MEMORY + " = Build_Comm_Area" + OPEN_PARENS + \
            "Get_Variable_Value(" + SELF_REFERENCE + name + MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + called_program + SINGLE_QUOTE \
                + COMMA + SINGLE_QUOTE + called_program + SINGLE_QUOTE + CLOSE_PARENS + COMMA + OPEN_BRACKET + using_args + CLOSE_BRACKET + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + \
                SELF_REFERENCE + EIB_MEMORY + COMMA + "Get_Variable_Value(" + SELF_REFERENCE + EIB_MEMORY + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + \
                COMMA + "'EIBTERM'" + COMMA + "'EIBTERM'" + CLOSE_PARENS + COMMA + "Get_Variable_Value(" + SELF_REFERENCE + EIB_MEMORY + COMMA + SELF_REFERENCE + \
                VARIABLES_LIST_NAME + COMMA + "'EIBTRANS'" + COMMA + "'EIBTRANS'" + CLOSE_PARENS + CLOSE_PARENS + NEWLINE)
        writer.write( writer.indent(level) + "module = importlib.import_module(module_name)" + NEWLINE)
        writer.write( writer.indent(level) + "module_class = getattr(module, module_name + 'Class')" + NEWLINE)
        writer.write( writer.indent(level) + "module_instance = module_class()" + NEWLINE)
        writer.write( writer.indent(level) + "sig_args = inspect.signature(module_instance.main)" + NEWLINE)
        writer.write( writer.indent(level) + "cargs = Translate_Arguments" + OPEN_PARENS + "str(sig_args)" + COMMA + OPEN_BRACKET + using_args + CLOSE_BRACKET + CLOSE_PARENS + NEWLINE)
        if using_args == EMPTY_STRING:
            using_args = "None"
        writer.write( writer.indent(level) + "if cargs != '':" + NEWLINE)
        writer.write( writer.indent(level + 1) + "call_result = module_instance.main" + OPEN_PARENS + "self," + using_args + CLOSE_PARENS + NEWLINE)
        writer.write( writer.indent(level) + "else:" + NEWLINE)
        writer.write( writer.indent(level + 1) + "call_result = module_instance.main" + OPEN_PARENS + "self" + CLOSE_PARENS + NEWLINE)
        writer.write( writer.indent(level) + "if self.terminate:" + NEWLINE)
        writer.write( writer.indent(level + 1) + "return" + NEWLINE)
        writer.write( writer.indent(level) + SELF_REFERENCE + name + MEMORY + " = Retrieve_Comm_Area" + OPEN_PARENS + comm_area_args + CLOSE_PARENS + NEWLINE)
        write_return_code_copy("module_instance", level, writer)
    writer.write( writer.indent(level) + "if call_result != None and str(sig_args) != '()':" + NEWLINE)
    # BY REFERENCE: the called program hands back its USING values, in order
    if pass_by_content or not all_params:
        writer.write( writer.indent(level + 1) + "pass" + NEWLINE)
    else:
        memory = SELF_REFERENCE + name + MEMORY
        writer.write( writer.indent(level + 1) + "for param, value in zip([" + COMMA.join(SINGLE_QUOTE + p + SINGLE_QUOTE for p in all_params) + "], call_result):" + NEWLINE)
        writer.write( writer.indent(level + 2) + memory + " = Set_Variable(" + memory + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",param,value,param)[1]" + NEWLINE)
    return

def process_cics_link(tokens, name, indent, level, args, current_line, writer: CodeWriter):
    new_tokens = [COBOL_VERB_CALL, '', USING_KEYWORD, '', PERIOD]
    count = 0
    for token in tokens:
        if token.startswith(PROGRAM_KEYWORD):
            s = token.split(OPEN_PARENS)
            new_tokens[1] = s[1].replace(CLOSE_PARENS, EMPTY_STRING)
        elif token.startswith(COMMAREA_KEYWORD):
            s = token.split(OPEN_PARENS)
            new_tokens[3] = s[1].replace(CLOSE_PARENS, EMPTY_STRING)
        elif token.startswith(LENGTH_KEYWORD):
            s = token.split(OPEN_PARENS)

        count = count + 1
    
    process_call_verb(new_tokens, name, indent, level, args, current_line, writer)

    return

INSPECT_REPLACING_MODES = [ALL_KEYWORD, "LEADING", FIRST_KEYWORD, CHARACTERS_KEYWORD]
INSPECT_REGION_KEYWORDS = ["BEFORE", "AFTER"]
INSPECT_FIGURATIVE_CONSTANTS = {
    SPACE_KEYWORD: " ", SPACES_KEYWORD: " ",
    ZERO_KEYWORD: "0", ZEROS_KEYWORD: "0", "ZEROES": "0",
    "LOW-VALUE": "\x00", LOW_VALUES_KEYWORD: "\x00",
    "HIGH-VALUE": "\xff", HIGH_VALUES_KEYWORD: "\xff",
    "QUOTE": DOUBLE_QUOTE, "QUOTES": DOUBLE_QUOTE,
}


def inspect_operand(token: str, name: str):
    """The Python expression for an INSPECT operand, or None if it isn't supported."""
    if token.startswith(SINGLE_QUOTE) and token.endswith(SINGLE_QUOTE) and len(token) > 1:
        return repr(token[1:-1].replace(SINGLE_QUOTE + SINGLE_QUOTE, SINGLE_QUOTE))
    if token in INSPECT_FIGURATIVE_CONSTANTS:
        return repr(INSPECT_FIGURATIVE_CONSTANTS[token])
    if token == PERIOD or token.startswith("X" + SINGLE_QUOTE) or SINGLE_QUOTE in token:
        return None
    return "str(Get_Variable_Value(" + SELF_REFERENCE + name + MEMORY + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + token + "','" + token + "',True))"


def parse_inspect_replacing(tokens, start: int, name: str):
    """Parse the REPLACING phrases starting at tokens[start]: returns a list of
    (mode, from-expression, to-expression), or None if a phrase is not supported."""
    phrases = []
    i = start
    mode = None
    while i < len(tokens):
        token = tokens[i]
        if token in INSPECT_REPLACING_MODES:
            mode = token
            i = i + 1
            continue
        if token in INSPECT_REGION_KEYWORDS:
            return None
        if mode is None:
            return None
        if mode == CHARACTERS_KEYWORD:
            if token != BY_KEYWORD or i + 1 >= len(tokens):
                return None
            replacement = inspect_operand(tokens[i + 1], name)
            if replacement is None:
                return None
            phrases.append((mode, "''", replacement))
            i = i + 2
        else:
            if i + 2 >= len(tokens) or tokens[i + 1] != BY_KEYWORD:
                return None
            original = inspect_operand(token, name)
            replacement = inspect_operand(tokens[i + 2], name)
            if original is None or replacement is None:
                return None
            phrases.append((mode, original, replacement))
            i = i + 3
        # the statement ends unless another phrase (or another pair for this mode) follows
        if i >= len(tokens) or tokens[i] == PERIOD:
            break
        next_token = tokens[i]
        if next_token in INSPECT_REPLACING_MODES or next_token in INSPECT_REGION_KEYWORDS:
            continue
        if mode != CHARACTERS_KEYWORD and i + 1 < len(tokens) and tokens[i + 1] == BY_KEYWORD:
            continue
        break
    return phrases if len(phrases) > 0 else None


INSPECT_TALLYING_MODES = [ALL_KEYWORD, "LEADING", CHARACTERS_KEYWORD]


def parse_inspect_tallying(tokens, start: int, name: str):
    """Parse the TALLYING phrases starting at tokens[start]: returns
    (counters, index after them) where counters is a list of
    (counter, [(mode, operand, before, after)]) as Python expression text,
    or None if a phrase is not supported."""
    counters = []
    i = start
    while i + 1 < len(tokens) and tokens[i] not in (PERIOD, REPLACING_KEYWORD):
        counter = tokens[i]
        if tokens[i + 1] != "FOR":
            return None
        i = i + 2
        phrases = []
        mode = None
        while i < len(tokens) and tokens[i] not in (PERIOD, REPLACING_KEYWORD):
            if i + 1 < len(tokens) and tokens[i + 1] == "FOR":
                break  # the next counter
            token = tokens[i]
            if token in INSPECT_TALLYING_MODES:
                mode = token
                i = i + 1
                if mode != CHARACTERS_KEYWORD:
                    continue
                operand = "None"
            elif token in INSPECT_REGION_KEYWORDS:
                if len(phrases) == 0:
                    return None
                i = i + 1
                if i < len(tokens) and tokens[i] == "INITIAL":
                    i = i + 1
                if i >= len(tokens):
                    return None
                region = inspect_operand(tokens[i], name)
                if region is None:
                    return None
                last_mode, last_operand, before, after = phrases[-1]
                phrases[-1] = (last_mode, last_operand, region, after) if token == "BEFORE" else (last_mode, last_operand, before, region)
                i = i + 1
                continue
            elif mode is None or mode == CHARACTERS_KEYWORD:
                return None
            else:
                operand = inspect_operand(token, name)
                if operand is None:
                    return None
                i = i + 1
            phrases.append((mode, operand, "None", "None"))
        if len(phrases) == 0:
            return None
        counters.append((counter, phrases))
    if len(counters) == 0:
        return None
    return counters, i


def _unsupported_inspect(tokens, level: int, current_line: LexicalInfo, writer: CodeWriter):
    writer.write(writer.indent(level) + "# unsupported INSPECT statement " + str(tokens) + NEWLINE)
    current_line.unknown_cobol_verbs = current_line.unknown_cobol_verbs + 1


def process_inspect_verb(tokens, name: str, level: int, current_line: LexicalInfo, writer: CodeWriter):
    memory = SELF_REFERENCE + name + MEMORY
    if tokens[2] == CONVERTING_KEYWORD:
        original = inspect_operand(tokens[3], name)
        replacement = inspect_operand(tokens[5], name) if len(tokens) > 5 and tokens[4] == TO_KEYWORD else None
        if original is None or replacement is None or (len(tokens) > 6 and tokens[6] in INSPECT_REGION_KEYWORDS):
            _unsupported_inspect(tokens, level, current_line, writer)
            return
        func = memory + " = Replace_Variable_Value(" + memory + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ", '" + tokens[1] + "'," + original + COMMA + replacement + CLOSE_PARENS + OPEN_BRACKET + "1" + CLOSE_BRACKET
        writer.write( writer.indent(level) + func + NEWLINE)
    elif tokens[2] == REPLACING_KEYWORD:
        phrases = parse_inspect_replacing(tokens, 3, name)
        if phrases is None:
            _unsupported_inspect(tokens, level, current_line, writer)
            return
        phrase_list = "[" + ",".join("('" + mode + "'," + original + "," + replacement + ")" for mode, original, replacement in phrases) + "]"
        func = memory + " = Inspect_Replacing(" + memory + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ", '" + tokens[1] + "'," + phrase_list + ")[1]"
        writer.write( writer.indent(level) + func + NEWLINE)
    elif tokens[2] == TALLYING_KEYWORD:
        parsed = parse_inspect_tallying(tokens, 3, name)
        phrases = None
        if parsed is not None and parsed[1] < len(tokens) and tokens[parsed[1]] == REPLACING_KEYWORD:
            phrases = parse_inspect_replacing(tokens, parsed[1] + 1, name)
            if phrases is None:
                parsed = None
        if parsed is None:
            _unsupported_inspect(tokens, level, current_line, writer)
            return
        counter_list = "[" + ",".join("('" + counter + "',[" + ",".join("('" + mode + "'," + operand + "," + before + "," + after + ")" for mode, operand, before, after in counter_phrases) + "])" for counter, counter_phrases in parsed[0]) + "]"
        writer.write(writer.indent(level) + memory + " = Inspect_Tallying(" + memory + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ", '" + tokens[1] + "'," + counter_list + ")[1]" + NEWLINE)
        if phrases is not None:
            phrase_list = "[" + ",".join("('" + mode + "'," + original + "," + replacement + ")" for mode, original, replacement in phrases) + "]"
            writer.write(writer.indent(level) + memory + " = Inspect_Replacing(" + memory + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + ", '" + tokens[1] + "'," + phrase_list + ")[1]" + NEWLINE)
    else:
        _unsupported_inspect(tokens, level, current_line, writer)

    return

def process_move_verb(tokens, name: str, indent: bool, level: int, writer: CodeWriter, text_items=frozenset()):
    """MOVE value TO target...: text_items are the alphanumeric data items;
    moving a data item to one copies the source's characters as stored (a
    PIC 99 holding 1 moves as 01), not its numeric value."""
    do_indent = writer.indent(level)

    if not indent:
        do_indent = EMPTY_STRING

    value = tokens[1]
    if value == SPACE_KEYWORD or value == SPACES_KEYWORD:
        value = SINGLE_QUOTE + SPACES_INITIALIZER + SINGLE_QUOTE
    elif value == ZERO_KEYWORD or value == ZEROS_KEYWORD:
        value = ZERO
    elif value == NULL_KEYWORD:
        value = SINGLE_QUOTE + ADDRESS_INDICATOR + NULL_KEYWORD + SINGLE_QUOTE

    if value.startswith("X'"):
        value = value.replace("X'", SINGLE_QUOTE + HEX_PREFIX)
    elif len(value) > 1 and value.startswith(SINGLE_QUOTE) and value.endswith(SINGLE_QUOTE):
        # a COBOL literal ('IT''S') as a Python string
        from cobol_expressions import python_string
        value = python_string(value)

    target_offset = 3

    memory_area = SELF_REFERENCE + name + MEMORY

    if value.startswith(SINGLE_QUOTE) == False \
            and value.startswith(MAIN_ARG_VARIABLE_PREFIX) == False \
            and value.startswith(HEX_PREFIX) == False \
            and value.startswith(DOUBLE_QUOTE) == False \
            and value.startswith(LENGTH_KEYWORD) == False:
        if OPEN_PARENS in value:
            old_value = value
            s = value.split(OPEN_PARENS)
            
            memory_area = SELF_REFERENCE + name + MEMORY
            if s[0] in EIB_VARIABLES:
                memory_area = SELF_REFERENCE + EIB_MEMORY
            elif s[0] in SPECIAL_REGISTERS_VARIABLES:
                memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
            get_var_value = "Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + "variables_list,'" + s[0] + "','" + s[0] + "')"
            end = s[1].replace(CLOSE_PARENS, EMPTY_STRING)
            end_offset = s[1].replace(CLOSE_PARENS, EMPTY_STRING)
            if COLON in s[1]:
                s1 = s[1].split(COLON)
                end = s1[1].replace(CLOSE_PARENS, EMPTY_STRING)
                end_offset = s1[0]
                if s1[0].isnumeric() == False:
                    memory_area = SELF_REFERENCE + name + MEMORY
                    if s1[0] in EIB_VARIABLES:
                        memory_area = SELF_REFERENCE + EIB_MEMORY
                    elif s1[0] in SPECIAL_REGISTERS_VARIABLES:
                        memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
                    end_offset = "Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + "variables_list,'" + s1[0] + "','" + s1[0] + "')"
                if end.isnumeric() == False:
                    memory_area = SELF_REFERENCE + name + MEMORY
                    if s1[0] in EIB_VARIABLES:
                        memory_area = SELF_REFERENCE + EIB_MEMORY
                    elif s1[0] in SPECIAL_REGISTERS_VARIABLES:
                        memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
                    end = "Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + "variables_list,'" + end + "','" + end + "')"

                value = get_var_value + OPEN_BRACKET + end_offset + "- 1" + COLON + end_offset + " - 1 + " + end + CLOSE_BRACKET
            else:
                memory_area = SELF_REFERENCE + name + MEMORY
                if old_value in EIB_VARIABLES:
                    memory_area = SELF_REFERENCE + EIB_MEMORY
                elif old_value in SPECIAL_REGISTERS_VARIABLES:
                    memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
                value = get_var_value = "Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + "variables_list,'" + old_value + "','" + old_value + "')"
        elif value == FUNCTION_KEYWORD:
            value = "Exec_Function('" + name +  "','" + tokens[2] + "')"
            target_offset = 4
        elif value == TRUE_KEYWORD:
            value = 'True'
        elif value.replace(PLUS_SIGN, EMPTY_STRING).replace(MINUS_SIGN, EMPTY_STRING).replace(PERIOD, EMPTY_STRING).isnumeric() == False:
            func_name = "Get_Variable_Value("
            if value.startswith(ADDRESS_OF_PREFIX):
                func_name = "Get_Variable_Address(" + SELF_REFERENCE + CALLING_MODULE_MEMBER + COMMA
                value = value.replace(ADDRESS_OF_PREFIX, EMPTY_STRING)
            memory_area = SELF_REFERENCE + name + MEMORY
            if value in EIB_VARIABLES:
                memory_area = SELF_REFERENCE + EIB_MEMORY
            elif value in SPECIAL_REGISTERS_VARIABLES:
                memory_area = SELF_REFERENCE + "SPECIALREGISTERSMemory"
            value = func_name + memory_area + COMMA + SELF_REFERENCE + "variables_list,'" + value + "','" + value + "')"
        elif value.replace(PLUS_SIGN, EMPTY_STRING).replace(MINUS_SIGN, EMPTY_STRING).replace(PERIOD, EMPTY_STRING).isnumeric():
            if PERIOD not in value:
                value = str(int(value))
    elif value.startswith(SINGLE_QUOTE):
        x = 0
    elif value.startswith(LENGTH_KEYWORD):
        target_offset = 5
        value = "Get_Variable_Value(" + memory_area + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + COMMA + SINGLE_QUOTE + 'len_' + tokens[3] + SINGLE_QUOTE + COMMA + SINGLE_QUOTE + tokens[3] + SINGLE_QUOTE + CLOSE_PARENS

    target = tokens[target_offset].replace(PERIOD, EMPTY_STRING)

    set_func_name = "Set_Variable("

    suffix = EMPTY_STRING

    if target.startswith(ADDRESS_OF_PREFIX):
        target = target.replace(ADDRESS_OF_PREFIX, EMPTY_STRING)
        set_func_name = "Set_Variable_Address(" + SELF_REFERENCE + CALLING_MODULE_MEMBER + COMMA
        if value.startswith("Get_Variable_Value"):
            t = value.split(COMMA)
            value = t[2]

    if value.startswith(MAIN_ARG_VARIABLE_PREFIX):
        suffix = ",0, self.calling_module"

    target_name = target.split(OPEN_PARENS)[0]
    is_text_target = target_name in text_items or (COLON in target and OPEN_PARENS in target)
    if is_text_target and value.startswith("Get_Variable_Value(") and value.endswith("')") and value.count("Get_Variable_Value(") == 1:
        # Get_Variable_Value(memory,list,'A','A') -> Get_Variable_Text(memory,list,'A')
        value = "Get_Variable_Text(" + value[len("Get_Variable_Value("):value.rindex(",")] + ")"

    target_memory = memory_area_for(name, target)
    writer.write( do_indent + target_memory + " = " + set_func_name + target_memory + COMMA + SELF_REFERENCE + VARIABLES_LIST_NAME + ",'" + target + "', " + value + ",'" + target + "'" + suffix + ")[1]" + NEWLINE)

    if len(tokens) > 1 + target_offset and tokens[1 + target_offset] != PERIOD and tokens[1 + target_offset] != NEG_ONE and tokens[1 + target_offset] not in COBOL_END_BLOCK_VERBS and tokens[1 + target_offset] not in COBOL_VERB_LIST:
        limit = len(tokens)
        for x in range(4, limit):
            tokens[x - 1] = tokens[x]
        tokens.pop()
        process_move_verb(tokens, name, indent, level, writer, text_items)

    return

def process_display_verb(tokens, name: str, level: int, writer: CodeWriter):
    count = 0
    skip_the_rest = False
    skip_next = False
    skip_next_2 = False
    for t in tokens:
        t = str(t)
        if t == PERIOD:
            continue
        if t == UPON_KEYWORD:
            skip_the_rest = True
            continue
        if skip_the_rest:
            continue
        if skip_next:
            skip_next = False
            continue
        if skip_next_2:
            skip_next = True
            skip_next_2 = False
            continue
        if count > 0:
            if tokens[count] in COBOL_VERB_LIST:
                break

            if count + 1 < len(tokens):
                if tokens[count + 1].startswith(OPEN_PARENS) and tokens[count + 1].endswith(CLOSE_PARENS):
                    skip_next = True
                    t = t + tokens[count + 1]
            is_literal = False
            if t.endswith(PERIOD):
                is_literal = True
            elif t.startswith(SINGLE_QUOTE):
                is_literal = True
                
            if is_literal == False:
                t = t.replace(PERIOD, EMPTY_STRING)
            parent = t
            if len(t) > 1 and t.startswith(SINGLE_QUOTE) and t.endswith(SINGLE_QUOTE):
                t = t[1:-1].replace(SINGLE_QUOTE + SINGLE_QUOTE, SINGLE_QUOTE)
                parent = LITERAL
            elif t == EMPTY_STRING:
                parent = LITERAL
            if t == SPACE_KEYWORD:
                t = SPACE
                parent = LITERAL
            if t.startswith(LENGTH_KEYWORD) and is_literal == False:
                skip_next_2 = True
                skip_next = False
                if tokens[count + 1] == OF_KEYWORD:
                    t = 'len_' + tokens[count + 2]
                    parent = tokens[count + 2]
            display_memory = SELF_REFERENCE + name + MEMORY if parent == LITERAL else memory_area_for(name, parent)
            text = repr(t) if parent == LITERAL else "'" + t + "'"
            writer.write( writer.indent(level) + "Display_Variable(self.calling_module, " + display_memory + "," + SELF_REFERENCE + VARIABLES_LIST_NAME + "," + text + ",'" + parent + "'," + str(is_literal) + ",False)" + NEWLINE)
        count = count + 1

    return
