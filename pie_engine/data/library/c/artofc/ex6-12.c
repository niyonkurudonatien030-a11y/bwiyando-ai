#include <stdio.h>
#define MAX_SCORES 100

void draw_bar(int score, char symbol)
{
    int i;
    for (i = 0; i < score; ++i)
        putchar(symbol);
    putchar('\n');
}

int main(void)
{
    int scores[MAX_SCORES], count = 0, score, i;
    char symbol;

    printf("Enter scores (negative ends): ");
    while (count < MAX_SCORES && scanf("%d", &score) == 1 && score >= 0)
        scores[count++] = score;

    printf("What symbol would you like to use? ");
    if (scanf(" %c", &symbol) != 1)
        return 1;

    for (i = 0; i < count; ++i)
    {
        printf("score = %d\n", scores[i]);
        draw_bar(scores[i], symbol);
    }
    return 0;
}
