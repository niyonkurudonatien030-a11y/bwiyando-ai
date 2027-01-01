#include <ctype.h>
#include <stdio.h>
#include <string.h>

#define MAX_NAMES 20
#define NAME_LEN 40

/* Copies src into dst in capitals, keeping letters and digits only. */
void normalize(const char src[], char dst[])
{
    int j = 0, i;

    for (i = 0; src[i] != '\0'; i++)
        if (isalnum((unsigned char)src[i]))
            dst[j++] = (char)toupper((unsigned char)src[i]);
    dst[j] = '\0';
}

int compareNames(const char a[], const char b[])
{
    char na[NAME_LEN], nb[NAME_LEN];

    normalize(a, na);
    normalize(b, nb);
    return strcmp(na, nb);
}

int main(void)
{
    char names[MAX_NAMES][NAME_LEN], temp[NAME_LEN];
    int n, i, j;

    printf("How many names (1-%d)? ", MAX_NAMES);
    if (scanf("%d", &n) != 1 || n < 1 || n > MAX_NAMES)
        return 1;
    getchar(); /* remove the newline after the number */

    for (i = 0; i < n; i++)
    {
        printf("Name %d: ", i + 1);
        if (fgets(names[i], sizeof names[i], stdin) == NULL)
            return 1;
        names[i][strcspn(names[i], "\n")] = '\0';
    }

    for (i = 0; i < n - 1; i++)
        for (j = 0; j < n - 1 - i; j++)
            if (compareNames(names[j], names[j + 1]) > 0)
            {
                strcpy(temp, names[j]);
                strcpy(names[j], names[j + 1]);
                strcpy(names[j + 1], temp);
            }

    printf("Sorted names:\n");
    for (i = 0; i < n; i++)
        printf("%s\n", names[i]);
    return 0;
}
