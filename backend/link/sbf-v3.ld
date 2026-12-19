/* The v3 loader uses separate read-only and executable address spaces. */
ENTRY(entrypoint)
PHDRS {
    constants PT_LOAD FLAGS(4);
    code PT_LOAD FLAGS(1);
    unused PT_NULL FLAGS(0);
}
SECTIONS {
    .rodata 0 : SUBALIGN(8) {
        BYTE(0)
        *(.rodata .rodata.* .data.rel.ro .data.rel.ro.*)
        . = ALIGN(8);
    } :constants
    .text 0x100000000 : {
        *(.text .text.*)
    } :code
    /DISCARD/ : {
        *(.comment .eh_frame* .gnu.hash .hash .dynamic .dynsym .dynstr)
    }
}
