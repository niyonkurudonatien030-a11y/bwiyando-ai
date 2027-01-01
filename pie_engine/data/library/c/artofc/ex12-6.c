#include <stdio.h>

void print_binary(unsigned int value, int bits)
{
    int i;
    for (i = bits - 1; i >= 0; --i)
        putchar((value & (1U << i)) ? '1' : '0');
}

int main(void)
{
    int input;
    unsigned int reg, brp, sjw;

    printf("Enter register value (0-255, decimal or 0x hex): ");
    if (scanf("%i", &input) != 1 || input < 0 || input > 255)
        return 1;
    reg = (unsigned int)input;

    brp = reg & 0x3FU;
    sjw = (reg & 0xC0U) >> 6;

    printf("Baud Rate Prescaler: 0x%02X, binary ", brp);

    print_binary(brp, 6);
    printf("\nSynchronization Jump Width: 0x%X, binary ", sjw);
    print_binary(sjw, 2);
    putchar('\n');
    return 0;
}
