#include <stdio.h>

int main(void) {
    FILE *f = fopen("notes.txt", "w");
    if (!f) { perror("notes.txt"); return 1; }
    fprintf(f, "saved line\n");
    fclose(f);

    char line[64];
    f = fopen("notes.txt", "r");
    if (!f) { perror("notes.txt"); return 1; }
    while (fgets(line, sizeof line, f))
        fputs(line, stdout);
    fclose(f);
    return 0;
}
