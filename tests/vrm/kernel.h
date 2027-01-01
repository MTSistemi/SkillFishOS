/* A made-up kernel, just large enough to run bc250_vrm.c against a made-up chip. */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef int16_t s16; typedef int32_t s32;
typedef unsigned short umode_t;
#define KBUILD_MODNAME "bc250_vrm"
#define THIS_MODULE NULL
#define __init
#define __exit
#define __initconst
#define HZ 100
#define ARRAY_SIZE(x) (sizeof(x) / sizeof(*(x)))
#define module_init(f) int made_up_init(void) { return f(); }
#define module_exit(f) void made_up_exit(void) { f(); }
#define MODULE_AUTHOR(x)
#define MODULE_DESCRIPTION(x)
#define MODULE_LICENSE(x)
#define MODULE_DEVICE_TABLE(a, b)
extern unsigned long jiffies;
#define time_before(a, b) ((long)((a) - (b)) < 0)
extern char said[4096];
#define pr_warn(...) (sprintf(said + strlen(said), __VA_ARGS__))
#define pr_info pr_warn
struct mutex { int held; };
#define mutex_init(m) ((m)->held = 0)
#define mutex_lock(m) do { if ((m)->held++) { puts("DEADLOCK"); exit(2); } } while (0)
#define mutex_unlock(m) ((m)->held--)
void outb(u8 value, int port);
u8 inb(int port);
void usleep_range(long a, long b);
#define GFP_KERNEL 0
#define IORESOURCE_IO 1
struct resource { const char *name; unsigned long start, end; int flags; };
struct device { void *drvdata; void (*action)(void *); void *arg; };
struct platform_device { struct device dev; };
struct device_driver { const char *name; };
struct platform_driver { struct device_driver driver; int (*probe)(struct platform_device *); };
int platform_driver_register(struct platform_driver *d);
void platform_driver_unregister(struct platform_driver *d);
struct platform_device *platform_device_register_simple(const char *n, int id, struct resource *r, int k);
void platform_device_unregister(struct platform_device *p);
#define dev_get_drvdata(d) ((d)->drvdata)
#define devm_kzalloc(d, n, g) calloc(1, n)
int devm_add_action_or_reset(struct device *d, void (*f)(void *), void *a);
#define request_muxed_region(p, n, x) true
#define release_region(p, n) do { } while (0)
#define acpi_check_resource_conflict(r) ((r)->end < (r)->start)
#define IS_ERR(p) ((unsigned long)(p) > (unsigned long)-4096)
#define PTR_ERR(p) ((long)(p))
#define PTR_ERR_OR_ZERO(p) (IS_ERR(p) ? (int)PTR_ERR(p) : 0)
struct dmi_match { const char *s; };
struct dmi_system_id { struct dmi_match matches[4]; };
#define DMI_MATCH(a, b) { b }
int dmi_check_system(const struct dmi_system_id *t);
enum hwmon_sensor_types { hwmon_temp, hwmon_in, hwmon_curr, hwmon_power };
enum { hwmon_temp_input, hwmon_temp_max, hwmon_temp_crit, hwmon_curr_input, hwmon_curr_crit, hwmon_in_input, hwmon_power_input };
struct hwmon_channel_info { int type; const u32 *config; };
#define HWMON_CHANNEL_INFO(t, ...) &(const struct hwmon_channel_info){ hwmon_##t, (const u32[]){ __VA_ARGS__, 0 } }
enum { HWMON_I_INPUT = 1, HWMON_I_LABEL = 2, HWMON_C_INPUT = 1, HWMON_C_LABEL = 2, HWMON_C_CRIT = 4,
       HWMON_T_INPUT = 1, HWMON_T_LABEL = 2, HWMON_T_MAX = 4, HWMON_T_CRIT = 8, HWMON_P_INPUT = 1, HWMON_P_LABEL = 2 };
struct hwmon_ops {
	umode_t (*is_visible)(const void *, enum hwmon_sensor_types, u32, int);
	int (*read)(struct device *, enum hwmon_sensor_types, u32, int, long *);
	int (*read_string)(struct device *, enum hwmon_sensor_types, u32, int, const char **);
};
struct hwmon_chip_info { const struct hwmon_ops *ops; const struct hwmon_channel_info * const *info; };
struct device *devm_hwmon_device_register_with_info(struct device *d, const char *n, void *v,
						    const struct hwmon_chip_info *c, void *x);
