# system/: the files SkillFishOS adds to Debian

The tree **mirrors the root of the filesystem**: each file belongs at its path without
the `system/` prefix.

⚠️ **Do not copy this folder over a running system.** The packages are built from it by
[`scripts/build-debs-ci.sh`](../scripts/build-debs-ci.sh), which decides what goes where,
with which permissions, and which services start on which machine. To get these files,
install the packages from our apt repository. A few files are not in any package and only
record how the development board is set: `etc/default/grub` names its disk,
`etc/bc250-smu-oc.conf` is an example of the format.

| Path | What |
|---|---|
| `usr/local/bin/` | our commands: fan, HUD, AI mode, snapshots, kernel, compute units, console mode |
| `usr/share/skillfish/` | the modules the windows share, and the dictionaries of the eight translations |
| `usr/lib/`, `etc/systemd/system/` | services and timers. Those that talk to the BC-250 hardware carry `ExecCondition=skillfish-is-bc250` |
| `etc/default/grub.d/`, `etc/grub.d/` | kernel parameters and boot menu entries |
| `etc/modprobe.d/`, `etc/modules-load.d/`, `etc/sysctl.d/` | driver options and kernel settings |
| `etc/polkit-1/`, `usr/share/polkit-1/actions/` | who may do what, and when a password is asked |
| `etc/skel/`, `etc/xdg/`, `home/` | the desktop of a new user |
| `etc/pipewire/`, `etc/wireplumber/`, `etc/alsa/` | sound |
| `etc/apt/` | our repository, its mirrors and the snapshot hooks |
| `boot/grub/themes/`, `usr/share/plymouth/`, `usr/share/sddm/` | the look from the boot menu to the login screen |
| `opt/bc250_smu_oc/` | the CPU clock tool, from [bc250-collective](https://github.com/bc250-collective/bc250_smu_oc) |
| `usr/bin/cyan-skillfish-governor` | the stock GPU governor, from [Magnap](https://github.com/Magnap/cyan-skillfish-governor). Ours is in [`packages/skillfish-vf-governor`](../packages/skillfish-vf-governor/) |

No secrets are in here. The themes live in [`../theme/`](../theme/) and the windows in
[`../apps/`](../apps/).
