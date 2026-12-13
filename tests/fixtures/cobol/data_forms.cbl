       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKDATA2.
      * Test fixture: data division layout. Each line says what it expects.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-REC.
          05 WS-A      PIC X(2) VALUE 'AA'.
          05 FILLER    PIC X VALUE '-'.
          05 WS-B      PIC X(2) VALUE 'BB'.
          05 FILLER    PIC X VALUE '-'.
          05 WS-C      PIC X(2) VALUE 'CC'.
          05           PIC X VALUE '/'.
       01 WS-NUMS COMP-3.
          05 WS-P      PIC S9(3) VALUE 5.
       01 WS-DATE     PIC 9(8) VALUE 20261213.
       01 FILLER REDEFINES WS-DATE.
          05 WS-YEAR   PIC 9(4).
          05 WS-MONTH  PIC 99.
             88 SUMMER VALUE 6 THRU 8.
             88 WINTER VALUES 12 1 2.
          05 WS-DAY    PIC 99.
       01 WS-STARS    PIC X(5) VALUE ALL '*'.
       PROCEDURE DIVISION.
           DISPLAY 'ok 1 both FILLERs kept: ' WS-REC
           DISPLAY 'ok 2 COMP-3 from the group: ' LENGTH OF WS-NUMS
           DISPLAY 'ok 3 REDEFINES year ' WS-YEAR ' month ' WS-MONTH
              ' day ' WS-DAY
           IF WINTER
              DISPLAY 'ok 4 month 12 is WINTER'
           ELSE
              DISPLAY 'FAIL 4 month 12 is not WINTER'
           END-IF
           MOVE 7 TO WS-MONTH
           IF SUMMER
              DISPLAY 'ok 5 month 7 is in 6 THRU 8'
           ELSE
              DISPLAY 'FAIL 5 month 7 is not SUMMER'
           END-IF
           DISPLAY 'ok 6 VALUE ALL: ' WS-STARS
           STOP RUN.
