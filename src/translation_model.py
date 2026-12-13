"""
Translation model types for Cobra (LexicalInfo, Replacement).
"""


class LexicalInfo:
    def __init__(self):
        self.current_section = ""
        self.level = 1
        self.import_statement = []
        self.needs_except_block = False
        self.last_known_index = 0
        self.source_filename = "unknown"
        self.index_variables = []
        self.sections_list = []
        self.total_copybooks_inserted = 0
        self.unknown_cobol_verbs = 0
        self.paragraph_list = []
        self.last_known_paragraph = ""
        self.last_cmd_display = False
        self.is_cics = False


class Replacement:
    def __init__(self) -> None:
        self.old_value = ""
        self.new_value = ""
