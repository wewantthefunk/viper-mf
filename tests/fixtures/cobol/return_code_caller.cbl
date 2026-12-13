       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKRCMAIN.
      * Test fixture: RETURN-CODE comes back from CALLed programs, and a
      * STOP RUN in a CALLed program ends the run with its RETURN-CODE.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-MODE     PIC 9 VALUE 1.
       PROCEDURE DIVISION.
           CALL 'LKRCSUB' USING WS-MODE.
           DISPLAY 'LKRCMAIN after GOBACK, RETURN-CODE ' RETURN-CODE.
           ADD 1 TO RETURN-CODE.
           DISPLAY 'LKRCMAIN after ADD 1, RETURN-CODE ' RETURN-CODE.
           MOVE 2 TO WS-MODE.
           CALL 'LKRCSUB' USING WS-MODE.
           DISPLAY 'after STOP RUN in subprogram - should not print'.
           STOP RUN.
