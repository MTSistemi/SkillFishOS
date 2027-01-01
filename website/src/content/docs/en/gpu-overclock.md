---
title: GPU, CPU, overclocking and undervolting
description: How SkillFishOS controls the BC-250's clocks, voltages and temperatures — with the real numbers measured on the hardware.
group: System
order: 2
---

On a normal APU you tune clocks through the `amdgpu` sysfs. On the BC-250 **that doesn't work**: control goes through the **SMU** (System Management Unit) and needs dedicated tools. SkillFishOS has them all, with a measured curve and a thermal protection, one switch away.

> **Warning:** **Silicon lottery.** Every number on this page is **measured on our BC-250**. Each card is different: one may take a steeper curve, another less. That's why on a new installation the governor is **off**. Turn it on from Control Center → [Tuner](/en/docs/control-center) with the **Governor** switch: it starts with our curve (the **Performance** preset, 2100 MHz ceiling), and each curve you change is tried **on your card** for 25 seconds and rolled back on its own if it doesn't hold.

## The voltage/frequency curve and the three presets

![the voltage/frequency curve in the Tuner, with the knot table and the three presets](/img/control-center-tuner.png)

The [Tuner](/en/docs/control-center) drives the GPU with a **voltage/frequency curve**: MHz on the horizontal axis, millivolts on the vertical one, points you drag on the chart or type into the table next to it. Three presets move the curve's **ceiling**:

| Preset | GPU ceiling | Notes |
|---|---|---|
| **Cautious** | 1850 MHz | The sweet spot with the stock cooler: almost the same frame rate, ten degrees cooler |
| **Balanced** | 2000 MHz | Trade-off between clock and heat |
| **Performance** | 2100 MHz | The fifteen-point curve measured on the dev board — the one we ship by default |

**Apply is a trial, not an immediate write.** A curve that asks for too little voltage hangs the card, and on the BC-250 a hang is fixed only by cutting the power. That's why Apply keeps the previous curve on disk, tries the candidate for **25 seconds** and waits for confirmation: press Keep and it's written for real; otherwise — or if the card hangs and reboots on its own — the previous curve comes back at boot.

## The GPU's V/F governor

Once turned on, GPU clocks are handled by **skillfish-vf-governor**, our service that takes the clock and rail away from the stock governor and drives them directly through the SMU, holding a **frequency ceiling** that heat and power may lower and, once the card has calmed down, give back. A separate process, **skillfish-vf-watchdog**, takes over if the governor crashes with the clock forced.

Measured on *Black Myth: Wukong*, same session, same 84 °C in both arms: **+4.5%** on a cold board, **+11%** on a warm one compared to the stock governor. The advantage grows with temperature because the stock governor sheds clock as the board warms up, and ours doesn't.

> The standard amdgpu sysfs (`power_dpm_force_performance_level`, `pp_dpm_sclk`) does **not** control the BC-250 — only skillfish-vf-governor does. The GPU only ramps to the ceiling under real **graphics saturation**.

The voltage has a limit: since 26.12.7 the governor stays within **1075 mV**. At 1110 mV our board froze; at 1060 and 1075 mV it did not. If your curve asks for more, the clock stops at the last knot that fits.

## CPU overclocking and undervolting

The CPU has **6 cores / 12 threads** of Zen 2 "Oberon" as the board presents itself, and **8 / 16** after Control Center → Tuner → **Cores** → **Unlock the 8 cores** (**Before boot (EFI)** does it without the extra reboot). It runs at the stock clock until you press **Save at boot** in the CPU panel: that writes `/etc/bc250-smu-oc.conf` and enables the one-shot service **`bc250-smu-oc.service`**, which applies the values at every start via the [bc250_smu_oc](https://github.com/bc250-collective/bc250_smu_oc) project. It shows as *inactive* after applying — that's normal (it's one-shot).

What we measured pushing **our** card:

- **3700 MHz** undervolted to ~**1106 mV** (`scale −16`);
- **3900 MHz** at ~**1199 mV** (`scale −24`);
- **4.0 GHz** validated at ~**1224 mV** (`scale −36`) for 120 s of sustained stress, peaking at **83 °C** — the usable maximum on this sample;
- **Hard Vid ceiling: 1.325 V** (never exceeded).

**Undervolting** isn't about "pushing" — it's about doing the same work with **less heat and less power**: at a given frequency, lowering the voltage until it stays stable drops the temperature and leaves thermal headroom for the rest of the APU.

### CPU↔GPU thermal coupling

CPU and GPU share the **same die** and the **same power budget**. Under **mixed** load (a demanding game: CPU + GPU together) the APU self-protects and the CPU spontaneously drops to ~**3450 MHz** to stay within budget. **This is not a defect**: it's the chip protecting itself by shedding the least-useful clocks. For the same reason, a CPU undervolt leaves more thermal "room" for the GPU, and vice-versa.

## The 40 Compute Units — live

The BC-250 has **40 CUs** (20 pairs), but the driver enables **24** by default. SkillFishOS brings them up to 40 **at boot, with no extra step**; from the [Tuner](/en/docs/control-center) you adjust the count **live**, from 8 to 40, by typing the number you want or clicking the 20 paired boxes. Any pair can be switched off, also one of the first 24. **Keep at boot** keeps your choice after a restart.

With all 40 CUs enabled the GPU measures **11385 GFLOPS** FP32 (vkpeak) cold, versus ~**6141** for a 24-CU baseline: **+85%**. Under sustained stress (hot) it settles around **10214 GFLOPS**. Measured memory bandwidth (clpeak) is **~350–367 GB/s**.

> **Silicon lottery.** On salvaged/"discard" chips some CUs may be marginal. The [Tuner](/en/docs/control-center) has a **"CU test"** that stresses each pair with vkpeak and flags GPU faults/hangs, so you can confirm your chip sustains all 40 CUs. (Mechanism via `umr`, writing the WGP masks — credit to [bc250-cu-live-manager](https://github.com/WinnieLV/bc250-cu-live-manager), clean-room reimplementation.)

## Thermal protection

Two protections, one per side of the chip:

1. **GPU**: the governor lowers the frequency ceiling from **88 °C** (`gradi_max` in `/etc/skillfish-vf-governor.json`) or above the power limit (`watt_max`, ours, not the firmware's), sharply at **93 °C**, and gives it back once the card has calmed down. **skillfish-vf-watchdog**, a separate process, takes over if the governor crashes with the clock forced;
2. **CPU**: the limit is **95 °C**. If you want a lower one set it in the Tuner, CPU panel: from then on a small service watches it and lowers the clock.

Things to know about the stock cooler (see also [BC-250 hardware](/en/docs/hardware-bc250) for **3D-printable cases and recommended fans**):

- the stock heatsink is **marginal**: "back-to-back" benchmark comparisons are skewed by *heat-soak* — let the card cool for a few minutes between runs;
- the GDDR6 has no sensor that Linux reads by itself, but the SMU knows the temperature of its eight chips: Control Center → **Monitor** → **Read the memory** shows them while you ask for them;
- memory bandwidth is healthy but `mclk` is **not** adjustable.

## A real case: CPU-bound games

Some titles — like *Black Myth: Wukong* in **gameplay** — are **CPU/draw-call bound**: FPS barely depend on resolution or GPU clock. There, **CPU** overclocking and good cooling help instead. For upscaling, FSR 4 runs through [OptiScaler](https://github.com/optiscaler/OptiScaler) on the game's DLSS path (see [Gaming](/en/docs/gaming)).

When the workload **is** GPU-bound (e.g. the Wukong benchmark *flythrough*), the curve's ceiling matters: in the [Tuner](/en/docs/control-center) raise the preset from Cautious or Balanced to **Performance** (2100 MHz), or write your own curve. The measured advantage on Wukong versus the old stock governor is **+4.5% on a cold board, +11% on a warm one**: the V/F governor doesn't shed clock as it warms up, where the stock one does. The governor never goes above **1075 mV**, whatever the curve says.

## All of this, without a terminal

Clocks, the GPU curve, fan and Compute Units are tuned from the **Tuner** GUI, with the GPU's three ready presets, an **automatic 25-second trial that reverts to the previous curve** if your card can't hold it — see [Control Center](/en/docs/control-center). It's the recommended way: start at Cautious, move up to Balanced or Performance, and the Tuner validates everything on **your** BC-250.

## Sources

- skillfish-vf-governor — our V/F governor for the GPU, direct SMU control with a configurable ceiling
- [bc250_smu_oc (bc250-collective)](https://github.com/bc250-collective/bc250_smu_oc) — CPU overclock/undervolt via SMU
- [bc250.info](https://bc250.info) — community safe-points and thermal notes
- [vkpeak](https://github.com/nihui/vkpeak) · [clpeak](https://github.com/krrishnarraj/clpeak) — FP32 and memory-bandwidth benchmarks
