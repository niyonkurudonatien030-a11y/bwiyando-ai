#include <ctype.h>
#include <stdio.h>

int main(void)
{
    const char *morse[26] = {".-",   "-...", "-.-.", "-..",  ".",   "..-.", "--.",  "....", "..",

                             ".---", "-.-",  ".-..", "--",   "-.",  "---",  ".--.", "--.-", ".-.",
                             "...",  "-",    "..-",  "...-", ".--", "-..-", "-.--", "--.."};
    char word[100];
    int i;

    printf("Enter a word: ");
    if (scanf("%99s", word) != 1)
        return 1;
    printf("Morse code: ");
    for (i = 0; word[i] != '\0'; ++i)
    {
        int c = toupper((unsigned char)word[i]);
        if (c < 'A' || c > 'Z')
        {
            printf("[non-letter] ");
        }
        else
        {
            printf("%s ", morse[c - 'A']);
        }
    }
    putchar('\n');
    return 0;
}
