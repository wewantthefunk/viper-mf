       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKSRCH.
      * Test fixture: SEARCH with several WHENs, SEARCH VARYING, AND in a
      * WHEN, PERFORM VARYING ... AFTER. Each line says what it expects.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-TABLE.
          05 WS-ENTRY OCCURS 5 TIMES INDEXED BY WS-IDX.
             10 WS-KEY   PIC X(2).
             10 WS-QTY   PIC 9(2).
       01 WS-I        PIC 9 VALUE 0.
       01 WS-J        PIC 9 VALUE 0.
       01 WS-COUNT    PIC 99 VALUE 0.
       01 WS-SEEN     PIC 9 VALUE 0.
       PROCEDURE DIVISION.
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > 5
              SET WS-IDX TO WS-I
              MOVE WS-I TO WS-QTY(WS-IDX)
           END-PERFORM
           MOVE 'AA' TO WS-KEY(1)
           MOVE 'BB' TO WS-KEY(2)
           MOVE 'CC' TO WS-KEY(3)
           MOVE 'DD' TO WS-KEY(4)
           MOVE 'EE' TO WS-KEY(5)
           SET WS-IDX TO 1
           SEARCH WS-ENTRY
              AT END DISPLAY 'FAIL AT END'
              WHEN WS-KEY(WS-IDX) = 'ZZ'
                 DISPLAY 'FAIL ZZ'
              WHEN WS-KEY(WS-IDX) = 'CC'
                 DISPLAY 'ok 1 second WHEN at entry ' WS-QTY(WS-IDX)
           END-SEARCH
           SET WS-IDX TO 1
           SEARCH WS-ENTRY VARYING WS-SEEN
              AT END DISPLAY 'ok 2 AT END after ' WS-SEEN ' steps'
              WHEN WS-KEY(WS-IDX) = 'ZZ'
                 DISPLAY 'FAIL ZZ'
           END-SEARCH
           SET WS-IDX TO 1
           SEARCH WS-ENTRY
              WHEN WS-KEY(WS-IDX) = 'DD' AND WS-QTY(WS-IDX) = 4
                 DISPLAY 'ok 3 AND condition at entry 4'
           END-SEARCH
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > 3
                   AFTER WS-J FROM 1 BY 1 UNTIL WS-J > 2
              ADD 1 TO WS-COUNT
           END-PERFORM
           DISPLAY 'ok 4 VARYING AFTER ran 6 times: ' WS-COUNT
           STOP RUN.
