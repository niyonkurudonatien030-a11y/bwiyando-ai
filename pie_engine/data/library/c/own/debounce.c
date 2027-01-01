#include <stdbool.h>
#include <stdio.h>

static bool debounce(bool raw)
{
    static bool stable = false;
    static int count = 0;

    if (raw == stable)
        count = 0;
    else if (++count >= 3)
    {
        stable = raw;
        count = 0;
    }
    return stable;
}

int main(void)
{
    const char *samples = "0101111110100000";

    for (const char *s = samples; *s; ++s)
        putchar(debounce(*s == '1') ? '1' : '0');
    putchar('\n');
    return 0;
}
