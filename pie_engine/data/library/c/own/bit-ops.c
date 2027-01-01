#include <stdint.h>
#include <stdio.h>

#define BIT(n) (1u << (n))

static volatile uint8_t PORT; /* stands in for a hardware register */

int main(void)
{
    PORT = 0;
    PORT |= BIT(3);
    printf("set:    0x%02X\n", (unsigned)PORT);
    PORT ^= BIT(0);
    printf("toggle: 0x%02X\n", (unsigned)PORT);
    PORT &= (uint8_t)~BIT(3);
    printf("clear:  0x%02X\n", (unsigned)PORT);
    printf("bit 0 is %s\n", (PORT & BIT(0)) ? "high" : "low");
    return 0;
}
