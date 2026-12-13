       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKDATA.
      * Test fixture: statements and data entries spread over lines.
       ENVIRONMENT DIVISION.
       CONFIGURATION SECTION.
       SPECIAL-NAMES.
           CLASS VALID-CHARS IS 'A' 'B'
               'C' 'D'.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT TEST-FILE
               ASSIGN TO TESTFILE
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-STATUS.
       DATA DIVISION.
       FILE SECTION.
       FD TEST-FILE.
       01 TEST-REC     PIC X(20).
       WORKING-STORAGE SECTION.
       01 WS-STATUS    PIC XX.
       01 WS-GROUP.
          05 WS-SPLIT-PIC
                PIC X(10).
          05 WS-SPLIT-VALUE  PIC X(30) VALUE
                'SPLIT VALUE'.
          05 WS-CONTINUED    PIC X(40) VALUE 'THIS LITERAL IS CONT      
      -    'INUED ON THE NEXT LINE'.
          05 WS-NUM
      * a comment inside a data entry
                PIC 9(4)
                VALUE 42.
          05 WS-NUM2         PIC 9(4) VALUE
                17.
       COPY TFXPLAIN.
       COPY TFXREPL REPLACING ==:PFX:== BY ==ONE==.
       COPY TFXREPL
           REPLACING ==:PFX:== BY ==TWO==.
       01 WS-AFTER-COPY PIC X(5) VALUE 'AFTER'.
       PROCEDURE DIVISION.
           DISPLAY WS-SPLIT-VALUE.
           STOP RUN.
