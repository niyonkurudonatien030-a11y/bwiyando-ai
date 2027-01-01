#include <stdio.h>

#include <string.h>

#define ROWS 3
#define COLS 4
#define NAME_LEN 11

void initialize(char room[ROWS][COLS][NAME_LEN])
{
    int r, c;
    for (r = 0; r < ROWS; ++r)
        for (c = 0; c < COLS; ++c)
            room[r][c][0] = '\0';
}

void print_room(char room[ROWS][COLS][NAME_LEN])
{
    int r, c;
    for (r = 0; r < ROWS; ++r)
    {
        for (c = 0; c < COLS; ++c)
            printf("%-11s", room[r][c][0] ? room[r][c] : ".");
        putchar('\n');
    }
}

int main(void)
{
    char room[ROWS][COLS][NAME_LEN], name[NAME_LEN];
    int row, seat;

    initialize(room);
    puts("Welcome. The theater has 3 rows of 4 seats each.");
    print_room(room);

    for (;;)
    {
        printf("Enter name row seat (0 0 0 ends): ");
        if (scanf("%10s%d%d", name, &row, &seat) != 3)
            break;
        if (row == 0 && seat == 0)
            break;
        if (row < 1 || row > ROWS || seat < 1 || seat > COLS)
        {
            puts("Invalid seat.");
        }
        else if (room[row - 1][seat - 1][0] != '\0')
        {
            puts("occupied");
        }
        else
        {
            strcpy(room[row - 1][seat - 1], name);
        }
        puts("Current reservations:");
        print_room(room);
    }
    return 0;
}
