#include <stdio.h>

int main(void)
{
    int n;
    int start;
    int next;
    int sum;
    int found = 0;

    printf("Enter an integer > 0: ");
    if (scanf("%d", &n) != 1 || n <= 0)
    {
        printf("Please enter a positive integer.\n");
        return 1;
    }

    for (start = 1; start < n; start++)
    {
        sum = 0;
        next = start;
        while (sum < n)
        {
            sum += next;
            next++;
            if (sum == n && next - start >= 3)
            {
                int value;
                printf("%d is the sum of: ", n);
                for (value = start; value < next - 1; value++)
                {
                    printf("%d ", value);
                }
                putchar('\n');
                found = 1;
                break;
            }
        }
    }

    if (!found)
    {

        printf("no solution\n");
    }
    return 0;
}
