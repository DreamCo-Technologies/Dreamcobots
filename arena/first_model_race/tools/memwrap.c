/* memwrap: run a contender and report its own peak memory.
 *
 * The judge is a Python program. A child forked straight from it can report
 * the judge's memory as its own peak on Linux, because ru_maxrss counts the
 * memory the child had before it started the contender. This wrapper is tiny,
 * so its children start near zero, and it reports the same unit (kilobytes)
 * on Linux and macOS.
 *
 * Usage: memwrap REPORT_FILE PROGRAM [ARGS...]
 * Exit code: the contender's exit code, or 128 + signal number.
 * REPORT_FILE gets one line: "<peak_kb> <cpu_ms>".
 */
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: memwrap REPORT_FILE PROGRAM [ARGS...]\n");
        return 2;
    }
    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        return 2;
    }
    if (pid == 0) {
        execvp(argv[2], argv + 2);
        perror("exec");
        _exit(127);
    }
    int status = 0;
    struct rusage usage;
    if (wait4(pid, &status, 0, &usage) < 0) {
        perror("wait4");
        return 2;
    }
#ifdef __APPLE__
    long peak_kb = usage.ru_maxrss / 1024; /* bytes on macOS */
#else
    long peak_kb = usage.ru_maxrss; /* kilobytes on Linux */
#endif
    long cpu_ms = (usage.ru_utime.tv_sec + usage.ru_stime.tv_sec) * 1000L +
                  (usage.ru_utime.tv_usec + usage.ru_stime.tv_usec) / 1000L;
    FILE *f = fopen(argv[1], "w");
    if (f == NULL) {
        perror("report");
        return 2;
    }
    fprintf(f, "%ld %ld\n", peak_kb, cpu_ms);
    fclose(f);
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
    return 2;
}
