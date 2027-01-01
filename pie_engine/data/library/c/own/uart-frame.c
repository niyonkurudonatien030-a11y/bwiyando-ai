#include <stdint.h>
#include <stdio.h>

/* frame: 0x7E, length, data..., checksum (xor of length and data) */
static int feed(uint8_t byte)
{
    static enum { WAIT, LEN, DATA, CHECK } state = WAIT;
    static uint8_t buf[16], len, n, sum;

    switch (state) {
    case WAIT:
        if (byte == 0x7E)
            state = LEN;
        break;
    case LEN:
        len = sum = byte;
        n = 0;
        state = (len == 0 || len > sizeof buf) ? WAIT : DATA;
        break;
    case DATA:
        buf[n++] = byte;
        sum ^= byte;
        if (n == len)
            state = CHECK;
        break;
    case CHECK:
        state = WAIT;
        if (byte != sum)
            return -1;
        printf("message: %.*s\n", len, (char *)buf);
        return 1;
    }
    return 0;
}

int main(void)
{
    const uint8_t stream[] = {0x00, 0x7E, 2, 'O', 'K', 2 ^ 'O' ^ 'K', 0x7E, 1, 'X', 0x00};
    for (unsigned i = 0; i < sizeof stream; i++)
        if (feed(stream[i]) < 0)
            puts("bad checksum");
    return 0;
}
