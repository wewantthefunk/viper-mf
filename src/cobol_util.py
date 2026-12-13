from util import *
from cobol_lexicon import *
from cobol_source import LINE_NUMBER_MARKER

def prep_source(r_lines: list, track_debug_lines = True):
    count = 0
    start_tracking_line_number = False
    raw_lines = []
    for rl in r_lines:
        count = count + 1
        rl = rl.replace(NEWLINE, EMPTY_STRING)
        if len(rl) < 7:
            rl = EMPTY_STRING

        if rl == EMPTY_STRING:
            continue
        if rl.strip().startswith("CBL "):
            continue
        if (rl[6] != COBOL_COMMENT and rl[7:] != EMPTY_STRING):
            if " PROCEDURE DIVISION" in rl and track_debug_lines:
                start_tracking_line_number = True

            if rl[6:7] == "-":
                line = rl[6:72].rstrip()
            else:
                line = rl[7:72].rstrip()
            t_line = line.split(SPACE, 1)
            l = pad(7) + t_line[0] + SPACE
            if len(t_line) > 1:
                if (SPACE + OPEN_PARENS) in t_line[1]:
                    sp = t_line[1].split(OPEN_PARENS)
                    pl = EMPTY_STRING
                    first = True
                    for s in sp:
                        if first == False:
                            t = s.strip().split(SPACE)
                            if pl in COBOL_VERB_LIST or pl in COBOL_COMPARISON_OPERATORS:
                                pl = pl + SPACE + OPEN_PARENS
                            else:
                                pl = pl + OPEN_PARENS
                        else:
                            first = False
                        pl = pl + s.strip()

                    l = l + pl
                else:
                    l = l + t_line[1]
            if start_tracking_line_number:
                if " PROCEDURE DIVISION" not in rl:
                    l = l + LINE_NUMBER_MARKER + str(count)
                else:
                    l = rl
            raw_lines.append(l)

    return raw_lines
