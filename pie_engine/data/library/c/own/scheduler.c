#include <stdint.h>
#include <stdio.h>

typedef struct {
    const char *name;
    uint32_t period, last;
} task_t;

int main(void)
{
    uint32_t start = UINT32_MAX - 250; /* the counter wraps during the run */
    task_t tasks[] = {{"blink", 200, start}, {"sensor", 300, start}};

    for (uint32_t t = 0; t <= 600; t++) {
        uint32_t now = start + t;
        for (int i = 0; i < 2; i++)
            if ((uint32_t)(now - tasks[i].last) >= tasks[i].period) {
                tasks[i].last = now;
                printf("%3u ms %s\n", (unsigned)t, tasks[i].name);
            }
    }
    return 0;
}
