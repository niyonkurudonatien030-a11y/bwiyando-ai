#include <stdio.h>

int main(void)
{
    float number1, number2, result;
    char operand;

    printf("Enter an expression (without spaces!): ");
    if (scanf("%f%c%f%*c", &number1, &operand, &number2) != 3)
    {
        printf("Invalid expression.\n");
        return 1;
    }

    switch (operand)
    {
    case '+':
        result = number1 + number2;
        break;
    case '-':
        result = number1 - number2;
        break;
    case '*':
        result = number1 * number2;
        break;
    case '/':
        if (number2 == 0.0f)
        {
            printf("Division by zero is not possible.\n");
            return 1;
        }
        result = number1 / number2;
        break;
    default:
        printf("Unknown operator '%c'.\n", operand);
        return 1;
    }

    printf("%g %c %g = %.2f\n", number1, operand, number2, result);
    return 0;
}
