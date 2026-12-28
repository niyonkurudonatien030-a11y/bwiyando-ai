       IDENTIFICATION DIVISION.
       PROGRAM-ID. SQUARES.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 N          PIC 99 VALUE 0.
       01 SQUARE-N   PIC 99 VALUE 0.
       01 TOTAL-N    PIC 99 VALUE 0.
       01 SHOWN      PIC Z9.
       PROCEDURE DIVISION.
           DISPLAY "Muraho!".
           PERFORM VARYING N FROM 1 BY 1 UNTIL N > 5
               COMPUTE SQUARE-N = N * N
               MOVE SQUARE-N TO SHOWN
               DISPLAY SHOWN
               ADD SQUARE-N TO TOTAL-N
           END-PERFORM.
           DISPLAY "Sum: " TOTAL-N.
           STOP RUN.
