# Hecatia – Rust Edition (experimental scaffold)

A `no_std` Rust project for the Tegra X1 BPMP (ARMv4T, Thumb), using the IPL load address `0x40008000`.

Build with nightly Rust and `build-std`, as `thumbv4t-none-eabi` is a Tier 3 target:

    cargo build --release

The project in this directory is only an experiment: it is not a functional
bootloader and must not be used as a Switch payload. `src/ini.rs` is a simplified
parser prototype, not a compatible port of Hekate's parser.

`hecatia-core` contains the Rust helper functions integrated into Nyx.
The existing C IPL and boot logic remain in place. The Rust integration and
experimental scaffold have not been fully tested on hardware.
