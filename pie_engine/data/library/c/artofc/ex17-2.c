#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    int rows, cols, r, c;
    int *matrix;

    printf("Rows and columns: ");
    scanf("%d%d", &rows, &cols);
    if (rows <= 0 || cols <= 0)
        return 1;

    matrix = malloc((size_t)rows * (size_t)cols * sizeof *matrix);
    if (matrix == NULL)
        return 1;

    for (r = 0; r < rows; r++)
        for (c = 0; c < cols; c++)

            matrix[r * cols + c] = (r + 1) * (c + 1);

    for (r = 0; r < rows; r++)
    {
        for (c = 0; c < cols; c++)
            printf("%3d", matrix[r * cols + c]);
        printf("\n");
    }

    free(matrix);
    return 0;
}
