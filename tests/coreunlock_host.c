/* The EFI core unlock program, compiled for the host with a pretend board.
 *
 *     coreunlock_host MASK KEEPS VARIABLES SMU STARTS
 *
 * MASK       what the mask register reads at a cold start (hex)
 * KEEPS      1 when the mask survives a warm reset
 * VARIABLES  ok | refused (cannot be written) | lost (says done, keeps nothing) | broken (cannot be read)
 * SMU        ok | mute (never answers) | deaf (answers done, writes nothing)
 * STARTS     how many times the firmware runs the program at most
 *
 * One line for each start: "reset" or "goes on", with the mask and the variable.
 */
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#define memcpy freestanding_memcpy
#define memset freestanding_memset
#include "main.c"
#undef memcpy
#undef memset

static unsigned mask, stock, response = 1, argument, address, writes;
static int keeps, stored = -1;
static const char *variables, *smu;
static jmp_buf reset;

void outpd(unsigned short port, unsigned int val) {
    static unsigned offset;
    if (port == 0xCF8) { offset = val & 0xFF; return; }
    if (offset == 0xB8) { address = val; return; }
    if (address == Q3_RSP) response = val;
    if (address == Q3_ARG) argument = val;
    if (address == Q3_CMD && val == MSG_WRITE_FF) {
        writes++;
        if (smu[0] != 'm') response = 1;
        if (smu[0] == 'o' && argument == MASK_REG) mask = 0xFF;
    }
}
unsigned int inpd(unsigned short port) {
    (void)port;
    return address == MASK_REG ? mask : address == Q3_RSP ? response : 0;
}
static EFI_STATUS get_variable(CHAR16 *n, EFI_GUID *g, UINT32 *a, UINTN *size, VOID *data) {
    (void)n; (void)g; (void)a;
    if (variables[0] == 'b') return EFI_ERROR_BIT | EFI_DEVICE_ERROR;
    if (stored < 0) return EFI_ERROR_BIT | EFI_NOT_FOUND;
    *size = 1; *(unsigned char *)data = (unsigned char)stored;
    return EFI_SUCCESS;
}
static EFI_STATUS set_variable(CHAR16 *n, EFI_GUID *g, UINT32 a, UINTN size, VOID *data) {
    (void)n; (void)g; (void)a;
    if (variables[0] == 'r') return EFI_ERROR_BIT | EFI_WRITE_PROTECTED;
    if (variables[0] == 'l') return EFI_SUCCESS;
    stored = size ? *(unsigned char *)data : -1;
    return EFI_SUCCESS;
}
static EFI_STATUS reset_system(EFI_RESET_TYPE t, EFI_STATUS s, UINTN n, VOID *d) {
    (void)s; (void)n; (void)d;
    longjmp(reset, t == EfiResetWarm ? 1 : 2);
    return EFI_SUCCESS;
}
static EFI_STATUS stall(UINTN us) { (void)us; return EFI_SUCCESS; }
static EFI_STATUS say(EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *p, CHAR16 *s) { (void)p; (void)s; return EFI_SUCCESS; }

int main(int argc, char **argv) {
    static EFI_RUNTIME_SERVICES rs;
    static EFI_BOOT_SERVICES bs;
    static EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL con;
    static EFI_SYSTEM_TABLE st;
    if (argc != 6) return 2;
    mask = stock = strtoul(argv[1], NULL, 16);
    keeps = atoi(argv[2]); variables = argv[3]; smu = argv[4];
    rs.GetVariable = get_variable; rs.SetVariable = set_variable; rs.ResetSystem = reset_system;
    bs.Stall = stall; con.OutputString = say;
    st.RuntimeServices = &rs; st.BootServices = &bs; st.ConOut = &con;
    for (volatile int i = 0; i < atoi(argv[5]); i++) {
        int how = setjmp(reset);
        if (how == 0) {
            efi_main(NULL, &st);
            printf("goes on mask=%02x count=%d writes=%u\n", mask, stored, writes);
            return 0;
        }
        printf("%s mask=%02x count=%d\n", how == 1 ? "reset" : "cold reset", mask, stored);
        if (!keeps) mask = stock;
    }
    puts("never ends");
    return 0;
}
