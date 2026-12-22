/* Streaming search for a needle in a file, 64KiB chunks.
 * Handles needles that straddle chunk boundaries by carrying over
 * the last (needle_len - 1) bytes of each chunk.
 *
 * Usage: ./indexof [--mem] [file]
 *   --mem: load the first 256MiB into memory and time the search alone
 *          (isolates the search cost from I/O and process startup).
 */
#define _GNU_SOURCE /* memmem */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static size_t CHUNK = 65536;
#define MEM_BYTES (256L * 1024 * 1024)
#define MEM_RUNS 10

static const char *NEEDLE = "--boundary--";
static size_t NEEDLE_LEN;

static const char *find_first(const char *data, size_t size)
{
#ifdef NAIVE_SEARCH
    /* Match Rust windows().position(): check each complete window in order. */
    if (size < NEEDLE_LEN)
        return NULL;
    for (size_t i = 0; i <= size - NEEDLE_LEN; i++)
        if (memcmp(data + i, NEEDLE, NEEDLE_LEN) == 0)
            return data + i;
    return NULL;
#else
    return memmem(data, size, NEEDLE, NEEDLE_LEN);
#endif
}

static double now_sec(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec / 1e9;
}

static int mem_bench(FILE *file)
{
    char *data = malloc(MEM_BYTES);
    if (data == NULL)
    {
        fprintf(stderr, "out of memory\n");
        return 1;
    }
    size_t size = fread(data, 1, MEM_BYTES, file);

    const char *p = NULL;
    double elapsed = 0;
    for (int i = 0; i < MEM_RUNS; i++)
    {
        double start = now_sec();
        __asm__ volatile("" ::: "memory");
        p = find_first(data, size);
        __asm__ volatile("" : : "r"(p));
        double seconds = now_sec() - start;
        elapsed += seconds;
        printf("sample_ns=%.0f index=%ld\n", seconds * 1e9, p ? (long)(p - data) : -1L);
    }
    double avg = elapsed / MEM_RUNS;

    long index = p ? (long)(p - data) : -1;
    double gibs = size / avg / (1024.0 * 1024.0 * 1024.0);
    printf("mem-search bytes=%zu runs=%d avg_ms=%.2f throughput_gib_s=%.2f index=%ld\n",
           size, MEM_RUNS, avg * 1000, gibs, index);
    free(data);
    return 0;
}

static int stream_bench(FILE *file)
{
    char *buf = malloc(NEEDLE_LEN - 1 + CHUNK);
    if (!buf) return 1;
    size_t tail = 0;         /* carried-over bytes at the start of buf */
    long long offset = 0;    /* global index of buf[0] */
    long long chunks = 0;
    size_t n;
    while ((n = fread(buf + tail, 1, CHUNK, file)) > 0)
    {
        chunks++;
        size_t total = tail + n;
        const char *p = find_first(buf, total);
        if (p != NULL)
        {
            printf("Number of chunks: %lld\n", chunks);
            printf("Found index at: %lld\n", offset + (p - buf));
            break;
        }
        size_t keep = total < NEEDLE_LEN - 1 ? total : NEEDLE_LEN - 1;
        memmove(buf, buf + total - keep, keep);
        offset += total - keep;
        tail = keep;
    }
    free(buf);
    return ferror(file) ? 1 : 0;
}

int main(int argc, char **argv)
{
    const char *pattern = getenv("BENCH_NEEDLE");
    const char *chunk = getenv("BENCH_CHUNK");
    if (pattern) NEEDLE = pattern;
    NEEDLE_LEN = strlen(NEEDLE);
    if (chunk) {
        char *end;
        CHUNK = strtoul(chunk, &end, 10);
        if (*end) return 1;
    }
    if (!NEEDLE_LEN || !CHUNK || CHUNK > 16777216) return 1;
    int mem_mode = 0;
    const char *path = "../sample_file/file.bin";
    for (int i = 1; i < argc; i++)
    {
        if (strcmp(argv[i], "--mem") == 0)
            mem_mode = 1;
        else
            path = argv[i];
    }

    FILE *file = fopen(path, "rb");
    if (file == NULL)
    {
        fprintf(stderr, "cannot read file %s\n", path);
        return 1;
    }
    int rc = mem_mode ? mem_bench(file) : stream_bench(file);
    fclose(file);
    return rc;
}
