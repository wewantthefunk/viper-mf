       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKTALLY.
      * Test fixture: INSPECT ... TALLYING. Each check displays the
      * count COBOL requires next to the actual count.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-TEXT     PIC X(20) VALUE 'AABACADA'.
       01 WS-WORD     PIC X(5)  VALUE '--X--'.
       01 WS-PAD      PIC X(6)  VALUE '  12  '.
       01 WS-D        PIC X     VALUE 'D'.
       01 WS-COUNTERS.
          05 C1       PIC 9(4) VALUE 0.
          05 C2       PIC 9(4) VALUE 0.
          05 C3       PIC 9(4) VALUE 0.
          05 C4       PIC 9(4) VALUE 0.
          05 C5       PIC 9(4) VALUE 0.
          05 C6       PIC 9(4) VALUE 0.
          05 C7       PIC 9(4) VALUE 0.
          05 C8       PIC 9(4) VALUE 0.
          05 C9       PIC 9(4) VALUE 0.
          05 C10      PIC 9(4) VALUE 0.
          05 C11      PIC 9(4) VALUE 0.
          05 C12      PIC 9(4) VALUE 0.
       PROCEDURE DIVISION.
           INSPECT WS-TEXT TALLYING C1 FOR ALL 'A'.
           DISPLAY 'ALL A expected 0005: ' C1
           INSPECT WS-TEXT TALLYING C2 FOR LEADING 'A'.
           DISPLAY 'LEADING A expected 0002: ' C2
           INSPECT WS-TEXT TALLYING C3 FOR CHARACTERS.
           DISPLAY 'CHARACTERS expected 0020: ' C3
           INSPECT WS-TEXT TALLYING C4
               FOR CHARACTERS BEFORE INITIAL 'C'.
           DISPLAY 'CHARACTERS BEFORE C expected 0004: ' C4
           INSPECT WS-TEXT TALLYING C5 FOR ALL 'A' AFTER 'C'.
           DISPLAY 'ALL A AFTER C expected 0002: ' C5
           INSPECT WS-TEXT TALLYING C6 FOR ALL 'AA'
                                    C7 FOR ALL 'A'.
           DISPLAY 'AA then A expected 0001 0003: ' C6 ' ' C7
           INSPECT WS-TEXT TALLYING C8 FOR ALL SPACES.
           DISPLAY 'ALL SPACES expected 0012: ' C8
           INSPECT WS-TEXT TALLYING C1 FOR ALL 'B'.
           DISPLAY 'counter added to expected 0006: ' C1
           INSPECT WS-WORD TALLYING C9 FOR ALL '-'
               REPLACING ALL '-' BY '*'.
           DISPLAY 'with REPLACING expected 0004 **X**: ' C9 ' '
               WS-WORD
           INSPECT WS-PAD TALLYING C10 FOR LEADING SPACES.
           DISPLAY 'LEADING SPACES expected 0002: ' C10
           INSPECT WS-TEXT TALLYING C11 FOR ALL 'B' 'C'.
           DISPLAY 'ALL B C expected 0002: ' C11
           INSPECT WS-TEXT TALLYING C12 FOR ALL WS-D.
           DISPLAY 'ALL data item expected 0001: ' C12
           STOP RUN.
