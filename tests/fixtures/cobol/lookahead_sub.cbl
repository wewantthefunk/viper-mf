       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKSUB.
      * Test fixture: subprogram CALLed by lookahead_proc.cbl.
       DATA DIVISION.
       LINKAGE SECTION.
       01 LK-A        PIC 9(4).
       01 LK-B        PIC 9(4).
       PROCEDURE DIVISION USING LK-A LK-B.
           DISPLAY 'LKSUB received ' LK-A ' ' LK-B.
           GOBACK.
