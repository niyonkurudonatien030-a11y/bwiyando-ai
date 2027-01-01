#include <stdio.h>
#define MAX 10

int main(void)
{
    int value[MAX];
    int count[MAX] = {0};
    int distinct = 0;
    int x, i, found;

    printf("Enter integers (999 ends): ");
    while (scanf("%d", &x) == 1 && x != 999)
    {
        found = 0;
        for (i = 0; i < distinct; i++)
        {
            if (value[i] == x)
            {
                count[i]++;
                found = 1;
                break;
            }
        }
        if (!found && distinct < MAX)
        {
            value[distinct] = x;
            count[distinct] = 1;
            distinct++;
        }
    }

    for (i = 0; i < distinct; i++)
        printf("%d occurs %d time(s)\n", value[i], count[i]);
    return 0;
}
