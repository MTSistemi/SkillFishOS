import fcntl
import os
import struct
import time
from typing import Optional


class Bc250PciTransport:
    def __init__(self, bdf: str, use_flock: bool = False):
        self._config_path = f"/sys/bus/pci/devices/{bdf}/config"
        self._use_flock = use_flock
        self._fd: Optional[int] = None
        self._patience = 1.0

    def open(self) -> None:
        if self._fd is None:
            self._fd = os.open(self._config_path, os.O_RDWR | os.O_CLOEXEC)

    def close(self) -> None:
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None

    # SkillFishOS change, see UPSTREAM.md. An SMN access is TWO config writes: the
    # address into 0xB8, the value into 0xBC. Upstream takes the flock around each
    # one, so another program can land in between and our value goes to ITS
    # register. The lock now covers the pair, as in our GDDR6 reader and in
    # skillfish-core-unlock, which lock the same file.
    #
    # It is waited for one second at most, and then not again until it has been free
    # at least once: an operation is thousands of accesses. Any user can open this file for reading
    # and hold the lock, and nobody holds it for more than a few microseconds with
    # good reason: waiting for ever would hang the CPU settings at boot.
    def _lock(self) -> None:
        if not self._use_flock or self._fd is None:
            return
        while True:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self._patience = 1.0
                return
            except BlockingIOError:
                if self._patience <= 0:
                    return
                before = time.monotonic()
                time.sleep(0.0005)
                self._patience -= time.monotonic() - before

    def _unlock(self) -> None:
        if self._use_flock and self._fd is not None:
            fcntl.flock(self._fd, fcntl.LOCK_UN)

    def read_config32(self, offset: int) -> int:
        if self._fd is None:
            raise RuntimeError("transport not opened")
        data = os.pread(self._fd, 4, offset)
        if len(data) != 4:
            raise OSError("short PCI config read")
        return struct.unpack("<I", data)[0]

    def write_config32(self, offset: int, value: int) -> None:
        if self._fd is None:
            raise RuntimeError("transport not opened")
        if os.pwrite(self._fd, struct.pack("<I", value), offset) != 4:
            raise OSError("short PCI config write")

    def read_smu_reg(self, reg: int) -> int:
        self._lock()
        try:
            self.write_config32(0xB8, reg)
            return self.read_config32(0xBC)
        finally:
            self._unlock()

    def write_smu_reg(self, reg: int, value: int) -> None:
        self._lock()
        try:
            self.write_config32(0xB8, reg)
            self.write_config32(0xBC, value)
        finally:
            self._unlock()
