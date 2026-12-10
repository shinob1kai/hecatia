//! Hecatia Rust-Kern: Speichersichere Hilfsfunktionen fuer Nyx (C-ABI).
#![no_std]

use core::panic::PanicInfo;
use core::slice;

#[panic_handler]
fn panic(_: &PanicInfo) -> ! {
	loop {}
}

fn rd_u32(b: &[u8], off: usize) -> u32 {
	u32::from_le_bytes([b[off], b[off + 1], b[off + 2], b[off + 3]])
}

/// Prueft einen 32-bit-BMP-Puffer vollstaendig, bevor Nyx ihn umkopiert.
/// Rueckgabe: 1 = gueltig, 0 = ungueltig. Verhindert Ueberlesen/Ueberschreiben
/// bei defekten oder manipulierten Headern.
///
/// # Safety
/// `data` muss auf `len` lesbare Bytes zeigen.
#[no_mangle]
pub unsafe extern "C" fn hecatia_bmp_validate(data: *const u8, len: u32) -> i32 {
	if data.is_null() || len < 54 {
		return 0;
	}
	let b = slice::from_raw_parts(data, len as usize);
	if b[0] != b'B' || b[1] != b'M' {
		return 0;
	}
	let size = rd_u32(b, 2);
	let offset = rd_u32(b, 10);
	let w = rd_u32(b, 18);
	let h_raw = rd_u32(b, 22) as i32;
	let bpp = u16::from_le_bytes([b[28], b[29]]);
	let compression = rd_u32(b, 30);

	if bpp != 32 || (compression != 0 && compression != 3) {
		return 0;
	}
	if size > len || offset < 54 || offset > size {
		return 0;
	}
	let h = h_raw.unsigned_abs();
	if w == 0 || h == 0 || w > 4096 || h > 4096 {
		return 0;
	}
	let pixels = match (w as u64).checked_mul(h as u64).and_then(|p| p.checked_mul(4)) {
		Some(p) => p,
		None => return 0,
	};
	(pixels <= (size - offset) as u64) as i32
}

/// Strikte Dezimal-Umwandlung in u8 (1..=255 sinnvoll, 0 erlaubt).
/// Rueckgabe: Wert oder -1 bei leerem/ungueltigem/ueberlaufendem Text.
///
/// # Safety
/// `s` muss ein NUL-terminierter String sein.
#[no_mangle]
pub unsafe extern "C" fn hecatia_parse_u8(s: *const u8) -> i32 {
	if s.is_null() {
		return -1;
	}
	let mut i = 0;
	let mut v: u32 = 0;
	loop {
		let c = *s.add(i);
		if c == 0 {
			break;
		}
		if !c.is_ascii_digit() {
			return -1;
		}
		v = v * 10 + (c - b'0') as u32;
		if v > 255 {
			return -1;
		}
		i += 1;
	}
	if i == 0 { -1 } else { v as i32 }
}

/// Kopiert einen Eintragsnamen in `dst` (inkl. NUL). Lehnt zu lange Namen
/// und Steuerzeichen ab. Rueckgabe: 1 = ok, 0 = abgelehnt.
///
/// # Safety
/// `dst` muss `dst_size` schreibbare Bytes haben, `src` NUL-terminiert sein.
#[no_mangle]
pub unsafe extern "C" fn hecatia_copy_entry_name(dst: *mut u8, dst_size: u32, src: *const u8) -> i32 {
	if dst.is_null() || src.is_null() || dst_size == 0 {
		return 0;
	}
	let cap = dst_size as usize;
	let mut n = 0;
	loop {
		let c = *src.add(n);
		if c == 0 {
			break;
		}
		if c < 0x20 || c == 0x7f || n + 1 >= cap {
			return 0;
		}
		n += 1;
	}
	if n == 0 {
		return 0;
	}
	core::ptr::copy_nonoverlapping(src, dst, n);
	*dst.add(n) = 0;
	1
}
