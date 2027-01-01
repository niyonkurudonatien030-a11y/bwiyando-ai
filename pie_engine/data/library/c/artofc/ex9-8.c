#include <ctype.h>
#include <stdio.h>

int main(void)
{
    const char *morse[26] = {".-",   "-...", "-.-.", "-..",  ".",   "..-.", "--.",  "....", "..",
                             ".---", "-.-",  ".-..", "--",   "-.",  "---",  ".--.", "--.-", ".-.",
                             "...",  "-",    "..-",  "...-", ".--", "-..-", "-.--", "--.."};
    char c;

    printf("Enter a letter: ");
    if (scanf(" %c", &c) != 1)
        return 1;
    c = (char)toupper((unsigned char)c);
    if (c < 'A' || c > 'Z')
    {
        printf("Please enter A-Z.\n");
        return 1;
    }
    printf("Corresponding Morse code: %s\n", morse[c - 'A']);
    return 0;
}
