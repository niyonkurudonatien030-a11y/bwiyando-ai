#include <stdint.h>
#include <stdio.h>

static volatile uint8_t PORT;

#define LED(n) (1u << (n))

int main(void)
{
    PORT |= LED(0) | LED(3);
    printf("set    0x%02X\n", PORT);
    PORT &= (uint8_t)~LED(0);
    printf("clear  0x%02X\n", PORT);
    PORT ^= LED(7);
    printf("toggle 0x%02X\n", PORT);
    printf("led3 is %s\n", (PORT & LED(3)) ? "on" : "off");
    return 0;
}
