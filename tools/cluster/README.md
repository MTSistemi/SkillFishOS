# AI cluster lab tools

Tools and units used on the BC-250 boards of the Qwen AI cluster and on the
standalone AI board. They are **not in any package** and are installed by hand:

| File | Installed as |
|---|---|
| `qwen-cluster-clock` | `/usr/local/sbin/qwen-cluster-clock` |
| `qwen-clock-auto` | `/usr/local/sbin/qwen-clock-auto` |
| `qwen-clock-auto.service` | `/etc/systemd/system/` (cluster boards) |
| `qwen-ai-mode.service` | `/etc/systemd/system/` (cluster boards) |
| `skillfish-ai-mode-boot.service` | `/etc/systemd/system/` (standalone board only) |

They used to live only on the boards. They are kept here since 13/12/2026,
when bc250-dev hung three ways that these tools and the product shared:

- `qwen-cluster-clock` changed the GPU floor (`freq_min`) by restarting
  `skillfish-vf-governor`. It now uses `systemctl reload`, which needs
  skillfish-vf-governor 26.12.5 or later. With an older governor it writes the
  value and says it is not applied yet; it never restarts the governor.
- A floor of 1850 MHz under a continuous load kept the governor from throttling
  for heat. Since 26.12.5 the governor may go below `freq_min` above
  `gradi_max`.
- The units removed the AI mode marker in `ExecStartPre`, because a marker left
  by the previous boot made `skillfish-ai-mode on` do nothing. The script now
  ignores a marker from an earlier boot by itself, so the `rm` is gone.

- The two AI mode units started after the desktop and then killed it, which left
  dozens of KDE core dumps and the system "degraded". Since 23/12/2026 they start
  before the display manager and cancel its start. They need the
  `skillfish-ai-mode` of the same date.

Do not enable any of these units on a board without asking first.
