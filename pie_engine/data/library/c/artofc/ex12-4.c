#include <stdint.h>
#include <stdio.h>

int16_t rotate_left_4(int16_t input)
{
    uint16_t x = (uint16_t)input;
    uint16_t rotated = (uint16_t)((x << 4) | (x >> 12));
    return (int16_t)rotated;
}

int main(void)
{
    int input;
    printf("Enter signed 16-bit value: ");
    if (scanf("%d", &input) != 1 || input < -32768 || input > 32767)
        return 1;
    printf("%d\n", (int)rotate_left_4((int16_t)input));
    return 0;
}
