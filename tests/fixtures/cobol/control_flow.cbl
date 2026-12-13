       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKFLOW.
      * Test fixture: paragraph control flow. PERFORM ... THRU with GO TO
      * to the exit paragraph, fall-through, GO TO DEPENDING ON, out-of-
      * line PERFORM UNTIL / TIMES / WITH TEST AFTER, EXIT PARAGRAPH.
      * Expected output is in each DISPLAY.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-N        PIC 9 VALUE 0.
       01 WS-K        PIC 9 VALUE 2.
       PROCEDURE DIVISION.
           DISPLAY '1 before the first paragraph'
           PERFORM 1000-CHECK THRU 1000-EXIT
           DISPLAY '4 back from PERFORM THRU'
           PERFORM 2000-COUNT UNTIL WS-N = 3
           DISPLAY '5 WS-N after PERFORM UNTIL is 3: ' WS-N
           PERFORM 2000-COUNT 2 TIMES
           DISPLAY '6 WS-N after 2 TIMES is 5: ' WS-N
           PERFORM 2000-COUNT WITH TEST AFTER UNTIL WS-N > 0
           DISPLAY '7 WS-N after TEST AFTER is 6: ' WS-N
           PERFORM 3000-EARLY
           GO TO 4000-A 4000-B DEPENDING ON WS-K.
       1000-CHECK.
           DISPLAY '2 in 1000-CHECK'
           GO TO 1000-EXIT.
           DISPLAY 'FAIL after GO TO'.
       1000-MIDDLE.
           DISPLAY 'FAIL 1000-MIDDLE skipped by GO TO'.
       1000-EXIT.
           DISPLAY '3 in 1000-EXIT'
           EXIT.
       2000-COUNT.
           ADD 1 TO WS-N.
       3000-EARLY.
           IF WS-N > 0
              EXIT PARAGRAPH
           END-IF
           DISPLAY 'FAIL after EXIT PARAGRAPH'.
       4000-A.
           DISPLAY 'FAIL 4000-A: DEPENDING ON WS-K = 2 goes to 4000-B'.
       4000-B.
           DISPLAY '8 in 4000-B'.
       4000-C.
           DISPLAY '9 fell through into 4000-C'
           STOP RUN.
       5000-NEVER.
           DISPLAY 'FAIL ran after STOP RUN'.
