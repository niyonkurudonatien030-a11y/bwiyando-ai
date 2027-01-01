#include <stdio.h>
#include <string.h>

int main(void)
{
    char a[100], b[100], temp[100];

    printf("First name: ");
    if (fgets(a, sizeof a, stdin) == NULL)
        return 1;
    a[strcspn(a, "\n")] = '\0';
    printf("Second name: ");
    if (fgets(b, sizeof b, stdin) == NULL)
        return 1;
    b[strcspn(b, "\n")] = '\0';

    if (strcmp(a, b) > 0)
    {
        strcpy(temp, a);
        strcpy(a, b);
        strcpy(b, temp);
    }
    printf("%s\n%s\n", a, b);
    return 0;
}
