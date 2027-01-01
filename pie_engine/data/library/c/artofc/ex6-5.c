#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int main(void)
{
    int secret;
    int guess;
    int attempts = 0;

    srand((unsigned int)time(NULL));
    secret = rand() % 100 + 1;

    do
    {
        printf("Guess a number (1-100): ");
        scanf("%d", &guess);
        attempts++;

        if (guess < secret)
            printf("Too low\n");
        else if (guess > secret)
            printf("Too high\n");
    } while (guess != secret);

    printf("Correct! Attempts: %d\n", attempts);
    return 0;
}
