       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKS806.
      * Test fixture: a dynamic CALL of a program that does not exist.
      * As on a mainframe, the CALL abends S806; the second DISPLAY must
      * not appear.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-PROGRAM PIC X(8) VALUE 'NOSUCHPG'.
       PROCEDURE DIVISION.
           DISPLAY 'before CALL'.
           CALL WS-PROGRAM.
           DISPLAY 'after CALL: must not appear'.
           STOP RUN.
