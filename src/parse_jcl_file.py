from util import *
from jcl_lexicon import *
import sys

job_name = EMPTY_STRING

def parse_jcl_file(file: str, target_dir: str, dep_dir = EMPTY_STRING):

    print("Converting JCL: " + file + " --> " + target_dir)

    r_lines = read_raw_file_lines(file, 0)

    count = 0
    job_name = EMPTY_STRING
    step_name = EMPTY_STRING
    program_name = EMPTY_STRING
    args = []
    parm = EMPTY_STRING
    cond = EMPTY_STRING
    reading_exec = False
    is_getting_inline = False
    is_getting_dd_info = False
    is_setting_vars = False
    is_getting_joblib = False
    inline_args = EMPTY_STRING

    for rl in r_lines:
        rl = rl[:72].strip()
        if not rl.startswith(JCL_LINE_START) and not is_getting_inline or rl.startswith(JCL_COMMENT_START):
            continue
        index = rl.find(SPACE)
        temp = rl[2:index]
        if count == 0:
            job_name = temp.replace("#", UNDERSCORE)
            write_out_job_info(job_name, target_dir)
        else:
            if rl.startswith(JCL_COMMENT_START):
                x = 0
            elif JCL_EXEC_INDICATOR in rl:
                is_getting_dd_info = False
                is_setting_vars = False
                is_getting_joblib = False
                if program_name == "IDCAMS":
                    process_idcams_cmd(job_name, step_name, inline_args.strip(), target_dir, program_name, cond)
                elif step_name != EMPTY_STRING:
                    write_out_step_info(job_name, step_name, program_name, args, target_dir, parm, cond)
                step_name = EMPTY_STRING
                program_name = EMPTY_STRING
                args = []
                cond = exec_abend_cond(rl)
                reading_exec = True
                step_name = temp
                if JCL_PGM_NAME in rl:
                    s = rl.split(JCL_PGM_NAME)
                    p = s[1].split(COMMA)
                    program_name = p[0].replace(NEWLINE, EMPTY_STRING)
                if JCL_PARM_INDICATOR in rl:
                    s = rl.split(JCL_PARM_INDICATOR)
                    p = s[1].split(EQUALS)
                    p[1] = p[1].replace(NEWLINE, EMPTY_STRING).replace(SINGLE_QUOTE, EMPTY_STRING)
                    parm = p[1]
            elif JCL_PARM_INDICATOR in rl:
                s = rl.split(JCL_PARM_INDICATOR)
                p = s[1].split(EQUALS)
                p[1] = p[1].replace(NEWLINE, EMPTY_STRING).replace(SINGLE_QUOTE, EMPTY_STRING)
                parm = p[1]
            elif JCL_SET_INDICATOR in rl:
                is_setting_vars = True
                i = rl.split(SPACE)
                append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + i[len(i) - 1].replace(COMMA, EMPTY_STRING).replace(PERIOD, FORWARD_SLASH) + "\n")
            elif rl.startswith("/*"):
                is_getting_dd_info = False
                is_getting_inline = False
            elif is_setting_vars:
                i = rl.split(SPACE)
                append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + i[len(i) - 1].replace(COMMA, EMPTY_STRING).replace(PERIOD, FORWARD_SLASH) + "\n")
            elif is_getting_inline:
                inline_args = inline_args + rl.strip() + SPACE
            elif reading_exec and "COND" in rl.upper():
                found = exec_abend_cond(rl)
                if found != EMPTY_STRING:
                    cond = found
            elif JCL_DD_INDICATOR in rl:
                reading_exec = False
                is_getting_dd_info = True
                t = rl.split(JCL_DD_INDICATOR)
                dd_target = t[1].replace(NEWLINE, EMPTY_STRING).strip()
                if dd_target == "*":
                    is_getting_inline = True
                    inline_args = EMPTY_STRING
                args.append(t[0].replace(JCL_LINE_START, EMPTY_STRING).strip() + DD_ARG_DELIMITER + dd_target)
            elif is_getting_dd_info:
                args[len(args) - 1] = args[len(args) - 1] + rl.replace(JCL_LINE_START, EMPTY_STRING).strip()
            elif is_getting_joblib or rl.startswith(JOBLIB_STATEMENT):
                is_getting_joblib = True

        count = count + 1

    write_out_step_info(job_name, step_name, program_name, args, target_dir, parm, cond)
    write_out_final_job_info(job_name, target_dir)

    print("completed conversion of " + file + " to --> " + target_dir + job_name + CONVERTED_JCL_EXT)
    if job_name != EMPTY_STRING:
        save_converted_source(file, target_dir, job_name)

    return

def write_out_job_info(job_name, target_dir):
    write_file(target_dir + job_name + CONVERTED_JCL_EXT, "# JOB NAME: " + job_name + NEWLINE)
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, "from cobol_variable import *\nfrom datetime import datetime\nimport sys, os\n") 
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, "class " + job_name + "JCLClass:\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 1) + "def __init__(self):\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "self.is_batch = True\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "self.jes_out_file = ''\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 1) + "def print_out(self, val, end_l):\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(self.jes_out_file + '.SYSOUT', val + end_l)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "return\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, "\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 1) + "def terminate_on_callback(self):\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "return\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, "\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 1) + "def process_key(self, keycode: int):\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "if keycode == 27 or keycode == 13 or (keycode >= 110 and keycode <= 123):\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "return True\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "return False\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, "\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 1) + "def main(self, caller_module):\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "start_time = datetime.now()\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "highest_return_code = 0\n")
    # the abend code of the step that abended; later steps are not run unless
    # their COND is EVEN or ONLY
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "job_abend = None\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + 'Path("JES2/OUTPUT/").mkdir(parents=True, exist_ok=True)\n')
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "jes_result_file = 'JES2/OUTPUT/" + job_name + "_' + datetime.strftime(start_time, '%d-%b-%Y-%H-%M-%S')" + NEWLINE)
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "self.jes_out_file = jes_result_file\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, 'Executing Job: " + job_name + "' + NEWLINE)\n")

    return

def write_out_final_job_info(job_name, target_dir):
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, "\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "Cleanup()\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "end_time = datetime.now()\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '" + pad_char(20, DASH) + "' + NEWLINE)" + NEWLINE)
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, 'Job Complete' + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '              Start: {}'.format(start_time) + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '                End: {}'.format(end_time) + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '           Duration: {}'.format(end_time - start_time) + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "if job_abend != None:\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "append_file_data(jes_result_file, 'Highest Return Code: ABEND=' + job_abend + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "else:\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "append_file_data(jes_result_file, 'Highest Return Code: ' + str(highest_return_code) + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "cat_file(jes_result_file)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "print('Job Results stored in file: ' + jes_result_file)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, "if __name__ == '__main__':\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 1) + "main_obj = " + job_name + "JCLClass()\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 1) + "main_obj.main(main_obj)\n")

    return

def write_out_step_info(job_name, step_name, program_name, args, target_dir, parm=EMPTY_STRING, cond=EMPTY_STRING):
    insert_beginning_of_file(target_dir + job_name + CONVERTED_JCL_EXT, "from " + program_name + " import *\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, NEWLINE + "# STEP: " + step_name + NEWLINE + "#  PGM: " + program_name + NEWLINE)
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '" + pad_char(20, DASH) + "' + NEWLINE)" + NEWLINE)
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, 'Executing    Step: " + step_name + "' + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '          Program: " + program_name + "' + NEWLINE)" + NEWLINE)

    environment_vars = []

    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "step = " + program_name + "Class()" + NEWLINE)
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "step.job_name = '" + job_name + "'\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "step.job_step = '" + step_name + "'\n")
    # The .SYSOUT file is shared by all steps of the job: remember where this step's output starts
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + 'sysout_file = jes_result_file + ".SYSOUT"\n')
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "sysout_start = os.path.getsize(sysout_file) if os.path.exists(sysout_file) else 0\n")

    for arg in args:
        a = arg.split(DD_ARG_DELIMITER)
        fname = a[1].split(EQUALS)[1].split(COMMA)[0]
        
        if a[0] not in IGNORED_DD_STATEMENTS:
            split = a[1].split(EQUALS)
            split1 = split[1].split(COMMA)
            file_info = split1[0].split(OPEN_PARENS)
            if len(file_info) > 1:
                append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + 'Path("' + file_info[0].replace(PERIOD, FORWARD_SLASH) + FORWARD_SLASH + '").mkdir(parents=True, exist_ok=True)\n')
                filename = file_info[0].replace(PERIOD, FORWARD_SLASH) + FORWARD_SLASH + file_info[1].replace(")", EMPTY_STRING)
            else:
                filename = file_info[0].replace(")", EMPTY_STRING)

            if filename.startswith(AMPERSAND):
                x = filename.index("..")
                filename = SINGLE_QUOTE + PLUS_SIGN + filename[1:x] + PLUS_SIGN + SINGLE_QUOTE + FORWARD_SLASH + filename[x + 2:]

            path = EMPTY_STRING
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "step.dd_name_list.append(['" + a[0] + "','" + filename + "'])\n")
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "os.environ['" + a[0] + "'] = '" + filename + "'\n")
            environment_vars.append(a[0])

    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "abend_code = None\n")
    if parm == EMPTY_STRING:
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "try:\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "step.main(self)\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "rc = step.get_return_code()\n")
    else:
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "var = COBOLVariable('parm-var', 2, 'S9', '', '', 0, 0, '01', 'COMP', 0, 4, '', 0, False)\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "ls = str(" + str(len(parm)) + ").zfill(4)\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "l = convert_to_comp(ls, var)\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "try:\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "step.main(self,str(l) + '" + parm + "')\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "rc = step.get_return_code()\n")
    # STOP RUN ends the step's program (perhaps in a program it CALLed); the
    # job goes on with the next step. The step's return code is the
    # RETURN-CODE of the program that stopped the run.
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "except StopRun as stop:\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "rc = stop.return_code\n")
    # an abend ends the step with its abend code (an internal viper-mf error
    # has none: return code 12)
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "except RunUnitAbend as abend:\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "rc = abend.return_code\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "abend_code = abend.code\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "if abend_code != None:\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "job_abend = abend_code\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "append_file_data(jes_result_file, Abend_Job_Message('" + job_name + "', '" + step_name + "', abend_code) + NEWLINE + '       Abend Code: ' + abend_code + NEWLINE + '--------------------' + NEWLINE + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "else:\n")
    # write the RETURN-CODE from the called program to the output 
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "if rc > highest_return_code:\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 4) + "highest_return_code = rc\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "append_file_data(jes_result_file, '      Return Code: ' + str(rc) + NEWLINE + '--------------------' + NEWLINE + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + NEWLINE)

    cleanup_normal = []
    cleanup_abnormal = []
    for arg in args:
        a1 = arg.split(DD_ARG_DELIMITER)
        a = a1[1].split(COMMA)
        dsn_index = check_for_dsn(a)
        disp_index = check_for_disp(a)
        if "SYSOUT=*" in a:
            # copy only what this step wrote to SYSOUT (it may have written nothing)
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "if os.path.exists(sysout_file):\n")
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + 'with open(sysout_file, mode="rb") as file:\n')
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 4) + "file.seek(sysout_start)\n")
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 4) + "for line in file:\n")
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 5) + 'line = str(line, encoding="utf-8")\n')
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 5) + "append_file_data(jes_result_file, line if line.endswith(NEWLINE) else line + NEWLINE)\n")
        if dsn_index > -1:
            split = a[dsn_index].split(EQUALS)
            split1 = split[1].split(COMMA)
            file_info = split1[0].split(OPEN_PARENS)
            filename = file_info[0]
            path = EMPTY_STRING
            if len(file_info) > 1:
                filename = file_info[1].replace(CLOSE_PARENS, EMPTY_STRING)
                path = file_info[0].replace(PERIOD, FORWARD_SLASH)
                if not path.endswith(FORWARD_SLASH):
                    path = path + FORWARD_SLASH
                append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + 'Path("' + path + '").mkdir(parents=True, exist_ok=True)\n')

            if a1[0] == "SYSOUT":
                if path != EMPTY_STRING:
                    if path.endswith(FORWARD_SLASH) == False:
                        path = path + FORWARD_SLASH
                append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '===> SYSOUT messages are stored in: " + path + filename + "' + NEWLINE + NEWLINE)\n")
        if disp_index > -1:
            disp_clause = a[disp_index].replace("DISP=", EMPTY_STRING)
            if OPEN_PARENS in a[disp_index]:
                disp_clause = disp_clause.replace(OPEN_PARENS, EMPTY_STRING)
                for x in range (disp_index, len(a)):
                    if x != disp_index:
                        disp_clause = disp_clause + COMMA + a[x]
                    if CLOSE_PARENS in a[x]:
                        disp_clause = disp_clause.replace(CLOSE_PARENS, EMPTY_STRING)
                        break 

            disp = disp_clause.split(COMMA)
            for x in range(0,len(disp)):
                if x == 1:
                    if disp[x] == "DELETE":
                        cleanup_normal.append(path + filename)
                elif x == 2:
                    if disp[x] == "DELETE":
                        cleanup_abnormal.append(path + filename)

    for e in environment_vars:
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "os.unsetenv('" + e + "')\n")

    if len(cleanup_normal) > 0:
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "if rc == 0:\n")
        for a in cleanup_normal:
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "if os.path.exists('" + a + "'):\n")
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 4) + "os.remove('" + a + "')\n")

    if len(cleanup_abnormal) > 0:
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "if rc > 0:\n")
        for a in cleanup_abnormal:
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "if os.path.exists('" + a + "'):\n")
            append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 4) + "os.remove('" + a + "')\n")

    skip_step_after_abend(job_name, step_name, target_dir, cond)
    return

def exec_abend_cond(text: str) -> str:
    """EVEN, ONLY, or '' from a COND parameter. Return-code tests in COND are
    not applied; EVEN and ONLY only decide whether an earlier abend skips the
    step. COND=EVEN runs it anyway, COND=ONLY runs it only after an abend."""
    compact = "".join(text.upper().split())
    at = compact.find("COND=")
    if at < 0:
        return EMPTY_STRING
    rest = compact[at + len("COND="):]
    if rest.startswith(OPEN_PARENS):
        depth = 0
        end = 0
        for i, ch in enumerate(rest):
            if ch == OPEN_PARENS:
                depth += 1
            elif ch == CLOSE_PARENS:
                depth -= 1
                if depth == 0:
                    end = i
                    break
        value = rest[:end + 1]
    else:
        comma = rest.find(COMMA)
        value = rest if comma < 0 else rest[:comma]
    words = value.replace(OPEN_PARENS, SPACE).replace(CLOSE_PARENS, SPACE).replace(COMMA, SPACE).split()
    if "ONLY" in words:
        return "ONLY"
    if "EVEN" in words:
        return "EVEN"
    return EMPTY_STRING

def skip_step_after_abend(job_name: str, step_name: str, target_dir: str, cond: str = EMPTY_STRING):
    """Wrap the step just written. An earlier abend skips it (IEF272I), unless
    COND=EVEN (run the step anyway) or COND=ONLY (run it only after an abend;
    otherwise skip it too)."""
    if cond == "EVEN":
        return
    path = target_dir + job_name + CONVERTED_JCL_EXT
    with open(path) as file:
        text = file.read()
    marker = "# STEP: " + step_name + NEWLINE
    start = text.rindex(marker)
    start = text.index(NEWLINE, start + len(marker)) + 1  # after the '#  PGM:' line
    body = [(pad(len(INDENT)) + line if line.strip() != EMPTY_STRING else line) for line in text[start:].split(NEWLINE)]
    # ONLY runs when an earlier step abended, so the skip test is the other way around
    test = "job_abend == None" if cond == "ONLY" else "job_abend != None"
    guard = pad(len(INDENT) * 2) + "if " + test + ":" + NEWLINE \
        + pad(len(INDENT) * 3) + "append_file_data(jes_result_file, '" + pad_char(20, DASH) + "' + NEWLINE + 'IEF272I " + job_name + " " + step_name + " - STEP WAS NOT EXECUTED.' + NEWLINE)" + NEWLINE \
        + pad(len(INDENT) * 2) + "else:" + NEWLINE
    with open(path, "w") as file:
        file.write(text[:start] + guard + NEWLINE.join(body))
    return

def process_idcams_cmd(job_name: str, step_name: str, inline_args: str, target_dir: str, program_name: str, cond: str = EMPTY_STRING):
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, NEWLINE + "# STEP: " + step_name + NEWLINE + "#  PGM: " + program_name + NEWLINE)
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '" + pad_char(20, DASH) + "' + NEWLINE)" + NEWLINE)
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, 'Executing    Step: " + step_name + "' + NEWLINE)\n")
    append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '          Program: " + program_name + "' + NEWLINE)" + NEWLINE)

    args = inline_args.split(SPACE)

    if args[0] == "DELETE":
        path_info = args[1].split("(")
        path = path_info[0].replace(PERIOD, FORWARD_SLASH)
        temp = path.split(FORWARD_SLASH)
        filename = temp[len(temp) - 1]
        if len(path_info) > 1:
            filename = path_info[1].replace(")", EMPTY_STRING)

        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "if os.path.exists('" + path + FORWARD_SLASH + filename + "'):\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "os.remove('" + path + FORWARD_SLASH + filename + "')\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "rc = 0\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "else:\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "rc = 8\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "append_file_data(jes_result_file, 'IDC3009I ** VSAM CATALOG RETURN CODE IS 8 - REASON CODE IS IGG0CLEG-42' + NEWLINE)\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "append_file_data(jes_result_file, 'IDC0551I ** ENTRY " + args[1] + "' + NEWLINE)\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "append_file_data(jes_result_file, 'IDC0001I FUNCTION COMPLETED, HIGHEST CONDITION CODE WAS 8' + NEWLINE)\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "append_file_data(jes_result_file, '      Return Code: ' + str(rc) + NEWLINE)\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 2) + "if rc > highest_return_code:\n")
        append_file(target_dir + job_name + CONVERTED_JCL_EXT, pad(len(INDENT) * 3) + "highest_return_code = rc\n")
        skip_step_after_abend(job_name, step_name, target_dir, cond)

    return

def check_for_disp(dd_list: list):
    return check_for_value(dd_list, "DISP")

def check_for_dsn(dd_list: list):
    result = check_for_value(dd_list, "DSNAME")
    if result == -1:
        result = check_for_value(dd_list, "DSN")

    return result

def check_for_value(l: list, value: str):
    count = 0
    for x in l:
        if x.startswith(value):
            return count
        count = count + 1
    
    return -1

if __name__ == "__main__":
    prefix = "../"
    for file in os.listdir("./"):
        d = os.path.join("./", file)
        if os.path.isdir(d):
            if 'examples' in d:
                prefix = ""
                break
    if len(sys.argv) > 1:
        parse_jcl_file(sys.argv[1], sys.argv[2], prefix)
    else:
        #parse_jcl_file("examples/hellow83_sort_2.jcl", "converted/")
        #parse_jcl_file("examples/hellow86_parm_example.jcl", "converted/")
        #parse_jcl_file("examples/hellowo1_basic.jcl", "converted/")
        #parse_jcl_file("examples/hellowo1_basic_sysout_to_file.jcl", "converted/")
        #parse_jcl_file("examples/hellow12_sequential_file_access.jcl", "converted/")
        #parse_jcl_file("examples/hellow79_sequential_file_access_into.jcl", "converted/")
        #parse_jcl_file("examples/hellowor_mulitple_steps.jcl", "converted/")
        #parse_jcl_file("examples/hellow75_indexed_file_access.jcl", "converted/") 
        #parse_jcl_file("examples/hellow76_indexed_file_write.jcl", "converted/")  
        parse_jcl_file("work/CABBEMBD.jcl","converted/") 