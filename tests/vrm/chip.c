/* bc250_vrm.c against a made-up Super I/O chip and a made-up regulator. */
#include "kernel.h"
#include "bc250_vrm.c"

unsigned long jiffies = 1000;
char said[4096];

/* the chip */
static u16 chip = 0xd592; static int ec_base_port = 0xa20, board = 1;
static int sio_index, sio_unlocked, sio_writes; static u8 ldn;
static int page = 0xff, index_; static u8 mem[256];
static int busy_for, busy_left, dead, foreign_busy, transfers, hangs_after = -1;
/* the regulator */
static u8 vpage; static int order_other, no_vrm; static u16 iout[2] = { 123, (u16)-7 };

static u16 regulator(u8 cmd)
{
	switch (cmd) {
	case 0x98: return 0x33;
	case 0x88: return 1213;
	case 0x8b: return vpage ? 981 : 1042;
	case 0x8c: return iout[vpage];
	case 0x8d: return 0xf800 | (vpage ? 51 : 44);	/* the upper bits are not temperature */
	case 0x46: return vpage ? 2000 : 1000;
	case 0x51: return 115;
	case 0x4f: return 125;
	}
	order_other++;
	return 0;
}
static void start(void)
{
	transfers++;
	if (hangs_after >= 0 && transfers > hangs_after) { mem[0x60] = 0x40; busy_left = -1; return; }
	if (mem[0x65] != 0x60 << 1 || no_vrm) { mem[0x60] = 0x20; return; }
	if (mem[0x61] != 0 || mem[0x62] != 3) { order_other += 100; return; }
	switch (mem[0x63]) {
	case 0x02:
		if (mem[0x66] != 0) { order_other++; break; }		/* only the page may be written */
		vpage = mem[0x70]; break;
	case 0x82: mem[0xb0] = regulator(mem[0x66]); break;
	case 0x83: { u16 w = regulator(mem[0x66]); mem[0xb0] = w; mem[0xb1] = w >> 8; break; }
	default: order_other++;
	}
	mem[0x60] = 0x80; busy_left = busy_for;
}
void outb(u8 v, int port)
{
	if (port == 0x2e) { if (v == 0x87) sio_unlocked++; else if (v == 0xaa) sio_unlocked = 0; else sio_index = v; return; }
	if (port == 0x2f) { if (sio_index == 7) ldn = v; else sio_writes++; return; }
	if (port == ec_base_port) { page = v; return; }
	if (port == ec_base_port + 1) { index_ = v; return; }
	if (port == ec_base_port + 2 && page == 4) {
		if (index_ == 0x60) { if (v == 0xc0) start(); else if (v == 8 && !dead) { mem[0x60] = 0; busy_left = 0; } }
		else mem[index_] = v;
		return;
	}
	printf("WRONG PORT %x\n", port); exit(3);
}
u8 inb(int port)
{
	if (port == 0x2f) {
		if (sio_index == 0x20) return chip >> 8;
		if (sio_index == 0x21) return chip;
		if (sio_index == 0x30) return ldn == 0x0b;
		if (sio_index == 0x60) return ec_base_port >> 8;
		if (sio_index == 0x61) return ec_base_port | 5;
		return 0;
	}
	if (index_ == 0x60) {
		if (foreign_busy) { foreign_busy--; return 0x40; }
		if (busy_left) { if (busy_left > 0) busy_left--; return 0x40; }
	}
	return mem[index_];
}
void usleep_range(long a, long b) { }

/* the kernel */
static struct platform_driver *drv; static struct platform_device dev_; static struct device hw; static int probed = -1;
static const struct hwmon_chip_info *info;
int platform_driver_register(struct platform_driver *d) { drv = d; return 0; }
void platform_driver_unregister(struct platform_driver *d) { drv = NULL; }
struct platform_device *platform_device_register_simple(const char *n, int id, struct resource *r, int k)
{ memset(&dev_, 0, sizeof dev_); probed = drv->probe(&dev_); return &dev_; }
void platform_device_unregister(struct platform_device *p) { if (p->dev.action) p->dev.action(p->dev.arg); }
int devm_add_action_or_reset(struct device *d, void (*f)(void *), void *a) { d->action = f; d->arg = a; return 0; }
int dmi_check_system(const struct dmi_system_id *t) { return board; }
struct device *devm_hwmon_device_register_with_info(struct device *d, const char *n, void *v, const struct hwmon_chip_info *c, void *x)
{ hw.drvdata = v; info = c; return &hw; }

static long get(int type, u32 attr, int ch) { long v = -1; int r = info->ops->read(&hw, type, attr, ch, &v); return r ? r : v; }
static int bad;
#define IS(what, want) do { long g_ = (what); if (g_ != (want)) { bad++; printf("line %d: %s = %ld, not %ld\n", __LINE__, #what, g_, (long)(want)); } } while (0)
static void fresh(void)
{
	if (drv) made_up_exit();
	chip = 0xd592; ec_base_port = 0xa20; board = 1; busy_for = 2; dead = 0; foreign_busy = 0; busy_left = 0; hangs_after = -1;
	no_vrm = 0; transfers = 0; vpage = 0; probed = -1; memset(mem, 0, sizeof mem); mem[0x61] = 9; mem[0x62] = 1;
	iout[0] = 123; iout[1] = (u16)-7; said[0] = 0; jiffies += 1000;
}

int main(void)
{
	fresh(); IS(made_up_init(), 0); IS(probed, 0);
	IS(get(hwmon_in, hwmon_in_input, 0), 12130); IS(get(hwmon_in, hwmon_in_input, 1), 1042); IS(get(hwmon_in, hwmon_in_input, 2), 981);
	IS(get(hwmon_curr, hwmon_curr_input, 0), 12300); IS(get(hwmon_curr, hwmon_curr_input, 1), 0);
	IS(get(hwmon_temp, hwmon_temp_input, 0), 44000); IS(get(hwmon_temp, hwmon_temp_input, 1), 51000);
	IS(get(hwmon_power, hwmon_power_input, 0), 12816600);
	IS(get(hwmon_curr, hwmon_curr_crit, 1), 200000); IS(get(hwmon_temp, hwmon_temp_max, 0), 115000); IS(get(hwmon_temp, hwmon_temp_crit, 1), 125000);
	IS(vpage, 0); IS(order_other, 0); IS(sio_writes, 0); IS(sio_unlocked, 0);

	int n = transfers;				/* one trip for everybody, once per second */
	get(hwmon_in, hwmon_in_input, 0); get(hwmon_temp, hwmon_temp_input, 1); IS(transfers, n);
	jiffies += HZ; iout[1] = 900; IS(get(hwmon_curr, hwmon_curr_input, 1), 90000); IS(transfers > n, 1);

	foreign_busy = 20; jiffies += HZ; IS(get(hwmon_in, hwmon_in_input, 0), 12130);	/* it waits for the firmware */
	mem[0x62] = 7; jiffies += HZ; IS(get(hwmon_in, hwmon_in_input, 0), 12130);	/* the settings were lost in a sleep */
	IS(order_other, 0);

	iout[0] = 3000; jiffies += HZ; IS(get(hwmon_curr, hwmon_curr_input, 0), -ENODATA);	/* 300 A is not a reading */
	IS(get(hwmon_power, hwmon_power_input, 0), -ENODATA); IS(get(hwmon_curr, hwmon_curr_input, 1), 90000);	/* the others are */
	IS(get(hwmon_in, hwmon_in_input, 0), 12130); IS(vpage, 0);
	iout[0] = 10; jiffies += HZ; IS(get(hwmon_curr, hwmon_curr_input, 0), 1000);

	foreign_busy = 220; jiffies += HZ;						/* the firmware keeps the master for a while */
	for (int i = 0; i < 9; i++) IS(get(hwmon_temp, hwmon_temp_input, 0), -EBUSY);	/* nine sensors, one failure */
	foreign_busy = 0; jiffies += HZ; IS(get(hwmon_temp, hwmon_temp_input, 0), 44000);

	hangs_after = transfers; dead = 1; jiffies += HZ;				/* the chip stops answering */
	for (int i = 0; i < 9; i++) { IS(get(hwmon_temp, hwmon_temp_input, 0) < 0, 1); jiffies += HZ; }
	IS(strstr(said, "stopped answering") != NULL, 1); IS(get(hwmon_temp, hwmon_temp_max, 0), 115000);
	/* it comes back: seen within the minute, and only one question per minute until then */
	hangs_after = -1; dead = 0; busy_left = 0; mem[0x60] = 0; n = transfers;
	get(hwmon_temp, hwmon_temp_input, 0); IS(transfers, n);
	jiffies += 60 * HZ; IS(get(hwmon_temp, hwmon_temp_input, 0), 44000); IS(strstr(said, "answers again") != NULL, 1);
	jiffies += HZ; n = transfers; get(hwmon_temp, hwmon_temp_input, 0); IS(transfers > n, 1);

	fresh(); made_up_init(); IS(probed, 0); IS(mem[0x62], 3); made_up_exit(); IS(mem[0x61], 9); IS(mem[0x62], 1); drv = NULL;	/* as the firmware left it */
	fresh(); board = 0; IS(made_up_init(), -ENODEV);
	fresh(); chip = 0xd123; IS(made_up_init(), -ENODEV);
	fresh(); no_vrm = 1; made_up_init(); IS(probed, -ENODEV);
	fresh(); foreign_busy = 1000; made_up_init(); IS(probed, -EBUSY);
	fresh(); ec_base_port = 0xf20; made_up_init(); IS(probed, 0);
	IS(order_other, 0);
	puts(bad ? "BAD" : "GOOD");
	return !!bad;
}
