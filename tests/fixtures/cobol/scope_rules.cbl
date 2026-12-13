       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKSCOPE.
      * Test fixture: COBOL scope rules in the PROCEDURE DIVISION. A period
      * ends every open IF / EVALUATE / PERFORM; ELSE belongs to the nearest
      * IF; statements and conditions may span lines. Each line printed
      * says what it expects.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-A        PIC 9 VALUE 1.
       01 WS-B        PIC 9 VALUE 2.
       01 WS-N        PIC 9 VALUE 0.
       PROCEDURE DIVISION.
       0000-MAIN.
           IF WS-A = 2
              DISPLAY 'FAIL period IF ran'.
           DISPLAY 'ok 1 after a period-ended IF'.
           IF WS-A = 1
              IF WS-B = 1
                 DISPLAY 'FAIL inner IF ran'
              ELSE
                 DISPLAY 'ok 2 inner ELSE'
           ELSE
              DISPLAY 'FAIL outer ELSE ran'.
           DISPLAY 'ok 3 after nested IF'.
           IF WS-A = 1 DISPLAY 'ok 4 one-line IF' END-IF
           IF WS-A = 2 DISPLAY 'FAIL one-line IF ran' ELSE
              DISPLAY 'ok 5 one-line IF ELSE'.
           EVALUATE TRUE
              WHEN WS-A = 2
                 DISPLAY 'FAIL WHEN ran'
              WHEN WS-B = 2
                 IF WS-A = 1
                    DISPLAY 'ok 6 IF inside WHEN'
                 END-IF
              WHEN OTHER
                 DISPLAY 'FAIL WHEN OTHER ran'.
           DISPLAY 'ok 7 after a period-ended EVALUATE'.
           PERFORM UNTIL WS-N = 3
              ADD 1 TO WS-N
              IF WS-N = 2
                 DISPLAY 'ok 8 inline PERFORM pass 2'
              END-IF
           END-PERFORM
           IF WS-A = 1
              AND WS-B = 2
              MOVE 7
                TO WS-N
           END-IF
           DISPLAY 'ok 9 WS-N is 7: ' WS-N
           STOP RUN.
