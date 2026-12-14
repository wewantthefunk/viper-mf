       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKFSTAT.
      * Test fixture: I/O on a file that isn't open. With a FILE STATUS
      * the program gets the status and carries on; without one it
      * abends (U4038), so the last DISPLAY must not appear.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT OUTFILE ASSIGN TO NODDSET
                  ORGANIZATION IS LINE SEQUENTIAL
                  FILE STATUS IS WS-STATUS.
           SELECT NOSTATUS ASSIGN TO NODDSET2
                  ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD OUTFILE.
       01 OUT-REC         PIC X(10).
       FD NOSTATUS.
       01 NS-REC          PIC X(10).
       WORKING-STORAGE SECTION.
       01 WS-STATUS       PIC X(2).
       PROCEDURE DIVISION.
           OPEN OUTPUT OUTFILE
           DISPLAY 'OPEN with no DD expected 35: ' WS-STATUS
           MOVE 'RECORD' TO OUT-REC
           WRITE OUT-REC
           DISPLAY 'WRITE when not open expected 48: ' WS-STATUS
           CLOSE OUTFILE
           DISPLAY 'CLOSE when not open expected 42: ' WS-STATUS
           CLOSE NOSTATUS
           DISPLAY 'after CLOSE with no FILE STATUS: must not appear'
           STOP RUN.
