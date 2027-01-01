#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int main(void)
{
    int numbers[6], count = 0, candidate, i, duplicate;

    srand((unsigned int)time(NULL));
    while (count < 6)
    {
        candidate = rand() % 42 + 1;
        duplicate = 0;
        for (i = 0; i < count; ++i)
            if (numbers[i] == candidate)
                duplicate = 1;
        if (!duplicate)
            numbers[count++] = candidate;
    }

    for (i = 0; i < 6; ++i)
        printf("%d ", numbers[i]);
    putchar('\n');
    return 0;
}
