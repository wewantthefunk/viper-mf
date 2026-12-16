       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKSTR.
      * Test fixture: STRING ... DELIMITED BY ... INTO. Each check displays
      * the value COBOL requires and the value produced. SIZE keeps every
      * character of a PIC X item, including the spaces that pad it. SPACE
      * and a quoted delimiter stop at the first match.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-A    PIC X(4) VALUE 'AB'.
       01 WS-B    PIC X(6) VALUE 'CD EF'.
       01 WS-C    PIC X(3) VALUE 'X/Y'.
       01 WS-SIZE PIC X(4).
       01 WS-SPC  PIC X(2).
       01 WS-BOTH PIC X(6).
       01 WS-LIT  PIC X(5).
       PROCEDURE DIVISION.
           STRING WS-A DELIMITED BY SIZE INTO WS-SIZE.
           DISPLAY '1 expected [AB  ] actual [' WS-SIZE ']'.
           STRING WS-B DELIMITED BY SPACE INTO WS-SPC.
           DISPLAY '2 expected [CD] actual [' WS-SPC ']'.
           STRING WS-A DELIMITED BY SIZE
                  WS-B DELIMITED BY SPACE
                  INTO WS-BOTH.
           DISPLAY '3 expected [AB  CD] actual [' WS-BOTH ']'.
           STRING 'HI' DELIMITED BY SIZE
                  WS-C DELIMITED BY '/'
                  INTO WS-LIT.
           DISPLAY '4 expected [HIX  ] actual [' WS-LIT ']'.
           STOP RUN.
