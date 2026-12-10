# Changelog

## Hecatia v1.1.0

### Interface
- Added a new Hecatia background and matching windows for Launch, More Configs, and tools.
- Improved readability with translucent gray text panels and dialogs.
- Updated the Hecatia tab with credits, a Rust notice, and a more readable version label.
- Latest Boot shows only the entry name below the button; its source remains visible in the confirmation dialog.

### Technical changes
- Added initial Rust components to Nyx for BMP validation and Latest Boot data handling.
- Updated the Hecatia version to 1.1.0 and the internal update identifier to `6.5.5i`.
- Continues to use Hekate 6.5.5 and Nyx 1.9.5 as its base.

### Notes
- The latest menu and Rust changes have not been fully tested on Switch hardware.
- Building from source also requires Rust nightly and the `rust-src` component.
- Back up your SD card configuration and custom resources before installation. The SD package does not include personal `hekate_ipl.ini` or `nyx.ini` files, but it does replace bundled resources such as the background.
