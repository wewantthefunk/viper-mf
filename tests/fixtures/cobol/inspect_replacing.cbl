       IDENTIFICATION DIVISION.
       PROGRAM-ID. LKINSP.
      * Test fixture: INSPECT ... REPLACING in the procedure division.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-TEXT     PIC X(20) VALUE 'A-B-C'.
       PROCEDURE DIVISION.
           INSPECT WS-TEXT
               REPLACING ALL '-' BY ' '.
           DISPLAY WS-TEXT.
           STOP RUN.
