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
       01 WS-AMOUNT   PIC S9(3)V99 VALUE 0.
       01 WS-SMALL    PIC 9 VALUE 0.
       01 WS-A        PIC 99 VALUE 10.
       01 WS-B        PIC 99 VALUE 20.
       01 WS-Q        PIC 99 VALUE 0.
       01 WS-R        PIC 99 VALUE 0.
       01 WS-PRICE    PIC 9(3)V99 VALUE 10.
       01 WS-QUOTED   PIC X(12) VALUE 'IT''S (OK)'.
       01 WS-LONG     PIC X(64) VALUE 'KEEPS                            
      -    'END'.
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
           COMPUTE WS-AMOUNT = WS-N / 3
           DISPLAY 'ok 12 4 / 3 into S9(3)V99 is 001.33: ' WS-AMOUNT
           COMPUTE WS-AMOUNT ROUNDED = 2 / 3
           DISPLAY 'ok 13 2 / 3 ROUNDED is 000.67: ' WS-AMOUNT
           COMPUTE WS-AMOUNT = WS-AMOUNT * 1.5 - 10.25
           DISPLAY 'ok 14 .67 * 1.5 - 10.25 is -009.24: '
              WS-AMOUNT
           COMPUTE WS-SMALL ROUNDED = 7 / 2
           DISPLAY 'ok 15 7 / 2 ROUNDED into 9 is 4: ' WS-SMALL
           COMPUTE WS-SMALL = WS-N * 5
              ON SIZE ERROR
                 DISPLAY 'ok 16 20 does not fit in 9; still ' WS-SMALL
              NOT ON SIZE ERROR
                 DISPLAY 'FAIL 16 no size error'
           END-COMPUTE
           COMPUTE WS-SMALL = WS-N / 0
              ON SIZE ERROR DISPLAY 'ok 17 division by zero'
           END-COMPUTE
           COMPUTE WS-SMALL = WS-N + 1
              NOT ON SIZE ERROR DISPLAY 'ok 18 5 fits: ' WS-SMALL
           END-COMPUTE
           IF WS-ITEM (WS-I + 1) (2:1) = '2'
              DISPLAY 'ok 19 subscript then reference modification'
           END-IF
           MOVE WS-ITEM(2)(1:1) TO WS-FLAG
           DISPLAY 'ok 20 MOVE WS-ITEM(2)(1:1) gives B: ' WS-FLAG
           ADD 1 2 TO WS-A WS-B
           DISPLAY 'ok 21 ADD 1 2 TO A B gives 13 23: ' WS-A ' ' WS-B
           ADD WS-A TO WS-B GIVING WS-Q
           DISPLAY 'ok 22 ADD A TO B GIVING Q is 36: ' WS-Q
           SUBTRACT 3 WS-SMALL FROM WS-B
           DISPLAY 'ok 23 SUBTRACT 3 5 FROM 23 is 15: ' WS-B
           SUBTRACT WS-A FROM WS-B GIVING WS-Q
           DISPLAY 'ok 24 15 - 13 GIVING is 02: ' WS-Q
           MULTIPLY 2 BY WS-A WS-Q
           DISPLAY 'ok 25 MULTIPLY 2 BY A Q is 26 04: ' WS-A ' ' WS-Q
           DIVIDE 4 INTO WS-A
           DISPLAY 'ok 26 DIVIDE 4 INTO 26 is 06: ' WS-A
           DIVIDE WS-B BY 4 GIVING WS-Q REMAINDER WS-R
           DISPLAY 'ok 27 15 BY 4 is 03 rem 03: ' WS-Q ' ' WS-R
           DIVIDE 4 INTO WS-B GIVING WS-B REMAINDER WS-R
           DISPLAY 'ok 28 GIVING the dividend: 03 rem 03: '
              WS-B ' ' WS-R
           DIVIDE 3 INTO WS-PRICE ROUNDED
           DISPLAY 'ok 29 10 / 3 ROUNDED is 003.33: ' WS-PRICE
           MULTIPLY 3 BY WS-PRICE
           DISPLAY 'ok 30 3.33 * 3 is 009.99: ' WS-PRICE
           ADD 95 TO WS-A
              ON SIZE ERROR DISPLAY 'ok 31 ADD size error; A still '
                 WS-A
              NOT ON SIZE ERROR DISPLAY 'FAIL 31'
           END-ADD
           ADD 95 TO WS-A
           DISPLAY 'ok 32 no SIZE ERROR phrase: 101 truncates to 01: '
              WS-A
           DISPLAY 'ok 33 doubled quote, parenthesis: IT''S (OK): '
              WS-QUOTED
           MOVE 'A (B)  ''C''' TO WS-QUOTED
           DISPLAY 'ok 34 MOVE keeps A (B)  ''C'': ' WS-QUOTED
           IF WS-LONG(6:31) = '                            END'
              DISPLAY 'ok 35 continued literal: spaces to column 72'
           END-IF
           MOVE WS-A TO WS-QUOTED
           DISPLAY 'ok 36 PIC 99 to text keeps its digits, 01: '
              WS-QUOTED
           MOVE WS-PRICE TO WS-QUOTED
           DISPLAY 'ok 37 PIC 9(3)V99 9.99 to text is 00999: '
              WS-QUOTED
           MOVE WS-NEG TO WS-QUOTED
           DISPLAY 'ok 38 S9(3) -5 to text is 005, no sign: ' WS-QUOTED
           STOP RUN.
