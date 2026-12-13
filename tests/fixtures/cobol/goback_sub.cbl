       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKGBSUB.
      * Test fixture: CALLed by goback_caller.cbl.
       DATA DIVISION.
       LINKAGE SECTION.
       01 LK-N        PIC 9.
       PROCEDURE DIVISION USING LK-N.
       0000-MAIN.
           PERFORM 1000-WORK.
           DISPLAY 'LKGBSUB after PERFORM - should not print'.
           GOBACK.
       1000-WORK.
           IF LK-N = 9
              DISPLAY 'LKGBSUB stopping the run'
              STOP RUN
           END-IF
           ADD 1 TO LK-N.
           DISPLAY 'LKGBSUB going back from inside 1000-WORK'.
           GOBACK.
