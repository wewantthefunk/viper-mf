       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKGBCALL.
      * Test fixture: GOBACK and STOP RUN inside a CALLed program.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-N        PIC 9 VALUE 0.
       PROCEDURE DIVISION.
       0000-MAIN.
           MOVE 1 TO WS-N.
           CALL 'LKGBSUB' USING WS-N.
           DISPLAY 'caller continues after GOBACK, WS-N = ' WS-N.
           MOVE 9 TO WS-N.
           CALL 'LKGBSUB' USING WS-N.
           DISPLAY 'after STOP RUN in subprogram - should not print'.
           STOP RUN.
