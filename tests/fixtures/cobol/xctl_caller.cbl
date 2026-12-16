       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKXCTL.
      * Test fixture: EXEC CICS XCTL transfers to the named program and
      * does not return. The DISPLAY after the XCTL must not appear.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-NOTE PIC X(4) VALUE 'note'.
       PROCEDURE DIVISION.
           DISPLAY 'before XCTL'.
           EXEC CICS XCTL PROGRAM('LKXSUB')
           END-EXEC.
           DISPLAY 'after XCTL: must not appear'.
           STOP RUN.
