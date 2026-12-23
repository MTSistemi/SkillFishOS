// Checks the BC-250 VM patches 0133-0140 on real hardware, without a game.
//   gcc -O2 -Wall -o bc250-vm-ops-test bc250-vm-ops-test.c -I/usr/include/libdrm -ldrm_amdgpu -ldrm -lpthread
// A job on the gfx ring writes to an address, waits on a flag, writes again.
// While it waits, the page tables under that address change. A watchdog thread
// always releases the flag, so a kernel that blocks can never hang the ring.
#include <amdgpu.h>
#include <amdgpu_drm.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <xf86drm.h>

#define EXPLICIT_SYNC (1u << 10)
#define OP_FLUSH 0xbc25
#define OP_ALIGN 0xbc26
#define PROBE (1u << 2)
#define MB (1ull << 20)
#define RWX (AMDGPU_VM_PAGE_READABLE | AMDGPU_VM_PAGE_WRITEABLE | AMDGPU_VM_PAGE_EXECUTABLE)
#define PKT3(op, n) ((3u << 30) | (((n) & 0x3fff) << 16) | ((op) << 8))

static int fd, bad;
static amdgpu_device_handle dev;
static amdgpu_context_handle ctx;

static void check(int ok, const char *what, long v)
{
	printf("%s  %s (%ld)\n", ok ? "PASS" : "FAIL", what, v);
	bad += !ok;
}
static void need(int r, const char *what)
{
	if (r) { printf("ERROR %s: %s\n", what, strerror(abs(r))); exit(2); }
}
static double now(void)
{
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}
static long param(const char *n)
{
	char p[128], b[64] = "";
	snprintf(p, sizeof p, "/sys/module/amdgpu/parameters/%s", n);
	int f = open(p, O_RDONLY);
	if (f < 0) return -1;
	if (read(f, b, sizeof b - 1) < 0) b[0] = 0;
	close(f);
	return b[0] == 'Y' ? 1 : b[0] == 'N' ? 0 : atol(b);
}
static int vm_op(uint32_t op, uint32_t flags, uint64_t *out)
{
	union drm_amdgpu_vm a = { .in = { .op = op, .flags = flags } };
	int r = drmCommandWriteRead(fd, DRM_AMDGPU_VM, &a, sizeof a);
	if (out) *out = a.out.flags;
	return r;
}

struct buf { amdgpu_bo_handle bo; uint64_t size; volatile uint32_t *cpu; };
static struct buf mk(uint64_t size)
{
	struct buf b = { .size = size };
	struct amdgpu_bo_alloc_request q = { .alloc_size = size, .phys_alignment = 2 * MB,
		.preferred_heap = AMDGPU_GEM_DOMAIN_GTT, .flags = AMDGPU_GEM_CREATE_VM_ALWAYS_VALID };
	need(amdgpu_bo_alloc(dev, &q, &b.bo), "alloc");
	void *p;
	need(amdgpu_bo_cpu_map(b.bo, &p), "cpu map");
	memset(p, 0, size);
	b.cpu = p;
	return b;
}
static void rm(struct buf b) { amdgpu_bo_cpu_unmap(b.bo); amdgpu_bo_free(b.bo); }
static int va(struct buf *b, uint64_t off, uint64_t size, uint64_t at, uint64_t flags, int op)
{
	return amdgpu_bo_va_op_raw(dev, b ? b->bo : NULL, off, size, at, flags, op);
}

static struct buf ib, flag;
static uint64_t ib_va, flag_va;
static uint32_t n;
static void e(uint32_t v) { ib.cpu[n++] = v; }
static void write_dw(uint64_t at, uint32_t v)
{
	e(PKT3(0x37, 3)); e((5 << 8) | (1 << 20)); e(at); e(at >> 32); e(v);	// WRITE_DATA, memory, confirm
}
static void wait_flag(uint32_t v)
{
	e(PKT3(0x3c, 5)); e(3 | (1 << 4)); e(flag_va); e(flag_va >> 32); e(v); e(~0u); e(4); // WAIT_REG_MEM ==
}
static uint64_t submit(void)
{
	while (n & 7) e(0xffff1000);
	struct drm_amdgpu_cs_chunk_ib ci = { .va_start = ib_va, .ib_bytes = n * 4, .ip_type = AMDGPU_HW_IP_GFX };
	struct drm_amdgpu_cs_chunk c = { AMDGPU_CHUNK_ID_IB, sizeof ci / 4, (uintptr_t)&ci };
	uint64_t seq;
	need(amdgpu_cs_submit_raw2(dev, ctx, 0, 1, &c, &seq), "submit");
	return seq;
}
static int finish(uint64_t seq)
{
	struct amdgpu_cs_fence f = { .context = ctx, .ip_type = AMDGPU_HW_IP_GFX, .fence = seq };
	uint32_t done = 0;
	int r = amdgpu_cs_query_fence_status(&f, 5000000000ull, 0, &done);
	return !r && done;
}
static atomic_int armed, fired;
static void *watchdog(void *x)
{
	for (int i = 0; i < 200 && atomic_load(&armed); i++) usleep(10000);
	if (atomic_load(&armed)) { atomic_store(&fired, 1); flag.cpu[0] = 1; }
	return x;
}

// mode 0: the whole 2 MiB moves to another buffer. mode 1/2: only the tail/head
// goes away and the job writes to the part that stays (a split huge page).
static int live(int mode, int quiet)
{
	uint64_t at;
	amdgpu_va_handle h;
	need(amdgpu_va_range_alloc(dev, amdgpu_gpu_va_range_general, 2 * MB, 2 * MB, 0, &at, &h, 0), "va");
	struct buf a = mk(2 * MB), b = mk(2 * MB);
	need(va(&a, 0, 2 * MB, at, RWX, AMDGPU_VA_OP_MAP), "map a");
	uint32_t off = mode == 2 ? MB + 4096 : 4096;
	n = 0; flag.cpu[0] = 0; flag.cpu[1] = 0;
	write_dw(at + off, 0x11111111);
	write_dw(flag_va + 4, 1);
	wait_flag(1);
	write_dw(at + off + 4, 0x22222222);
	uint64_t seq = submit();
	atomic_store(&fired, 0); atomic_store(&armed, 1);
	pthread_t t;
	pthread_create(&t, NULL, watchdog, NULL);
	while (!flag.cpu[1] && !atomic_load(&fired)) usleep(50);
	if (atomic_load(&fired))
		printf("      the job never said it had started: nothing was tested\n");
	double t0 = now();
	int r1 = mode == 0 ? va(&b, 0, 2 * MB, at, RWX | EXPLICIT_SYNC, AMDGPU_VA_OP_REPLACE)
	       : va(&b, 0, MB, mode == 1 ? at + MB : at, RWX | EXPLICIT_SYNC, AMDGPU_VA_OP_REPLACE);
	double t1 = now();
	uint64_t out = 0;
	int r2 = vm_op(OP_FLUSH, 20u << 16, &out);
	double t2 = now();
	int late = atomic_load(&fired);
	atomic_store(&armed, 0);
	flag.cpu[0] = 1;
	pthread_join(t, NULL);
	int done = finish(seq);
	uint32_t *want = (uint32_t *)(mode == 0 ? b.cpu : a.cpu), *other = (uint32_t *)(mode == 0 ? a.cpu : b.cpu);
	int ok = !r1 && !r2 && !late && done && a.cpu[off / 4] == 0x11111111 &&
		 want[off / 4 + 1] == 0x22222222 && other[off / 4 + 1] != 0x22222222;
	if (!quiet || !ok)
		printf("      mode %d: remap %d %.2f ms, flush %d %.2f ms vmids %llx, watchdog %d, done %d, a %x %x b %x\n",
		       mode, r1, t1 - t0, r2, t2 - t1, (unsigned long long)out, late, done,
		       a.cpu[off / 4], a.cpu[off / 4 + 1], b.cpu[off / 4 + 1]);
	va(NULL, 0, 2 * MB, at, 0, AMDGPU_VA_OP_CLEAR);
	rm(a); rm(b);
	amdgpu_va_range_free(h);
	return ok;
}

int main(int c, char **v)
{
	uint32_t maj, min;
	uint64_t out;
	int loops = c > 1 ? atoi(v[1]) : 200, r;
	fd = open("/dev/dri/renderD128", O_RDWR);
	need(amdgpu_device_initialize(fd, &maj, &min, &dev), "device");
	fd = amdgpu_device_get_fd(dev);
	need(amdgpu_cs_ctx_create(dev, &ctx), "context");

	check(param("bc250_prt_remainder") == 1, "marker bc250_prt_remainder", param("bc250_prt_remainder"));
	check(param("bc250_kfd_align_dword") == 1, "marker bc250_kfd_align_dword", param("bc250_kfd_align_dword"));
	check(param("bc250_va_defer_tlb_flush") == -1, "deferred TLB flush is not there, on purpose", param("bc250_va_defer_tlb_flush"));
	r = vm_op(OP_FLUSH, PROBE, &out);  check(!r, "flush op probe", r);
	r = vm_op(OP_ALIGN, PROBE, &out);  check(!r, "align op probe", r);
	r = vm_op(OP_FLUSH, 1u << 9, &out); check(r == -EINVAL, "flush op refuses unknown flags", r);
	r = vm_op(OP_ALIGN, 1, &out);      check(r == -EINVAL, "align op needs a reserved VMID", r);
	r = vm_op(1, 0, NULL);             check(!r, "reserve VMID", r);
	r = vm_op(OP_ALIGN, 1, &out);      check(!r && out > 0 && out < 16, "align op on the reserved VMID", out);
	r = vm_op(OP_ALIGN, 0, &out);      check(!r, "align op off", r);
	r = vm_op(OP_ALIGN, 1, &out);
	r = vm_op(2, 0, NULL);             check(!r, "unreserve VMID puts it back", r);
	if (bad) { printf("%d failed, live tests skipped\n", bad); return 1; }

	amdgpu_va_handle h1, h2, h3;
	ib = mk(2 * MB); flag = mk(2 * MB);
	need(amdgpu_va_range_alloc(dev, amdgpu_gpu_va_range_general, 2 * MB, 2 * MB, 0, &ib_va, &h1, 0), "va");
	need(amdgpu_va_range_alloc(dev, amdgpu_gpu_va_range_general, 2 * MB, 2 * MB, 0, &flag_va, &h2, 0), "va");
	// Uncached: a flag left in the GPU cache would reach the CPU only when the job ends.
	need(va(&ib, 0, 2 * MB, ib_va, RWX | AMDGPU_VM_MTYPE_UC, AMDGPU_VA_OP_MAP), "map ib");
	need(va(&flag, 0, 2 * MB, flag_va, RWX | AMDGPU_VM_MTYPE_UC, AMDGPU_VA_OP_MAP), "map flag");
	long huge = param("bc250_kept_huge"), kept = param("bc250_kept_rewrites");
	const char *name[] = { "running job sees a remap", "running job keeps the head of a split 2 MiB", "running job keeps the tail of a split 2 MiB" };
	for (int m = 0; m < 3; m++) {
		int ok = live(m, 0);
		for (int i = 1; ok && i < loops; i++) ok = live(m, 1);
		check(ok, name[m], loops);
		if (!ok) return 1;
	}
	huge = param("bc250_kept_huge") - huge; kept = param("bc250_kept_rewrites") - kept;
	check(huge > 0, "splits hit a huge page", huge);
	check(kept == huge, "every one was written again", kept);

	// 0136: thousands of small adjacent mappings freed by one call
	uint64_t at; struct buf s = mk(2 * MB); int N = 20000;
	need(amdgpu_va_range_alloc(dev, amdgpu_gpu_va_range_general, N * 4096ull, 2 * MB, 0, &at, &h3, 0), "va");
	for (int i = 0; i < N; i++)
		need(va(&s, (i % 512) * 4096ull, 4096, at + i * 4096ull, RWX | AMDGPU_VM_DELAY_UPDATE, AMDGPU_VA_OP_MAP), "small map");
	n = 0; write_dw(at + 8, 0x33333333); r = finish(submit());
	check(r && s.cpu[2] == 0x33333333, "small mappings work", s.cpu[2]);
	double t0 = now();
	r = va(NULL, 0, N * 4096ull, at, 0, AMDGPU_VA_OP_CLEAR);
	double t1 = now();
	check(!r && t1 - t0 < 1000, "clear 20000 small mappings, ms", (long)(t1 - t0));
	n = 0; write_dw(flag_va + 8, 0x44444444); r = finish(submit());
	check(r && flag.cpu[2] == 0x44444444, "the ring still works", r);
	printf("%d failed\n", bad);
	return !!bad;
}
