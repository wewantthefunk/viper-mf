       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKRCSUB.
      * Test fixture: CALLed by return_code_caller.cbl.
       DATA DIVISION.
       LINKAGE SECTION.
       01 LK-MODE     PIC 9.
       PROCEDURE DIVISION USING LK-MODE.
           IF LK-MODE = 1
              MOVE 8 TO RETURN-CODE
              GOBACK
           END-IF.
           MOVE 16 TO RETURN-CODE.
           DISPLAY 'LKRCSUB stopping the run'.
           STOP RUN.
