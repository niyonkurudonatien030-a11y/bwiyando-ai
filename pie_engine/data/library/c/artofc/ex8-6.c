#include <ctype.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    char line[200];
    char *word;

    printf("Enter a sentence: ");
    if (fgets(line, sizeof line, stdin) == NULL)
        return 1;

    word = strtok(line, " \t\r\n");
    while (word != NULL)
    {
        printf("%s\n", word);
        word = strtok(NULL, " \t\r\n");
    }
    return 0;
}
