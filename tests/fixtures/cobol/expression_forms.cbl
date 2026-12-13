       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKEXPR.
      * Test fixture: conditions and arithmetic. Each line says what it
      * expects; FAIL marks a wrong branch.
       ENVIRONMENT DIVISION.
       CONFIGURATION SECTION.
       SPECIAL-NAMES.
           CLASS HEX-DIGIT IS '0' THRU '9' 'A' THRU 'F'.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-YEAR     PIC 9(4) VALUE 2026.
       01 WS-N        PIC 99 VALUE 7.
       01 WS-TEXT     PIC X(6) VALUE 'AB'.
       01 WS-HEX      PIC X(4) VALUE '1F0C'.
       01 WS-RESULT   PIC 9(3) VALUE 0.
       01 WS-NEG      PIC S9(3) VALUE -5.
       01 WS-FLAG     PIC X VALUE 'Y'.
          88 FLAG-ON  VALUE 'Y'.
       01 WS-TABLE.
          05 WS-ITEM  PIC X(2) OCCURS 3 TIMES INDEXED BY WS-I.
       PROCEDURE DIVISION.
           IF WS-YEAR = (WS-YEAR / 4) * 4
              DISPLAY 'FAIL 1 2026 is not a leap year'
           ELSE
              DISPLAY 'ok 1 2026 is not a leap year'
           END-IF
           IF WS-N = 1 OR 5 OR 7
              DISPLAY 'ok 2 abbreviated OR objects'
           END-IF
           IF WS-N > 5 AND < 10
              DISPLAY 'ok 3 abbreviated operator'
           END-IF
           IF WS-N IS GREATER THAN OR EQUAL TO 7
              AND WS-TEXT = 'AB'
              DISPLAY 'ok 4 long operator; AB padded to AB    '
           END-IF
           IF WS-N NOT = 1 AND NOT = 2
              DISPLAY 'ok 5 NOT with abbreviated objects'
           END-IF
           IF WS-N = 1 OR FLAG-ON
              DISPLAY 'ok 6 level-88 name after OR'
           END-IF
           IF WS-HEX IS HEX-DIGIT AND WS-NEG IS NEGATIVE
              AND WS-TEXT IS NOT NUMERIC
              DISPLAY 'ok 7 class and sign conditions'
           END-IF
           IF WS-TEXT(3:4) = SPACES AND (WS-N = 7 OR WS-N = 8)
              DISPLAY 'ok 8 reference modification and parentheses'
           END-IF
           MOVE 'A1' TO WS-ITEM(1)
           MOVE 'B2' TO WS-ITEM(2)
           SET WS-I TO 1
           IF WS-ITEM (WS-I + 1) = "B2"
              DISPLAY 'ok 9 relative subscript, double-quoted literal'
           END-IF
           COMPUTE WS-RESULT = WS-N * 3 / 2
           DISPLAY 'ok 10 7 * 3 / 2 into 9(3) is 010: ' WS-RESULT
           COMPUTE WS-N = WS-N / 2 + 1
           DISPLAY 'ok 11 7 / 2 + 1 into 99 is 4: ' WS-N
           STOP RUN.
