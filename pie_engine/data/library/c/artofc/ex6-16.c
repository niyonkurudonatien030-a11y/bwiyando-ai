#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int main(void)
{
    const long total = 100000;
    long i, inside = 0;
    double x, y, pi;

    srand((unsigned int)time(NULL));
    for (i = 0; i < total; ++i)
    {
        x = (double)rand() / RAND_MAX;
        y = (double)rand() / RAND_MAX;
        if (x * x + y * y < 1.0)
            inside++;
    }

    pi = 4.0 * inside / total;
    printf("Estimated pi = %.6f using %ld points\n", pi, total);
    return 0;
}
