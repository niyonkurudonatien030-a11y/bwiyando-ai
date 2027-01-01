#include <stdio.h>
#include <string.h>
#define N 10
#define LEN 40

int main(void)
{
    char names[N][LEN];
    int count = 0, i;

    while (count < N)
    {
        printf("Name (end to stop): ");
        if (fgets(names[count], LEN, stdin) == NULL)
            break;
        names[count][strcspn(names[count], "\n")] = '\0';
        if (strcmp(names[count], "end") == 0)
            break;
        count++;
    }

    for (i = 0; i < count; ++i)
        puts(names[i]);
    return 0;
}
