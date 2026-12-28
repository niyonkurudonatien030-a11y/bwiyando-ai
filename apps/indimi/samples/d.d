import std.stdio;

void main()
{
    int total = 0;
    writeln("Muraho!");
    foreach (n; 1 .. 6)
    {
        int square = n * n;
        writeln(square);
        total += square;
    }
    writeln("Sum: ", total);
}
