# The Secure Boot key of SkillFishOS

Only the **public** part is here, and it is meant to be public: anyone can use it to
check that a SkillFishOS kernel is really ours, and users need it to register the key
in their firmware.

    SkillFishOS-SB.crt   certificate in PEM format, for sbverify --cert
    SkillFishOS-SB.cer   the same in DER format, the one MokManager wants

## The private key is not here, and must never end up here

It is in `/root/.skillfishos-secureboot/SkillFishOS-SB.key` on the machine that signs,
with mode 600. It has to be guarded like the signing key of the apt archive: if it is
lost, whoever registered our key in their firmware stops receiving kernels that the
firmware accepts.

## What it is for

With Secure Boot on, as almost every PC leaves the factory, a kernel that nobody has
signed is refused by the shim and the machine does not boot. It is issue #53. The
kernel signed with this key boots, after the user has registered it once with
MokManager.

Tried on 26/08/2026 in a virtual machine with Secure Boot on and the Microsoft keys in
the firmware: at the same GRUB prompt the unsigned kernel was refused with
"Verification failed: Security Policy Violation" and the signed one was loaded without
an error.

## How to sign

    kernel-build/scripts/firma-kernel.sh /root/linux-tkg/DEBS/linux-image-*.deb

It can be run again: a package already signed is left alone, so there is no risk of
stacking two signatures.

`scripts/publish-kernel.sh` refuses to upload an unsigned kernel, and says which
command to run. Without that guard the rule would last as long as someone remembers it.

## A trap, measured

`sbverify --list` **exits 0 even when there is no signature**: it prints "No signature
table present" and does not complain. A check written on the exit code declares
anything "signed". Look at the text, not at the code.
