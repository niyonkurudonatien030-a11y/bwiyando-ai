#include <stdio.h>

void printline(int number, char c)
{
    int i;

    for (i = 0; i < number; i++)
        putchar(c);
    putchar('\n');
}

int main(void)
{
    printline(10, '*');
    printline(5, '-');
    printline(8, '#');

    return 0;
}
