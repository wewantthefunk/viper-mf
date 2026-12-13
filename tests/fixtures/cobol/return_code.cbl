       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKRC.
      * Test fixture: RETURN-CODE set by MOVE and COMPUTE is the program's
      * return code (exit status when run alone, step RC in a job).
       PROCEDURE DIVISION.
           MOVE 2 TO RETURN-CODE.
           COMPUTE RETURN-CODE = RETURN-CODE * 2.
           DISPLAY 'LKRC RETURN-CODE ' RETURN-CODE.
           STOP RUN.
