#include <stdio.h>

int main(void)
{
    short int input;
    unsigned short value;
    int bit;

    printf("Enter a short integer: ");
    if (scanf("%hd", &input) != 1)
        return 1;
    value = (unsigned short)input;

    for (bit = (int)(sizeof value * 8) - 1; bit >= 0; --bit)
    {
        putchar(((value >> bit) & 1U) ? '1' : '0');
        if (bit > 0 && bit % 4 == 0)
            putchar(' ');
    }
    putchar('\n');
    return 0;
}
