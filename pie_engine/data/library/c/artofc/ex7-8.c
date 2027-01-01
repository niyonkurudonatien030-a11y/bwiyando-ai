#include <stdio.h>
#define CAPACITY 100

int read_count(void)
{
    int n;
    do
    {
        printf("How many integers (0-100)? ");
        if (scanf("%d", &n) != 1)
            return 0;
    } while (n < 0 || n > CAPACITY);
    return n;
}

void read_values(int a[], int n)
{
    int i;
    for (i = 0; i < n; ++i)
        scanf("%d", &a[i]);
}

void print_values(const int a[], int n)
{
    int i;
    for (i = 0; i < n; ++i)
        printf("%d ", a[i]);
    putchar('\n');
}

int main(void)
{
    int a[CAPACITY];
    int n = read_count();
    printf("Enter %d integers: ", n);
    read_values(a, n);
    print_values(a, n);
    return 0;
}
