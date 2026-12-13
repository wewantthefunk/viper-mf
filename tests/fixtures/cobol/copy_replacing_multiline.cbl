       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKCOPY.
      * Test fixture: COPY ... REPLACING written over several lines.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-BEFORE-COPY PIC X(6) VALUE 'BEFORE'.
       COPY TFXREPL
           REPLACING ==:PFX:== BY ==TWO==.
       01 WS-AFTER-COPY PIC X(5) VALUE 'AFTER'.
       PROCEDURE DIVISION.
           DISPLAY WS-AFTER-COPY.
           STOP RUN.
