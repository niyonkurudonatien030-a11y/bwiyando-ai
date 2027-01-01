#include <stdio.h>
#include <string.h>

int main(void)
{
    char names[4][30] = {"Zoe", "Bertin", "Aline", "Chadrack"};
    char temp[30];
    int i, j;

    for (i = 0; i < 3; i++)
    {
        for (j = 0; j < 3 - i; j++)
        {
            if (strcmp(names[j], names[j + 1]) > 0)
            {
                strcpy(temp, names[j]);
                strcpy(names[j], names[j + 1]);
                strcpy(names[j + 1], temp);
            }
        }
    }

    for (i = 0; i < 4; i++)
        printf("%s\n", names[i]);
    return 0;
}
