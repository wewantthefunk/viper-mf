       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKSTOP.
      * Test fixture: STOP RUN inside a PERFORMed paragraph ends the run.
       PROCEDURE DIVISION.
       0000-MAIN.
           PERFORM 1000-A.
           DISPLAY 'after PERFORM - should not print'.
           STOP RUN.
       1000-A.
           DISPLAY 'in 1000-A, about to STOP RUN'.
           STOP RUN.
       2000-B.
           DISPLAY '2000-B - should not print'.
