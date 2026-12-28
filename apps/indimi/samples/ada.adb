with Ada.Text_IO; use Ada.Text_IO;

procedure Example is
   Total : Integer := 0;
begin
   Put_Line ("Muraho!");
   for N in 1 .. 5 loop
      Put_Line (Integer'Image (N * N));
      Total := Total + N * N;
   end loop;
   Put_Line ("Sum:" & Integer'Image (Total));
end Example;
