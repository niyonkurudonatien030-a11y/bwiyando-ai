#include <stdio.h>
#include <string.h>

int Read(char word[])
{
    do
    {
        printf("Enter a word or series of letters: ");
        if (scanf("%99s", word) != 1)
            return 0;
    } while (strlen(word) < 2);
    return 1;
}

void Print(const char word[], char *smallest, char *largest)
{
    size_t i;
    *smallest = *largest = word[0];

    putchar(word[0]);
    putchar(word[1]);
    for (i = 0; word[i + 1] != '\0'; ++i)
    {
        char bigger = word[i] > word[i + 1] ? word[i] : word[i + 1];
        putchar(bigger);
        if (word[i + 1] < *smallest)
            *smallest = word[i + 1];
        if (word[i + 1] > *largest)
            *largest = word[i + 1];
    }
    putchar('\n');
}

int main(void)
{
    char word[100], smallest, largest;
    int again;

    do
    {
        if (!Read(word))
            return 1;
        Print(word, &smallest, &largest);
        printf("largest = %c and smallest = %c\n", largest, smallest);
        printf("Again? (1=yes, 0=no): ");
        if (scanf("%d", &again) != 1)
            return 1;
    } while (again == 1);
    return 0;
}
