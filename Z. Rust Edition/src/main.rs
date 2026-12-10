#![no_std]
#![no_main]

mod ini;

use core::arch::global_asm;
use core::panic::PanicInfo;

// Reset-Einstieg: Stack setzen und nach Rust springen (BDK nutzt IPL-Stack bei 0x90010000).
global_asm!(
	".section .text._start,\"ax\"",
	".global _start",
	".code 32",
	"_start:",
	"	ldr sp, =0x90010000",
	"	ldr r0, =ipl_main + 1",
	"	bx r0",
	".ltorg",
	".code 16",
);

#[no_mangle]
pub extern "C" fn ipl_main() -> ! {
	// Platzhalter: Hier folgen schrittweise Treiber (Clock, UART, SDMMC, Display ...).
	let _ = ini::parse_line("[Hecatia]");
	loop {}
}

#[panic_handler]
fn panic(_: &PanicInfo) -> ! {
	loop {}
}
