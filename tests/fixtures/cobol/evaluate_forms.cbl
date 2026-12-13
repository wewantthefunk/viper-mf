       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKEVAL.
      * Test fixture: EVALUATE forms and NEXT SENTENCE. Each line printed
      * says what it expects; FAIL lines must not appear.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-N        PIC 99 VALUE 7.
       01 WS-C        PIC X VALUE 'B'.
       01 WS-FLAG     PIC X VALUE 'Y'.
          88 FLAG-ON  VALUE 'Y'.
       PROCEDURE DIVISION.
           EVALUATE WS-N
              WHEN 1
                 DISPLAY 'FAIL value 1'
              WHEN 5 THRU 9
                 DISPLAY 'ok 1 WS-N in 5 THRU 9'
              WHEN OTHER
                 DISPLAY 'FAIL OTHER'
           END-EVALUATE
           EVALUATE WS-C
              WHEN 'A'
              WHEN 'B'
                 DISPLAY 'ok 2 A or B'
              WHEN OTHER
                 DISPLAY 'FAIL OTHER'
           END-EVALUATE
           EVALUATE WS-C ALSO WS-N
              WHEN 'B' ALSO NOT 7
                 DISPLAY 'FAIL NOT 7'
              WHEN 'B' ALSO ANY
                 DISPLAY 'ok 3 B ALSO ANY'
           END-EVALUATE
           EVALUATE TRUE
              WHEN WS-N > 10
                 DISPLAY 'FAIL WS-N > 10'
              WHEN FLAG-ON
                 DISPLAY 'ok 4 level-88 name'
           END-EVALUATE
           EVALUATE WS-N
              WHEN 1
                 DISPLAY 'FAIL value 1'
              WHEN OTHER
                 DISPLAY 'ok 5 WHEN OTHER'
           END-EVALUATE.
           IF WS-N = 7
              IF WS-C = 'B'
                 NEXT SENTENCE
              ELSE
                 DISPLAY 'FAIL inner ELSE'
              END-IF
              DISPLAY 'FAIL after NEXT SENTENCE'
           END-IF
           DISPLAY 'FAIL still in the sentence'.
           DISPLAY 'ok 6 after NEXT SENTENCE'
           STOP RUN.
