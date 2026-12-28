program Squares;
var
  n, total: integer;
begin
  total := 0;
  writeln('Muraho!');
  for n := 1 to 5 do
  begin
    writeln(n * n);
    total := total + n * n;
  end;
  writeln('Sum: ', total);
end.
