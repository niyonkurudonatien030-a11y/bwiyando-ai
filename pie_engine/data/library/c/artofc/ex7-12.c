#include <stdio.h>
#define MAX 10

int read_row(int a[MAX])
{
    int n = 0;
    printf("Enter row length (max 10): ");
    if (scanf("%d", &n) != 1 || n < 0 || n > MAX)
        return 0;
    printf("Enter sorted values: ");
    for (int i = 0; i < n; ++i)
        scanf("%d", &a[i]);
    return n;
}

int main(void)
{

    int a[MAX], b[MAX], out[2 * MAX];
    int na = read_row(a), nb = read_row(b);
    int i = 0, j = 0, k = 0;

    while (i < na && j < nb)
        out[k++] = (a[i] <= b[j]) ? a[i++] : b[j++];
    while (i < na)
        out[k++] = a[i++];
    while (j < nb)
        out[k++] = b[j++];

    printf("Merged row: ");
    for (i = 0; i < k; ++i)
        printf("%d ", out[i]);
    putchar('\n');
    return 0;
}
