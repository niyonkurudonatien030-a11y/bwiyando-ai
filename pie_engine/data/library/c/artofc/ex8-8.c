#include <stdio.h>
#include <string.h>

int main(void)
{
    char name[3][100], temp[100];
    int i, j;

    for (i = 0; i < 3; ++i)
    {
        printf("Name %d: ", i + 1);
        if (fgets(name[i], sizeof name[i], stdin) == NULL)
            return 1;
        name[i][strcspn(name[i], "\n")] = '\0';
    }

    for (i = 0; i < 2; ++i)
        for (j = i + 1; j < 3; ++j)
            if (strcmp(name[i], name[j]) > 0)
            {
                strcpy(temp, name[i]);
                strcpy(name[i], name[j]);

                strcpy(name[j], temp);
            }

    for (i = 0; i < 3; ++i)
        puts(name[i]);
    return 0;
}
