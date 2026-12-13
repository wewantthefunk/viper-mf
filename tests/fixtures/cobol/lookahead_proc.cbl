       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKPROC.
      * Test fixture: procedure statements spread over lines.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-A        PIC 9(4) VALUE 0.
       01 WS-B        PIC 9(4) VALUE 0.
       01 WS-TEXT     PIC X(20) VALUE 'A-B-C'.
       01 WS-TABLE.
          05 WS-ENTRY OCCURS 3 TIMES INDEXED BY WS-IDX.
             10 WS-KEY  PIC X(3).
       PROCEDURE DIVISION.
       MAIN-PARA.
           MOVE 1
             TO WS-A
           MOVE 2 TO WS-B
           IF WS-A = 1
              AND WS-B = 2
              DISPLAY 'BOTH'
                 ' SET'
           ELSE
              DISPLAY 'NOT BOTH'
           END-IF
           COMPUTE WS-A =
               WS-A + WS-B
                    
               * 2
           PERFORM VARYING WS-A FROM 1 BY 1
                   UNTIL WS-A > 3
              DISPLAY WS-A
           END-PERFORM
           EVALUATE TRUE
              WHEN WS-A > 3
                 DISPLAY 'BIG'
              WHEN OTHER
                 DISPLAY 'SMALL'
           END-EVALUATE
           SET WS-IDX TO 1
           SEARCH WS-ENTRY
              AT END DISPLAY 'NOT FOUND'
              WHEN WS-KEY(WS-IDX) = 'ABC'
                 DISPLAY 'FOUND'
           END-SEARCH
           CALL 'SUBPGM' USING WS-A
                               WS-B
           PERFORM SECOND-PARA
           STOP RUN.
       SECOND-PARA.
           DISPLAY 'SECOND'
              ' PARA'.
