# SkillFishOS kernel build recipe (linux-tkg, currently 7.2-skillfishos)

Build host: AMD BC-250 (Debian). Tool: https://github.com/Frogging-Family/linux-tkg

## Steps
1. git clone https://github.com/Frogging-Family/linux-tkg
2. Copy `customization.cfg` over linux-tkg/customization.cfg
3. In install.sh set `_localversion_tag=""` where it says `"tkg-"` (line ~191; older checkouts: drop `tkg-` from `_kernel_flavor`), so uname = 7.4-skillfishos
4. Put userpatches/*.mypatch into linux-tkg/linux70-tkg-userpatches/
   - 0001-bc250-freq-unlock.mypatch  (SCLK 350-2230 MHz)
   - 0002-bc250-40cu-unlock.mypatch  (40 CU, opt-in amdgpu.bc250_cc_write_mode=3) - from duggasco/bc250-40cu-unlock
   - 0003-bc250-rdseed-quiet.mypatch
   - 0004-rtw89-fw-O2.mypatch      (fw.c does not build at -O3)
   - 0005-bc250-vcn.mypatch         (registers VCN 2.0.3 behind amdgpu.bc250_vcn=1;
     off by default, and there is no firmware for it -- see the VCN notes)
   - 0006-bc250-8core-telemetry.mypatch (GPU clock readout with 8 cores unlocked:
     the 8-core SMU metrics layout has no slot for GfxclkFrequency, so the driver
     was reading a residency counter as a clock. Reads it from the firmware
     instead. By higorprado, carried from GabriWar/bc250-core-cu-unlock.
     ⚠️ Once this ships, check whether the Monitor's SMU sampler is still needed:
     it works around this very bug, and two fixes for one bug is one too many.)
 (drops the cosmetic per-CPU `pr_emerg("RDSEED is not reliable...")` boot spam in arch/x86/kernel/cpu/amd.c; RDSEED is still correctly disabled via clear_cpu_cap/msr_clear_bit, just silently)
4b. Copy `config-fragments/*.myfrag` into the linux-tkg root (same folder as
   the PKGBUILD). `customization.cfg` already has `_config_fragments="true"` and
   `_config_fragments_no_confirm="true"`, so they are applied without asking.
   - `skillfish-sched-ext.myfrag` — turns on `CONFIG_SCHED_CLASS_EXT`, the
     extensible scheduler class, plus the BTF it needs.
     Install `dwarves` on the build host first (`pahole`), or the build fails
     late with a missing tool.
   - `skillfish-hwmon.myfrag` — builds the sensors of the voltage regulators (0329).

### Which patch set to use

`userpatches/` is not the only set in here, and picking the wrong one gives a
kernel that boots and is not the one we ship. What each directory is:

- **`userpatches-350/` — the current recipe.** 68 patches; this is what builds
  `7.4-skillfishos`. (It built the 7.2 series before; 7.3.4 needed 0207/0208
  rewritten and 0212 added; 7.3.7 needed 0131 rebased and gained 0133; 7.3.8 takes the same series unchanged; 7.4 needed 0113 and 0123 reworked and
  0203 regenerated, dropped 0133 and 0313, which are upstream, and gained 0134;
  0133-0140 are the Kyty series, added after 7.4.0-1; 0213, 0323 and 0326-0333
  were added for 7.4.1.) The numbering says where
  each patch comes from:
  - `0100-0126` — Project Ariel (cachenetics): SMU/PMFW message enums, forced
    GFX clock and DPM levels, PMFW telemetry, the race-free GFXCLK query, the
    CU unlock that does *not* touch RLC_PG, the gfx1013 GFXOFF disable, the
    8-core telemetry.
  - `0130-0131` — DryhoppedIPA, the compute-queue pair. Measured on a BC-250:
    the Mesa half is worth +4.2% on Cyberpunk, the kernel half about +0.6% on
    Wukong. The +20.8% claimed upstream did not reproduce.
  - `0132` — the per-shader-array WGP mask, see below.
  - `0133-0140` — page-table updates while a queue is running: Natalie Vock's
    explicit sync for PRT unmaps, and MastaG's work for KytyPS5-Native. See below.
  - `0200-0212` and `0299` — our own series, renumbered from `0001-0016` so it
    applies after Ariel's.
  - `0213` — ours: a module outside the kernel can be built with an older compiler
    than ours. Without it nothing of DKMS builds on Debian 13 (GCC 14), the fan
    module `nct6687` and the NVIDIA driver included.
  - `0300` — gpu_busy_percent for gfx1013, see below.
  - `0310-0312` — our ccp/PSP fixes.
  - `0320` — from ebowwa (#158): the driver refuses to force the GFX clock
    (`amdgpu_force_sclk`, performance level `high`/`low`) unless
    `amdgpu.bc250_allow_force_sclk=1`. It would set the clock without the
    voltage, and `high` hangs the board. The V/F governor sends its own
    messages, voltage first, and is not affected.
  - `0325` — ours, after KytyPS5-Native: the compute wave save area is sized for
    all 40 CUs. The driver counts the 24 fused-on ones when it loads and
    `skillfish-cu` routes in the rest later, so a preempted ROCm queue could
    save more state than the area holds (`Queue preemption failed`, then a dead
    board).
  - `0323` — ours: the rtw89 Wi-Fi driver no longer sleeps inside an RCU section
    when it limits its airtime for Bluetooth. Only USB adapters (RTL8851BU) hit
    it. MastaG's 0047 is the same change, found by somebody else.
  - `0326` — ours: the debugfs file `psp_spirom_dump` exists only where the
    driver can read the ROM. On the BC-250 it was there and always failed (#159).
  - `0327` — MastaG's 0044: `amdgpu.bc250_dynamic_uma=1` keeps a small video
    memory carve-out (1 GiB or less) free for the screen. **Off by default**, and
    compiled but not tried on our board yet.
  - `0328` — after MastaG's 0051: with the newer MeiMeiDXEv3 BIOS and 8 cores the
    clock, power and temperature of the single cores came from the wrong places.
    Only boards with that BIOS are read differently. Tried on made-up tables: we
    have no board with it.
  - `0329` — ours, after bc250-vrm-dkms by Hexxeh: the sensor module `bc250_vrm`
    reads the 12 V that come in and the voltage, current and temperature of the
    CPU and GPU regulators, without touching the board. It only reads, and it does
    not reserve its ports, so it can never keep the fan module from loading.
    Turned on by `skillfish-hwmon.myfrag`. **Not tried on a board yet**: tried on
    a made-up chip (`tests/test_vrm_driver.py`).
  - `0330` — ours: NVMe disks that read a request list 512 bytes at a time. On
    7.4, behind an IOMMU, they fault (`IO_PAGE_FAULT`), and one report ended with
    damaged files on btrfs (CachyOS#1263). Mainline lists the drives one by one;
    we treat them all that way. Drop it when mainline does the same.
  - `0331-0333` — from the 7.4 fixes of CachyOS, written upstream: a loop that
    never ended when memory ran out (`list_lru`), the rtw89 send queue that could
    be freed while in use, old load left behind when a sched_ext scheduler takes
    over. Drop each one when a 7.4.x release has it: the patch stops applying.
- **`userpatches/`** — the legacy 16-patch set that built the published 7.2.0
  and 7.2.2 kernels. Kept because it documents what users currently get from
  the APT archive.
- **`userpatches-ariel/` and `userpatches-gfxon/`** — an A/B pair, not a
  recipe. `gfxon` is `ariel` minus the gfx1013 GFXOFF disable, built to find
  out whether GFXOFF was behind the compute errors on bc250-dev. Keep them
  together or the experiment cannot be repeated.
- **`userpatches-sospese/`** — the VCN patch. It registers the block, the PSP
  refuses to load firmware for it, and both donor firmwares wedge the board.
  Not built into anything.

### 0132: the compute units ROCm can see

`skillfish-cu` unlocks the harvested WGPs at boot through UMR, after amdgpu has
bound. Vulkan uses them (vkpeak scales to 40 CU), but KFD counts CUs once, in
`gfx_v10_0_get_cu_info()`, and keeps the fused 24: ROCm never sees the rest.

`amdgpu.bc250_cc_wgp_mask=SE0.SH0,SE0.SH1,SE1.SH0,SE1.SH1` (four 5-bit WGP
enable masks, e.g. `0x1f,0x1f,0x1f,0x1f`) writes, per shader array and before
that count, the disabled WGPs into `CC_GC_SHADER_ARRAY_CONFIG` bits 31:16 and
the mask into `SPI_PG_ENABLE_STATIC_WGP_MASK`. Unset, nothing changes.

From MastaG/linux-cachyos-bc250 0029 (ForceConstant, issue #14), ported onto
0114 instead of their 0011, and **without** their `RLC_PG_ALWAYS_ON_WGP_MASK`
write, for the reason 0114 gives (RLC deadlock on the first KFD queue).
Measured on bc250-dev, 7.3.4 test build: unset, KFD `simd_count` 48 and no
change from the released kernel; with `0x1f` x4, `simd_count` 80 (40 CU), the
registers read back as expected and vkpeak 10172 GFLOPS. A KFD queue in use
was not tested: the board has no ROCm stack.

### 0300: a real gpu_busy_percent on gfx1013

Cyan Skillfish has no GFX activity metric: `gpu_metrics` reports
`average_gfx_activity = 0xFFFF` ("not present") and no PMFW message returns it
either. Overlays divide 65535 by 100 and draw **655%** over every game.

The patch samples `GRBM_STATUS.GUI_ACTIVE` — the counter radeontop reads from
userspace — with a soft hrtimer at 1 kHz, publishes the average about four
times a second, and exposes it two ways: through
`AMDGPU_PP_SENSOR_GPU_LOAD` (that is sysfs `gpu_busy_percent`) **and** in the
`gpu_metrics` table.

Both are needed. Fixing only the sensor leaves the wrong number on screen:
measured with the sensor already reporting 99% while MangoHud still drew 655%,
because overlays read the table, not the sysfs file.

The sampling rate was measured, not guessed. Under a steady vkcube load,
sampling GUI_ACTIVE from userspace gives 75.0% at 100 Hz, 79.6% at 500 Hz and
84.8% at 2 kHz: the slower the sampling, the more the sample instants line up
with the CPU wake-ups that bracket GPU submissions, and the more busy time is
missed. At 1 kHz the driver reports 82-92% where radeontop reports 76-89%.
Cost is not measurable: 1.00% CPU with and without a reader, and the timer
stops itself two seconds after the last read.

### The x64 twin

The same 67 patches build `-skillfishos-x64` for machines that are not a
BC-250: the BC-250 patches are inert elsewhere because they hook that device.
What changes is `_processor_opt="x86-64"`, the localversion, and
`config-fragments/skillfish-generic-cpu.myfrag`, which **must** be in place or
the kernel comes out `-march=native` for the build host — the failure behind
issue #53, where a generic image loads GRUB and then does nothing.

### Two traps when building modules by hand

- **localversion.** Running `make` inside the tree by hand produces modules
  whose vermagic is `7.2.3` instead of `7.2.3-skillfishos`, and they will not
  load. Write the suffix into the tree first:
  `printf -- '-skillfishos\n' > localversion`.
- **debug symbols.** A hand-built module is not stripped: amdgpu came out at
  117 MB compressed against the 7 MB of the packaged one, which also blows up
  the initramfs. Run `strip --strip-debug` before compressing it.


5. ./install.sh install  -> .deb in DEBS/  (then publish via scripts/publish-kernel.sh)

Key config: BORE, GCC -O3, -march=znver2, 1000Hz, NTsync+fsync, no LTO,
localversion=skillfishos, and from 7.2.1 onwards `sched_ext` enabled.

### sched_ext: what it does and does not give you

`CONFIG_SCHED_CLASS_EXT` lets the kernel host a scheduler written in BPF and
swap it at runtime. It is the one real kernel-level difference between this
kernel and CachyOS's — measured on 2026-08-23, our config did not have the
symbol at all.

⚠️ On its own it changes nothing for a user. The scheduler itself is a separate
userspace program, and Debian sid ships neither `scx-scheds` nor `scx`. Until we
package them the kernel keeps running BORE, which is the default and is fine.
Enabling it now means the kernel is ready the day those land, instead of asking
people to wait for a rebuild.

⚠️ It is not free. sched_ext needs BTF, BTF needs debug info, and this config
had `CONFIG_DEBUG_INFO_NONE=y` — none at all. Turning it on lengthens the build
and adds a few MB to the image. The build host needs `pahole` from `dwarves`.

⚠️ Leave `_ftracedisable="false"`. With FTRACE off the LAVD scheduler does not
work — customization.cfg says so on the line above the option.

## Two traps that cost a build each

### The config in this repo is not the one that gets used

`install.sh` reads `~/.config/frogminer/linux-tkg.cfg` **if it exists**, and that
file **overrides** `customization.cfg` — the one in this repository. It says so in
one line of output that scrolls past in a second:

    -> External configuration file /root/.config/frogminer/linux-tkg.cfg will be
       used and will override customization.cfg values

On 2026-08-22 that leftover file still said `_version="7.1-latest"`, so a build
started for 7.2 quietly checked out 7.1 instead. Nothing failed; it just built
the wrong kernel.

Before every build, check what will actually be used:

```bash
grep -E '^_(version|kernel_localversion)=' ~/.config/frogminer/linux-tkg.cfg
```

and make it agree with `customization.cfg`, or move it aside.

### `_version` takes `x.y-latest` or an exact tag

`_version="7.2"` is refused — the value has to be either `7.2-latest` (resolves to
the newest 7.2.z) or a tag that exists in the remote, like `v7.2`. Getting this
wrong stops the build at the first step, which at least is honest.

### Userpatches live in a version-specific folder

`linux72-tkg-userpatches` — VERSION and PATCHLEVEL glued together, no dot. Put
them in the wrong folder and **the build succeeds without them**: no core unlock,
no frequency unlock, and nothing says so. Check the log:

```bash
grep 'Applying your own' /root/build-*.log
```

There should be one line per patch.

### A patch with a hunk header that lies

`0004-rtw89-fw-O2.mypatch` claimed three lines of context (`@@ -1,3 +1,6 @@`) and
carried none. `patch(1)` cannot place a hunk it cannot match, and linux-tkg
aborts the whole build on a failed patch. Never hand-write a hunk header:
generate patches with `diff` against the real tree, the way
`0005-bc250-vcn.mypatch` was made.

## Naming: the flavour belongs in the name

The BC-250 kernel is `<version>-skillfishos`. Its `-march=znver2` build will not
boot anywhere else, and the name does not say so — which is fine as long as it
is the only one.

⚠️ The next kernel built for OTHER machines must be named
`<version>-skillfishos-x64` (`LOCALVERSION=-skillfishos-x64`), not
`-skillfishos-generic` and not a bare `-skillfishos`.

The reason is not tidiness: both kernels land in the same `/boot`, the same GRUB
menu and the same APT repository, and a user who ends up with two entries whose
names differ only by version number has no way to tell which one runs on their
hardware. `-x64` says it plainly — this is the one for any 64-bit machine —
while the plain name stays with the board the distribution is built around.

`scripts/iso-prep-kernel.sh` matches `*skillfishos*`, so it keeps working for
both without changes.

### 0133-0140: page tables that change under a running queue

An emulator such as KytyPS5-Native keeps one long command stream on the GPU and
remaps memory underneath it. Stock amdgpu makes it wait, or lets the queue fault
on memory that is still mapped. From MastaG/linux-cachyos-bc250:

| Ours | MastaG | What it does | Active for |
| --- | --- | --- | --- |
| 0133, 0134 | 0030, 0031 | `AMDGPU_VM_EXPLICIT_SYNC`: unmapping a sparse range does not wait for every submission. By Natalie Vock, as in the SteamOS kernel | programs that set the flag |
| 0135 | 0033 | a partial unmap keeps the entries of what stays mapped (it was our 0134, rewritten) | everyone |
| 0136 | 0035 | adjacent freed mappings are cleared by one update | everyone |
| 0137, 0138 | 0036, 0038 | `AMDGPU_VM_OP_BC250_FLUSH`: running work sees the new mappings; fails if the GPU does not acknowledge | programs that call it, BC-250 |
| 0139 | 0039 | the rest of a split 2 MiB page is written again in the same update | BC-250 |
| 0140 | 0040 | `AMDGPU_VM_OP_BC250_ALIGN`: DWORD alignment for one process | programs that ask, BC-250 |

Switches: `amdgpu.bc250_vm_flush=0` refuses the flush op,
`amdgpu.bc250_prt_remainder_huge=0` turns 0139 off, `amdgpu.bc250_kfd_align_dword`
is the KFD side of 0140.

Left out on purpose:

- **0032**, deferred TLB flush. The flush it skips is owed until the buffer is
  closed, but the kernel can move or evict that memory earlier, and then a stale
  translation can still write to it. Its author measured no gain in frame time.
- **0034, 0037**: crash reports. **0041**: HDR10+, unrelated.
- **0042, 0043**: the window map, 2600 lines whose 7.4 port was only compiled.

`tools/hardware/bc250-vm-ops-test.c` checks the series on a board, without a
game. Measured on bc250-dev, 24/12/2026, test build against 7.4.0-1: every check
passes, also with vkpeak and llama.cpp running (3 x 1000 rounds per mode); without the flush
op the same job writes to the old memory. No GPU error in the log, and no
difference in speed:

| | 7.4.0-1 | with 0133-0140 |
| --- | --- | --- |
| GravityMark, 1080p Vulkan | 23797 | 23856 |
| vkmark | 20245 | 20323 |
| vkpeak fp32-scalar, GFLOPS | 8389 | 8390 |
| llama.cpp 2B Q4, prompt / generation, t/s | 1606 / 182.9 | 1609 / 182.9 |
| Cyberpunk 2077, DirectX 12, FSR 4, GPU at 1650 MHz, fps, two runs | 92.7 / 95.4 | 96.6 / 96.4 |

The first 7.4.0-1 run was on a cold board. The x64 build starts and runs a desktop
on a GTX 1050 Ti, with NVIDIA 550 built by DKMS. Not tested: a PS5 title, and the
KFD side (no ROCm on the board).

These patches are not in a published kernel yet. `skillfishos-kernel` skips the
download when a kernel of that name is installed, so a second 7.4.0 would reach
nobody: they go out with the next version.

### NVIDIA on 7.4

Debian's 550.163.01 does not build on 7.4 (`drm_fb_helper.h` moved, the plane
and CRTC `.reset` helpers are gone). A failed DKMS build fails the kernel's
postinst, and apt stays stuck. `skillfishos-kernel` therefore ships
`nvidia-dkms/`: a patch, and a `PRE_BUILD` hook in
`/etc/dkms/nvidia-current-550.163.01.conf` (and the `-open` variant) that
applies it to DKMS's copy of the sources, from 7.4 on and only when the driver
still needs it. Remove it once Debian's driver builds on 7.4.

Tried on a GTX 1050 Ti with the proprietary modules. The open modules take the
same patch without changes, but were not built or run.
