"""
Translation context for a single COBOL-to-Python conversion.
Holds all mutable state that was previously module-level globals,
so conversion is reentrant and testable.
"""
from typing import List, Any

from codegen import CodeWriter


class TranslationContext:
    """
    Carries all state for one conversion run.
    Replaces globals: args, verb state (evaluate/perform), data-division stacks.
    """

    def __init__(self, writer: CodeWriter, lexical_info, program_name: str = "abend"):
        self.writer = writer
        self.lexical_info = lexical_info
        self.program_name = program_name
        self.args: List[Any] = []

        # Verb state (from cobol_verb_process)
        self.last_cmd_display = False

        # Data division state (from cobol_line_process)
        self.data_division = None
        """cobol_data.DataDivision: the program's data items."""
        self.eib_data_division = None
        self.class_definitions = {}
        """SPECIAL-NAMES CLASS name -> its characters."""
        self.data_division_file_record = ""
        self.var_init_list: List[Any] = []

        # Counter for names given to unnamed data items (deterministic output)
        self.generated_name_count = 0

    def next_generated_name(self) -> str:
        """Return a unique, deterministic name for an unnamed data item."""
        self.generated_name_count += 1
        return "__anon" + str(self.generated_name_count)
