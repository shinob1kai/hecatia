#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_LOGO_PIXELS (16 * 1024)

static uint16_t read_u16(const uint8_t *data)
{
	return (uint16_t)data[0] | ((uint16_t)data[1] << 8);
}

static uint32_t read_u32(const uint8_t *data)
{
	return (uint32_t)data[0] |
		((uint32_t)data[1] << 8) |
		((uint32_t)data[2] << 16) |
		((uint32_t)data[3] << 24);
}

static int fail(const char *message)
{
	fprintf(stderr, "bmp2rle: %s\n", message);
	return 1;
}

static uint8_t encode_hecatia_pixel(uint8_t red, uint8_t green, uint8_t blue)
{
	int min = red < green ? red : green;
	int max = red > green ? red : green;
	min = min < blue ? min : blue;
	max = max > blue ? max : blue;

	if (max - min <= 8)
	{
		int luminance = (red + green + blue + 1) / 3;
		return (uint8_t)(80 + (luminance * 175 + 127) / 255);
	}

	uint8_t red_index = (uint8_t)((red * 9 + 127) / 255);
	uint8_t shade_index = (uint8_t)(((red + green + blue - red) / 2 * 7 +
		127) / 255);

	return (uint8_t)(red_index * 8 + shade_index);
}

static size_t compress_packbits(const uint8_t *src, size_t src_size,
	uint8_t *dst, size_t dst_capacity)
{
	size_t src_pos = 0;
	size_t dst_pos = 0;

	while (src_pos < src_size)
	{
		size_t run = 1;
		while (run < 130 && src_pos + run < src_size &&
			src[src_pos + run] == src[src_pos])
		{
			run++;
		}

		if (run >= 3)
		{
			if (dst_pos + 2 > dst_capacity)
				return 0;

			dst[dst_pos++] = (uint8_t)(0x80 | (run - 3));
			dst[dst_pos++] = src[src_pos];
			src_pos += run;
			continue;
		}

		size_t literal_start = src_pos++;
		while (src_pos < src_size && src_pos - literal_start < 128)
		{
			size_t next_run = 1;
			while (next_run < 3 && src_pos + next_run < src_size &&
				src[src_pos + next_run] == src[src_pos])
			{
				next_run++;
			}

			if (next_run >= 3)
				break;

			src_pos++;
		}

		size_t literal_size = src_pos - literal_start;
		if (dst_pos + literal_size + 1 > dst_capacity)
			return 0;

		dst[dst_pos++] = (uint8_t)(literal_size - 1);
		memcpy(dst + dst_pos, src + literal_start, literal_size);
		dst_pos += literal_size;
	}

	return dst_pos;
}

int main(int argc, char *argv[])
{
	FILE *fp;
	uint8_t *bmp = NULL;
	uint8_t *palette_pixels = NULL;
	uint8_t *rle = NULL;
	long file_size;
	int result = 1;

	if (argc != 2)
	{
		fprintf(stderr, "Usage: %s bootlogo.bmp\n", argv[0]);
		return 1;
	}

	fp = fopen(argv[1], "rb");
	if (!fp)
		return fail("cannot open input bitmap");

	if (fseek(fp, 0, SEEK_END) || (file_size = ftell(fp)) < 0 ||
		fseek(fp, 0, SEEK_SET))
	{
		fclose(fp);
		return fail("cannot determine input size");
	}

	bmp = (uint8_t *)malloc((size_t)file_size);
	if (!bmp)
	{
		fclose(fp);
		return fail("out of memory");
	}

	if (fread(bmp, 1, (size_t)file_size, fp) != (size_t)file_size)
	{
		fclose(fp);
		goto out;
	}
	fclose(fp);
	fp = NULL;

	if ((size_t)file_size < 54 || bmp[0] != 'B' || bmp[1] != 'M' ||
		read_u32(bmp + 14) < 40)
	{
		result = fail("unsupported BMP header");
		goto out;
	}

	int32_t signed_width = (int32_t)read_u32(bmp + 18);
	int32_t signed_height = (int32_t)read_u32(bmp + 22);
	uint16_t bpp = read_u16(bmp + 28);
	uint32_t compression = read_u32(bmp + 30);
	uint32_t pixel_offset = read_u32(bmp + 10);
	uint16_t planes = read_u16(bmp + 26);

	if (signed_width <= 0 || signed_width > 720 || signed_height == 0 ||
		signed_height < -1280 || signed_height > 1280)
	{
		result = fail("bitmap dimensions exceed Switch display limits");
		goto out;
	}
	if (planes != 1 || (bpp != 24 && bpp != 32) || compression != 0)
	{
		result = fail("bitmap must be uncompressed 24-bit or 32-bit BMP");
		goto out;
	}

	uint32_t width = (uint32_t)signed_width;
	uint32_t height = (uint32_t)(signed_height < 0 ? -signed_height : signed_height);
	size_t pixel_size = (size_t)width * height;
	if (!pixel_size || pixel_size > MAX_LOGO_PIXELS)
	{
		result = fail("bitmap is too large for the embedded logo allocation");
		goto out;
	}

	size_t bytes_per_pixel = bpp / 8;
	size_t row_stride = ((size_t)width * bytes_per_pixel + 3) & ~(size_t)3;
	if ((size_t)pixel_offset > (size_t)file_size ||
		row_stride * height > (size_t)file_size - pixel_offset)
	{
		result = fail("bitmap pixel data is truncated");
		goto out;
	}

	palette_pixels = (uint8_t *)malloc(pixel_size);
	rle = (uint8_t *)malloc(pixel_size * 2 + 1);
	if (!palette_pixels || !rle)
	{
		result = fail("out of memory");
		goto out;
	}

	size_t out_pos = 0;
	for (uint32_t y = 0; y < height; y++)
	{
		uint32_t src_y = signed_height > 0 ? height - 1 - y : y;
		const uint8_t *row = bmp + pixel_offset + (size_t)src_y * row_stride;

		for (uint32_t x = 0; x < width; x++)
		{
			const uint8_t *pixel = row + (size_t)x * bytes_per_pixel;
			palette_pixels[out_pos++] = encode_hecatia_pixel(
				pixel[2], pixel[1], pixel[0]);
		}
	}

	uint32_t top_y = signed_height > 0 ? height - 1 : 0;
	const uint8_t *background = bmp + pixel_offset +
		(size_t)top_y * row_stride;
	uint32_t background_color = 0xFF000000 |
		((uint32_t)background[2] << 16) |
		((uint32_t)background[1] << 8) |
		background[0];

	size_t rle_size = compress_packbits(palette_pixels, pixel_size, rle, pixel_size * 2 + 1);
	if (!rle_size)
	{
		result = fail("failed to compress bitmap");
		goto out;
	}
	if (rle_size > 9 * 1024)
	{
		result = fail("compressed bitmap exceeds the embedded payload budget");
		goto out;
	}

	printf("#ifndef _HECATIA_BOOTLOGO_H_\n");
	printf("#define _HECATIA_BOOTLOGO_H_\n\n");
	printf("#define BOOTLOGO_WIDTH    %u\n", width);
	printf("#define BOOTLOGO_HEIGHT   %u\n", height);
	printf("#define BOOTLOGO_SIZE     %zu\n", pixel_size);
	printf("#define BOOTLOGO_RLE_SIZE %zu\n", rle_size);
	printf("#define BOOTLOGO_BG_COLOR 0x%08XU\n\n", background_color);
	printf("static const u8 bootlogo_rle[] = {");
	for (size_t i = 0; i < rle_size; i++)
	{
		if (!(i % 12))
			printf("\n\t");
		printf("0x%02X%s", rle[i], i + 1 < rle_size ? ", " : "");
	}
	printf("\n};\n\n#endif\n");
	result = 0;

out:
	free(rle);
	free(palette_pixels);
	free(bmp);
	return result;
}
