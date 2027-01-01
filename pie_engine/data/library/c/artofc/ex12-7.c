#include <stdint.h>
#include <stdio.h>

unsigned short pseudo_random(void)
{
    static unsigned short state = 3254U;
    unsigned short bit14 = (unsigned short)((state >> 14) & 1U);
    unsigned short bit13 = (unsigned short)((state >> 13) & 1U);
    unsigned short feedback = (unsigned short)(bit14 ^ bit13);

    state = (unsigned short)(((state << 1) | feedback) & 0x7FFFU);
    if (state == 0U)
        state = 3254U;
    return state;
}

int main(void)
{
    int i;

    for (i = 0; i < 10; ++i)
        printf("%u\n", pseudo_random());

    return 0;
}
