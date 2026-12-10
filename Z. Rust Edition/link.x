/* IPL wird von der Tegra-X1-Bootrom (RCM) nach 0x40008000 geladen. */
ENTRY(_start)

MEMORY
{
	IRAM (rwx) : ORIGIN = 0x40008000, LENGTH = 0x20000
}

SECTIONS
{
	.text : { KEEP(*(.text._start)) *(.text .text.*) } > IRAM
	.rodata : { *(.rodata .rodata.*) } > IRAM
	.data : { *(.data .data.*) } > IRAM
	.bss (NOLOAD) : { __bss_start = .; *(.bss .bss.*) *(COMMON) __bss_end = .; } > IRAM
	/DISCARD/ : { *(.ARM.exidx*) *(.comment) }
}
