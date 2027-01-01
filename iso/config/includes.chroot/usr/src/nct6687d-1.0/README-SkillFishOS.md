# nct6687d, the fan sensor

The module that reads and drives the fan of the BC-250. It is kept here, and not
downloaded on the fly, for two reasons found on 12/09/2026 while building the first
image from the VM:

- upstream (Fred78290/nct6687d) has no release at all: the address of the .deb has
  always answered 404, so the sources were used anyway;
- and today's source does NOT build with our 7.2.5 kernel. This copy does: it is the
  one running on our boards, with two fixes of ours from 18/08/2026, when 7.2 broke
  the build.

## What we changed from upstream

Since kernel 7.2 `<linux/string.h>` no longer comes in by a side door, and the kernel
builds with `-Werror` on implicit declarations, so:

- the include of `<linux/string.h>` is explicit;
- `strncpy()` became `strscpy()`. In 7.2 `strncpy` is only named in string.h, as a
  replaced function: without this change the module does not build. `strscpy` does
  exactly the same here (it truncates and always terminates) and has existed for
  years, so the source is good for 7.1.7 too.

Eleven lines in all. If one day upstream takes them, this folder can go back to being
a clean copy.

Without this module the fan stays on the firmware's curve: no curve, no anticipation,
no control from the Control Center.

⚠️ And the right module is `nct6687`, not `nct6683`: the stock one accepts the PWM
commands and silently does not carry them out.

Licence GPL-2.0, see LICENSE in this folder.
