#include <stdio.h>
#include <string.h>

typedef struct
{
    char surname[40];
    int recordNumber;
} Index;

int main(void)
{
    Index index[100], temp;
    int n, i, j;

    printf("How many records (max 100)? ");
    if (scanf("%d", &n) != 1 || n < 0 || n > 100)
        return 1;
    for (i = 0; i < n; ++i)
    {
        printf("Surname and record number: ");
        scanf("%39s%d", index[i].surname, &index[i].recordNumber);
    }

    for (i = 0; i < n - 1; ++i)
        for (j = i + 1; j < n; ++j)
            if (strcmp(index[i].surname, index[j].surname) > 0)
            {
                temp = index[i];

                index[i] = index[j];
                index[j] = temp;
            }

    puts("Records in alphabetical order:");
    for (i = 0; i < n; ++i)
        printf("Record %d: %s\n", index[i].recordNumber, index[i].surname);
    return 0;
}
