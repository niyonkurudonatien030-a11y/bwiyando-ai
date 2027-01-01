#include <stdio.h>

int main(void)
{
    short int input;
    unsigned short value;
    int shift;

    printf("Enter a short integer: ");
    if (scanf("%hd", &input) != 1)
        return 1;
    value = (unsigned short)input;

    for (shift = 12; shift >= 0; shift -= 4)
        printf("%X ", (value >> shift) & 0xF);
    putchar('\n');
    return 0;
}
