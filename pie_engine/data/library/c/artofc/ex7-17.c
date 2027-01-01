#include <stdio.h>
#include <stdlib.h>
#include <time.h>

void DrawLine(int count)
{
    int i;
    for (i = 0; i < count; ++i)
        putchar('#');
    putchar('\n');
}

int main(void)
{
    int occurrence[13] = {0};
    int roll, a, b, sum;

    srand((unsigned int)time(NULL));
    for (roll = 0; roll < 400; ++roll)
    {
        a = rand() % 6 + 1;
        b = rand() % 6 + 1;
        sum = a + b;
        occurrence[sum]++;
    }

    for (sum = 2; sum <= 12; ++sum)
    {
        printf("%2d: %3d ", sum, occurrence[sum]);

        DrawLine(occurrence[sum] / 2);
    }
    return 0;
}
