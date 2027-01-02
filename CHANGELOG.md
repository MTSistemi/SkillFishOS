# Changelog

All notable changes to SkillFishOS. Dates are ISO-8601.

## [Unreleased] — 26.12.8

Waiting for Mesa 26.3.4 and kernel 7.4.1.

### Added
- **Update from the USB stick, keeping everything**: where there is a SkillFishOS already, the installer first offers to put the new one in its place with users, files, games, programs and settings. The earlier system stays in the boot menu. This is the way from Debian sid to Debian 13. The same works from an ISO file on an installed system, and with `skillfish-move` in a terminal, where the new system can also be tried first.
- **A new release without a USB stick**: when a SkillFishOS built on another Debian comes out, a notice says so, and *Move to the new release* in the Status page downloads it, checks it and puts it in the place of the present one. A download that stops goes on from where it was.
- **AI mode**: how much text the model keeps in mind, a faster mode for editing code, and, if asked, what the engine has already read kept on the SSD across restarts.
- **GE-Proton 11-20**: *Fix Direct3D 12* makes a corrected copy of this release too.
- **Guide**: the user manual and the technical manual, with a picture for every step, in the Control Center and in the Remote Manager, in Italian and in English.
- **Three more themes**: Coral, Medusa and Pearl, the first light one. The first-start window lets you choose one, the Control Center and the Remote Manager (*System status*) show a picture of each, and the terminal and the login screen take the colours of the theme too.
- Abyss and the new themes draw the small folders and places (side bar of Dolphin, panel) as lines: at that size the pictures could not be told apart.
- The file manager, the system settings and the terminal have an icon in the style of the theme in Abyss and in the new themes. The other programs keep their own.
- The login screen: a wrong password is told in the language of the system (it was always in Italian), Caps Lock is pointed out, and the drop-downs are no longer white.
- The colours of every window, of the Remote Manager pages and of the Hub follow the theme of the desktop.
- New users find our applications, the browser and the tools of the system among the favourites of the menu, which used to be empty.
- Remote Manager: the ZeroTier card installs ZeroTier, which Debian does not have.
- The search of the Hub starts when you stop typing, forgives a spelling mistake (*stema* finds Steam), and when no program has all the words it shows the closest ones instead of an empty page. The same in the browser.
- The Hub shows what else a removal takes along, and the reviews of Flatpak applications.
- The first-start window and the Status page say that the GPU governor is off on a new BC-250, and open the Tuner.
- HUD: a line with the 12 V input, the amperes of the GPU and the temperature of the voltage regulators, to switch on in its settings (BC-250, with kernel 7.4.1).

### Changed
- A terminal already open takes the colors of a new theme at once. A profile of your own is left alone.
- The terminal in the Remote Manager has the colors of the theme, readable on the light one too, and the one-time password of the remote desktop is no longer in the part of the address that reaches the server and its logs.
- When the memory ran out and the system closed programs, the Remote Manager says which ones and the Status page how many, and `skillfish-report` keeps the lines that matter instead of the hundred the kernel prints each time.
- An AI model that does not fit in the memory of the board is refused with its size and what is free, in the chats and before AI mode closes the desktop; it used to end with the desktop closed. When it is only the GTT limit that is set too low for it, that is what is said. If the memory runs out anyway, it is the AI engine that stops.
- The memory of the conversation of AI models is kept at 8 bits: half the space, and long texts read up to 3.5 times faster.
- The fan speeds up when a load starts and slows down gradually; a load that wobbles no longer moves it.
- The corrected GE-Proton copies are at the top of the Proton list.
- The Hub in the browser lists our service packages by name, each with its icon, and no longer shows an entry called *conky*.
- On a phone, the buttons at the top of the Remote Manager fit the screen.
- AI page: without the engine, *Install* is the button in evidence and the ones that need it are off.
- In the Hub and in the Control Center, names are no longer boxed or cut, and dates are written the short way.
- The Remote Manager window switches the Games, Profiles and Snapshots pages too.
- `skillfish-control-center --page fan` opens a section by its English name; `--pagina` still works.
- The files of the repository have English names. Installed commands, packages and settings keep theirs.
- Command line tools and notices follow the language of the system, and speak English where there is no translation. All nine languages are there, `skillfish-rollback` included.
- The Dolby package works with several versions of WirePlumber, the one of Debian 13 included, and no longer holds back its updates. Its two files moved out of `/etc`.

### Fixed
- **Sound with the display off**: with the HDMI output chosen and the display switched off or unplugged, programs stayed silent even with USB speakers connected. They play there, and go back to HDMI when the display returns. A Dolby output is still never taken by itself.
- **Remote Manager, sessions**: an open terminal, remote desktop or live graph ends within a few seconds when you log out, when the session expires and when its card is turned off; turning off the terminal or the remote desktop also stops the program behind it.
- Remote Manager: the files of a user (Steam, Heroic, profiles, first password of Studio) are read as that user, never as root.
- Remote Manager: programs opened on the desktop stay open when the panel restarts, and the page says why one was not opened (nobody logged in, Steam already open, program missing). Leaving a ZeroTier network, turning the HUD on or off and the end of a CPU test say when something went wrong, the last one in the Tuner window too.
- Remote Manager: a damaged settings file no longer loses the port, the networks and the other cards at the next box ticked.
- Memory temperature: the page no longer asks for a restart while a reading is at work.
- HUD: where nobody measures the load of the GPU the value is missing, not 0.
- **Memory of the GPU on boards installed from the 26.06 images**: they stayed at 6 GiB, where a new installation gives it 13.5. The amount those images wrote is taken out once, at the update, and the present one holds from the next restart. An amount chosen in the AI page is not touched.
- **On a normal PC** the fan driver of the BC-250 took any Nuvoton chip of the same family and wrote in its registers. It is forced on the BC-250 only; elsewhere it loads for the chips it knows, and the sensors of the others show again.
- The CPU frequency table turned off with `skillfish-acpi-pstates disable` came back at the next update.
- First start: where Flathub is missing it is added before the applications are downloaded.
- Images: an encrypted installation stops, with the reason, if GRUB could not open the disk; each `apt` run takes one pair of snapshots and not two, so the earlier restore points last; a build without the restore points in the boot menu or without Flathub stops; an old image can no longer take the name of the new one.
- **Our Mesa, turned off for the whole system**: root wrote by itself in the folder of each user, where a link could send it to any file. It does so as the owner of the folder now, a broken or strange file no longer stops the others, and a library path the user wrote stays.
- **Games page**: a click on Steam no longer changes what was set by hand for Heroic, and the other way round; the state of the driver is read off the window, which stopped for a moment every five seconds.
- **Console**: with Steam already open on the desktop the screen went black for a moment and nothing started. The page offers to close it first.
- **Controller**: in lists and drop-down menus the arrows pick a row, so a Proton version or a resolution can be chosen without a mouse.
- **AI**: the password of Studio goes to the port it was given, and only if Studio is what answers there; the update works on the Studio in use whoever asks for it; a board of the cluster that was installed again can come back.
- Control Center: switching the AI engine and applying a profile no longer freeze the window, and closing the Monitor while a sensor is slow to answer no longer closes everything.
- AI mode: with the level *Studio on* and Studio off, the question says that no model will answer once the desktop is gone.
- A sensor name or a CPU temperature limit that could not be saved is no longer shown as saved.
- Hub in the browser: Flatpak applications can be installed and removed (the answer was "Invalid name.") and the installed ones are shown as such. The size was a thousand times too large.
- Fan, in the browser: what is changed in the three boxes survives opening another one, renaming a sensor no longer erases the names of the others, and a PWM test that could not run is not told as a fan that does not answer.
- Fan: the values written by hand in the configuration stay there when a page saves, and a service that does not start is said, instead of "applied".
- Remote Manager, AI: an update that fails says so and leaves its last lines on the page; a download is no longer "finished" when Studio just does not answer; a context length written by hand, and the lack of a chosen model, are shown as they are instead of being overwritten.
- Remote Manager: ZeroTier networks without a name yet are read correctly, the telemetry page follows the chosen language, and *Keep* pressed in the last second of a curve trial is no longer followed by the way back.
- Snapshots, from the USB stick: an encrypted disk still closed is named, with what to do, instead of "there are no snapshots" (`skillfish-rollback --disks` too).
- Snapshots, on a system installed on ext4: it says there are none to go back to, instead of promising one before every update.
- GRUB updated between a restore and the restart: the machine went on starting the system just left, and would not have started at all once that was discarded.
- Removing a kernel takes away that kernel and nothing else, and when it fails the kernel keeps its hold and its place in the boot menu.
- A BC-250 whose modified BIOS lost the name of the board no longer has its boot parameters removed.
- Hub: adding a repository with a key no longer freezes the window.
- **Hub: after an update cut short** (power, a crash) it said *Everything is up to date* and had no button to finish it. Now it says so, *Update all* picks it up again and repairs what was left without its parts. The same in the browser.
- **Hub: packages that an update or an installation removes** are listed before, and nothing is touched without a yes. If the list has changed in the meantime the operation stops and shows the new one. The same in the browser.
- **Tuner: a new GPU curve on trial was not the one running.** The old one was put back on the disk before the governor had read the new one, so the 25 seconds of the trial, and *Keep*, were about a curve nobody had tried. Now the trial starts when the governor says it is using it, and when it does not take it that is said. Going back no longer freezes the window.
- The CPU thermal guard took the clock written in the settings for the one in use: on a processor at its stock clock it could set an overclock that had only been tried once, and a minute after every start it put back the MHz it had taken off before. Now it works from what was applied since power on, and never rewrites the clock you chose. An update gives back the one it had lowered.
- Updating `skillfish-base` alone could leave the thermal guard of the CPU running without doing anything: the two packages now go together.
- CPU: going to a lower clock with a deeper undervolt, the clock goes down first.
- Profiles: one whose ceiling or CPU clock nobody is applying is no longer shown as active after a restart, and applying it says when it will last only until then. Cancelling the trial of a curve turns the governor off again if it was off.
- On a kernel without our command for the GPU clock the governor no longer looks active while doing nothing: it stops and says why. If the sensors of the GPU stay silent for half a minute, the clock comes down.
- The preview of the HUD, in its window and in the browser, had no watts.
- After a change of theme the file manager, the settings and the other programs kept the brown widgets, and the GTK ones the dark ones, until the next login. Now they follow the theme, most of them while they are open.
- GNOME programs (the ones made with libadwaita, Flatpaks included) had lost their own look since our theme exists: flat buttons of the wrong size and no colors of their own. The variable that caused it leaves every home at the next login, and the settings of Flatpak with the update. Flatpak applications made with GTK take the colors of the theme too.
- First start: the bar of each application shows how much has arrived. It always moved back and forth, because Flatpak had changed the line it was read from.
- Encrypted installations: with a keyboard that is not American, the first question at power on refused the right passphrase. New installations open with it; on the others run `sudo skillfish-grub-passphrase` once. Characters typed with AltGr, and < and > where they have a key of their own, cannot work there: the installer now says so.
- *Boot once* in the Kernel section: on btrfs with an older GRUB, and on an encrypted disk, a kernel that hung was started again at every power on. Now it is tried once.
- The core unlock that runs before GRUB can no longer restart a board for ever: after two tries it steps aside and the board starts with 6 cores. Boards whose missing cores may really be broken are left alone.
- Sunshine: its settings page, opened from another computer, refused to save with *CSRF Protection Error*. The addresses of the machine are now trusted; other sites stay blocked.
- FSR 4 could flicker and stay coarse until the next restart, as seen on a BC-250 of the community: its compute shaders got wrong wave numbers (Mesa patch by erewego).
- **Dolby Digital output**: every sound that opened and closed, a notification for instance, left the audio 32 ms later than before, up to half a second, and then samples were lost. The delay now stays the same.
- A video in the browser, or any steady movement on the desktop, held the GPU of the BC-250 at 2100 MHz: 84 W instead of 34. Games and AI models run as fast as before.
- ROCm no longer takes the BC-250 down (kernel patch 0325, with 7.4.1).
- Kernel modules built on the machine (DKMS: the fan, NVIDIA) work with the compiler of Debian 13 too, older than the one of our kernel (with 7.4.1).
- NVIDIA 550: the driver of Debian 13 builds on our kernel too, and so do the open modules (built, not tried on a card).
- NVMe disks: with Linux 7.4 and the IOMMU on, many models read past the end of their request list (`IO_PAGE_FAULT` in the log, damaged files in one report elsewhere). Our kernel keeps every list away from the edge, for all drives (with 7.4.1).
- Kernel fixes that the first 7.4 releases do not have yet: a lockup when memory runs out, one in the Wi-Fi driver rtw89, one for sched_ext (with 7.4.1).
- On the BC-250 with the kernel of Debian the GPU has another number: the HUD, the clock sampler, the monitor swap and the cluster did not find it.
- `skillfish-memcfg set` tries again a memory size that the firmware refused; it used to answer that it was already so.
- The GPU clock of NVIDIA cards with the nouveau driver was never read.
- Kernel section: with a plain and an *-x64* kernel of the same version, both could be marked as the default, and removing one could reset the choice of the other. Versions are sorted by number, and a default kept by GRUB itself is recognised.
- Pages for the phone: the curves of the fan and of the GPU voltage are changed with a finger (hold a point to remove it), and the pages of the fan, of the panel and of the Hub fit a narrow screen.
- Page of the desktop panel on the web: all in Italian for who uses it in Italian (half was in English), and its entries are moved with two buttons too, since a finger cannot always drag them. Names and descriptions of the profiles are translated.
- Hub on the web: reviews are shown in the language of the page, for Flatpak apps that are not installed too, as in the window.
- Hub on the web: removing a package says first which others go away with it; the Flatpak apps installed by a user (the emulators, for one) are shown as installed, updated and removed; an app just installed is shown as such at once.
- Going back to a snapshot that was made under another name of the system (by `skillfish-move`, on trial or set aside) gave a system that did not start.
- `skillfish-move` from the USB stick on an encrypted disk that was opened by hand under a name of its own: the new system could not open it at the start.
- BC-250: the watts of the chip, CPU and GPU started again from zero every 65.5, in the HUD, over the games and in Monitor: 125 W of GPU were shown as 59, and a busy CPU made the whole chip go down to 3 W.
- Half of the journal of a night on a BC-250 was one line of the KDE crash handler, tried again without end for root and the login screen, where it never runs. It no longer is.
- New `skillfish-report`: one text with versions, settings of the board, errors and unclean
  shutdowns, to attach to a bug report. Names, network addresses and serial numbers are taken
  out and nothing is sent. Also in Control Center, Status, "Report a problem", and among the
  logs of the web panel.
- Status page and System card of the web panel: what is out of place is said first, with the page
  where it can be dealt with: a new kernel installed and not running, a full disk, an update
  left halfway, a service of ours that stopped with an error, a system disk gone read-only.
- Status page: the scheduler of our kernel is shown as BORE, not EEVDF.
- Kernel 7.4.1: on the BC-250 the voltage regulators can be read (12 V in, volts, amperes
  and degrees of CPU and GPU), with no wire to solder. Monitor and web telemetry show
  two more charts there, current and 12 V input. To be tried on the board.
- Web telemetry: a reading this machine does not have no longer draws a line at zero, and the
  full-screen page shows the minimum, average and maximum of the cores again.
- Hub, in the window and in the browser: a search puts the program you asked for first, then what has those words in its name, then the rest by how many people voted it, instead of everything in alphabetical order. The words can be in any order and the keywords given by the author count. Sorting by rating no longer starts with programs that have a single vote.
- Hub: the Control Center appears with its name, its description and its pictures, not as "skillfish-control-center"; our other packages have a name and a line in your language too. The first page opens with the programs you can open, and the parts of the system are at the end.
- Hub: a long summary ends with an ellipsis, whole in the tooltip, instead of being cut in the middle of a letter; the menu on the left is as wide as the language needs.
- Remote Manager window: the same drawn icons as the web pages instead of emoji, and it scrolls on a small screen.
- Control Center: the buttons of the Fan page are no longer cut in the longer languages.
- Web Tuner: without an answer from the board it says so instead of showing stock values, a
  CPU test already going can be followed and stopped after the page is opened again, the
  test of the compute units answers in words, and the curves are sharp on a phone.
- AI chat, in the web panel and in the Control Center: the answer shows while the model
  writes it, with its speed, and a button stops it. The reasoning is kept apart, closed. When the engine refuses, its
  reason is shown instead of "HTTP Error 400".
- Web panel, home page: the numbers of the fan card move, the telemetry says when it has
  stopped, a card shows what was changed in the page opened from it, the cards can be
  moved with a finger, and a download or an update of the AI engine is found again after
  the page is opened anew.
- Web panel: turning Wake-on-LAN off lasts after a restart too, and a planned power off or
  restart is shown with its time.
- `install-minecraft-mods.sh` works when it is run with sudo, for the user who called it, and a new version of a mod takes the place of the old one.
- Desktop panel: its words are in the language of the user. They were always English, because the panel is started with a neutral locale for the dates.
- The line shown in games takes clock and watts from the sampler, instead of asking the SMU for them every second.
- `skillfish-theme` and the Bluetooth part of the desktop panel speak all nine languages, not only Italian and English.
- GPU calibration: interrupted halfway, it puts the earlier curve back at once.
- System restore: closing the terminal at the wrong moment can no longer leave the disk without a system.
- A saved map of the compute units that cannot be read turns all of them on, instead of leaving 24.
- The freeze log says the GPU ceiling of our own governor when that is the one in use.
- Status, Tuner and Monitor: the watts of the whole chip are called APU, not GPU.
- Fan: a sensor that comes or goes no longer undoes the ticks not saved yet.
- Monitor: a recording of a whole evening is as quick to look at as a short one.
- Tuner: two knots of the GPU curve can no longer end up on the same clock, which made Apply refuse the curve.
- First start: after a reboot with something still to download, the window follows the new attempt instead of stopping on the result of the one before.
- Tuner: changing a limit or a threshold of the GPU governor no longer restarts it. It reads the new values between two ticks, without letting go of the clock; only a new curve needs a restart.
- Control Center: scrolling a page with the wheel changed the list or the number under the pointer; on the AI page the new level was saved at once. Click one first to use the wheel on it.
- AI page: the window no longer stops for seconds while Studio loads a model.
- Monitor: a recording reaches the disk every five seconds, so the last moments before a hang are there after the restart.
- Tuner, *Advanced*: two settings that our file leaves to the governor were shown at the bottom of their scale, and *Apply* wrote them: the clock then came down 10 MHz at a time instead of 70. If you have pressed *Apply* there, look at *Step* (70) and *Descent confirmations* (3).
- Tuner: power and temperature limits the governor would have ignored without a word are refused; a panel opened again shows the values of now; with the governor off the readings are the ones of the driver, not the last it left.
- Tuner: *Stop* pressed while a CPU test was starting left the load running; a test refused by the system no longer reads *does not hold*.
- Remote Manager: the default Proton chosen with Steam open was lost when Steam closed: the check for an open Steam always answered no. Heroic must be closed too, from both panels.
- Proton: with more than four or five games set to a version of their own, choosing the default added a second one to the Steam settings instead of replacing it.
- Removing a Proton version says how many games are set to it. Its download no longer goes through `/tmp`, which on Debian 13 is memory.
- Starting the HUD when it was already on drew a second panel over the first.
- Turning AI mode on with Heroic open left the system marked *degraded* five minutes later.
- `sudo skillfish-rollback`, `skillfish-cu` and the other commands of the guides answered *command not found* since Debian shortened the path of `sudo`.
- Remote Manager: AI-Ops answers in the language of the page, not always in Italian, and so does the note of the heat rule.
- **Fan control on a new BC-250** drove an output with nothing attached, so the curve had no effect. The output is now the one of the fan that turns, also for who has the wrong one saved, and processor and GPU are the temperatures to start from.
- Control Center with a gamepad: LB, RB and Start no longer change its section while a game is in front, every connected pad works and not only the first, and it no longer wakes up fifty times a second.
- A long snapshot description in Cyrillic could be cut in the middle of a letter, which snapper cannot read back.
- *Test PWM* watches the fan of the output being tested, not the first one that turns.
- A ZeroTier source that is switched off no longer counts as one: the button adds the working one.
- German, French and Brazilian Portuguese speak to the reader in one way only, in the applications, in the Remote Manager and on the website.
- Profiles set the fan without opening its page first.
- ISO: the installer asks once more before it starts writing on the disk.
- ISO: a step of the installer that makes the boot image again ran without its settings, so it did nothing.
- In AI mode the button that brings the desktop back is always in the Remote Manager, even with the AI card off.
- Remote Manager: the *Turbo* and *Crazy* presets named a GPU clock, 2200 MHz, over the 2100 they set; two addresses of the API that no page used, and that moved the GPU to 2200 MHz, are gone.
- Remote Manager: the fan page says when its service is off, instead of *The change was refused*.
- With the fan control off, the daemon says what the board does with the fan, not a curve that is not in charge, and the fan page starts on *Balanced*.
- The Remote Manager window names the account that really exists, not always *skillfish*, and installing Unsloth from the browser works for that account too.
- *System information* speaks all nine languages.
- `skillfish-rollback --list` shows the hour of the clock, as the windows do, and not UTC.
- The list of the emulators describes them in the language of the window, and the name of the ceiling in the Tuner chart is never cut.
- A fan sensor that stops answering means full speed, and the fan is taken back after a sleep.
- An update no longer turns Unsloth back on, nor replaces settings changed by hand.
- Adding a repository or a key never replaces one that is already there.
- A graphics card asleep or a disk taken out no longer keeps the fan at full speed.
- Remote Manager: the heat rule no longer says that the *Stock* preset was applied when it was refused, as on a computer that is not a BC-250.
- `skillfish-memcfg restore` asks the firmware to use the settings it writes back, as `set` does.
- The programs chosen at the first start wait for the network, and try again when a download drops.
- The first-start window stays alive while the password is asked, without a time limit, and a click anywhere on an application ticks it.
- The Console starts at the resolution chosen in the Control Center from the login screen too.
- The CPU tests bring sysbench along: without it every setting was called unstable.
- A GPU calibration cut short never leaves the voltage it was trying behind.
- An unexpected error no longer closes the window it happens in: every application says what went wrong and stays open.
- In AI mode, with no desktop running, a program that crashes no longer leaves the system marked as degraded.
- Monitor: the lines of a chart keep their names when the window is narrow. The Status page no longer shows the processor as if it were the graphics driver.
- Without OpenCL the GPU calibration says so, instead of reporting a hung GPU and raising the voltage to the limit. The program that checks the GPU speaks English.
- **Remote Manager, security**: the description of a program in the web Hub cannot run code in the page; only the pages of the panel give it orders; the password of the remote desktop is no longer on a command line; a program that takes the place of Unsloth Studio is not sent its key; a guest login does not clear the count of failed attempts; changing the panel from its window asks for the password.
- Remote Manager: a GPU curve on trial ends by itself when the page is closed, and stopping the service puts the values being tried back.
- Remote Manager: the test of the compute units was cut before its end and left the GPU on 8 of them.
- Remote Manager: a refused change says why, and a saving, a Wake-on-LAN or a desktop that did not work is not reported as done.
- Switching off a repository whose file holds more than one, such as Debian with its security updates, switches all of them.
- **Restore points**: the ones of an update are kept for five updates, those of a new kernel on a count of their own, and starting the machine no longer pushes them out. The boot menu does not offer the ones already deleted.
- Going back after a restore leaves a system that starts, also when the boot menu was written in between; a restored system is not reported as hung, and a kernel still waiting to be installed does not enter it.
- BC-250: the storage heartbeat restarts the board when the disk hangs, and only then. A broken Python would have restarted it for ever.
- **Kernel**: the packages downloaded from GitHub are checked against the sums in our signed archive; a download that drops is taken up again by itself; a kernel that cannot be installed is tried three times, not at every start. The machine switches off at once also while a kernel is being downloaded.
- Turning the CPU P-states off with a full /boot no longer leaves a system that does not start.
- Turning the 8-core unlock off turns off the one before GRUB too.
- The spare copy of GRUB, the one many BC-250 boards start from, is renewed together with GRUB.
- An encrypted disk always shows the question for the passphrase.
- An ISO image that is still in use is not reported as unmounted, and one whose label has accents or Cyrillic opens.
- **Games**: the CPU scheduler set to *While gaming* starts with the game. It never did: GameMode could not write the flag that starts it.
- Our Mesa cannot be turned on for Steam or Heroic alone on a PC or on another kernel, where games would lose the driver or the GPU would hang.
- FreeFG writes the settings of Steam and Heroic whole or not at all, and an installation that stops half way puts them back.
- `skillfish-games-subvolume crea` does not cover a games folder that already holds games, and on a machine with two accounts the games stay with their owner.
- **AI mode** checks that there is a model and an engine before it closes the desktop, and warns when the network belongs to the desktop user only and would go down with it.
- With two users who have Unsloth Studio, the service, AI mode and both panels work on the same one.
- On a PC the engine alone works out how much of the model fits on the graphics card, instead of not starting when it is too large.
- **AI cluster**: a node ran as root and answered the whole network. It now runs with no rights and answers only the board that started it. It is built again when llama.cpp changes, a node that does not start is reported, and a board can be taken out. The window shows the boards again: the service that reads them was never switched on.
- The memory limit of the GPU offers only values that are accepted.
- Emulators are installed one at a time, so that one missing from Flathub does not stop the others. Azahar takes the place of Lime3DS, Vita3K is no longer on Flathub. EmuDeck installs from the window without waiting for an answer nobody could give.
- `skillfish-secureboot --togli` refuses while Secure Boot is on, when the system would not start any more, and explains the right steps.
- Saving a profile with the name of another one asks first.
- An application chosen at the first start and then removed does not come back because another one could not be downloaded. Lutris can use /games.
- The lock screen picture of the user is no longer replaced at every login, a change of theme leaves the photo on another monitor alone, and an update keeps the boot theme chosen by the user.
- `skillfish-repair-desktop` works on systems that are not in English, and with any version of Qt.
- A full disk no longer leaves half a HUD configuration, that is no HUD.
- The HUD does not run what is written in the name of a Bluetooth device.
- The HUD window follows the theme, and opens even when its file is damaged.
- The desktop panel (HUD) no longer disappears now and then when its settings or the theme change: conky could crash while it read its file again, so it is started again instead.
- The list of updates, in the Hub and in the Remote Manager, is there in 2 seconds instead of 22 with 400 packages to update. With a thousand it went over its time limit and said there was nothing. The hourly check no longer keeps a core busy for 20 seconds.
- The desktop panel reads its sensors without starting a program for every number: half the CPU time. The fan of a graphics card is no longer listed among those of the motherboard.
- The help of the game scheduler says what was measured again on this kernel (four runs with and four without): in Cyberpunk the 1% lows rise from 64 to 74 fps, the average does not change.
- Dolby Digital 5.1 can be installed again: it follows WirePlumber 0.5.21, the version now in Debian.
- The clock is set from the network on systems installed from our images: the program that does it was missing.
- Next images: 64-bit Vulkan drivers in the edition for PCs, the CPU P-states of the BC-250 from the first start, tools for NTFS and exFAT disks, power profiles on PCs, no installer left in the menu.

## [26.12.7] — 2026-12-26

- **SkillFish Abyss**, a dark theme next to the brass one.
- AI mode shows the model in use, its speed and the load of the GPU; AI engines use the GPU on every installation (2B model: 32 to 171 tokens per second).
- *Fix Direct3D 12* for GE-Proton 11-19: a corrected copy next to the original, in the Control Center and in the Remote Manager.
- The GPU governor stays within 1075 mV: at 1110 mV the board froze.

## [26.12.6] — 2026-12-24

- The V/F governor and its watchdog no longer give orders to the chip at the same moment, and the watchdog no longer takes a live governor for a dead one.

## [26.12.5] — 2026-12-23

- **Kernel 7.4.0** and **Mesa 26.3.3**. The driver refuses a forced GPU clock without the matching voltage. Debian's NVIDIA 550 driver builds on 7.4.
- Steam games start again after the December client update (the overlay pointed at the old client).
- The Console session recovers when the TV is off at login, and Shutdown powers the machine off.

## [26.12.4] — 2026-12-09

- The BC-250 restarts by itself after a freeze that took disk and network down: a service writes to the disk every ten seconds, and the board restarts when that stops for three minutes. A kernel panic restarts it too.

## [26.12.3] — 2026-12-07

- The snapshot taken at boot waits for the first-boot setup (#147).
- The HUD shows Bluetooth devices also with an adapter plugged in later (#148).

## [26.12.2] — 2026-12-07

- **Kernel 7.3.8**.
- The fan daemon survives a board out of memory (#144).

## [26.12.1] — 2026-12-06

- **Kernel 7.3.7** and **Mesa 26.3.1**, with AMD Anti-Lag in Vulkan games. A board started without a monitor shows a normal picture when one is plugged in.
- Removing FreeFG also deletes the copies of earlier installs, except those that hold files it needs.

## [26.11.4] — 2026-11-21

- Systems installed from the 26.06.5 image receive new kernels again (#137).
- USB network adapters that first show up as a disk are switched over (#136).

## [26.11.3] — 2026-11-15

- **FreeFG**: frame generation, one game at a time, from the Control Center and the Remote Manager.
- The GPU clock sampler no longer writes into the message box the driver uses: the refused sensor tables are gone.

## [26.11.1, 26.11.2] — 2026-11-14

- **Kernel 7.3.4** and **Mesa 26.2.7**.
- Systems installed from the 26.06.5 image: package lists fetched at the first start with a network, recommended packages on again, sound profiles for mini PCs, scanners and printers.
- The Hub lists every APT source, the classic `sources.list` included.
- A second, unsigned copy of our archive left by the 26.06 images is removed.

## [26.10.1 – 26.10.3] — 2026-10-06 / 2026-10-07

- **Kernel 7.2.9** and **Mesa 26.2.4**.
- Dolby Digital 5.1 works with WirePlumber 0.5.18.
- The remote desktop and the launcher work with any user name.

## [26.09] — 2026-09-11 / 2026-09-28

Fifty package releases in a month; what matters of them:

- **SkillFishOS Control Center**: one window for the tuner, games, profiles, fan, monitor, kernels, snapshots, AI, emulators, console and ISO images.
- **Video encoding in hardware** (H.264 and HEVC) on the 40 compute units, and H.265 decoding at 96 frames per second at 1080p.
- **Our Mesa is the driver of the whole system** on the BC-250, with compute queues and FSR 4.
- **AI mode**: the desktop goes off and the memory is left to the model.
- **skillfish-desktop-guard**: an update that would remove KDE Plasma is refused. Discover leaves the system, the Hub takes its place.
- **skillfish-repair-desktop** puts back a desktop an update removed.
- The 8-core unlock happens before the boot loader: one boot instead of two.
- The temperature of the eight GDDR6 chips, and the power of CPU and GPU apart.
- The BC-250 no longer goes to sleep, because it never wakes up (#100).
- PCs that are not a BC-250 no longer carry the board's boot parameters.
- Kernels 7.2.5 and 7.2.6; new kernels reach the systems installed from an ISO (#103).

## [26.06.5 "Aetherium"] — 2026-09-13

Installation images for **BC-250** and **Generic**, with kernel 7.2.5. The applications are chosen at the first start instead of being in the image, and every Flatpak application starts (a folder of the home belonged to root). Notes in [RELEASE-NOTES-26.06.5.md](RELEASE-NOTES-26.06.5.md).

## [26.08 packages] — 2026-08-17 / 2026-08-27

- The thermal guard gives the megahertz back when the board cools down (26.08.65).
- The wallpaper waits for Plasma to answer (26.08.60).

### Packages 26.08.26 — 2026-08-17

Published to both apt mirrors: `skillfishos.com/apt` and GitHub Pages.

#### Fixed
- **The web terminal in Remote Manager returned 404** — Debian's own `ttyd.service` was holding port 7681, so the dashboard's reverse proxy reached a `ttyd` running without the `/terminal` base path. The package now masks `ttyd.service`; the dashboard starts its own with `-b /terminal`, on loopback only.
- **The AI engine pointed at `/root`, which never ships** — `skillfish-unsloth` looked for the Unsloth installation under `/root/.unsloth`, a path that exists on the development board and in no released image. It now finds the real user through `dashboard.json`, the active graphical session, or the first uid ≥ 1000 with an installation, and runs as that user.
- **The package shipped a systemd unit nobody ever enabled** — `skillfish-unsloth.service` was installed and left alone. On the board it looked healthy only because it had been enabled by hand months earlier, and the ISO inherits that state by cloning the board, so every test passed while an `apt` install got the unit file and no service. `skillfish-ai-panel` now has its own postinst, and a build-time check refuses to produce the `.deb` if that postinst stops enabling the unit.
- **"Unsloth is not installed" is no longer treated as a failure** — the launcher exited 1, and the unit has `Restart=on-failure`: enabling it on a machine without Unsloth would have restarted it every ten seconds until systemd gave up. It exits 0 and systemd leaves it `inactive (dead)`.
- The engine binds `127.0.0.1` instead of `0.0.0.0`.

#### Added
- `skillfish-unsloth-update` — Unsloth releases often; this runs the official installer as the real user, removes the desktop entry it drops on every install, restarts the service and prints the version before and after.

### Repository — 2026-08-17

- **The release tooling is now public** (`repo-server/bin/`) — `skillfish-rilascio`, `skillfish-carica-ovh`, `skillfish-archivia` and `skillfish-stat-sourceforge` ran only on the services container and existed nowhere else. None contains a credential; each reads `~/.skillfishos/*.env`, and the templates are next to the scripts. The signing key deliberately stays out: putting it in a CI secret is a decision to take on purpose, not to slip into a workflow.
- `scripts/pubblica-sito.py` — the website deploy step was not versioned at all. It refuses to upload a build with no CSS, never deletes anything on the server, and verifies the live pages afterwards.
- `scripts/sincronizza-ghpages.py` takes the version as an argument — it had it written in twice, so the next release would have stopped with "not the expected version" and, if it had not, committed a message describing the previous one.
- `skillfish-battletron-reconnect.sh` reads `/etc/skillfish/battletron.conf` instead of a single hard-coded controller MAC address.

### Website — 2026-08-17

- News announces 26.06.4 in Italian, English, Polish and Ukrainian; the 26.06.3 entry now carries a withdrawal notice.
- Statistics refresh every 30 minutes instead of every 1 to 24 hours, and downloads are split by SkillFishOS version.
- Gallery: two entries showed the top of the same Tuner window, one of them old enough to advertise presets that no longer exist. One is replaced with the lower half — CU grid, the eight unlocked cores, VRAM allocation and fan control.

## [26.06.4 "Aetherium"] — 2026-08-16

Editions: **BC-250** (`7.1.7-skillfishos`) and **Generic** (`7.1.7-skillfishos-generic`).

### Fixed
- **The installer no longer reboots the board mid-installation** (#31) — `skillfish-core-unlock` ran at `sysinit.target` on every boot, including inside the live session, and deliberately reboots after writing the SMU core-presence mask. On real hardware the board restarted seconds after start-up and, if that landed while Calamares was copying, the installation died. Reported by a user on 26.06.3; both reported symptoms ("installer crashes", "board reboots once at first boot") were the same cause. **The 8-core unlock is now off by default and opt-in** via a switch in SkillFishOS Tuner, guarded by `ConditionKernelCommandLine=!boot=live` and a marker file. Upgrading preserves the unlock for anyone already using it. ⚠️ It was never caught because every install test ran in a VM, where the SMU write fails and the reboot never happens.
- **Btrfs installs boot** (#12, reopened) — the real cause: Calamares copies with `rsync -aHAXS`, and that `S` is `--sparse`, so the 512 zero bytes at the end of `vmlinuz` became a hole. On Btrfs a hole has no extent, the map ends one block short of the declared size with no `eof` flag, and GRUB stops with "premature end of file". The 26.06.3 repair rewrote the files with `cp --reflink=never` but **without** `--sparse=never`, and GNU `cp` reproduces the hole faithfully — so it repaired nothing for six days. The CI guard meant to catch this searched for a string present in the broken version too, and passed either way. The repair now verifies its own result.
- **SSH works on a fresh install** — host keys are stripped from the image on purpose, but `skillfish-sshd-keygen` was not enabled, so `sshd` failed forever with "no hostkeys available". Five other services were in the same state (core unlock, freeze check, GPU clock sampler, Wake-on-LAN, first-boot snapshots): `systemctl enable` from a package postinst does not take effect in the live-build chroot. They are now enabled by a hook that **verifies the symlink exists** and fails the build otherwise.
- **A third-party sensor module can no longer abort the installation** — `nct6687d` failed to build, `dpkg-reconfigure` returned non-zero and Calamares gave up *before* writing the bootloader. That step now tolerates the failure but still demands an initrd.
- **The `nct6687` module builds** (#30) — its `Kbuild` file, which is where the upstream project keeps `obj-m`, was never copied. Without it `make` finds nothing to compile and exits **successfully** while DKMS reports failure. The hook now also unregisters the module if no `.ko` is produced, so a broken module cannot make every future kernel upgrade fail.
- **The initrd is zstd-compressed**, not gzip — the `zstd` binary was missing from the image.
- **Third-party code without a licence is no longer shipped** — `bc250_memcfg` and `bc250-cu-ref` are excluded from the images; the memory-split tool is our own `skillfish-memcfg` (GPL-3.0).

### Changed
- The live session of the live-build image: X11 instead of Wayland, no screen lock (it asked for a password nobody could know), and an *Install SkillFishOS* icon on the desktop. All three came from one wrong assumption — that the live user is called `live`, when live-build names it `user`.
- The ISO boot menu carries SkillFishOS branding instead of "Debian GNU/Linux none (sid)".

## [26.06.3 "Aetherium"] — 2026-08-10

Editions: **Generic** (`7.1.7-skillfishos-generic`, any x86-64 PC) and **BC-250** (`7.1.7-skillfishos`). The Slim edition is not part of this release: it was a third kernel flavour of the 7.0.11 series and has not been rebuilt for 7.1.7.

### Added
- **Ukrainian in every native app** — 292 strings across the hub, tuner, monitor, kernel manager, remote manager and AI panel, alongside cyryllo's Polish. The AI panel had an empty Polish dictionary and now has both languages. **The Ukrainian is not a native speaker's work** and wants the same review the Polish received.
- **All 8 CPU cores unlocked** (`skillfish-base`) — the BC-250 ships as 6c/12t because two of its eight Zen 2 cores are switched off by product configuration, not by defect (the presence mask reads a symmetric `0x77` on virtually every board). `skillfish-core-unlock` writes that mask through the SMU at boot and warm-reboots once, bringing the board up as **8c/16t**. No modified BIOS required. It refuses any non-`0x77` mask — a different pattern suggests a real harvest of defective cores — and only reboots after confirming the write, so it can never loop. Verified on hardware: 16 threads, zero MCEs under stress. Credit to [rw-r-r-0644/bc250-core-unlock](https://github.com/rw-r-r-0644/bc250-core-unlock).
- **CPU frequency scaling** (`skillfish-acpi-pstates`, in `skillfish-base`) — the board's firmware exposes no `_PSS` objects, so Linux had no cpufreq interface at all. An SSDT injected through GRUB's early initrd gives `acpi-cpufreq` with 8 P-states (800–3200 MHz), the usual governors including `schedutil`, and working C-states. Idle drops from ~1400 MHz to 800 MHz while the peak is unchanged (~3500 with the SMU overclock — the table's frequency labels don't cap the hardware). Only enables itself on an actual BC-250, and `skillfish-acpi-pstates disable` reverses it.
- **Unsloth Studio as the AI engine** (`scripts/install-unsloth.sh`) — runs GGUF models through llama.cpp's **Vulkan** backend, the only GPU-accelerated path on gfx1013, and serves both a chat UI and an OpenAI-compatible API from one native service. Measured on the board with Qwen3-1.7B Q4_K_M: **210 tok/s** generation and 157 tok/s prompt, against 41 and 9 CPU-only. The dashboard detects the engine and proxies its UI behind the PAM login. The Ollama + Open WebUI stack keeps working where it's already installed.
- **Efficient tuner preset** (1850 MHz @ 950 mV) — with all 40 CUs enabled, asking for 2200 MHz buys ~3% frames for 10 °C and 18 W, and the clock throttles back to ~1859 MHz anyway. 1850 holds, runs 10 °C cooler and is now the first preset offered.
- **Polish and Ukrainian** on the website — full UI translation under `/pl` and `/uk`; the documentation stays in English for now.
- `scripts/install-minecraft.sh` and `scripts/install-minecraft-mods.sh` — official Mojang launcher (the .deb needs repackaging: it declares dependency names that no longer exist on sid) plus Fabric with Sodium, Lithium and FerriteCore.

### Fixed
- **Desktop HUD after the core unlock** — `amdgpu` reports a bogus GPU clock once the cores are unlocked (~100 MHz at idle instead of 350). `skillfish-gpu-freq-sampler` reads the SMU's own getter, which stays correct, and the HUD now shows 16 CPU bars instead of 12. Existing per-user HUD configs are migrated in place, and only when they still match what we shipped.
- **Blank icons** (`skillfish-theme` 26.06.1) — 93 icons in the steampunk theme referenced gradient ids belonging to a *different* icon. Older qtsvg tolerated the dangling reference; since 6.10.2-9 Qt refuses to paint those elements, so they rendered as empty frames. Also, the theme is now a package at all: it used to live only in the ISO filesystem, so fixes could never reach installed systems.
- **Installed systems boot again on btrfs** (#12) — the kernel and initrd written by the installer had an extent map that didn't cover the declared file size: the last extent was missing its `eof` flag, so GRUB read the extent tree, stopped where it ended and gave "premature end of file". Linux read the same file without complaining, which is why it only showed at boot. `skillfish-fix-boot-extents` rewrites them after installation. **This fix did not work** and the defect survived into 26.06.3: see 26.06.4, where the actual cause (`rsync --sparse` punching a hole into the tail of vmlinuz) and the actual flag (`--sparse=never`) are described. `/boot` stays inside btrfs, so snapshots still cover it and rollback still works.
- **No more `grub rescue>` on the first boot** (#20) — with `installEFIFallback` Calamares copies shim and grubx64 into the removable EFI path but not the `grub.cfg` stub that sits beside them, so the GRUB started from there had a prefix that resolved nothing. The installer now runs `grub-install --removable` as well, which writes a self-contained `BOOTX64.EFI`. This is why the bug hit ext4 and btrfs alike.
- **SSH accepts a password again** — a fresh install refused with "allowed types: ['publickey']". eggs strips `PermitRootLogin` and `PasswordAuthentication` from `sshd_config` and appends `PasswordAuthentication no`. A drop-in under `sshd_config.d/`, which is included at the *top* of the file, now wins: OpenSSH keeps the first occurrence of a directive. Root stays key-only, by OpenSSH's own default.
- **The overclock button in the Tuner works on installed systems** — `skillfish-tuner-helper` had `/root/bc250_smu_oc/...` written into it, and eggs excludes `/root` from the image, so those tools existed on the development board and nowhere else: the button failed silently for every user. It now resolves them from `/opt`. Overclocking *at boot* was unaffected, which is why nobody noticed.
- **The AI setup wizard no longer crashes** — its install step filled `self.steps` while the runner read `self._queue`, an attribute nothing created, so pressing "Install" raised `AttributeError`. Invisible on any machine where the engine was already installed.
- **Polish is actually selectable** — the translations have shipped for months, but the image only generated the `en_US` and `it_IT` locales. Without a generated locale KDE doesn't offer the language and SDDM doesn't list it, so Polish was present in the code and unreachable in practice. `skillfish-base` now generates `it_IT`, `en_US`, `pl_PL` and `uk_UA`.
- **The SkillFishOS wallpaper is the actual wallpaper** — the look-and-feel pointed `Image=` at a bare PNG, where Plasma expects a wallpaper *package* (a directory with `metadata.json` and `contents/images/`); handed a file it silently falls back to its own default. It also shipped from nowhere: no package owned it. It is now a proper package inside `skillfish-theme`.
- **The installer shows the right version** — the release string was written by hand in seven places and they had drifted: `os-release` said 26.06.2, `lsb-release` and `/etc/issue` said 26.06, and the two Calamares branding directories disagreed with each other. Calamares selects `branding: eggs`, so the installer was showing 26.06 while the installed system called itself 26.06.2. `scripts/set-release-branding.sh` now sets all of them at once. "Known issues" in the installer also pointed at the penguins-eggs issue tracker rather than ours.
- **The media no longer ships the developer's overclock** — the image is built from the live system, so `/etc/bc250-smu-oc.conf` went in as-is: a profile tuned for one particular chip, applied to every board that installs it. The build script now swaps in the safe 3500 MHz profile for the duration of the build and reads it back out of the finished squashfs to prove it.

### Changed
- **Kernel 7.1.7** — the 7.0 series is end of life. Same tuning; the BC-250 patches apply cleanly. Two flavours were rebuilt, generic and BC-250: the slim one has not been. Performance measured within ±2% of 7.0.11 on both CPU and Vulkan workloads: this is a maintenance move, not a speed one.
- **The image is 4.6 GB, down from 10.2** — and the cause was not what it looked like. Mounting both images and diffing them showed `/var/lib/systemd` had grown by 3.10 GB: five core dumps left by emulator testing, one of them 1.6 GB. systemd's defaults keep dumps up to 10% of the disk with no per-file limit, and the image is built from the live system. A cap now ships in `coredump.conf.d`. The rest: squashfs now uses `-comp xz -Xbcj x86 -b 1M` (measured 13% smaller than plain xz on binaries — and note that eggs picks compression from a `produce` flag, not from `eggs.yaml`), eggs' own exclude list had `var/cache/* var/lib/aide/*` on a single line, which mksquashfs reads as one pattern and never matches, and the LLVM/Rust development toolchain no longer ships.
- **Docker is gone** — it ran exactly one container, dockge, whose stack directory was empty: it had nothing left to manage once the AI moved to native Unsloth. That was a daemon at every boot, a `docker0` bridge, iptables rules and a container-management panel listening on `0.0.0.0:5001`. The Ollama code paths went with it, in both the dashboard and the AI panel.
- **Steam ROM Manager and Sober are no longer preinstalled** — 18 MB of Sober kept 1.1 GB of GNOME runtime alive, and Steam ROM Manager was the last application on the freedesktop 24.08 generation, worth 1.65 GB of runtime by itself. Both are one click away in the software store.

## [26.06.2 "Aetherium" — media respin] — 2026-07-11

A maintenance respin of the 26.06 "Aetherium" media, fixing four community-reported bugs (thanks to **@SwiatLinuksa**). Same three editions and kernel family (`7.0.11-skillfishos` ×3 flavours). Existing installs get the app fixes via `apt full-upgrade` — no reinstall needed; the ISO fixes (locale, installer) only matter for fresh installs.

### Fixed
- **Language no longer stuck on Italian** (#11) — a hardcoded locale in `/etc/environment` overrode the language chosen at install / in KDE, leaving the SkillFishOS apps and game launchers in Italian on English (and other) systems. The installed system now honours the chosen language; the language is set solely by `/etc/default/locale`.
- **On-device AI uses the GPU out of the box** (#14) — the AI setup wizard's generated `compose.yaml` was missing the GPU flags, so Ollama fell back to slow CPU inference. It now sets `OLLAMA_VULKAN=1` + `OLLAMA_IGPU_ENABLE=1` (plus flash-attention and a 30-minute keep-alive). Shipped as `skillfish-ai-panel` 26.06.5.
- **SkillFish AI starts on the first try** (#13) — the setup wizard now adds the user to the `docker` group and runs the first stack start as root (`pkexec`), so it no longer fails with a Docker permission error before the user re-logs in.

### Hardening
- **Sturdier install/boot** (for #12) — the installer now also writes the removable EFI fallback bootloader (`\EFI\BOOT\BOOTX64.EFI`), which the BC-250's firmware often boots from, and uses an explicit GRUB-safe Btrfs subvolume layout (`@`, `@home`, `@cache`, `@log`).

### Also updated
- The media capture the latest **SkillFishOS Remote Manager** web dashboard, the web **Tuner** (temperature→fan% curve editor, named CU/WGP profiles, CPU core map, GPU/CPU "find my max" wizards) and the full web **Hub** app store with a featured "App SkillFishOS" section.

## [26.06.1 "Aetherium" — media respin] — 2026-06-10

### ISOs
Three refreshed installable editions — **BC-250**, **Generic x86-64** and **Slim (BC-250)** — published on SourceForge as `SkillFishOS-26.06.1-Aetherium-<Edition>-amd64.iso` (with SHA-256 checksums). Same kernel family (`7.0.11-skillfishos` ×3 flavours) as 26.06; the respin exists because the original media shipped the old Tuner whose **Turbo/Crazy presets pointed the GPU at 2230 MHz @ 1000 mV**, an undervolted combination that can hard-freeze the board. Out of the box the new media include:
- the **safe GPU presets and multi-point voltage curve** (max 2200 MHz @ 1000 mV) and the safe **Stock CPU profile** (3500 MHz);
- **`skillfish-base`**: the SP5100 **hardware watchdog** (auto-reboot on hard hangs) and the boot-time **freeze detector** with desktop notification;
- **`skillfish-console`**: the SteamOS-style **"SkillFishOS Console (Big Picture)"** login session (and the PATH fix that made the old session bounce back to login);
- the full updated app suite: Tuner 26.06.8 (find-my-max wizards CPU+GPU, "My silicon" panel), Hub 26.06.9, Monitor 26.06.5 (REC), Kernel Manager 26.06.1, AI 26.06.4 — each with its MetaInfo app page.

Existing 26.06 installations get everything via `apt full-upgrade` — no reinstall needed.

### Added
- **`skillfish-base` 26.06 (new package)** — the safety net: enables the AMD SP5100 **hardware watchdog** (the board reboots itself on a hard hang instead of needing a physical power-cycle) and a boot-time **freeze detector** that logs an unclean previous shutdown and notifies the desktop user that their overclock/undervolt profile may be unstable.
- **`skillfish-console` 26.06 (new package)** — a SteamOS-style **"SkillFishOS Console (Big Picture)"** session on the SDDM login screen: boots straight into Steam's gamepad UI inside gamescope; quitting Steam returns to the login screen. (Also fixes the pre-existing session, which called a bare `gamescope` not on SDDM's PATH and silently bounced back to login.)
- **Tuner 26.06.7/26.06.8** — **"Find my max" wizards for CPU and GPU** (stepped benchmark-and-rollback validation that applies the highest stable point for *your* board), a **"My silicon" status panel** (validated profile + freeze counter + one-click sharing), and the **silicon-lottery community database** (prefilled GitHub issue reports, zero backend).
- **Monitor 26.06.5** — **REC** button: record telemetry to CSV (`~/SkillFishOS-benchmarks/`) with min/avg/max stats on stop.
- **Hub 26.06.9** — 24-hour on-disk cache for ODRS ratings (faster launches, stars work offline).
- Infrastructure: a third APT mirror on **SourceForge Project Web**, an **`aetherium-proposed`** staging suite, CI that **builds every package from git and verifies the packaged content**, ruff + shellcheck quality gates, encrypted SFTP deploys, an off-site backup of the repo signing key, and GitHub Discussions.

### Safety
- **Hard-freeze root cause fixed**: the BC-250 hard-froze on **2230 MHz @ 1000 mV** (undervolted — community data says 2230 needs 1000–1060 mV) and on a persistent **4000 MHz @ -36** CPU profile. Presets now cap the GPU at the validated **2200 MHz**, the helper **clamps** any undervolted >2200 request, applying a 4000-class preset warns it is benchmark-only, and CPU tests are **crash-safe** (the on-disk config keeps the last-known-good values while a candidate is benched, so a freeze mid-test can no longer create a reboot loop).
- **SkillFishOS Hub** (`skillfish-hub` 26.06.7) reborn as a Discover-style software centre: sidebar layout (Explore / Categories / Installed / Updates / Sources) with search, category browsing with AppStream icons and descriptions, and install/remove/update across **APT + Flatpak + Snap**. Software sources can be added/removed/enabled (APT deb822 repos with optional signing key; Flatpak remotes), and a single "Update all" applies updates from every backend. Privileged APT/repository actions run via `skillfish-hub-helper` (pkexec).
  - **Discover-style app pages**: a hero (96 px icon, title, developer, summary, star rating, Install / Remove / Open) over a metadata strip (source · version · size · licence · sandbox + website link), a full-width **screenshot carousel** with arrows and dots, then description, "What's new", permissions and ODRS reviews.
  - **Sidebar sub-categories** that expand/collapse under each top category (with a disclosure caret and an "All" entry), matching Discover; clicking the open category collapses it again.
- **In-distro app catalogue (MetaInfo)**: each SkillFishOS app now ships its own `/usr/share/metainfo/*.metainfo.xml` plus local screenshots, so the Hub (and any AppStream client) shows full app pages for **Tuner, AI, Monitor, Kernel Manager and Hub** themselves — bundled into `skillfish-tuner` 26.06.4, `skillfish-ai-panel` 26.06.4, `skillfish-monitor` 26.06.4, `skillfish-kernel-manager` 26.06.1 and `skillfish-hub` 26.06.7.
- **GPU governor "Performance" mode** in the **Tuner** (`skillfish-tuner` 26.06.5): a *Balanced / Performance* toggle in the GPU section. Performance lowers the `cyan-skillfish-governor` load-target so the GPU **holds its top safe-point under any gaming load** (still idling to 350 MHz on the desktop). Measured on the Black Myth: Wukong benchmark (1080p): **100 → 111 FPS average (+11%)**, 92 → 102 FPS on the 5% slowest frames. Default stays Balanced.

### Changed
- **Kernel Switch → Kernel Manager** (`skillfish-kernel-manager`, replaces `skillfish-kernel-switch`): besides choosing the boot kernel (default / boot-once), it now lists every installed kernel with flavour, size and running/default badges, and can **completely uninstall** a kernel (`apt purge` image + headers + modules) so kernels don't pile up. Guardrails: never removes the running kernel or the last remaining one, and moves the GRUB default off a kernel before removing it; a confirmation dialog shows the packages removed and the space freed.

### Fixed
- Hub: clicking a category no longer freezes the window — the sidebar rebuild is deferred so it never deletes the button mid-click.
- Hub: three async view-clobber races fixed with a per-view token — a slow **search**, **updates check** or **snap-category** fetch can no longer overwrite the view after the user has navigated elsewhere (e.g. searching right after opening a category now shows the search results, not the category).
- Hub: starting a search now clears any selected category/sub-category highlight (Discover behaviour), and duplicate Flatpak remotes (system + user) are de-duplicated in Sources.
- Cleared all CodeQL code-scanning alerts (file-not-closed, empty-except, unused-import, a duplicate `closeEvent`, and two overly-permissive `chmod`s) across the native apps.
- **GPU hard-freeze on clock transitions** (BC-250): the default governor voltage curve used a 2-point line topping out at **2230 MHz @ 1000 mV**, which is *undervolted* — abrupt clock transitions there could hard-hang the whole machine. The Tuner now writes a **smooth multi-point curve** (`350/700, 1500/900, 2000/1000, 2200/1000`), caps the GPU max at the validated-stable **2200 MHz @ 1000 mV**, and reloads the governor gently (stop → settle → start) to avoid the abrupt SMU jump.

## [26.06 "Aetherium"] — 2026-06-07

### Kernel
- Updated the custom `linux-tkg` kernel to **`7.0.11-skillfishos`** (BORE, GCC `-O3`, 1000 Hz, NTsync + fsync, BC-250 patches: 350–2230 MHz clock unlock, 40-CU unlock, RDSEED boot-spam silenced).
- Now built in **three flavours**: **main** (`-march=znver2`, BC-250), **generic** (`-march=x86-64`, PCs & VMs) and **slim** (BC-250-only, lean module set).
- Published as GitHub Release `kernel-7.0.11-skillfishos`, and installable from the APT repo via the `skillfishos-kernel` wrapper (postinst fetches the full 152 MB `.deb` out-of-band, sidestepping GitHub Pages' 100 MB limit and the dpkg-in-postinst deadlock).

### ISOs
- Three installable editions for 26.06 "Aetherium" — **BC-250**, **Generic** and **Slim** — each ~6.2 GB, captured with penguins-eggs and verified to boot the matching kernel.
- Calamares installer now shows the release name **"SkillFishOS 26.06 Aetherium"** instead of the build date.
- First-boot service creates the Btrfs `.snapshots` subvolume and configures Snapper + grub-btrfs, so rollbacks appear in GRUB after the first updates.
- Published to **SourceForge Files** under `26.06-Aetherium/`.

### Apps (all shipped as updatable `.deb`s from the `aetherium` repo)
- **New — SkillFishOS Hub**: a native software centre that installs and updates SkillFishOS packages from our signed APT repo.
- **New — SkillFishOS Kernel Switch**: pick the boot kernel (set default / boot once) from a themed GUI.
- **New — SkillFishOS Monitor**: standalone live temperature / frequency / voltage / fan charts (extracted from the Tuner).
- **New — SkillFishOS menu**: a dedicated "SkillFishOS" submenu (via the `X-SkillFishOS` desktop category) that groups every native app.
- **AI Panel**: first-run setup wizard (installs the stack, picks a model from 38 options ≤14B), hardware readout (CPU/GPU/VRAM/RAM) and a shared-memory slider.

### Fixed
- **Apps would not launch from the KDE menu** — two distinct bugs:
  - desktop entries used a relative `Exec=`; KDE's launcher (KIO) has no `/usr/local/bin` on PATH, so it failed with *"Cannot find the program"*. All entries now use the absolute `/usr/local/bin/…` path.
  - `main()` called `Widget().show()` without keeping a Python reference, so the top-level window was garbage-collected immediately and stayed 1×1 / unmapped (invisible). Fixed by holding the reference and raising the window.
- **Monitor crash (SIGSEGV)** — `paintEvent` could leave a `QPainter` active on teardown; rewritten with a `begin()`-checked painter + `try/finally`, sensor sampling moved to a worker thread, and graceful `closeEvent` / SIGTERM shutdown.
- **Branding** — `os-release` no longer reverts to Debian on `apt upgrade` (dpkg-divert); KDE "About this system" shows *SkillFishOS 26.06 Aetherium*.

### Infrastructure
- Signed **`aetherium`** APT repository live at <https://mtsistemi.github.io/SkillFishOS/> (amd64 + i386), end-to-end update flow validated (`apt upgrade` pulls new kernel and app versions).
