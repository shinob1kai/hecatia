# Hecatia – Rust Edition (Grundgerüst)

`no_std`-Rust-Projekt für den Tegra-X1-BPMP (ARMv4T, Thumb), IPL-Ladeadresse `0x40008000`.

Build (Nightly, `build-std`, da `thumbv4t-none-eabi` Tier 3 ist):

    cargo build --release

Das Projekt im Hauptverzeichnis ist nur ein Experiment: Es ist kein funktionsfähiger
Bootloader und darf nicht als Switch-Payload verwendet werden. `src/ini.rs` ist
ein vereinfachter Parser-Prototyp und kein kompatibler Port des Hekate-Parsers.

`hecatia-core` enthält die tatsächlich in Nyx eingebundenen Rust-Hilfsfunktionen.
Das bestehende C-IPL und die C-Bootlogik bleiben erhalten. Die Rust-Integration
und das experimentelle Grundgerüst sind nicht vollständig auf Hardware getestet.
