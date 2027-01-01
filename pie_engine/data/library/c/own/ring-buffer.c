#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

#define SIZE 8u /* a power of two */

static volatile uint8_t buf[SIZE], head, tail;

static bool put(uint8_t c)
{
    uint8_t next = (uint8_t)((head + 1u) & (SIZE - 1u));
    if (next == tail)
        return false; /* full */
    buf[head] = c;
    head = next;
    return true;
}

static bool get(uint8_t *c)
{
    if (tail == head)
        return false; /* empty */
    *c = buf[tail];
    tail = (uint8_t)((tail + 1u) & (SIZE - 1u));
    return true;
}

int main(void)
{
    const char *msg = "Bwiyando!";
    uint8_t c;

    for (const char *s = msg; *s; ++s)
        if (!put((uint8_t)*s))
            printf("dropped %c\n", *s);
    while (get(&c))
        putchar(c);
    putchar('\n');
    return 0;
}
