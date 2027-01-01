#include <ctype.h>
#include <stdio.h>
#include <string.h>

#define MAX_WORDS 50
#define WORD_LEN 30

/* Splits text into lower-case words (letters only). Returns the word count. */
int splitWords(const char text[], char words[][WORD_LEN])
{
    int count = 0, len = 0, i;

    for (i = 0;; i++)
    {
        if (isalpha((unsigned char)text[i]))
        {
            if (len < WORD_LEN - 1)
                words[count][len++] = (char)tolower((unsigned char)text[i]);
        }
        else
        {
            if (len > 0)
            {
                words[count][len] = '\0';
                if (++count == MAX_WORDS)
                    return count;
                len = 0;
            }
            if (text[i] == '\0')
                break;
        }
    }
    return count;
}

int isWordPalindrome(char words[][WORD_LEN], int count)
{
    int i;

    for (i = 0; i < count / 2; i++)
        if (strcmp(words[i], words[count - 1 - i]) != 0)
            return 0;
    return 1;
}

int main(void)
{
    char line[400];
    char words[MAX_WORDS][WORD_LEN];
    int count;

    printf("Enter a sentence: ");
    if (fgets(line, sizeof line, stdin) == NULL)
        return 1;

    count = splitWords(line, words);
    if (count > 0 && isWordPalindrome(words, count))
        printf("This is a word palindrome.\n");
    else
        printf("This is not a word palindrome.\n");
    return 0;
}
