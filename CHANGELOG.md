# Changelog

## Hecatia v1.1.0

### Oberfläche
- Neuer Hecatia-Hintergrund und abgestimmte Fenster für Launch, More Configs und Werkzeuge.
- Halbtransparente graue Textflächen und Dialoge für bessere Lesbarkeit.
- Überarbeiteter Hecatia-Tab mit Credits, Rust-Hinweis und besser lesbarer Versionsanzeige.
- Latest Boot zeigt unter dem Button nur den Namen des letzten Eintrags; die Quelle bleibt im Bestätigungsfenster sichtbar.

### Technik
- Erste Rust-Komponenten in Nyx prüfen BMP-Dateien und verarbeiten Latest-Boot-Daten.
- Hecatia-Version auf 1.1.0 angehoben; die interne Update-Kennung ist `6.5.5i`.
- Basiert weiterhin auf Hekate 6.5.5 und Nyx 1.9.5.

### Hinweise
- Die neuesten Menü- und Rust-Änderungen sind noch nicht vollständig auf Switch-Hardware getestet.
- Für den Quellcode-Build werden zusätzlich Rust Nightly und die Komponente `rust-src` benötigt.
- Vor der Installation die SD-Karten-Konfiguration und eigene Ressourcen sichern. Das SD-Paket enthält keine persönliche `hekate_ipl.ini` oder `nyx.ini`, ersetzt aber mitgelieferte Ressourcen wie den Hintergrund.
