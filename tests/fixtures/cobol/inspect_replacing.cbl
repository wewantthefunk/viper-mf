       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKINSP.
      * Test fixture: INSPECT ... REPLACING. Each case displays the value
      * COBOL requires next to the actual value.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-TEXT     PIC X(20) VALUE 'A-B-C'.
       01 WS-DASH     PIC X VALUE '-'.
       01 WS-PLUS     PIC X VALUE '+'.
       01 WS-COUNT    PIC 9(4) VALUE 0.
       PROCEDURE DIVISION.
           INSPECT WS-TEXT
               REPLACING ALL '-' BY ' '.
           DISPLAY 'ALL       expected [A B C               ]'.
           DISPLAY '          actual   [' WS-TEXT ']'.
           MOVE 'AABAAB' TO WS-TEXT.
           INSPECT WS-TEXT REPLACING ALL 'AB' BY 'XY'.
           DISPLAY 'ALL 2     expected [AXYAXY              ]'.
           DISPLAY '          actual   [' WS-TEXT ']'.
           MOVE 'AABAAB' TO WS-TEXT.
           INSPECT WS-TEXT REPLACING FIRST 'AA' BY 'ZZ'.
           DISPLAY 'FIRST     expected [ZZBAAB              ]'.
           DISPLAY '          actual   [' WS-TEXT ']'.
           MOVE '**12*3' TO WS-TEXT.
           INSPECT WS-TEXT REPLACING LEADING '*' BY '0'.
           DISPLAY 'LEADING   expected [0012*3              ]'.
           DISPLAY '          actual   [' WS-TEXT ']'.
           MOVE 'ABCD' TO WS-TEXT.
           INSPECT WS-TEXT REPLACING CHARACTERS BY '#'.
           DISPLAY 'CHARS     expected [####################]'.
           DISPLAY '          actual   [' WS-TEXT ']'.
           MOVE 'A-B C' TO WS-TEXT.
           INSPECT WS-TEXT REPLACING ALL WS-DASH BY WS-PLUS.
           DISPLAY 'VARIABLES expected [A+B C               ]'.
           DISPLAY '          actual   [' WS-TEXT ']'.
           MOVE 'A B' TO WS-TEXT.
           INSPECT WS-TEXT REPLACING ALL SPACES BY ZERO.
           DISPLAY 'FIGURATIVEexpected [A0B00000000000000000]'.
           DISPLAY '          actual   [' WS-TEXT ']'.
           MOVE 'ABAB' TO WS-TEXT.
           INSPECT WS-TEXT REPLACING ALL 'A' BY 'X' 'B' BY 'Y'.
           DISPLAY 'PAIRS     expected [XYXY                ]'.
           DISPLAY '          actual   [' WS-TEXT ']'.
           MOVE 'ABAB' TO WS-TEXT.
           INSPECT WS-TEXT REPLACING ALL 'A' BY 'X'
                                     FIRST 'B' BY 'Y'.
           DISPLAY 'MODES     expected [XYXB                ]'.
           DISPLAY '          actual   [' WS-TEXT ']'.
           MOVE 'ABAB' TO WS-TEXT.
           INSPECT WS-TEXT TALLYING WS-COUNT FOR ALL 'A'.
           INSPECT WS-TEXT REPLACING ALL 'A' BY 'X'
                                 AFTER INITIAL 'B'.
           STOP RUN.
