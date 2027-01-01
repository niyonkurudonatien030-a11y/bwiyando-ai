#include <stdio.h>

int readnumber(int lower_boundary, int upper_boundary);

int main(void)
{
    int n = readnumber(-5, 5);
    printf("Accepted number = %d\n", n);
    return 0;
}

int readnumber(int lower_boundary, int upper_boundary)
{
    int n;

    do
    {
        printf("Enter a number from %d to %d: ", lower_boundary, upper_boundary);
        if (scanf("%d", &n) != 1)
            return lower_boundary;
    } while (n < lower_boundary || n > upper_boundary);

    return n;
}
