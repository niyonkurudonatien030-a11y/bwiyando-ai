#include <stdio.h>
#define MAX 10

int read_row(int a[MAX])
{
    int n = 0, x;
    while (n < MAX && scanf("%d", &x) == 1 && x != 0)
        a[n++] = x;
    return n;
}

int have_common(const int a[], int na, const int b[], int nb)
{
    int i, j;
    for (i = 0; i < na; ++i)
        for (j = 0; j < nb; ++j)
            if (a[i] == b[j])
                return 1;
    return 0;
}

int main(void)
{
    int a[MAX], b[MAX], na, nb;
    printf("Enter first row (0 ends): ");
    na = read_row(a);
    printf("Enter second row (0 ends): ");
    nb = read_row(b);
    puts(have_common(a, na, b, nb) ? "The rows contain equal numbers."
                                   : "The rows contain no equal numbers.");
    return 0;
}
