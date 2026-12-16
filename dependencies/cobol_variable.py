from datetime import datetime
import importlib
import os, math, string, time
from pathlib import Path
from os.path import exists
from random import *
from io import StringIO
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, InvalidOperation

ACCEPT_VALUE_FLAG = "__ACCEPT "
ADD_COMMAND = "add"
ADDRESS_INDICATOR = "&&*"
ALPHANUMERIC_DATA_TYPE = "X"
BIG_BYTE_ORDER = "big"
BINARY_INDICATOR = "BINARY"
CLOSE_PARENS = ")"
COBOL_FILE_VARIABLE_TYPE = "COBOLFileVariable"
COLON = ":"
COMMA = ","
COMM_AREA_EXT = "comm.txt"
COMP_INDICATOR = "COMP"
COMP_3_INDICATOR = "COMP-3"
COMP_5_INDICATOR = "COMP-5"
DASH = "-"
DATA_FILE_EXT = ".dat"
DFHCOMMAREA_NAME = "DFHCOMMAREA"
DISP_COMMAND = "display"
DIVISION_OPERATOR = "/"
DOUBLE_EQUALS = "=="
EIB_EXT = "eib.txt"
EMPTY_STRING = ""
END_OF_FILE_STATUS = "10"
GET_COMMAND = "get"
GREATER_THAN = ">"
GREATER_THAN_EQUAL = ">="
HEX_DISPLAY_PREFIX = "0x"
HEX_PREFIX = "_hex_"
HIGH_VALUES_NAME = 'HIGH-VALUES'
INDEX_FILE_EXT = ".idx"
INDEX_FILE_FIELD_DELIMITER = "^^^"
INIT_ALL_PREFIX = "___&"
INIT_VALUE = "~_~_~_~_"
LENGTH_FUNC_PREFIX = "len_"
LESS_THAN = "<"
LESS_THAN_EQUAL = "<="
LEVEL_88 = "88"
LINUX_OS = "posix"
LITERAL = "literal"
LOW_VALUES_NAME = 'LOW-VALUES'
MULTIPLICATION_OPERATOR = "*"
NEGATIVE_SIGN = "-"
NEGATIVE_SIGNED_HEX_FLAG = "D"
NEWLINE = "\n"
NOT_EQUALS = "!="
NUMERIC_DATA_TYPE = "9"
NUMERIC_SIGNED_DATA_TYPE = "S9"
ONE = 1
OPEN_PARENS = "("
PERIOD = "."
PLUS_SIGN = "+"
MINUS_SIGN = "-"
POINTER_DATATYPE = "P"
POSITIVE_SIGN = "+"
POSITIVE_SIGNED_HEX_FLAG = "C"
SET_COMMAND = "set"
SORT_IDENTIFIER = "___sd"
SPACE = " "
SPACES_INITIALIZER = "____spaces"
SYSIN_ENV_VARIABLE = "SYSIN"
UNSIGNED_HEX_FLAG = "F"
UPD_COMMAND = "update"
WINDOWS_OS = "nt"
ZERO = 0
ZERO_MASK = "Z"
ZERO_STRING = "0"

BINARY_COMP_LIST = [
    COMP_5_INDICATOR
    , COMP_INDICATOR
    , BINARY_INDICATOR
]

COMP_DATA_TYPES = [
    COMP_INDICATOR
    , COMP_3_INDICATOR
    , COMP_5_INDICATOR
    , BINARY_INDICATOR
]

EBCDIC_ASCII_CHART = [

]

NUMERIC_DATA_TYPES = [
    NUMERIC_DATA_TYPE
    , NUMERIC_SIGNED_DATA_TYPE
]

NUMERIC_SIGNS = [
    POSITIVE_SIGN
    , NEGATIVE_SIGN
]

ATTENTION_KEYS = [
    13,
    10,
    27,
    110,
    111,
    112,
    113,
    114,
    115,
    116,
    117,
    118,
    119,
    120,
    121,
    122,
    123
]

LINUX_ATTENTION_KEYS = [
    36,
    104
]

def CheckAttentionKey(keycode: int):
    if os.name == WINDOWS_OS:
        return keycode in ATTENTION_KEYS
    elif os.name == LINUX_OS:
        return keycode in LINUX_ATTENTION_KEYS
    
    return False

class StopRun(BaseException):
    """STOP RUN: ends the run unit, however deeply nested the PERFORMs and CALLs
    are. Caught by whatever started the run: the program's __main__ block, a JCL
    job step, or Krait. Derives from BaseException so the generated
    `except Exception` handlers let it through. `result` holds the stopping
    program's USING values, `return_code` its RETURN-CODE."""
    def __init__(self, result = None, return_code = 0):
        super().__init__()
        self.result = result
        self.return_code = return_code

class NextSentence(BaseException):
    """NEXT SENTENCE: continues after the period that ends the sentence. The
    generated code catches it right after the sentence."""

class Abend(Exception):
    """A mainframe abend. code is the completion code (S0C7, U4038, ...),
    messages the lines the system prints for it; {program} in a message is
    replaced by the name of the program that abended."""
    def __init__(self, code: str, messages):
        super().__init__(messages[-1])
        self.code = code
        self.messages = messages

class RunUnitAbend(BaseException):
    """Ends the run unit after an abend, however deeply nested the CALLs: no
    caller carries on, as on a mainframe. Raised by a program's error handler
    once the abend has been reported; caught by the program's __main__
    block, a JCL job step (which reports the abend code and skips the job's
    remaining steps), or Krait. code is the abend code (S0C7, U4038, ...),
    or None for an internal viper-mf error, which ends the step with
    return code 12."""
    def __init__(self, code = None, return_code = 12):
        super().__init__(code)
        self.code = code
        self.return_code = return_code

def Abend_Job_Message(job_name: str, step_name: str, code: str):
    """The system's message for a job step that abended (IEF450I)."""
    if code.startswith('U'):
        completion = 'S000 ' + code
    else:
        completion = code + ' U0000'
    return 'IEF450I ' + job_name + ' ' + step_name + ' - ABEND=' + completion + ' REASON=00000000'

def Data_Exception():
    """S0C7: a numeric item holds data that is not a valid number."""
    return Abend('S0C7', ['CEE3207S The system detected a data exception (System Completion Code=0C7).'])

def Program_Not_Found(name: str):
    """S806: a dynamic CALL could not find the program it named."""
    return Abend('S806', ['CEE3501S The module ' + str(name).strip() + ' was not found.'])

def Load_Called_Program(module_name: str):
    """The module and class a dynamic CALL names. A program that is not there
    abends S806, as it does on IBM. The name is stored in a PIC X item, so it
    may carry trailing spaces."""
    name = str(module_name).strip()
    try:
        module = importlib.import_module(name)
        return module, getattr(module, name + 'Class')
    except (ImportError, AttributeError):
        raise Program_Not_Found(name)

def Protection_Exception():
    """S0C4: a pointer or address that does not point at valid storage."""
    return Abend('S0C4', ['CEE3204S The system detected a protection exception (System Completion Code=0C4).'])

def File_Abend(message_id: str, problem: str, file: str, status: str, ddname = None, declared_status = False):
    """U4038 for an I/O error the program has no FILE STATUS for."""
    messages = []
    if ddname != None:
        messages.append('IEC130I ' + ddname + ' DD STATEMENT MISSING')
    reason = 'The status code was ' + status + '.' if declared_status else 'Neither FILE STATUS nor an ERROR declarative were specified. The status code was ' + status + '.'
    messages.append(message_id + ' ' + problem + ' file ' + file + ' in program {program}. ' + reason)
    messages.append('CEE3250C The system or user abend U4038 R=00000000 was issued.')
    return Abend('U4038', messages)

def Abend_Report(error, program: str, statement: str, source_file: str, traceback = None):
    """The lines printed when a program abends: the system's messages and
    where it happened. An error that isn't an Abend is a fault in viper-mf
    itself, reported with its Python location so it can be fixed."""
    where = '         From compile unit ' + program + ' at entry point ' + program
    if str(statement) not in (EMPTY_STRING, ZERO_STRING):
        where = where + ' at statement ' + str(statement)
    where = where + '.'
    if isinstance(error, Abend):
        messages = [m.replace('{program}', program) for m in error.messages]
        # system (IEC) messages come first; the location follows the program's own message
        at = 0
        while at < len(messages) - 1 and messages[at].startswith('IEC'):
            at = at + 1
        return messages[:at + 1] + [where] + messages[at + 1:]
    location = EMPTY_STRING
    if traceback != None:
        while traceback.tb_next != None:
            traceback = traceback.tb_next
        location = ' (' + os.path.split(traceback.tb_frame.f_code.co_filename)[1] + ' line ' + str(traceback.tb_lineno) + ')'
    return ['VIPR0001S viper-mf internal error: ' + type(error).__name__ + ': ' + str(error) + location,
            where[:-1] + ' of ' + source_file + '.']

class GoBack(BaseException):
    """GOBACK: returns from the current program to its caller (or ends the run
    unit, for the main program). Caught by the program's own main() method."""

class EBCDICASCII:
    def __init__(self, hex_val: str, ebcdic_val: str, ascii_val: str, ascii_hex = '') -> None:
        self.hex_value = hex_val
        self.EBCDIC_value = ebcdic_val
        self.ASCII_value = ascii_val
        self.decimal_value = int(hex_val, 16)
        self.COMP3_value = ascii_val
        if ascii_hex == EMPTY_STRING:
            self.ASCII_hex = hex(ord(ascii_val))
        else:
            self.ASCII_hex = ascii_hex

class COBOLVariable:
    def __init__(self, name: str, length: int, data_type: str, parent: str, redefines: str, occurs_length: int, decimal_length: int, level: str, comp_indicator: str, pos: int, unpacked_length: int, index: str, array_pos: int, is_top_redefines: bool, display_mask = EMPTY_STRING):
        self.name = name
        self.length = length
        self.data_type = data_type
        self.parent = parent
        if parent != name:
            self.parent = parent
        else:
            self.parent = EMPTY_STRING
        self.value = EMPTY_STRING
        self.level88value = []
        self.occurs_values = []
        self.occurs_indexes = []
        self.redefines = redefines
        self.occurs_length = occurs_length
        self.level = level
        self.decimal_length = decimal_length
        self.is_hex = False
        self.comp_indicator = comp_indicator
        self.main_memory_position = pos
        self.redefine_length = 0
        self.child_length = 0
        self.child_length_divisor = 1
        self.sign = EMPTY_STRING
        self.unpacked_length = unpacked_length
        self.index_variable = index
        self.array_pos = array_pos
        self.is_top_redefines = is_top_redefines
        self.display_mask = display_mask
        self.children = []

class AddressModule:
    def __init__(self, module, pos) -> None:
        self.module = module
        self.position = pos

class COBOLFileVariable:
    def __init__(self, name: str, assign: str, organization: str, access: str, record_key: str, file_status: str):
        if organization.strip() == EMPTY_STRING:
            organization = "SEQUENTIAL"
        self.name = name
        self.assign = assign
        self.organization = organization
        self.access = access
        self.record_key = record_key
        self.file_status = file_status
        self.file_pointer = None
        self.record = EMPTY_STRING
        self.parent = EMPTY_STRING
        self.redefines = EMPTY_STRING
        self.filename = EMPTY_STRING
        self.method = EMPTY_STRING
        self.in_memory_array = []
        self.is_in_memory = False

    def open_file(self, main_variable_memory, variables_list, method: str, implicit = False):
        """OPEN: status 35 when the DD is missing or an input file doesn't
        exist. As on a mainframe, that abends (U4038) unless the program has a
        FILE STATUS for the file; a SORT's USING/GIVING files (implicit) abend
        either way, as the program never gets to check the status."""
        filename = os.getenv(self.assign)
        status = None
        if filename == None:
            status = '35'
        else:
            if self.organization == "INDEXED":
                filename = filename + INDEX_FILE_EXT
            if method == "rb" and exists(filename) == False:
                status = '35'
            else:
                try:
                    self.file_pointer = open(filename, method)
                except OSError:
                    status = '35' if method == "rb" else '30'

        if status != None:
            if self.file_status == EMPTY_STRING or implicit:
                raise File_Abend('IGZ0035S', 'There was an unsuccessful OPEN of', self.name, status,
                                 self.assign if filename == None else None, self.file_status != EMPTY_STRING)
            result = Set_Variable(main_variable_memory, variables_list, self.file_status, status, self.file_status)
            return result[1]

        result = Set_Variable(main_variable_memory, variables_list, self.file_status, '00', self.file_status)

        self.filename = filename
        self.method = method

        return result[1]

    def close_file(self):
        if self.file_pointer != None:
            self.file_pointer.close()
            self.file_pointer = None

        return

    def append_data(self, data: str):
        if self.is_in_memory:
            self.in_memory_array.append(data)
        else:
            self._write_sequential(data)

        return 
    
    def _read_sequential(self):
        line = self.file_pointer.readline().decode('latin-1').replace(NEWLINE, EMPTY_STRING).replace("\r", EMPTY_STRING)

        at_end = False

        if not line:
            at_end = True
            line = EMPTY_STRING

        return [line, at_end]
    
    def _read_indexed(self, main_variable_memory, variables_list):
        key_data = Get_Variable_Value(main_variable_memory, variables_list, self.record_key, [self.record_key], True)
        self.file_pointer.seek(0)
        line = self.file_pointer.readline().decode('latin-1').replace(NEWLINE, EMPTY_STRING).replace("\r", EMPTY_STRING)
        rec_line = -1
        while line:
            s = line.split(INDEX_FILE_FIELD_DELIMITER)
            if s[0] == key_data:
                rec_line = int(s[1])
                break
            line = self.file_pointer.readline().decode('latin-1').replace(NEWLINE, EMPTY_STRING).replace("\r", EMPTY_STRING)
        
        if rec_line == -1:
            return [EMPTY_STRING, True]

        data_filename = self.filename[0:len(self.filename) - len(INDEX_FILE_EXT)] + DATA_FILE_EXT
        data_file = open(data_filename, "rb")
        data_line = data_file.readline().decode('latin-1').replace(NEWLINE, EMPTY_STRING).replace("\r", EMPTY_STRING)
        count = 0
        at_end = False
        while data_line and count < rec_line:
            data_line = data_file.readline().decode('latin-1').replace(NEWLINE, EMPTY_STRING).replace("\r", EMPTY_STRING)
            count = count + 1

        if count != rec_line:
            at_end = True
            
        data_file.close()

        return [data_line, at_end]
    
    def _write_sequential(self, data: str):
        if self.file_pointer != None:
            if not data.endswith(NEWLINE):
                data = data + NEWLINE
            self.file_pointer.write(bytes(data, 'utf-8'))
    
        return

    def _write_indexed(self, data: str, key_value: str):
        if self.file_pointer == None:
            return
        
        data_filename = self.filename[0:len(self.filename) - len(INDEX_FILE_EXT)] + DATA_FILE_EXT

        data_file = open(data_filename, "ab+")
        data_file.write(bytes(NEWLINE + data, 'utf-8'))
        count = -1
        data_file.seek(0)
        line = data_file.readline()
        while line:
            line = data_file.readline().decode('latin-1').replace(NEWLINE, EMPTY_STRING).replace("\r", EMPTY_STRING)
            count = count + 1
        data_file.close()

        self.file_pointer.write(bytes(NEWLINE + key_value + INDEX_FILE_FIELD_DELIMITER + str(count),"utf-8"))

        self.file_pointer.flush()

        return
    
    def read(self, main_variable_memory, variables_list):
        if self.organization == "LINE SEQUENTIAL" or self.organization == "SEQUENTIAL":
            return self._read_sequential()
        elif self.organization == "INDEXED":
            return self._read_indexed(main_variable_memory, variables_list)
        return [EMPTY_STRING, True]

    def write(self, data: str, key_data: str):
        if self.organization == "LINE SEQUENTIAL" or self.organization == "SEQUENTIAL":
            self._write_sequential(data)
        if self.organization == "INDEXED":
            self._write_indexed(data, key_data)

        return

def Add_Variable(main_variable_memory, list, name: str, length: int, data_type: str, parent: str, redefines = EMPTY_STRING, occurs_length = 0, decimal_len = 0, comp_indicator = EMPTY_STRING, level = "01", index = EMPTY_STRING, is_top_redefines = False, display_mask = EMPTY_STRING):
    for l in list:
        if l.name == name:
            return [list, main_variable_memory]

    unpacked_length = length
    digits = length

    if comp_indicator == COMP_3_INDICATOR and data_type in NUMERIC_DATA_TYPES:
        length = math.ceil((length + 1) / 2)
        # fix the math to account for the sign nibble
        if length == 2:
            unpacked_length = 4
        elif length == 1:
            unpacked_length = 2
    elif (comp_indicator in BINARY_COMP_LIST) and data_type in NUMERIC_DATA_TYPES:
        if length < 5:
            length = 2
        elif length < 10:
            length = 4
        else:
            length = 8

    if redefines != EMPTY_STRING:
        orig_redefines = redefines
        next_redefines = redefines
        while next_redefines != EMPTY_STRING:
            rv = _find_variable(list, redefines)
            if rv != None:
                if rv.level == level:
                    rv.redefine_length = ZERO
                next_redefines = rv.redefines
                redefines = next_redefines
                if level == LEVEL_88:
                    next_pos = rv.main_memory_position
                else:
                    next_pos = rv.main_memory_position + rv.redefine_length
                rv.redefine_length = rv.redefine_length + length
            else:
                next_redefines = EMPTY_STRING
                next_pos = -1

        redefines = orig_redefines
    else:
        next_pos = len(main_variable_memory)

    if level == LEVEL_88:
        redefines = EMPTY_STRING

    if display_mask != EMPTY_STRING and len(display_mask) < unpacked_length:
        display_mask = pad_char(unpacked_length - len(display_mask), "Z")

    list.append(COBOLVariable(name, length, data_type, parent, redefines, occurs_length, decimal_len, level, comp_indicator, next_pos, unpacked_length, index, len(list), is_top_redefines, display_mask))
    list[-1].digits = digits

    return [list, main_variable_memory]

def _find_all_variables(var_list, name: str):
    result = []

    for var in var_list:
        if var.name == name:
            result.append(var)

    return result

def _find_all_sibling_variables(var_list, name: str):
    result = []

    for var in var_list:
        if var.parent == name:
            result.append(var)

    return result

def _is_level_88_value(value, conditional_variable, level88values) -> bool:
    """Whether a conditional variable's value is one of a level 88's values.
    A numeric variable is compared as a number (its 88 values are stored padded
    with zeros: 7 is '07' for PIC 99)."""
    if str(value) in level88values:
        return True
    if conditional_variable.data_type in NUMERIC_DATA_TYPES:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return False
        for v in level88values:
            try:
                if float(v) == number:
                    return True
            except ValueError:
                continue
    return False

def Allocate_Memory(var_list, memory: str):
    if len(var_list) == ZERO:
        return [var_list, memory]
    
    memory_temp = EMPTY_STRING

    for var in reversed(var_list):
        children = _find_all_children(var_list, var.name)

        for child in children:
            var.children.append(child)

        if var.occurs_length > 0:
            pv = _find_variable(var_list, var.parent)
            if pv != None:
                pv.child_length_divisor = var.occurs_length
            var.child_length_divisor = var.occurs_length

    for var in reversed(var_list):
        if len(var.children) > 0 and var.child_length == 0:
            length = _get_length_of_children(var)
            if var.occurs_length > 0:
                length = length * var.occurs_length
                var.child_length_divisor = var.occurs_length
            var.child_length = length

    position = len(memory)
    highest_level = 0
    array_length_padding = 0
    array_start_position = 0
    for var in var_list:
        if var.redefines != EMPTY_STRING:
            continue

        if array_length_padding > ZERO and int(var.level) < highest_level:
            position = array_start_position + array_length_padding
            array_length_padding = ZERO
            array_start_position = ZERO

        var.main_memory_position = position   
        length = var.length
        if var.occurs_length > 0:
            length = var.length * var.occurs_length
            if length == ZERO:
                array_start_position = position
                array_length_padding = var.child_length

        if int(var.level) < highest_level:
            position = var.main_memory_position + length
            highest_level = int(var.level)
        else:
            position = position + length
            highest_level = int(var.level)
        
    last_known_redefine = EMPTY_STRING
    for var in var_list:
        if var.redefines == EMPTY_STRING:
            continue
        
        if var.redefines != last_known_redefine or var.is_top_redefines:
            # each item that redefines another starts where that one does,
            # also the second of two items redefining the same one
            last_known_redefine = var.redefines
            rv = _find_variable(var_list, last_known_redefine)
            position = rv.main_memory_position

        var.main_memory_position = position        
        if int(var.level) < highest_level:
            position = var.main_memory_position + var.length
            highest_level = int(var.level)
        else:
            position = position + var.length
            highest_level = int(var.level)

    memory_temp = memory + pad(var_list[len(var_list) - 1].main_memory_position + var_list[len(var_list) - 1].length)

    return [var_list, memory_temp]

def _get_length_of_children(var: COBOLVariable):
    result = ZERO

    for child in var.children:
        if child.level == "88":
            continue
        if child.length == 0:
            result = result + child.child_length
        else:
            occurs = 1
            if child.occurs_length > 0:
                occurs = child.occurs_length
            result = result + (child.length * occurs)
            result = result + _get_length_of_children(child)

    return result

def Display_Memory(mem_len, list):
    main_variable_memory = EMPTY_STRING
    count = 0
    for x in range(0,mem_len):
        main_variable_memory = main_variable_memory + str(count)
        count = count + 1
        if count > 9:
            count = 0
    for var in list:
        length = var.length
        if length == 0:
            length = var.child_length
        print(var.name + "," + str(var.main_memory_position) + "," + str(length) + "," + main_variable_memory[var.main_memory_position:var.main_memory_position + length])

    return

def _update_parent_child_length(main_variable_memory, list, name: str, length: int, sub_occurs_length: int):
    skip_add = False
    if name == EMPTY_STRING:
        return [skip_add, main_variable_memory]

    for l in list:
        if l.name == name:
            l.child_length = l.child_length + length
            if l.occurs_length > 0:
                pc = SPACE
                if l.data_type in NUMERIC_DATA_TYPES:
                    pc = ZERO_STRING
                main_variable_memory = main_variable_memory + pad_char(l.occurs_length * length, pc)
                skip_add = True
            if sub_occurs_length > 0:
                pc = SPACE
                if l.data_type in NUMERIC_DATA_TYPES:
                    pc = ZERO_STRING
                main_variable_memory = main_variable_memory + pad_char(sub_occurs_length * length, pc)
                l.length = l.length + length * sub_occurs_length
                skip_add = True
            if l.parent != EMPTY_STRING and not l.is_top_redefines:
                result = _update_parent_child_length(main_variable_memory, list, l.parent, length, ZERO)
                skip_add = result[0]
                main_variable_memory = result[1]
            break

    return [skip_add, main_variable_memory]

def _find_variable(list, name: str):
    result = None

    for var in list:
        if var.name == name:
            result = var
            break

    return result

def _find_all_children(list, name: str):
    result = []

    for var in list:
        if var.parent == name:
            result.append(var)

    return result

def Open_File(main_variable_memory, variables_list, var_list, name: str, method: str, implicit = False):
    success = main_variable_memory
    for var in var_list:
        if var.name == name:
            success = var.open_file(main_variable_memory, variables_list, convert_open_method(method), implicit)            
            break

    return success

def Close_File(var_list, name: str, main_variable_memory = None, variables_list = None):
    """CLOSE: with the program's memory given, returns it with the FILE
    STATUS set. A CLOSE of a file that isn't open is status 42, an abend
    (U4038) when the file has no FILE STATUS."""
    success = False
    for var in var_list:
        if var.name == name:
            status = '00'
            if var.file_pointer == None and not var.is_in_memory:
                status = '42'
                if var.file_status == EMPTY_STRING and main_variable_memory != None:
                    raise File_Abend('IGZ0035S', 'There was an unsuccessful CLOSE of', var.name, status)
            var.close_file()
            success = status == '00'
            if main_variable_memory != None and var.file_status != EMPTY_STRING:
                main_variable_memory = Set_Variable(main_variable_memory, variables_list, var.file_status, status, var.file_status)[1]
            break

    if main_variable_memory != None:
        return main_variable_memory
    return success

def Get_Sort_Array(var_list, name: str):
    for var in var_list:
        if var.name == name:
            return var.in_memory_array
        
    return []

def Get_Sort_Record_Name(var_list, name: str):
    for var in var_list:
        if var.name == name:
            return var.record
        
    return EMPTY_STRING

def Append_Data_To_File(var_list, name: str, data: str):
    success = False
    for var in var_list:
        if var.record == name:
            var.append_data(data)
            success = True
            break

    return success

def Sort_File(var_list, variables_list, name: str, key_fields):
    success = False
    start_positions = []
    sort_key_len = 0
    sort_key_len_mod = 1
    for key_field in key_fields:
        for var_list_name in variables_list:
            key_var = _find_variable(var_list_name, key_field)
            if key_var != None:
                parent_var = _find_variable(var_list_name, key_var.parent)
                if parent_var != None:
                    start_pos = key_var.main_memory_position - parent_var.main_memory_position
                    start_positions.append([start_pos, start_pos + key_var.length])
                    sort_key_len = sort_key_len + key_var.length
                    x = 0

    for var in var_list:
        if var.name == name:
            if var.is_in_memory:
                # prepend the key to the record for sorting
                for x in range(0,len(var.in_memory_array)):
                    data = var.in_memory_array[x]
                    sort_key = EMPTY_STRING
                    sp_list = start_positions
                    # no sort keys specified, so make the entire record the sort key
                    if len(start_positions) == ZERO:
                        sp_list.append([0,len(data)])
                        sort_key_len = len(data)

                    # build the key based on the identified key fields
                    for sp in sp_list:
                        t = EMPTY_STRING
                        h = data[sp[0]:sp[1]]
                        # convert the key data to EBCDIC for emulated mainframe sorting order
                        for c in h:                            
                            a = find_hex_value_by_ebcdic(c)
                            t = t + a.ASCII_hex[2:]
                        sort_key = sort_key + t
                        sort_key_len_mod = 2
                    # prepend the key to the record
                    var.in_memory_array[x] = sort_key + var.in_memory_array[x]
                # sort the array
                var.in_memory_array.sort()
                var.return_position = 0
                # strip the prepended key for final output
                for x in range(0,len(var.in_memory_array)):
                    var.in_memory_array[x] = var.in_memory_array[x][sort_key_len * sort_key_len_mod:]
                
                success = True
                break

    return success

def Return_Sort_Record(main_variable_memory, var_list, variables_list, name: str, into_rec = ""):
    """RETURN: the next record of a sorted work file, into its record (or
    into_rec). Returns [at_end, memory]."""
    for var in var_list:
        if var.name == name:
            position = getattr(var, "return_position", 0)
            if position >= len(var.in_memory_array):
                return [True, main_variable_memory]
            var.return_position = position + 1
            record = into_rec if into_rec != EMPTY_STRING else var.record
            main_variable_memory = Set_Variable(main_variable_memory, variables_list, record, var.in_memory_array[position], record)[1]
            return [False, main_variable_memory]
    return [True, main_variable_memory]

def Search_Table_Info(variable_lists, table: str):
    """SEARCH: [the table's index variable, its OCCURS count]; ['', 0] when
    the table or its index is unknown."""
    for var_list in variable_lists:
        array_var = _find_variable(var_list, table)
        if array_var != None:
            if array_var.index_variable == None or array_var.index_variable == EMPTY_STRING:
                return [EMPTY_STRING, 0]
            return [array_var.index_variable, array_var.occurs_length]
    return [EMPTY_STRING, 0]

def Read_File(main_variable_memory, var_list, file_rec_var_list, name: str, into_rec = "", at_end_clause = ""):
    read_result = [False, main_variable_memory]
    for var in var_list:
        if var.name == name:
            if var.file_pointer == None and not var.is_in_memory:
                # READ of a file that isn't open: status 47
                if var.file_status == EMPTY_STRING:
                    raise File_Abend('IGZ0020S', 'A logic error occurred for', var.name, '47')
                main_variable_memory = Set_Variable(main_variable_memory, file_rec_var_list, var.file_status, '47', var.file_status)[1]
                return [False, main_variable_memory]
            read_result = var.read(main_variable_memory, file_rec_var_list)
            if read_result[1]:
                main_variable_memory = Set_Variable(main_variable_memory,file_rec_var_list,var.file_status,END_OF_FILE_STATUS,var.file_status)[1]
                read_result = [True, main_variable_memory]
                break
            # set the variable from the read
            into_record = var.record
            if into_rec != EMPTY_STRING:
                into_record = into_rec
            read_result = Set_Variable(main_variable_memory, file_rec_var_list, into_record, read_result[0], [into_record], 0)
            read_result[0] = not read_result[0]
            break

    return read_result

def Write_File(var_list, variables_list, main_variable_memory: str, name: str):
    """WRITE record: returns the memory, with the FILE STATUS set. A WRITE to
    a file that isn't open is status 48, an abend (U4038) when the file has
    no FILE STATUS."""
    for var in var_list:
        if var.record == name:
            if var.file_pointer == None and not var.is_in_memory:
                if var.file_status == EMPTY_STRING:
                    raise File_Abend('IGZ0020S', 'A logic error occurred for', var.name, '48')
                return Set_Variable(main_variable_memory, variables_list, var.file_status, '48', var.file_status)[1]
            data = Get_Variable_Value(main_variable_memory, variables_list, name, name, True)
            key_value = Get_Variable_Value(main_variable_memory, variables_list, var.record_key, var.record_key, True)
            # write the value from the variable indicated in 'name' parameter
            var.write(data, key_value)
            if var.file_status != EMPTY_STRING:
                main_variable_memory = Set_Variable(main_variable_memory, variables_list, var.file_status, '00', var.file_status)[1]
            break

    return main_variable_memory

def Set_File_Record(var_list, name: str, record: str):
    is_in_memory_array = False
    if name.endswith(SORT_IDENTIFIER):
        name = name.replace(SORT_IDENTIFIER, EMPTY_STRING)
        is_in_memory_array = True

    for var in var_list:
        if var.name == name:
            var.record = record
            var.is_in_memory = is_in_memory_array
            break

    return var_list

def Exec_Function(module: str, func_name: str):
    result = EMPTY_STRING
    if func_name == "CURRENT-DATE":
        result = datetime.today().strftime('%Y%m%d%H%M%S%f')
    elif func_name.startswith("RANDOM"):
        s = func_name.split("(")
        result = gen_rand_number(int(s[1].replace(")", EMPTY_STRING)))
    elif func_name.startswith("WHEN-COMPILED"):
        ti_c = os.path.getmtime('converted/' + module + '.py')
        date_time = datetime.fromtimestamp(ti_c)
        result = date_time.strftime('%Y%m%d%H%M%S')

    return result

def Add_File_Variable(list, name: str, assign: str, organization: str, access: str, record_key: str, file_status: str):
    for l in list:
        if l.name == name:
            return list

    list.append(COBOLFileVariable(name, assign, organization, access, record_key, file_status))

    return list

def Set_Variable_Address(caller_module, main_variable_memory, variable_lists, name: str, value, parent: str):
    var = None
    for var_list in variable_lists:
        var = _find_variable(var_list, name)
        if var != None:
            break

    if var != None:
        if type(value) == AddressModule:
            var.value = ADDRESS_INDICATOR
            var.address_module = value

        else:
            var2 = None
            for var_list in variable_lists:
                var2 = _find_variable(var_list, value)
                if var2 != None:
                    break

            if var2 != None:
                var.value = ADDRESS_INDICATOR
                if var2.data_type == POINTER_DATATYPE:
                    var.address_module = var2.address_module
                else:
                    var.address_module = AddressModule(caller_module, var2.name)

    return [True, main_variable_memory]

def Set_Variable(main_variable_memory, variable_lists, name: str, value, parent: str, index_pos = 0, caller_module = None):
    if type(value) == AddressModule or str(value).startswith(ADDRESS_INDICATOR):
        if str(value).startswith(ADDRESS_INDICATOR):
            value = AddressModule(caller_module, str(value).replace(ADDRESS_INDICATOR, EMPTY_STRING))
        return Set_Variable_Address(caller_module, main_variable_memory, variable_lists, name, value, name)

    modified = _subscripted_reference_modification(name)
    if modified != None:
        whole = str(Get_Variable_Value(main_variable_memory, variable_lists, modified[0], modified[0], True))
        begin, end = _reference_modified(whole, modified[1], modified[2], main_variable_memory, variable_lists)
        part = str(value)[:end - begin].ljust(end - begin)
        return Set_Variable(main_variable_memory, variable_lists, modified[0], whole[:begin] + part + whole[end:], modified[0], index_pos, caller_module)

    found = [False, main_variable_memory]
    for var_list in variable_lists:
        found = _set_variable(main_variable_memory, var_list, name, value, [parent], index_pos, variable_lists, caller_module)
        if found[0]:
            break
    return found

def _set_variable(main_variable_memory, var_list, name: str, value: str, parent, index_pos: int, orig_var_list, caller_module):
    count = 0
    occurrence = 1
    if type(value) == list:
        value = str(value[0])
    else:
        value = str(value)
    var_name = name
    new_value = EMPTY_STRING
    is_hex = False
    sub_string = []

    if OPEN_PARENS in name:
        s = name.split(OPEN_PARENS)
        var_name = s[0]
        offset_val = s[1].replace(CLOSE_PARENS, EMPTY_STRING)
        if offset_val.isnumeric():
            occurrence = int(offset_val)
        elif COLON in offset_val:
            occurrence = 1
            s1 = offset_val.split(COLON)
            s_start = 1
            s_end = 1
            s_start = _subscript_value(s1[0], main_variable_memory, orig_var_list)
            s_end = _subscript_value(s1[1], main_variable_memory, orig_var_list)
            sub_string = [s_start - 1, s_end]
        else:
            occurrence = _subscript_value(offset_val, main_variable_memory, orig_var_list)

    for var in var_list:
        if var.name == var_name or var.parent in parent:
            if str(value).startswith(ACCEPT_VALUE_FLAG):
                value = parse_accept_statement(value)
            count = count + 1
            if var.level == LEVEL_88:
                if value == 'True':
                    main_variable_memory = Set_Variable(main_variable_memory, orig_var_list, var.parent, var.level88value, var.parent)[1]
                else:
                    vp = _find_variable(var_list, var.parent)
                    l = ZERO
                    if vp != None:
                        l = vp.length
                        if l == ZERO:
                            l = vp.child_length
                    t = EMPTY_STRING
                    ch = SPACE
                    if value.isnumeric():
                        ch = ZERO_STRING
                    t = pad_char(l, ch)
                    t1 = t + value
                    value = t1[len(t1) - l:]
                    var.level88value.append(value)
                return [True, main_variable_memory]
            elif var.data_type == POINTER_DATATYPE or var.value.startswith(ADDRESS_INDICATOR):
                if not hasattr(var, 'address_module'):
                    raise Protection_Exception()
                var.address_module.module.set_value(var.address_module.position, value)
                return [True, main_variable_memory]
            else:
                if var.data_type in NUMERIC_DATA_TYPES and value.startswith(HEX_PREFIX):
                    # MOVE X'..' to a numeric field copies the bytes as they are
                    # (converted below for COMP-3 and binary fields)
                    pass
                elif var.data_type in NUMERIC_DATA_TYPES:
                    if value == INIT_VALUE:
                        value = ZERO
                    value = value.strip()
                    if value.strip() == EMPTY_STRING or value.strip() == SPACES_INITIALIZER:
                        value = ZERO_STRING
                    value = _scaled_digits(value, var)
                    tval = value
                    if tval.startswith(DASH):
                        tval = tval[1:]
                    if not tval.isnumeric():
                        raise Data_Exception()
                    if var.data_type == NUMERIC_SIGNED_DATA_TYPE:
                        if value.startswith(NEGATIVE_SIGN):
                            var.sign = NEGATIVE_SIGN
                            if var.comp_indicator not in BINARY_COMP_LIST:
                                value = value[1:]
                        else:
                            var.sign = POSITIVE_SIGN
                    else:
                        value = tval
                    pad_length = var.unpacked_length
                    if var.comp_indicator == COMP_3_INDICATOR:
                        # a packed field holds two digits (or a digit and the sign) per byte
                        pad_length = var.length * 2
                        if not value.endswith(POSITIVE_SIGNED_HEX_FLAG) and not value.endswith(NEGATIVE_SIGNED_HEX_FLAG) and not value.endswith(UNSIGNED_HEX_FLAG):
                            if var.data_type == NUMERIC_SIGNED_DATA_TYPE:
                                if var.sign == NEGATIVE_SIGN:
                                    value = value + NEGATIVE_SIGNED_HEX_FLAG
                                else:
                                    value = value + POSITIVE_SIGNED_HEX_FLAG
                            else:
                                value = value + UNSIGNED_HEX_FLAG
                    value = str(value)
                    # Binary COMP stores the integer. Padding the character
                    # form would push a leading minus into the digits
                    # ("-1" in a 4-digit field becomes "00-1").
                    if var.comp_indicator not in BINARY_COMP_LIST:
                        value = value.rjust(pad_length, ZERO_STRING)
                if var.comp_indicator == COMP_3_INDICATOR:
                    if value.startswith(HEX_PREFIX):
                        value = value.replace(HEX_PREFIX, EMPTY_STRING)
                    value = convert_to_comp3(value, var)
                elif var.comp_indicator in BINARY_COMP_LIST:
                    if value.startswith(HEX_PREFIX):
                        value = value.replace(HEX_PREFIX, EMPTY_STRING)
                        new_value = EMPTY_STRING
                        for x in range(0, len(value), 2):
                            new_value = new_value + find_hex_value(value[x:x+2]).EBCDIC_value
                        value = new_value
                    else:
                        value = convert_to_comp(value, var)
                length = var.length
                if length == ZERO:
                    length = var.child_length
                var_parent = _find_variable(var_list, var.parent)
                start = var.main_memory_position
                if var_parent != None:
                    pl = int(var_parent.child_length / var_parent.child_length_divisor)
                    start = (pl * (occurrence - 1)) + start
                if str(value).startswith(HEX_PREFIX):
                    is_hex = True
                    value = value.replace(HEX_PREFIX, EMPTY_STRING)
                    new_value = EMPTY_STRING
                    for x in range(0, len(value), 2):
                        eh = find_hex_value(value[x:x+2])
                        new_value = new_value + eh.EBCDIC_value
                    value = new_value[:length]
                    var.is_hex = is_hex
                elif str(value).startswith(INIT_ALL_PREFIX):
                    tv = value.replace(INIT_ALL_PREFIX, EMPTY_STRING)
                    le = var.length
                    if le == ZERO:
                        le = var.child_length
                    value = pad_char(le, tv)
                elif str(value) == SPACES_INITIALIZER:
                    value = pad(length)
                elif var.data_type not in NUMERIC_DATA_TYPES:
                    if value == INIT_VALUE:
                        value = EMPTY_STRING
                    value = value.ljust(length, SPACE)
                
                if len(sub_string) > 0:
                    start = start + sub_string[0]
                    length = sub_string[1]
                    value = value[0:length]
                if var.name == DFHCOMMAREA_NAME:
                    _write_file(orig_var_list[0][0].value + COMM_AREA_EXT, value)
                else:
                    if var.data_type in NUMERIC_DATA_TYPES:
                        main_variable_memory = main_variable_memory[:start] + value[len(value) - length:length + 1] + main_variable_memory[start + length:]
                    else:
                        main_variable_memory = main_variable_memory[:start] + value[:length] + main_variable_memory[start + length:]
            return [True, main_variable_memory]
        else:
            count = count + 1

    return [False, main_variable_memory]

def _inspect_region(value: str, before, after):
    """The [start, end) region of value an INSPECT phrase looks at: after the
    first occurrence of `after` (none: empty region) and up to the first
    occurrence of `before` that follows (none: the end of the value)."""
    start = 0
    if after is not None:
        found = value.find(str(after))
        if found < 0:
            return (len(value), len(value))
        start = found + len(str(after))
    end = len(value)
    if before is not None:
        found = value.find(str(before), start)
        if found > -1:
            end = found
    return (start, end)

def Inspect_Tallying(main_variable_memory, variable_lists, name: str, counters):
    """INSPECT name TALLYING ...: counters is a list of (counter, phrases), each
    phrase (mode, operand, before, after), mode one of 'ALL', 'LEADING',
    'CHARACTERS' (operand None), before/after the BEFORE/AFTER INITIAL
    operands or None.

    COBOL rules: one left-to-right scan for all the phrases; at each position
    the phrases are tried in the order written and the first that matches
    within its region adds 1 to its counter, and the scan continues after the
    characters it matched. LEADING counts only occurrences contiguous from the
    start of its region. Counters are added to, not reset."""
    value = str(Get_Variable_Value(main_variable_memory, variable_lists, name, name, True))
    phrases = []
    for counter_index, (counter, counter_phrases) in enumerate(counters):
        for mode, operand, before, after in counter_phrases:
            phrases.append((counter_index, mode, None if operand is None else str(operand), _inspect_region(value, before, after)))
    counts = [0] * len(counters)
    leading_active = [True] * len(phrases)
    pos = 0
    while pos < len(value):
        matched_by = -1
        size = 1
        for i, (counter_index, mode, operand, (start, end)) in enumerate(phrases):
            if pos < start:
                continue
            if mode == 'CHARACTERS':
                size = 1
            else:
                if operand == EMPTY_STRING or (mode == 'LEADING' and not leading_active[i]):
                    continue
                if not value.startswith(operand, pos):
                    continue
                size = len(operand)
            if pos + size > end:
                continue
            counts[counter_index] = counts[counter_index] + 1
            matched_by = i
            break
        for i, (counter_index, mode, operand, (start, end)) in enumerate(phrases):
            if mode == 'LEADING' and matched_by != i and pos >= start:
                leading_active[i] = False
        pos = pos + (size if matched_by > -1 else 1)

    for (counter, counter_phrases), count in zip(counters, counts):
        if count > 0:
            current = Get_Variable_Value(main_variable_memory, variable_lists, counter, counter)
            main_variable_memory = Set_Variable(main_variable_memory, variable_lists, counter, str(int(current) + count), counter)[1]
    return [True, main_variable_memory]

def Inspect_Replacing(main_variable_memory, variable_lists, name: str, phrases):
    """INSPECT name REPLACING ... phrases: a list of (mode, from, to), mode one of
    'ALL', 'LEADING', 'FIRST', 'CHARACTERS' (from is ignored for CHARACTERS).

    COBOL rules: the field is scanned left to right; at each position the phrases
    are tried in order and the first that matches replaces its characters, and the
    scan continues after them. FIRST applies once; LEADING only to occurrences
    contiguous from the start of the field; CHARACTERS replaces one character.
    The replacement is made the same length as what it replaces, so the field
    length never changes (a one-character replacement, e.g. a figurative
    constant, is repeated)."""
    value = str(Get_Variable_Value(main_variable_memory, variable_lists, name, name, True))
    result = list(value)
    first_done = [False] * len(phrases)
    leading_active = [True] * len(phrases)
    pos = 0
    while pos < len(value):
        matched_by = -1
        size = 1
        for i, (mode, orig, rep) in enumerate(phrases):
            if mode == 'CHARACTERS':
                size = 1
            else:
                orig = str(orig)
                if orig == EMPTY_STRING:
                    continue
                if mode == 'FIRST' and first_done[i]:
                    continue
                if mode == 'LEADING' and not leading_active[i]:
                    continue
                if not value.startswith(orig, pos):
                    continue
                size = len(orig)
            rep = str(rep)
            if len(rep) == 1:
                rep = rep * size
            rep = rep[:size].ljust(size)
            result[pos:pos + size] = list(rep)
            if mode == 'FIRST':
                first_done[i] = True
            matched_by = i
            break
        for i, (mode, orig, rep) in enumerate(phrases):
            if mode == 'LEADING' and matched_by != i:
                leading_active[i] = False
        pos = pos + (size if matched_by > -1 else 1)

    main_variable_memory = Set_Variable(main_variable_memory, variable_lists, name, EMPTY_STRING.join(result), name)[1]
    return [True, main_variable_memory]

def Replace_Variable_Value(main_variable_memory, variable_lists, name: str, orig: str, rep: str, only_first = False):
    result = Get_Variable_Value(main_variable_memory, variable_lists, name, name, False)
    if result != EMPTY_STRING:
        orig_array = list(orig)
        rep_array = list(rep)
        count = 0
        num = -1
        if only_first:
            num = 1
        for o in orig_array:
            new_val = rep_array[count]
            result = result.replace(o, new_val, num)
            count = count + 1

        main_variable_memory = Set_Variable(main_variable_memory, variable_lists, name, result, name)[1]
        return [True, main_variable_memory]

    return [False, main_variable_memory]

def Build_String(main_variable_memory, variable_lists, target: str, strings):
    """STRING ... INTO target. Each piece is [source, delimiter] for a data
    name, or [characters, delimiter, 'LITERAL'] for a quoted literal. SIZE
    takes every character. Any other delimiter takes the characters before
    the first time it occurs; SPACE is that delimiter. A field with no
    occurrence contributes all of its characters."""
    concat_string = EMPTY_STRING
    for piece in strings:
        if len(piece) > 2 and piece[2] == "LITERAL":
            val = piece[0]
        else:
            val = Get_Variable_Value(main_variable_memory, variable_lists, piece[0], piece[0], True)
        delim = piece[1]
        if delim == "SIZE":
            concat_string = concat_string + val
        else:
            stop = val.find(SPACE if delim == "SPACE" else delim)
            concat_string = concat_string + (val if stop < 0 else val[:stop])

    main_variable_memory = Set_Variable(main_variable_memory, variable_lists, target, concat_string, target)[1]

    return main_variable_memory

def Get_Variable_Length(variable_lists, name: str):
    for var_list in variable_lists:
        var = _find_variable(var_list, name)
        if var != None:
            if var.length == ZERO:
                return var.child_length

            return var.length
    return ZERO

def Get_Variable_Address(caller_module, main_variable_memory, variable_lists, name: str, parent: str, force_str = False):
    var = None

    for var_list in variable_lists:
        var = _find_variable(var_list, name)
        if var != None:
            break

    if var == None and caller_module != None:
        result = caller_module.retrieve_pointer(name)
    elif var != None:
        result = AddressModule(caller_module, var.name)
    else:
        result = AddressModule(caller_module, 'not found')

    return result

def _subscripted_reference_modification(name: str):
    """T(I)(start:length) -> ['T(I)', 'start', 'length'] (length may be
    empty); None for any other name."""
    if not name.endswith(CLOSE_PARENS) or name.count(OPEN_PARENS) != 2:
        return None
    second = name.rindex(OPEN_PARENS)
    if name[second - 1] != CLOSE_PARENS or COLON not in name[second:]:
        return None
    start, _, length = name[second + 1:-1].partition(COLON)
    return [name[:second], start, length]

def _reference_modified(value: str, start: str, length: str, main_variable_memory, variable_lists):
    """The [from, to) slice positions that start:length select in value."""
    begin = _subscript_value(start, main_variable_memory, variable_lists) - 1
    if length == EMPTY_STRING:
        return [begin, len(value)]
    return [begin, begin + _subscript_value(length, main_variable_memory, variable_lists)]

def Get_Variable_Text(main_variable_memory, variable_lists, name: str) -> str:
    """A data item as a MOVE to an alphanumeric item sees it: the characters
    it holds; a numeric item's digits as stored (PIC 99 holding 1 is 01),
    without a sign, as COBOL moves only the digits."""
    value = Get_Variable_Value(main_variable_memory, variable_lists, name, name, True)
    var = None
    for var_list in variable_lists:
        var = _find_variable(var_list, name.split(OPEN_PARENS)[0])
        if var != None:
            break
    if var != None and var.data_type == NUMERIC_SIGNED_DATA_TYPE and value[:1] in (MINUS_SIGN, PLUS_SIGN):
        value = value[1:]
    return value

def Get_Variable_Value(main_variable_memory, variable_lists, name: str, parent: str, force_str = False):
    t = EMPTY_STRING

    modified = _subscripted_reference_modification(name)
    if modified != None:
        value = str(Get_Variable_Value(main_variable_memory, variable_lists, modified[0], modified[0], True))
        begin, end = _reference_modified(value, modified[1], modified[2], main_variable_memory, variable_lists)
        return value[begin:end]

    if name == LOW_VALUES_NAME:
        return pad_char(100, '\x00')
    
    if name == HIGH_VALUES_NAME:
        return pad_char(100, '\xff')

    if name.startswith(LENGTH_FUNC_PREFIX):
        type_result = Get_Variable_Length(variable_lists, name[len(LENGTH_FUNC_PREFIX):])
        return type_result

    for var_list in variable_lists:
        t = _get_variable_value(main_variable_memory, var_list, name, [parent], force_str, variable_lists)
        if t[1] > 0:
            break

    return t[0]

def _get_variable_value(main_variable_memory, var_list, name: str, parent, force_str, orig_var_list):
    count = 0
    found_count = 0
    occurrence = 1
    result = EMPTY_STRING
    var_name = name
    type_result = EMPTY_STRING
    sub_string = EMPTY_STRING

    if OPEN_PARENS in name and COLON not in name:
        s = name.split(OPEN_PARENS)
        var_name = s[0]
        if COMMA in s[1]:
            occurrence = _get_multidimensional_array_values(var_name, s[1].replace(CLOSE_PARENS, EMPTY_STRING), main_variable_memory, orig_var_list)
        else:
            offset_val = s[1].replace(CLOSE_PARENS, EMPTY_STRING)
            occurrence = _subscript_value(offset_val, main_variable_memory, orig_var_list)
    elif OPEN_PARENS in name and COLON in name:
        s = var_name.split(OPEN_PARENS)
        var_name = s[0]
        temp_sub_string = s[1].replace(CLOSE_PARENS, EMPTY_STRING).split(COLON)
        if temp_sub_string[0].isnumeric() and temp_sub_string[1].isnumeric():
            sub_string = str(int(temp_sub_string[0]) - 1) + COLON + str(int(temp_sub_string[0]) + int(temp_sub_string[1]) - 1)
        else:
            s_start = 0
            s_end = 0
            if not temp_sub_string[0].isnumeric():
                s_start = Get_Variable_Value(main_variable_memory, orig_var_list, temp_sub_string[0], temp_sub_string[0])
            else:
                s_start = int(temp_sub_string[0])
            if not temp_sub_string[1].isnumeric():
                s_end = Get_Variable_Value(main_variable_memory, orig_var_list, temp_sub_string[1], temp_sub_string[1])
            else:
                s_end = int(temp_sub_string[1])

            sub_string = str(s_start - 1) + COLON + str(s_start - 1 + s_end)

    var = _find_variable(var_list, var_name)

    if var != None:
        if var.name == var_name or var.parent in parent:
            if var.name == DFHCOMMAREA_NAME:
                result = result + _read_file(orig_var_list[0][0].value + COMM_AREA_EXT)
                count = len(var_list)
                found_count = 1
            elif var.level == LEVEL_88:
                var_parent = _find_variable(var_list, var.parent)
                if var_parent != None:
                    result = _is_level_88_value(Get_Variable_Value(main_variable_memory, orig_var_list, var_parent.name, var_parent.name), var_parent, var.level88value)
                else:
                    result = False
                count = len(var_list)
                found_count = 1
            elif var.value == ADDRESS_INDICATOR:
                if not hasattr(var, 'address_module'):
                    raise Protection_Exception()
                if var.data_type == POINTER_DATATYPE:
                    result = ADDRESS_INDICATOR + var.address_module.position
                else:
                    result = var.address_module.module.retrieve_pointer(var.address_module.position)
                found_count = 1
                count = 1
            else:
                length = var.length
                if length == ZERO:
                    length = var.child_length
                if length == ZERO and var.redefines != EMPTY_STRING:
                    rvar = _find_variable(var_list, var.redefines)
                    length = rvar.length
                    if length == ZERO:
                        length = rvar.child_length
                var_parent = _find_variable(var_list, var.parent)
                if occurrence > 0 and var_parent != None:
                    if var_parent.occurs_length > 0:
                        if occurrence > var_parent.occurs_length:
                            result = EMPTY_STRING
                            found_count = 1
                            return [result, found_count, result, 1, var]
                        
                start = var.main_memory_position
                start = _calc_start_pos(var_list, var_parent, start, occurrence)
                result = main_variable_memory[start:start + length]

                if sub_string != EMPTY_STRING:
                    ss = sub_string.split(COLON)
                    result = result[int(ss[0]):int(ss[1])]

                if var.data_type in NUMERIC_DATA_TYPES:
                    if var.comp_indicator == COMP_3_INDICATOR:
                        result = convert_from_comp3(result, var)
                    elif var.comp_indicator in BINARY_COMP_LIST:
                        result = convert_from_comp(var, result)
                    elif var.data_type == NUMERIC_SIGNED_DATA_TYPE:
                        if var.sign == NEGATIVE_SIGN:
                            result = var.sign + result
                elif var.level == LEVEL_88:
                    result = result in var.level88value
                count = len(var_list)
                found_count = 1
    
    if var != None:
        if var.data_type in NUMERIC_DATA_TYPES and result != EMPTY_STRING:
            if result.endswith(PERIOD):
                result = result[0:len(result) - 1]

            result = result.strip()
            if result == EMPTY_STRING:
                result = ZERO_STRING
                
            try:
                type_result = int(result)
            except ValueError:
                raise Data_Exception()
            if var.decimal_length > 0:
                type_result = Decimal(type_result).scaleb(-var.decimal_length)
        else:
            type_result = result
    else:
        type_result = result

    if force_str:
        type_result = str(result)

    return [type_result, found_count, result, count, var]

def _calc_start_pos(var_list, var_parent: COBOLFileVariable, start: int, occurrence: int):
    result = start
    if var_parent != None:
        if var_parent.child_length > 0:
            pl = int(var_parent.child_length / var_parent.child_length_divisor)
            start = (pl * (occurrence - 1)) + start
            result = start
        else:
            result = result = _calc_start_pos(var_list, _find_variable(var_list, var_parent.parent), start, occurrence)
    return result

def _subscript_value(text: str, main_variable_memory, variable_lists) -> int:
    """A subscript as the translator writes it: 3, I, I+1, or I+-1 (I - 1)."""
    total = 0
    for term in text.split(PLUS_SIGN):
        if term == EMPTY_STRING:
            continue
        if term.lstrip(MINUS_SIGN).isdigit():
            total = total + int(term)
        else:
            total = total + int(Get_Variable_Value(main_variable_memory, variable_lists, term, term))
    return total

def _get_multidimensional_array_values(var_name: str, w_indexes: str, main_variable_memory: str, variable_lists):
    indexes = w_indexes.split(COMMA)
    parent_var = None
    var = None
    field_var = None
    occurence = 0

    for var_list in variable_lists:
        field_var = _find_variable(var_list, var_name)
        if field_var != None:
            break

    major_index = 0

    index = indexes[0]

    major_index = _subscript_value(index, main_variable_memory, variable_lists)

    sub_occurrences = 0
    main_occurrences = 0

    index = indexes[1]

    for var_list in variable_lists:
        var = _find_variable(var_list, index)
        if var != None:
            parent_var = _find_variable(var_list, var.parent)
            if parent_var != None:
                sub_occurrences = parent_var.occurs_length
                parent_parent_var = _find_variable(var_list, parent_var.parent)
                if parent_parent_var != None:
                    main_occurrences = parent_parent_var.occurs_length

    occurence = ((major_index - 1) * (sub_occurrences - 1)) + major_index

    if occurence > main_occurrences * sub_occurrences:
        occurence = occurence - 2

    if occurence <= 0:
        occurence = 1

    return occurence

def convert_from_comp3(temp_result: str, var: COBOLVariable):
    t = EMPTY_STRING
    result = EMPTY_STRING
    if temp_result[0:1] in NUMERIC_SIGNS:
        temp_result = temp_result[1:]
    for x in range(0, var.length):
        hv = find_hex_value_by_ebcdic(temp_result[x:x+1])
        t = t + hv.hex_value
    if t == EMPTY_STRING:
        temp_result = ZERO_STRING
    elif var.data_type == NUMERIC_DATA_TYPE:
        temp_result = t[0:len(t) - 1]
    elif t.endswith(NEGATIVE_SIGNED_HEX_FLAG):
        if var.data_type == NUMERIC_SIGNED_DATA_TYPE:
            var.sign = NEGATIVE_SIGN
        else:
            var = EMPTY_STRING
        temp_result = t[0:len(t) - 1]
    else:
        if var.data_type == NUMERIC_SIGNED_DATA_TYPE:
            var.sign = POSITIVE_SIGN
        else:
            var.sign = EMPTY_STRING
        temp_result = t[0:len(t) - 1]
    result = result +  var.sign + temp_result

    return result

def convert_from_comp(var: COBOLVariable, temp_result: str):
    result = EMPTY_STRING
    signed = var.data_type == NUMERIC_SIGNED_DATA_TYPE
    t = EMPTY_STRING
    for x in range(0, len(temp_result), 1):
        t = t + find_hex_value_by_ebcdic(temp_result[x:x+1]).hex_value
    result = result + str(fromhex(t, signed))  

    return result

def convert_to_comp3(value: str, var: COBOLVariable):
    result = EMPTY_STRING
    if len(value) % 2 != ZERO:
        value = ZERO_STRING + value

    for x in range(0,len(value), 2):
        hv = find_hex_value(value[x:x+2])
        result = result + hv.EBCDIC_value

    return result

def convert_to_comp(value, var):
    return tohex(int(value), var.length)

def convert_multi_comp(var_list, var: COBOLVariable, value: str):
    children = _find_all_children(var_list, var.name)
    new_value = EMPTY_STRING
    start = 0
    for child in children:
        l = child.length
        if l == ZERO:
            new_value = new_value + convert_multi_comp(var_list, var, value[start:])
        else:
            new_value = new_value + convert_to_comp(value[start:start+l], child)

    return new_value

def Get_All_Variables(main_module, caller_module, main_variable_memory, variable_lists, name: str):
    children = []
    for var_list in variable_lists:
        for vars in var_list:
            if vars.name == name:
                children = _find_all_children(var_list, name)
                break
            
    for child in children:
        if child.name == 'FILLER' or child.name.startswith('FILLER__'):
            continue
        x = 0
        main_variable_memory = Set_Variable(main_variable_memory, variable_lists, child.name, Get_Variable_From_Caller(main_module, caller_module, child.name), child.name)[1]
        x = 0

    return main_variable_memory

def Get_Variable_From_Caller(main_module, caller_module, name: str):
    result = caller_module.get_value(main_module, name)
    return result

def _scaled_digits(value: str, var) -> str:
    """A number as the digits a field stores: the decimal point implied by
    the PICTURE's V (decimals beyond it are truncated, as MOVE does), and
    high-order digits beyond the field's length dropped. A leading - is kept."""
    try:
        number = Decimal(value)
    except InvalidOperation:
        return value
    scaled = int((abs(number) * (Decimal(10) ** var.decimal_length)).to_integral_value(rounding=ROUND_DOWN))
    digits = str(scaled)
    if var.comp_indicator in BINARY_COMP_LIST:
        # a binary field holds what its bytes hold, as with IBM's TRUNC(BIN)
        pass
    elif var.unpacked_length > 0 and len(digits) > var.unpacked_length:
        digits = digits[-var.unpacked_length:]
    if number < 0 and scaled != 0:
        return MINUS_SIGN + digits
    return digits

def _with_decimal_point(digits: str, decimals: int) -> str:
    sign = EMPTY_STRING
    if digits[:1] in (MINUS_SIGN, PLUS_SIGN):
        sign, digits = digits[:1], digits[1:]
    digits = digits.rjust(decimals + 1, ZERO_STRING)
    return sign + digits[:-decimals] + PERIOD + digits[-decimals:]

def Display_Variable(calling_module, main_variable_memory, variable_lists, name: str, parent: str, is_literal: bool, is_last: bool):
    dv = name
    if is_literal == False:
        get_length_of = False
        if name.startswith(LENGTH_FUNC_PREFIX):
            get_length_of = True
            name = name[len(LENGTH_FUNC_PREFIX):]
            dv = Get_Variable_Length(variable_lists, name)
        elif _subscripted_reference_modification(name) != None:
            dv = Get_Variable_Value(main_variable_memory, variable_lists, name, name)
        else:
            for var_list in variable_lists:            
                r = _get_variable_value(main_variable_memory, var_list, name, [parent], False, variable_lists)
                if r[1] > 0:
                    if get_length_of:
                        dv = str(r[4].length)
                    else:
                        dv = r[2]
                    if r[4] != None:
                        var = r[4]
                        if var.data_type in NUMERIC_DATA_TYPES and var.decimal_length > 0 and var.comp_indicator in (EMPTY_STRING, COMP_3_INDICATOR) \
                                and var.display_mask == EMPTY_STRING and not get_length_of:
                            dv = _with_decimal_point(str(dv), var.decimal_length)
                        if var.display_mask != EMPTY_STRING:
                            if var.display_mask.endswith(DASH):
                                if (int(dv) < 0):
                                    dv = dv + DASH
                                else:
                                    dv = dv + SPACE 

                                dv = dv[1:]

                            if COMMA in var.display_mask:
                                indices = _find_indices(COMMA, var.display_mask)
                                dv = dv[len(indices):]
                                for i in indices:
                                    dv = dv[0:i] + COMMA + dv[i:]

                            if ZERO_MASK in var.display_mask:
                                pos = 0
                                for c in var.display_mask:
                                    if c == ZERO_MASK and dv[pos:pos + 1] == ZERO_STRING:
                                        dv = dv[0:pos] + SPACE + dv[pos + 1:]
                                    pos = pos + 1

                            pos = 0
                            for c in dv:
                                if c == COMMA and dv[pos + 1:pos + 2] == SPACE:
                                    dv = dv[0:pos] + SPACE + dv[pos + 1:]
                                pos = pos + 1
                                        
                    break

    print_value(dv, calling_module)

    return

def Translate_Arguments(sig_args, args):
    if len(args) == ZERO or sig_args == "()":
        return EMPTY_STRING

    return args

def Build_Comm_Area(module_name: str, data, variable_lists,eib_memory: str, term_id = "TERM", trans_id = "XXXX"):
    comm_area = EMPTY_STRING
    for d in data:
        comm_area = comm_area + d

    _write_file(module_name + COMM_AREA_EXT, comm_area)

    eib_memory = Set_Variable(eib_memory, variable_lists, "EIBCALEN", len(comm_area), "EIBCALEN")[1]
    eib_memory = Set_Variable(eib_memory, variable_lists, "EIBDATE", format_date_cyyddd(), "EIBDATE")[1]
    eib_memory = Set_Variable(eib_memory, variable_lists, "EIBTIME", get_current_time(), "EIBTIME")[1]
    eib_memory = Set_Variable(eib_memory, variable_lists, "EIBTRMID", term_id, "EIBTRMID")[1]
    eib_memory = Set_Variable(eib_memory, variable_lists, "EIBTRNID", trans_id, "EIBTRNID")[1]

    _write_binary_file(module_name + EIB_EXT, bytes(eib_memory, 'utf-8'))

    return eib_memory    

def Retrieve_Comm_Area(main_variable_memory, variable_lists, variables, module_name: str):
    """The comm area back into the USING items: each item its own slice."""
    data = _read_file(module_name + COMM_AREA_EXT)
    if len(variables) == 1:
        return Set_Variable(main_variable_memory, variable_lists, variables[0], data, variables[0])[1]
    start = 0
    for variable in variables:
        length = Get_Variable_Length(variable_lists, variable)
        main_variable_memory = Set_Variable(main_variable_memory, variable_lists, variable, data[start:start + length], variable)[1]
        start = start + length
    return main_variable_memory

def Retrieve_EIB_Area(module_name: str):
    eib_data = _read_file(module_name + EIB_EXT, False)
    return eib_data

def append_file_data(file: str, data: str):
    _append_file(file, data)
    return

def _append_file(file: str, data: str):
    _append_binary_file(file,bytes(data, 'utf-8'))
    return

def _append_binary_file(file: str, data):
    _write_file_data(file,data,"ab")
    return

def write_file_data(file: str, data: str):
    _write_file(file, data)
    return

def _write_file(file: str, data: str):
    _write_binary_file(file,bytes(data, 'utf-8'))
    return

def _write_binary_file(file: str, data):
    _write_file_data(file,data,"wb")
    return

def _write_file_data(file: str, data, method: str):
    f = open(file,method)
    f.write(data)
    f.close()
    return

def _read_file(file: str, remove_line_breaks = True):
    if exists(file) == False:
        return EMPTY_STRING
    result = EMPTY_STRING
    with open(file, mode="rb") as file:
        for line in file:
            line = str(line, encoding="utf-8")
            if remove_line_breaks:
                line = line.replace(NEWLINE, EMPTY_STRING)
            result = result + line
    return result

def _file_exists(file: str):
    return exists(file)

def cat_file(file: str):
    with open(file, 'r') as f:
        print(f.read())
    return

def format_date_cyyddd():
    now = datetime.now()
    century = str(now.year)[0:1]
    if century == '1':
        century = '0'
    else:
        century = '1'
    cyyddd = f"{century}{now.year % 100:02}{now.timetuple().tm_yday:03}".rjust(7, ZERO_STRING)
    return cyyddd

def get_current_time():
    now = datetime.now()
    time = now.strftime("%H%M%S").rjust(7, ZERO_STRING)
    return time

def milliseconds_since_1900():
    start = datetime(1900, 1, 1)
    now = datetime.now()
    diff = now - start
    milliseconds = diff.total_seconds() * 1000
    return int(milliseconds)

def print_value(l: str, calling_module):
    end_l = EMPTY_STRING
    if l == EMPTY_STRING:
        end_l = NEWLINE
    calling_module.print_out(l, end_l)
    return

def gen_rand(length: int):
    return ''.join(random.choices(string.ascii_lowercase + string.ascii_uppercase + string.digits, k=length))

def gen_rand_number(limit):
    """FUNCTION RANDOM(n), as this runtime has it: a whole number from 1 to n
    (a position in an n-character list, as RANDSTR uses it)."""
    return randint(1, limit)

def Check_Value_Numeric(value):
    return str(value).isnumeric()


# ---------------------------------------------------------------------------
# Conditions (generated by cobol_expressions.py)

class Figurative:
    """A figurative constant (SPACES, ZEROS, LOW-VALUES, HIGH-VALUES, QUOTES,
    ALL 'x'): as long as whatever it is compared with."""
    def __init__(self, text: str):
        self.text = text

    def fit(self, length: int) -> str:
        length = max(length, 1)
        return (self.text * length)[:length]


SPACES = Figurative(" ")
ZEROS = Figurative("0")
LOW_VALUES = Figurative("\x00")
HIGH_VALUES = Figurative("\xff")
QUOTES = Figurative("'")


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) or type(value).__name__ == "Decimal"


def _as_number(value):
    if _is_number(value):
        return value
    try:
        text = str(value).strip()
        return int(text) if text.lstrip("+-").isdigit() else Decimal(text)
    except (ValueError, InvalidOperation):
        return None


def Compare(left, operator: str, right) -> bool:
    """A COBOL relation condition: numbers compare as numbers; otherwise as
    text, the shorter side padded with spaces; a figurative constant takes the
    length of the other side."""
    if isinstance(left, Figurative) and isinstance(right, Figurative):
        left, right = left.text, right.text
    elif isinstance(right, Figurative):
        if right.text == "0" and _as_number(left) is not None:
            left, right = _as_number(left), 0
        else:
            left = str(left)
            right = right.fit(len(left))
    elif isinstance(left, Figurative):
        if left.text == "0" and _as_number(right) is not None:
            left, right = 0, _as_number(right)
        else:
            right = str(right)
            left = left.fit(len(right))
    if _is_number(left) or _is_number(right):
        l, r = _as_number(left), _as_number(right)
        if l is not None and r is not None:
            left, right = l, r
        else:
            left, right = str(left), str(right)
    if isinstance(left, str) and isinstance(right, str):
        width = max(len(left), len(right))
        left, right = left.ljust(width), right.ljust(width)
    if operator == "=":
        return left == right
    if operator == "<>":
        return left != right
    if operator == ">":
        return left > right
    if operator == "<":
        return left < right
    if operator == ">=":
        return left >= right
    if operator == "<=":
        return left <= right
    raise ValueError("unknown comparison " + operator)


def Is_Class(value, class_name: str) -> bool:
    """NUMERIC, ALPHABETIC, ALPHABETIC-LOWER, ALPHABETIC-UPPER class conditions."""
    if class_name == "NUMERIC":
        if _is_number(value):
            return True
        text = str(value)
        return text != EMPTY_STRING and text.isdigit()
    text = str(value)
    if class_name == "ALPHABETIC":
        return all(c.isalpha() or c == SPACE for c in text)
    if class_name == "ALPHABETIC-LOWER":
        return all(c.islower() or c == SPACE for c in text)
    if class_name == "ALPHABETIC-UPPER":
        return all(c.isupper() or c == SPACE for c in text)
    raise ValueError("unknown class " + class_name)


class Computed:
    """The value of a COMPUTE expression. size_error is set when the
    expression divides by zero, or (Store_Computed) the value does not fit."""
    def __init__(self, expression):
        self.size_error = False
        self.evaluate(expression)

    def evaluate(self, expression):
        """The next receiving item's value (ADD a TO x y: x + a, then y + a);
        size_error stays set once set."""
        try:
            self.value = expression()
        except (ZeroDivisionError, ArithmeticError):
            self.value = None
            self.size_error = True


def Store_Computed(main_variable_memory, variable_lists, name: str, computed: Computed, rounded: bool, size_error_phrase: bool):
    """COMPUTE's store into one target: rounded (half away from zero) or
    truncated to the target's decimal places. A value too large for the
    target is a size error: with an ON SIZE ERROR phrase the target is left
    unchanged, without one the high-order digits are lost."""
    if computed.value is None:
        return [False, main_variable_memory]
    var = None
    for var_list in variable_lists:
        var = _find_variable(var_list, name.split(OPEN_PARENS)[0])
        if var != None:
            break
    value = Decimal(str(computed.value))
    if var != None and var.data_type in NUMERIC_DATA_TYPES:
        places = Decimal(1).scaleb(-var.decimal_length)
        value = value.quantize(places, rounding=ROUND_HALF_UP if rounded else ROUND_DOWN)
        if var.comp_indicator in BINARY_COMP_LIST:
            # a binary field holds what its bytes hold, as with IBM's TRUNC(BIN)
            limit = Decimal(2) ** (8 * var.length - (1 if var.data_type == NUMERIC_SIGNED_DATA_TYPE else 0))
        else:
            limit = Decimal(10) ** (getattr(var, "digits", var.unpacked_length) - var.decimal_length)
        if abs(value) * (Decimal(10) ** var.decimal_length if var.comp_indicator in BINARY_COMP_LIST else 1) >= limit:
            computed.size_error = True
            if size_error_phrase:
                return [False, main_variable_memory]
    return Set_Variable(main_variable_memory, variable_lists, name, format(value, "f"), name)


def Divide(dividend, divisor, places: int):
    """A quotient in a COBOL expression, truncated to `places` decimal places."""
    quotient = Decimal(str(_as_number(dividend))) / Decimal(str(_as_number(divisor)))
    if places == 0:
        return int(quotient.to_integral_value(rounding=ROUND_DOWN))
    return quotient.quantize(Decimal(1).scaleb(-places), rounding=ROUND_DOWN)


def Is_In_Class(value, characters: str) -> bool:
    """A SPECIAL-NAMES CLASS condition: every character is one of the class's."""
    return all(c in characters for c in str(value))


def Sign_Is(value, sign: str) -> bool:
    """POSITIVE, NEGATIVE, ZERO sign conditions."""
    number = _as_number(value)
    if number is None:
        number = 0
    if sign == "POSITIVE":
        return number > 0
    if sign == "NEGATIVE":
        return number < 0
    return number == 0


def Hex_Literal(hex_digits: str) -> str:
    """X'C1C2': the characters for those EBCDIC bytes."""
    return EMPTY_STRING.join(find_hex_value(hex_digits[i:i + 2]).EBCDIC_value for i in range(0, len(hex_digits), 2))

def Get_Spaces(length: int):
    return pad(length)

def pad(l: int):
    return pad_char(l, SPACE)

def pad_char(l: int, ch: str):
    result = StringIO()
    for x in range(l):
        result.write(ch)

    return result.getvalue()

def _find_indices(ch: str, string: str):
    indexes = []
    index = -1
    while True:
        index = string.find(ch, index+1)
        if index == -1:
            break
        indexes.append(index)

    return indexes

def convert_open_method(method: str):
    if method == "INPUT":
        return "rb"
    elif method == "OUTPUT":
        return "ab"
    elif method == "INPUT-OUTPUT" or method == "I-O":
        return "ab+"
    
    return "ab+"

def convert_EBCDIC_hex_to_string(input: str, var: COBOLVariable):
    result = find_hex_value(input).EBCDIC_value
    return result

def convert_string_to_EBCDIC_value(input: str, var: COBOLVariable):
    result = EMPTY_STRING
    for c in input:
        if (var.data_type == NUMERIC_DATA_TYPE or var.data_type == NUMERIC_SIGNED_DATA_TYPE) and var.comp_indicator != EMPTY_STRING:
            result = result + c.encode('utf-8').hex().upper()
        else:            
            result = result + find_hex_value(c).EBCDIC_value
    return result

def find_hex_value(value: str):
    for hv in EBCDIC_ASCII_CHART:
        if hv.hex_value == value:
            return hv

    return EBCDIC_ASCII_CHART[0]

def find_hex_value_by_ascii(value: str):
    for hv in EBCDIC_ASCII_CHART:
        if hv.ASCII_value == value:
            return hv

    return EBCDIC_ASCII_CHART[0]

def find_hex_value_by_ebcdic(value: str):
    for hv in EBCDIC_ASCII_CHART:
        if hv.EBCDIC_value == value:
            return hv

    return EBCDIC_ASCII_CHART[0]

def find_hex_value_by_comp3(value: str):
    for hv in EBCDIC_ASCII_CHART:
        if hv.COMP3_value == value:
            return hv

    return EBCDIC_ASCII_CHART[0]

def parse_accept_statement(accept: str):
    result = accept.replace(ACCEPT_VALUE_FLAG, EMPTY_STRING).strip()
    if result != EMPTY_STRING:
        temp = EMPTY_STRING
        s = result.split(SPACE)
        if s[0] == "DAY":
            tt = datetime.today().timetuple()
            temp = str(tt.tm_year * 1000 + tt.tm_yday)
            if len(s) > 1:
                if s[1] != "YYYYDDD":
                    temp = str(temp)[2:]
            else:
                temp = str(temp)[2:]
        elif s[0] == 'DATE':
            temp = datetime.today().strftime("%Y%m%d")
            if len(s) > 1:
                if s[1] != "YYYYMMDD":
                    temp = str(temp)[2:]
            else:
                temp = str(temp)[2:]

        result = temp
    else:
        result = os.getenv(SYSIN_ENV_VARIABLE)
        if result == None:
            result = input("[input value]: ")

    return result

def get_hex_value(c: str):
    return hex(ord(c))

def tohex(val: int, bytes: int):
    step = 2
    nbits = bytes * 8
    h = hex((val + (1 << nbits)) % (1 << nbits))[2:]
    temp = h.rjust(bytes * 2, ZERO_STRING).upper()
    result = EMPTY_STRING
    for x in range(0, len(temp), step):
        result = result + find_hex_value(temp[x:x+step]).EBCDIC_value

    return result

def fromhex(val: str, sign: bool):
    v = val
    if v.startswith(HEX_DISPLAY_PREFIX):
        v = val[2:]
    return int.from_bytes(bytes.fromhex(v), byteorder=BIG_BYTE_ORDER, signed=sign)

def comp_conversion(var: COBOLVariable, value: str):
    result = EMPTY_STRING
    if var.comp_indicator == COMP_3_INDICATOR:
        if value.startswith(NEGATIVE_SIGN):
            var.sign = NEGATIVE_SIGN
            value = value[1:]
        if len(value) % 2 != 0:
            if var.data_type == NUMERIC_SIGNED_DATA_TYPE:
                if var.sign == NEGATIVE_SIGN:
                    value = value + NEGATIVE_SIGNED_HEX_FLAG
                else:
                    value = value + POSITIVE_SIGNED_HEX_FLAG            
            else:
                value = value + UNSIGNED_HEX_FLAG
        for x in range(0, len(value), 2):
            t = find_hex_value(value[x:x+2]).EBCDIC_value
            result = result + t
    else:
        result = value

    return result

def reverse_comparison_operator(operator: str):
    if operator == GREATER_THAN:
        return LESS_THAN
    elif operator == GREATER_THAN_EQUAL:
        return LESS_THAN_EQUAL
    elif operator == LESS_THAN:
        return GREATER_THAN
    elif operator == LESS_THAN_EQUAL:
        return GREATER_THAN_EQUAL
    
    return operator

def Cleanup():
    dir_name = Path.cwd()
    test = os.listdir(dir_name)

    for item in test:
        if item.endswith(COMM_AREA_EXT):
            os.remove(os.path.join(dir_name, item))

    for item in test:
        if item.endswith(EIB_EXT):
            os.remove(os.path.join(dir_name, item))

    return

def initialize():
    EBCDIC_ASCII_CHART.append(EBCDICASCII('00', '\x00', '\x00'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('01', '\x01', '\x01'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('02', '\x02', '\x02'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('03', '\x03', '\x03'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('04', '\xA6', '\x04'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('05', '\x09', '\x05'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('06', '\xA1', '\x06'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('07', '\x7F', '\x07'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('08', '\xA2', '\x08'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('09', '\xA3', '\x09'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('0A', '\xA4', '\x0A'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('0B', '\x0B', '\x0B'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('0C', '\x0C', '\x0C'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('0D', '\x0D', '\x0D'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('0E', '\x0E', '\x0E'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('0F', '\x0F', '\x0F'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('10', '\x10', '\x10'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('11', '\x11', '\x11'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('12', '\x12', '\x12'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('13', '\x13', '\x13'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('14', '\xAC', '\x14'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('15', '\xA5', '\x15'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('16', '\x08', '\x16'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('17', '\xA7', '\x17'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('18', '\x18', '\x18'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('19', '\x19', '\x19'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('1A', '\xA8', '\x1A'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('1B', '\xA9', '\x1B'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('1C', '\x1C', '\x1C'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('1D', '\x1D', '\x1D'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('1E', '\x1E', '\x1E'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('1F', '\x1F', '\x1F'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('20', '\xC3', ' '))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('21', '\xC4', '\x21'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('22', '\xC1', '"'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('23', '\xC5', '#'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('24', '\xC6', '$'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('25', '\x0A', '%'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('26', '\x17', '&'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('27', '\x1B', "'"))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('28', '\xC7', '('))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('29', '\xC8', ')'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('2A', '\xC9', '*'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('2B', '\xD0', '+'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('2C', '\xD1', ','))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('2D', '\x05', '\x2D'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('2E', '\x06', '.'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('2F', '\x07', '/'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('30', '\xD3', '0'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('31', '\xD4', '1'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('32', '\x16', '2'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('33', '\xD5', '3'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('34', '\xD6', '4'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('35', '\xC2', '5'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('36', '\xD7', '6'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('37', '\x04', '7'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('38', '\xD8', '8'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('39', '\xD9', '9'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('3A', '\xE0', ':'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('3B', '\xE2', ';'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('3C', '\x14', '<'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('3D', '\x15', '='))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('3E', '\x3E', '>'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('3F', '\x1A', '?'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('40', '\x20', '@'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('41', '\xE4', 'A'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('42', '\xE5', 'B'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('43', '\xE6', 'C'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('44', '\xE7', 'D'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('45', '\xE8', 'E'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('46', '\xE9', 'F'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('47', '\xF0', 'G'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('48', '\xF1', 'H'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('49', '\xF2', 'I'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('4A', '\x5B', 'J'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('4B', '\x2E', 'K'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('4C', '\x3C', 'L'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('4D', '\x28', 'M'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('4E', '\x2B', 'N'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('4F', '\x21', 'O'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('50', '\x26', 'P'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('51', '\xF3', 'Q'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('52', '\xF4', 'R'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('53', '\xF5', 'S'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('54', '\xF6', 'T'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('55', '\xF7', 'U'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('56', '\xF8', 'V'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('57', '\xF9', 'W'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('58', '\x90', 'X'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('59', '\x91', 'Y'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('5A', '\x5D', 'Z'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('5B', '\x24', '['))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('5C', '\x2A', '\\'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('5D', '\x29', ']'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('5E', '\x3B', '^'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('5F', '\x5E', '_'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('60', '\x2D', '`'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('61', '\x2F', 'a'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('62', '\x92', 'b'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('63', '\x93', 'c'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('64', '\x94', 'd'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('65', '\x95', 'e'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('66', '\x96', 'f'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('67', '\x97', 'g'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('68', '\x98', 'h'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('69', '\x99', 'i'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('6A', '\x7C', 'j'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('6B', '\x2C', 'k'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('6C', '\x25', 'l'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('6D', '\x5F', 'm'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('6E', '\x3E', 'n'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('6F', '\x3F', 'o'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('70', '\x82', 'p'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('71', '\x83', 'q'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('72', '\x84', 'r'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('73', '\x85', 's'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('74', '\x86', 't'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('75', '\x87', 'u'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('76', '\x88', 'v'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('77', '\x89', 'w'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('78', '\xD2', 'x'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('79', '\x60', 'y'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('7A', '\x3A', 'z'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('7B', '\x23', '{'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('7C', '\x40', '!'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('7D', "\x27", '}'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('7E', '\x3D', '~'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('7F', '\x22', '\x7F'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('80', '\x80', '\x80'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('81', '\x61', '\x5C'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('82', '\x62', '\x82'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('83', '\x63', '\x83'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('84', '\x64', '\x84'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('85', '\x65', '\x85'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('86', '\x66', '\x86'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('87', '\x67', '\x87'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('88', '\x68', '\x88'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('89', '\x69', '\x89'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('8A', '\x8A', '\x8A'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('8B', '\x8B', '\x8B'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('8C', '\x8C', '\x8C'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('8D', '\x8D', '\x8D'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('8E', '\x8E', '\x8E'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('8F', '\x8F', '\x8F'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('90', '\x81', '\x90'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('91', '\x6A', '\x91'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('92', '\x6B', '\x92'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('93', '\x6C', '\x93'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('94', '\x6D', '\x94'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('95', '\x6E', '\x95'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('96', '\x6F', '\x96'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('97', '\x70', '\x97'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('98', '\x71', '\x98'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('99', '\x72', '\x99'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('9A', '\x9A', '\x9A'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('9B', '\x9B', '\x9B'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('9C', '\x9C', '\x9C'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('9D', '\x9D', '\x9D'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('9E', '\x9E', '\x9E'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('9F', '\x9F', '\x9F'))  
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A0', '\xA0', '\xA0'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A1', '\x7E', '\xA1'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A2', '\x73', '\xA2'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A3', '\x74', '\xA3'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A4', '\x75', '\xA4'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A5', '\x76', '\xA5'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A6', '\x77', '\xA6'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A7', '\x78', '\xA7'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A8', '\x79', '\xA8'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('A9', '\x7A', '\xA9'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('AA', '\xAA', '\xAA'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('AB', '\xAB', '\xAB'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('AC', '\xBD', '\xAC'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('AD', '\xAD', '\xAD'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('AE', '\xAE', '\xAE'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('AF', '\xAF', '\xAF'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B0', '\xB0', '\xB0'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B1', '\xB1', '\xB1'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B2', '\xB2', '\xB2'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B3', '\xB3', '\xB3'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B4', '\xB4', '\xB4'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B5', '\xB5', '\xB5'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B6', '\xB6', '\xB6'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B7', '\xB7', '\xB7'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B8', '\xB8', '\xB8'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('B9', '\xB9', '\xB9'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('BA', '\xBA', '\xBA'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('BB', '\xBB', '\xBB'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('BC', '\xBC', '\xBC'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('BD', '\xC0', '\xBD'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('BE', '\xBE', '\xBE'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('BF', '\xBF', '\xBF'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C0', '\x7B', '\xC0'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C1', '\x41', '\xC1'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C2', '\x42', '\xC2'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C3', '\x43', '\xC3'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C4', '\x44', '\xC4'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C5', '\x45', '\xC5'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C6', '\x46', '\xC6'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C7', '\x47', '\xC7'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C8', '\x48', '\xC8'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('C9', '\x49', '\xC9'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('CA', '\xCA', '\xCA'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('CB', '\xCB', '\xCB'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('CC', '\xCC', '\xCC'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('CD', '\xCD', '\xCD'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('CE', '\xCE', '\xCE'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('CF', '\xCF', '\xCF'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('D0', '\x7D', '\xD0'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('D1', '\x4A', '\xD1'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('D2', '\x4B', '\xD2'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('D3', '\x4C', '\xD3'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('D4', '\x4D', '\xD4'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('D5', '\x4E', '\xD5'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('d6', '\x4F', '\xD6'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('D7', '\x50', '\xD7'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('D8', '\x51', '\xD8'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('D9', '\x52', '\xD9'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('DA', '\xDA', '\xDA'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('DB', '\xDB', '\xDB'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('DC', '\xDC', '\xDC'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('DD', '\xDD', '\xDD'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('DE', '\xDE', '\xDE'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('DF', '\xDF', '\xDF'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E0', '\x5C', '\xE0'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E1', '\xE1', '\xE1'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E2', '\x53', '\xE2'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E3', '\x54', '\xE3'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E4', '\x55', '\xE4'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E5', '\x56', '\xE5'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E6', '\x57', '\xE6'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E7', '\x58', '\xE7'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E8', '\x59', '\xE8'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('E9', '\x5A', '\xE9'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('EA', '\xEA', '\xEA'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('EB', '\xEB', '\xEB'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('EC', '\xEC', '\xEC'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('ED', '\xED', '\xED'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('EE', '\xEE', '\xEE'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('EF', '\xEF', '\xEF'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F0', '\x30', '\xF0'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F1', '\x31', '\xF1'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F2', '\x32', '\xF2'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F3', '\x33', '\xF3'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F4', '\x34', '\xF4'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F5', '\x35', '\xF5'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F6', '\x36', '\xF6'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F7', '\x37', '\xF7'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F8', '\x38', '\xF8'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('F9', '\x39', '\xF9'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('FA', '\xFA', '\xFA'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('FB', '\xFB', '\xFB'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('FC', '\xFC', '\xFC'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('FD', '\xFD', '\xFD'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('FE', '\xFE', '\xFE'))
    EBCDIC_ASCII_CHART.append(EBCDICASCII('FF', '\xFF', '\xFF'))

    return

def print_out():
    print('Decimal,Hex,EBCDIC,ASCII,EBCDIC Char, ASCII Char')
    for eac in EBCDIC_ASCII_CHART:
        print(str(eac.decimal_value).rjust(3,ZERO_STRING) + COMMA + eac.hex_value.upper() + COMMA + HEX_DISPLAY_PREFIX \
            + hex(ord(eac.EBCDIC_value))[2:].rjust(2,ZERO_STRING).upper() + COMMA + HEX_DISPLAY_PREFIX \
            + hex(ord(eac.ASCII_value))[2:].rjust(2,ZERO_STRING).upper() + COMMA + chr(ord(eac.EBCDIC_value)) + COMMA + chr(ord(eac.ASCII_value)))
    return
        
if __name__ == "__main__":
    initialize()
    print_out()