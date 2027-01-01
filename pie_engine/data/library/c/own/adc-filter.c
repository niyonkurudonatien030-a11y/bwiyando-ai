#include <stdint.h>
#include <stdio.h>

#define N 4

static uint16_t average(uint16_t sample)
{
    static uint16_t window[N];
    static uint32_t sum;
    static uint8_t i, count;

    sum += sample - window[i];
    window[i] = sample;
    i = (uint8_t)((i + 1) % N);
    if (count < N)
        count++;
    return (uint16_t)(sum / count);
}

int main(void)
{
    const uint16_t adc[] = {512, 520, 508, 900, 515, 510};
    for (int k = 0; k < 6; k++) {
        uint16_t a = average(adc[k]);
        uint32_t mv = (uint32_t)a * 5000u / 1024u;
        printf("raw %u avg %u = %lu mV\n", adc[k], a, (unsigned long)mv);
    }
    return 0;
}
