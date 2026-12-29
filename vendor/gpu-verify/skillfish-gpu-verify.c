/* skillfish-gpu-verify — do the 40 CUs of this BC-250 compute RIGHT?
 *
 *   skillfish-gpu-verify compute <seconds> [work-items] [inner-rounds]
 *   skillfish-gpu-verify memory <MB> [passes]
 *
 * WHY AN ORDINARY BENCHMARK IS NOT ENOUGH. clpeak, a game, a benchmark: they
 * measure SPEED. A faulty CU is not slow, it is WRONG: it returns a number that
 * is not the one it should. An ordinary benchmark does not see it: the frames
 * come out, perhaps with a crooked pixel now and then, and the game gets the
 * blame. Here the result is checked, and one bit out of place is a failure.
 *
 * HOW THE RIGHT RESULT IS KNOWN. Two ways, different on purpose:
 *
 *   1. The INTEGER chain is compared with the same chain computed by the CPU.
 *      Integers give the very same result on any machine, so the comparison is
 *      fair bit by bit: if the GPU disagrees with the CPU, the GPU is wrong.
 *
 *   2. The FLOATING POINT chain is compared with the FIRST pass of the GPU
 *      itself, not with the CPU.
 *      ⚠️ That is a choice, not laziness: in floating point a CPU and a GPU give
 *      slightly different results quite legitimately (the GPU fuses multiply and
 *      add into one instruction and rounds once instead of twice). Comparing them
 *      would give differences that are not faults all the time, and with enough
 *      false alarms nobody looks at alarms any more. With the GPU compared with
 *      itself every difference is a real fault: same silicon, same sum, two
 *      results.
 *
 * WHAT IT SEES AND WHAT IT DOES NOT. It sees the error that changes the result: a
 * marginal CU that goes wrong with heat or low voltage, memory that drops a bit.
 * It does NOT see a CU that is off or lazy: that shows in the GFLOPS, and is
 * another matter.
 *
 * EXIT CODE: 0 all right, 1 wrong results, 2 the check could not be carried out.
 *
 * Built with: gcc -O2 -fopenmp -o skillfish-gpu-verify skillfish-gpu-verify.c -lOpenCL
 */
#define CL_TARGET_OPENCL_VERSION 300
#include <CL/cl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <dirent.h>

/* The same chain as the kernel, in C. It must stay IDENTICAL to the one inside
 * KERNEL: change one and the other has to follow, or the comparison means nothing. */
static unsigned int integer_chain(unsigned int gid, unsigned int iters, unsigned int seed)
{
    unsigned int x = gid * 2654435761u ^ seed;
    for (unsigned int i = 0; i < iters; i++) {
        x = x * 1664525u + 1013904223u;
        x ^= (x >> 15);
        x = (x << 7) | (x >> 25);
        x += 0x9E3779B9u;
    }
    return x;
}

static const char *KERNEL =
"__kernel void chain(__global uint *oi, __global float *of,\n"
"                     const uint iters, const uint seed)\n"
"{\n"
"    uint gid = get_global_id(0);\n"
"    uint x = gid * 2654435761u ^ seed;\n"
"    float f = 1.0f + (float)(gid & 1023) * 0.000977f;\n"
"    float g = 2.0f;\n"
"    for (uint i = 0; i < iters; i++) {\n"
"        x = x * 1664525u + 1013904223u;\n"
"        x ^= (x >> 15);\n"
"        x = (x << 7) | (x >> 25);\n"
"        x += 0x9E3779B9u;\n"
"        f = f * 1.0000003f + 0.0000001f;\n"
"        g = fma(g, 0.9999997f, 0.0000002f);\n"
"        f = f + g * 1e-7f;\n"
"    }\n"
"    oi[gid] = x;\n"
"    of[gid] = f + g;\n"
"}\n"
"\n"
"__kernel void fill(__global uint *b, const uint seed)\n"
"{\n"
"    uint i = get_global_id(0);\n"
"    uint x = i ^ seed;\n"
"    x = x * 2654435761u;\n"
"    x ^= x >> 16;\n"
"    b[i] = x;\n"
"}\n";

static unsigned int memory_pattern(unsigned int i, unsigned int seed)
{
    unsigned int x = i ^ seed;
    x = x * 2654435761u;
    x ^= x >> 16;
    return x;
}

static double now(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}

/* GPU temperature and watts, from the kernel: they say AT WHAT TEMPERATURE the
 * silicon went wrong, which is half of the answer. */
static int hwmon(const char *file)
{
    DIR *d = opendir("/sys/class/hwmon");
    struct dirent *e;
    char p[512], n[64];
    int v = 0;
    if (!d) return 0;
    while ((e = readdir(d))) {
        if (e->d_name[0] == '.') continue;
        snprintf(p, sizeof p, "/sys/class/hwmon/%s/name", e->d_name);
        FILE *f = fopen(p, "r");
        if (!f) continue;
        if (!fgets(n, sizeof n, f)) { fclose(f); continue; }
        fclose(f);
        if (strncmp(n, "amdgpu", 6)) continue;
        snprintf(p, sizeof p, "/sys/class/hwmon/%s/%s", e->d_name, file);
        f = fopen(p, "r");
        if (!f) continue;
        if (fscanf(f, "%d", &v) != 1) v = 0;
        fclose(f);
        break;
    }
    closedir(d);
    return v;
}
#define TEMPC (hwmon("temp1_input") / 1000)
#define WATT  (hwmon("power1_average") / 1000000)

/* The GPU voltage is not in hwmon: it is in the debug file of the driver, written
 * as "\t968 mV (VDDGFX)", with a tab in front of the figure.
 * ⚠️ It tells apart two explanations that look alike from outside: the governor
 * lowering the voltage as time goes by, and the silicon giving way as the heat
 * builds up. */
static int millivolt(void)
{
    FILE *f = fopen("/sys/kernel/debug/dri/0/amdgpu_pm_info", "r");
    char r[256];
    int v = 0;
    if (!f) return 0;
    while (fgets(r, sizeof r, f))
        if (strstr(r, "(VDDGFX)")) { v = atoi(r + strspn(r, " \t")); break; }
    fclose(f);
    return v;
}

#define CHECK(x, where) do { \
    cl_int _e = (x); \
    if (_e != CL_SUCCESS) { fprintf(stderr, "%s: OpenCL error %d\n", where, _e); return 2; } \
} while (0)

static cl_context ctx;
static cl_command_queue queue;
static cl_program prog;
static cl_device_id dev;

static int open_gpu(void)
{
    cl_platform_id platform;
    cl_uint n = 0;
    cl_int err;
    if (clGetPlatformIDs(1, &platform, &n) != CL_SUCCESS || n == 0) {
        fprintf(stderr, "no OpenCL platform. RUSTICL_ENABLE=radeonsi is needed\n");
        return 1;
    }
    if (clGetDeviceIDs(platform, CL_DEVICE_TYPE_GPU, 1, &dev, &n) != CL_SUCCESS || n == 0) {
        fprintf(stderr, "no OpenCL GPU. RUSTICL_ENABLE=radeonsi is needed\n");
        return 1;
    }
    char name[256] = "?";
    cl_uint cu = 0;
    clGetDeviceInfo(dev, CL_DEVICE_NAME, sizeof name, name, NULL);
    clGetDeviceInfo(dev, CL_DEVICE_MAX_COMPUTE_UNITS, sizeof cu, &cu, NULL);
    printf("GPU: %s\ncompute units seen by OpenCL: %u\n", name, cu);

    ctx = clCreateContext(NULL, 1, &dev, NULL, NULL, &err);
    if (!ctx) { fprintf(stderr, "context: error %d\n", err); return 1; }
    queue = clCreateCommandQueueWithProperties(ctx, dev, NULL, &err);
    if (!queue) { fprintf(stderr, "queue: error %d\n", err); return 1; }
    prog = clCreateProgramWithSource(ctx, 1, &KERNEL, NULL, &err);
    if (clBuildProgram(prog, 1, &dev, "-cl-std=CL1.2", NULL, NULL) != CL_SUCCESS) {
        char log[8192] = "";
        clGetProgramBuildInfo(prog, dev, CL_PROGRAM_BUILD_LOG, sizeof log, log, NULL);
        fprintf(stderr, "the kernel does not build:\n%s\n", log);
        return 1;
    }
    return 0;
}

static int compute_mode(int seconds, size_t N, unsigned int iters)
{
    cl_int err;
    unsigned int seed = 0x5F1547;

    printf("\nverified compute: %zu work-items, %u inner rounds, for %d seconds\n",
           N, iters, seconds);

    unsigned int *right = malloc(N * sizeof(unsigned int));
    unsigned int *gi  = malloc(N * sizeof(unsigned int));
    float        *gf  = malloc(N * sizeof(float));
    float        *ref = malloc(N * sizeof(float));
    if (!right || !gi || !gf || !ref) { fprintf(stderr, "host memory\n"); return 2; }

    printf("working out the right result on the CPU");
    fflush(stdout);
    double t0 = now();
    #pragma omp parallel for schedule(static)
    for (long long i = 0; i < (long long)N; i++)
        right[i] = integer_chain((unsigned int)i, iters, seed);
    printf(": %.1f s\n", now() - t0);

    cl_mem bi = clCreateBuffer(ctx, CL_MEM_WRITE_ONLY, N * sizeof(unsigned int), NULL, &err);
    cl_mem bf = clCreateBuffer(ctx, CL_MEM_WRITE_ONLY, N * sizeof(float), NULL, &err);
    if (!bi || !bf) { fprintf(stderr, "no room on the GPU for the results (error %d)\n", err); return 2; }
    cl_kernel k = clCreateKernel(prog, "chain", &err);
    CHECK(err, "kernel");
    CHECK(clSetKernelArg(k, 0, sizeof bi, &bi), "arg0");
    CHECK(clSetKernelArg(k, 1, sizeof bf, &bf), "arg1");
    CHECK(clSetKernelArg(k, 2, sizeof iters, &iters), "arg2");
    CHECK(clSetKernelArg(k, 3, sizeof seed, &seed), "arg3");

    long rounds = 0, bad_int = 0, bad_float = 0;
    int tmax = 0, wmax = 0, first_told = 0;
    double begin = now(), end = begin + seconds;

    while (now() < end) {
        CHECK(clEnqueueNDRangeKernel(queue, k, 1, NULL, &N, NULL, 0, NULL, NULL), "start");
        CHECK(clEnqueueReadBuffer(queue, bi, CL_TRUE, 0, N * sizeof(unsigned int), gi, 0, NULL, NULL), "reading int");
        CHECK(clEnqueueReadBuffer(queue, bf, CL_TRUE, 0, N * sizeof(float), gf, 0, NULL, NULL), "reading float");
        rounds++;

        long si = 0, sf = 0;
        for (size_t i = 0; i < N; i++) {
            if (gi[i] != right[i]) {
                si++;
                if (!first_told) {
                    printf("\n  ⚠️ FIRST ERROR, round %ld, work-item %zu: "
                           "the GPU says 0x%08x, the right sum is 0x%08x, at %d C\n",
                           rounds, i, gi[i], right[i], TEMPC);
                    first_told = 1;
                }
            }
        }
        if (rounds == 1) {
            memcpy(ref, gf, N * sizeof(float));   /* the first pass is the reference */
        } else {
            for (size_t i = 0; i < N; i++)
                if (memcmp(&gf[i], &ref[i], sizeof(float))) sf++;
        }
        bad_int += si;
        bad_float += sf;

        int t = TEMPC, w = WATT;
        if (t > tmax) tmax = t;
        if (w > wmax) wmax = w;
        printf("%6.0fs  round %-5ld  %4d mV  %2d C  %3d W  integer errors %ld  float errors %ld\n",
               now() - begin, rounds, millivolt(), t, w, bad_int, bad_float);
        fflush(stdout);
    }

    printf("\n\n=== outcome of the compute check ===\n");
    printf("  rounds completed       %ld  (%zu work-items each)\n", rounds, N);
    printf("  highest                %d C, %d W\n", tmax, wmax);
    printf("  wrong integer results  %ld\n", bad_int);
    printf("  wrong float results    %ld\n", bad_float);
    if (!rounds) {
        printf("  RESULT: nothing was checked, there was no time for one round.\n");
        return 2;
    }
    if (bad_int == 0 && bad_float == 0)
        printf("  RESULT: not one bit out of place in %.0f billion operations.\n",
               (double)rounds * N * iters * 7.0 / 1e9);
    else
        printf("  RESULT: THE SILICON IS NOT RELIABLE with these settings.\n");

    free(right); free(gi); free(gf); free(ref);
    clReleaseMemObject(bi); clReleaseMemObject(bf); clReleaseKernel(k);
    return (bad_int || bad_float) ? 1 : 0;
}

static int memory_mode(int mb, int passes)
{
    cl_int err;
    size_t N = (size_t)mb * 1024 * 1024 / sizeof(unsigned int);
    printf("\nvideo memory: %d MB, %d passes\n", mb, passes);

    unsigned int *host = malloc(N * sizeof(unsigned int));
    if (!host) { fprintf(stderr, "host memory\n"); return 2; }

    cl_mem b = clCreateBuffer(ctx, CL_MEM_READ_WRITE, N * sizeof(unsigned int), NULL, &err);
    if (!b) { fprintf(stderr, "cannot allocate %d MB on the GPU (error %d)\n", mb, err); return 2; }
    cl_kernel k = clCreateKernel(prog, "fill", &err);
    CHECK(err, "kernel");
    CHECK(clSetKernelArg(k, 0, sizeof b, &b), "arg0");

    long bad = 0;
    for (int p = 0; p < passes; p++) {
        unsigned int seed = 0xA5A5 + p * 7919;
        CHECK(clSetKernelArg(k, 1, sizeof seed, &seed), "arg1");
        CHECK(clEnqueueNDRangeKernel(queue, k, 1, NULL, &N, NULL, 0, NULL, NULL), "start");
        CHECK(clEnqueueReadBuffer(queue, b, CL_TRUE, 0, N * sizeof(unsigned int), host, 0, NULL, NULL), "reading");
        long s = 0;
        for (size_t i = 0; i < N; i++)
            if (host[i] != memory_pattern((unsigned int)i, seed)) {
                if (!s) printf("\n  ⚠️ pass %d, word %zu: read 0x%08x instead of 0x%08x\n",
                               p + 1, i, host[i], memory_pattern((unsigned int)i, seed));
                s++;
            }
        bad += s;
        printf("\rpass %d/%d  %2d C  %3d W  errors %ld   ", p + 1, passes, TEMPC, WATT, bad);
        fflush(stdout);
    }
    printf("\n\n=== outcome of the memory check ===\n");
    printf("  words checked      %.0f million\n", (double)N * passes / 1e6);
    printf("  errors             %ld\n", bad);
    printf("  RESULT: %s\n", bad ? "THE MEMORY IS NOT RELIABLE" : "not one bit lost.");
    free(host);
    clReleaseMemObject(b); clReleaseKernel(k);
    return bad ? 1 : 0;
}

int main(int argc, char **argv)
{
    if (argc < 3) {
        fprintf(stderr,
            "usage:\n"
            "  %s compute <seconds> [work-items] [inner-rounds]\n"
            "  %s memory <MB> [passes]\n", argv[0], argv[0]);
        return 2;
    }
    setvbuf(stdout, NULL, _IOLBF, 0);
    if (open_gpu()) return 2;

    /* The Italian names are those of the first version, still in people's notes. */
    if (!strcmp(argv[1], "compute") || !strcmp(argv[1], "calcolo")) {
        size_t N = argc > 3 ? (size_t)atol(argv[3]) : 4u * 1024 * 1024;
        unsigned int it = argc > 4 ? (unsigned int)atol(argv[4]) : 20000;
        return compute_mode(atoi(argv[2]), N, it);
    }
    if (!strcmp(argv[1], "memory") || !strcmp(argv[1], "memoria"))
        return memory_mode(atoi(argv[2]), argc > 3 ? atoi(argv[3]) : 10);

    fprintf(stderr, "unknown mode: %s\n", argv[1]);
    return 2;
}
