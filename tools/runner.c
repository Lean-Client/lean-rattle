// Single-request-at-a-time native runner for the offline benchmark container.
// Input preparation and output checking are deliberately outside child time.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static unsigned char data[16 + 4096*80];

static uint64_t micros(struct timeval t) {
    return (uint64_t)t.tv_sec * 1000000 + t.tv_usec;
}
static uint64_t now(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) exit(10);
    return (uint64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}
static int scratch(void) {
    char path[] = "/tmp/trial-XXXXXX";
    int fd = mkstemp(path);
    if (fd < 0 || unlink(path) < 0) exit(11);
    return fd;
}

int main(void) {
    uint32_t request[2];
    const char *paths[] = {"/run/lean-native", "/run/rattle-native", "/run/lean-wide"};
    while (fread(request, sizeof(request), 1, stdin) == 1) {
        size_t n = request[1];
        if (request[0] >= sizeof(paths)/sizeof(*paths) || n > sizeof(data) || fread(data, 1, n, stdin) != n) return 12;
        int src = scratch(), dst = scratch();
        if (write(src, data, n) != (ssize_t)n || lseek(src, 0, SEEK_SET) < 0) return 13;
        uint64_t before = now();
        pid_t pid = fork();
        if (pid < 0) return 14;
        if (!pid) {
            alarm(45);
            if (dup2(src, STDIN_FILENO) < 0 || dup2(dst, STDOUT_FILENO) < 0) _exit(15);
            close(src);
            close(dst);
            const char *path = paths[request[0]];
            execl(path, path, (char *)NULL);
            _exit(16);
        }
        struct rusage r;
        int status;
        if (wait4(pid, &status, 0, &r) != pid) return 17;
        uint64_t elapsed = now() - before;
        if (!WIFEXITED(status) || WEXITSTATUS(status)) {
            fprintf(stderr, "trial failed (wait status %d)\n", status);
            return 18;
        }
        off_t size = lseek(dst, 0, SEEK_END);
        if (size < 0 || (size_t)size > sizeof(data) || pread(dst, data, size, 0) != size) return 19;
        close(src);
        close(dst);
        uint64_t stats[] = {(uint64_t)size, micros(r.ru_utime)+micros(r.ru_stime), elapsed, (uint64_t)r.ru_maxrss};
        if (fwrite(stats, sizeof(stats), 1, stdout) != 1 ||
            fwrite(data, 1, size, stdout) != (size_t)size || fflush(stdout)) return 20;
    }
    return 0;
}
