#include <efi.h>

#ifndef NULL
#define NULL ((void *)0)
#endif

// The same address as skillfish-core-unlock, the service inside the system: read from the CPU and
// passed to the SMU it is the one proven on real boards (the SMU also knows it as 0x0115A870).
#define MASK_REG 0x0005A870
// The mask of a normal BC-250, two cores off. Any other value is a different harvest: the
// missing cores may be broken, and the service inside the system leaves them alone too.
#define MASK_STOCK 0x77
#define MASK_ALL 0xFF
#define MSG_WRITE_FF 0x98
#define Q3_CMD 0x03B10A20
#define Q3_RSP 0x03B10A80
#define Q3_ARG 0x03B10A88

// Set to 1 to halt the system after successful warm reboot validation instead of booting OS
#define TEST_MODE 0

// How many resets in a row we may ask for without ever finding the 8 cores. The mask normally
// survives the warm reset. On a board where it does not, every start would find 0x77, write and
// reset again: for ever, before the boot menu. After MAX_RESETS this program steps aside, until
// a start finds the 8 cores on.
#define MAX_RESETS 2
#define VAR_NV_BS 0x00000003 // EFI_VARIABLE_NON_VOLATILE | EFI_VARIABLE_BOOTSERVICE_ACCESS
#define EFI_ERROR_BIT ((EFI_STATUS)1 << (EFI_WORD_SIZE - 1))

// Freestanding helper routines for compiler intrinsic calls
void *memcpy(void *dest, const void *src, UINTN n) {
    unsigned char *d = (unsigned char *)dest;
    const unsigned char *s = (const unsigned char *)src;
    while (n--) {
        *d++ = *s++;
    }
    return dest;
}

void *memset(void *s, int c, UINTN n) {
    unsigned char *p = (unsigned char *)s;
    while (n--) {
        *p++ = (unsigned char)c;
    }
    return s;
}

// Direct PCI config space access helpers (Bus 0, Device 0, Function 0)
#ifdef HOST_TEST
// tests/test_coreunlock_efi.py compiles this file for the host, with a pretend SMU
void outpd(unsigned short port, unsigned int val);
unsigned int inpd(unsigned short port);
#else
static inline void outpd(unsigned short port, unsigned int val) {
    __asm__ __volatile__("outl %0, %1" : : "a"(val), "Nd"(port));
}

static inline unsigned int inpd(unsigned short port) {
    unsigned int val;
    __asm__ __volatile__("inl %1, %0" : "=a"(val) : "Nd"(port));
    return val;
}
#endif

unsigned int smn_rd(unsigned int reg) {
    outpd(0xCF8, 0x80000000 | 0xB8);
    outpd(0xCFC, reg);
    outpd(0xCF8, 0x80000000 | 0xBC);
    return inpd(0xCFC);
}

void smu_wr(unsigned int reg, unsigned int val) {
    outpd(0xCF8, 0x80000000 | 0xB8);
    outpd(0xCFC, reg);
    outpd(0xCF8, 0x80000000 | 0xBC);
    outpd(0xCFC, val);
}

unsigned int smu_rd(unsigned int reg) {
    return smn_rd(reg);
}

int is_done(unsigned int status) {
    return (status == 0x01 || status == 0xFF || status == 0xFE || status == 0xFD || status == 0xFC);
}

int send_msg(EFI_SYSTEM_TABLE *SystemTable, unsigned int msg, unsigned int arg) {
    int timeout = 2500;
    while (!is_done(smu_rd(Q3_RSP)) && timeout > 0) {
        SystemTable->BootServices->Stall(2000);
        timeout--;
    }
    if (timeout <= 0) {
        return -1;
    }
    smu_wr(Q3_RSP, 0);
    smu_wr(Q3_ARG, arg);
    smu_wr(Q3_ARG + 4, 0);
    smu_wr(Q3_CMD, msg);
    
    timeout = 2500;
    while (timeout > 0) {
        unsigned int st = smu_rd(Q3_RSP);
        if (is_done(st)) {
            return (int)st;
        }
        SystemTable->BootServices->Stall(2000);
        timeout--;
    }
    return -2;
}

void print(EFI_SYSTEM_TABLE *SystemTable, UINT16 *str) {
    SystemTable->ConOut->OutputString(SystemTable->ConOut, str);
}

void print_hex(EFI_SYSTEM_TABLE *SystemTable, unsigned int val) {
    UINT16 buf[11];
    buf[0] = '0';
    buf[1] = 'x';
    for (int i = 7; i >= 0; i--) {
        unsigned int digit = (val >> (i * 4)) & 0xF;
        buf[9 - i] = (digit < 10) ? ('0' + digit) : ('A' + (digit - 10));
    }
    buf[10] = '\0';
    print(SystemTable, buf);
}

void print_hex_byte(EFI_SYSTEM_TABLE *SystemTable, unsigned char val) {
    UINT16 buf[5];
    buf[0] = '0';
    buf[1] = 'x';
    for (int i = 1; i >= 0; i--) {
        unsigned char digit = (val >> (i * 4)) & 0xF;
        buf[3 - i] = (digit < 10) ? ('0' + digit) : ('A' + (digit - 10));
    }
    buf[4] = '\0';
    print(SystemTable, buf);
}

static UINT16 count_name[] = L"SkillFishUnlockResets";
static EFI_GUID count_guid = {0x5b1f7c52, 0x3c0e, 0x4d7a, {0x9e, 0x21, 0x6a, 0x0d, 0xb2, 0x50, 0x08, 0xc0}};

// Counts this reset. 0 when there have been too many, or when the count cannot be kept: without
// it nothing would ever stop the loop.
int may_reset(EFI_SYSTEM_TABLE *SystemTable) {
    unsigned char count = 0, back = 0;
    UINTN size = sizeof(count);
    EFI_STATUS st = SystemTable->RuntimeServices->GetVariable(count_name, &count_guid, NULL, &size, &count);
    if (st == (EFI_ERROR_BIT | EFI_NOT_FOUND)) {
        count = 0;
    } else if (st != EFI_SUCCESS || size != sizeof(count)) {
        return 0;
    }
    if (count >= MAX_RESETS) {
        return 0;
    }
    count++;
    if (SystemTable->RuntimeServices->SetVariable(count_name, &count_guid, VAR_NV_BS, sizeof(count), &count) != EFI_SUCCESS) {
        return 0;
    }
    // some firmware answers "done" and keeps nothing
    size = sizeof(back);
    st = SystemTable->RuntimeServices->GetVariable(count_name, &count_guid, NULL, &size, &back);
    return st == EFI_SUCCESS && size == sizeof(back) && back == count;
}

// The 8 cores are on: the next cold start counts from zero. Writes only if there is something to
// delete, because the memory behind the variables wears out.
void forget_resets(EFI_SYSTEM_TABLE *SystemTable) {
    unsigned char count = 0;
    UINTN size = sizeof(count);
    EFI_STATUS st = SystemTable->RuntimeServices->GetVariable(count_name, &count_guid, NULL, &size, &count);
    if (st != (EFI_ERROR_BIT | EFI_NOT_FOUND)) {
        SystemTable->RuntimeServices->SetVariable(count_name, &count_guid, VAR_NV_BS, 0, NULL);
    }
}

EFI_STATUS efi_main(EFI_HANDLE ImageHandle, EFI_SYSTEM_TABLE *SystemTable) {
    // Read mask register
    unsigned int before = smn_rd(MASK_REG);
    unsigned char mask = before & 0xFF;

#if TEST_MODE
    print(SystemTable, L"BC-250 Core Unlocker EFI Utility\r\n");
    print(SystemTable, L"Current Core Mask: ");
    print_hex_byte(SystemTable, mask);
    print(SystemTable, L"\r\n");
#endif

    if (mask == MASK_ALL) {
        forget_resets(SystemTable);
#if TEST_MODE
        print(SystemTable, L"Cores already unlocked! (TEST_MODE active). Verification successful! Halting...\r\n");
        while (1) {
            __asm__ __volatile__("hlt");
        }
#endif
        // Cores are unlocked. Return EFI_SUCCESS to allow UEFI Boot Manager to proceed natively to option #2 in BootOrder!
        return EFI_SUCCESS;
    } else if (mask != MASK_STOCK) {
        // Not the mask we know: nothing is written, the firmware goes on with the next entry.
        return EFI_SUCCESS;
    } else {
#if TEST_MODE
        print(SystemTable, L"Sending SMU message to unlock cores...\r\n");
#endif
        int st = send_msg(SystemTable, MSG_WRITE_FF, MASK_REG);
        if (st < 0) {
            print(SystemTable, L"Error: SMU mailbox timeout!\r\n");
            SystemTable->BootServices->Stall(5000000);
            return EFI_LOAD_ERROR;
        }
        if (st != 0x01) {
            print(SystemTable, L"Error: SMU Msg 0x98 returned status: ");
            print_hex(SystemTable, st);
            print(SystemTable, L"\r\n");
            SystemTable->BootServices->Stall(5000000);
            return EFI_LOAD_ERROR;
        }
        
        unsigned int after = smn_rd(MASK_REG);
        if ((after & 0xFF) != MASK_ALL) {
            print(SystemTable, L"Error: Core mask write failed to take effect!\r\n");
            SystemTable->BootServices->Stall(5000000);
            return EFI_LOAD_ERROR;
        }
        
        // The count is written only now: a write that did not take never resets, so it costs nothing.
        if (!may_reset(SystemTable)) {
            print(SystemTable, L"Core unlock: the 8 cores do not stay on after the reset, starting with 6\r\n");
            SystemTable->BootServices->Stall(2000000);
            return EFI_SUCCESS;
        }

        // Instant warm reboot
        SystemTable->RuntimeServices->ResetSystem(EfiResetWarm, EFI_SUCCESS, 0, NULL);
        
        while (1) {
            __asm__ __volatile__("hlt");
        }
    }
}
