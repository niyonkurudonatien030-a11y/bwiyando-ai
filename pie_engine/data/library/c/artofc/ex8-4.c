#include <ctype.h>
#include <stdio.h>
#include <string.h>

int isSentencePalindrome(const char text[])
{
    int left = 0;
    int right = (int)strlen(text) - 1;

    while (left < right)
    {
        while (left < right && !isalnum((unsigned char)text[left]))
            left++;
        while (left < right && !isalnum((unsigned char)text[right]))
            right--;
        if (tolower((unsigned char)text[left]) != tolower((unsigned char)text[right]))
            return 0;
        left++;
        right--;
    }
    return 1;
}

int main(void)
{
    char line[200];

    printf("Enter a sentence: ");
    fgets(line, sizeof line, stdin);
    printf("%s\n", isSentencePalindrome(line) ? "Palindrome" : "Not palindrome");
    return 0;
}
