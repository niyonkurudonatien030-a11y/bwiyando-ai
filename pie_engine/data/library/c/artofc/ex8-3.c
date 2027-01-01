#include <stdio.h>
#include <string.h>

int isPalindrome(const char text[])
{
    int left = 0;
    int right = (int)strlen(text) - 1;

    while (left < right)
    {
        if (text[left] != text[right])
            return 0;
        left++;
        right--;
    }
    return 1;
}

int main(void)
{
    char word[80];

    printf("Enter a word: ");
    scanf("%79s", word);
    printf("%s\n", isPalindrome(word) ? "Palindrome" : "Not palindrome");
    return 0;
}
