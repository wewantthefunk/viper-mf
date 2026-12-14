       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKABEND.
      * Test fixture: OPEN of a file whose DD is not set, with no FILE
      * STATUS for it. As on a mainframe, the program abends (U4038);
      * the second DISPLAY must not appear.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT INPUTFILE ASSIGN TO NODDSET
                  ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD INPUTFILE.
       01 IN-REC          PIC X(10).
       PROCEDURE DIVISION.
           DISPLAY 'before OPEN'
           OPEN INPUT INPUTFILE
           DISPLAY 'after OPEN: must not appear'
           STOP RUN.
