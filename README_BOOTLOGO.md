# Hecatia - Bootlogo

The bootlogo can be any size with a maximum of 720 x 1280.

When it's smaller than 720 x 1280, it is automatically centered and the background takes the color of the first pixel.

The process is to create a landscape bootlogo and then rotate it 90 degrees counterclockwise.

Lastly, the supported runtime format is 32-bit (ARGB) BMP. Classic 24-bit (RGB) BMPs are not supported by the runtime loader for performance reasons.

The embedded Hecatia cold-start logo is generated from
`res/bootlogo/bootC_Hecatia.bmp`. The build tool accepts the prepared 32-bit
source (and 24-bit source images for compatibility),
converts it to a compact grayscale/color PackBits resource and embeds it in the
bootloader. A matching 32-bit Hecatia fallback is installed as
`bootloader/bootlogo.bmp`.

The cold-start transition from RCM/glitching into Hecatia always uses the
embedded Hecatia logo, so an older `bootloader/bootlogo.bmp` on the SD card
cannot replace it. `logopath=` and `bootloader/bootlogo.bmp` continue to work
for normal boot-entry autoboot logos.


## How to configure

If a boot entry specifies a custom logo path (`logopath=`), this one will be loaded.

If the above is not found or the format is not correct, it will try to load `bootloader/bootlogo.bmp`.
If this is not found, the embedded Hecatia logo will be used.

(`bootloader/bootlogo.bmp` is basically like a global bootlogo.)
