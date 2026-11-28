/*
 * Copyright (c) 2026 shinob1kai
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms and conditions of the GNU General Public License,
 * version 2, as published by the Free Software Foundation.
 */

#include <stdlib.h>
#include <string.h>

#include <bdk.h>
#include <libs/fatfs/ff.h>

#include "gui.h"
#include <libs/lvgl/lv_themes/lv_theme_hekate.h>
#include "gui_hecatia.h"

#define HECATIA_LATEST_PATH     "bootloader/hecatia_latest.ini"
#define HECATIA_ENTRY_NAME_SIZE 128

typedef enum
{
	HECATIA_BOOT_SOURCE_MAIN = 0,
	HECATIA_BOOT_SOURCE_MORE
} hecatia_boot_source_t;

typedef struct
{
	char name[HECATIA_ENTRY_NAME_SIZE];
	u8 boot_index;
	u8 source;
	bool payload;
	bool l4t;
} hecatia_boot_entry_t;

static hecatia_boot_entry_t latest_boot;
static bool latest_boot_loaded;
static bool latest_boot_valid;

static bool _copy_entry_name(char *dst, const char *src)
{
	size_t len = strlen(src);
	if (len >= HECATIA_ENTRY_NAME_SIZE)
		return false;

	memcpy(dst, src, len + 1);
	return true;
}

static bool _parse_latest_reference()
{
	memset(&latest_boot, 0, sizeof(latest_boot));

	LIST_INIT(ini_sections);
	if (ini_parse(&ini_sections, HECATIA_LATEST_PATH, false))
	{
		ini_free(&ini_sections);
		return false;
	}

	bool reference_valid = false;
	LIST_FOREACH_ENTRY(ini_sec_t, ini_sec, &ini_sections, link)
	{
		if (ini_sec->type != INI_CHOICE ||
			strcmp(ini_sec->name, "latest_boot"))
		{
			continue;
		}

		const char *source = NULL;
		const char *name = NULL;
		u8 boot_index = 0;

		LIST_FOREACH_ENTRY(ini_kv_t, kv, &ini_sec->kvs, link)
		{
			if (!strcmp(kv->key, "source"))
				source = kv->val;
			else if (!strcmp(kv->key, "index"))
				boot_index = (u8)atoi(kv->val);
			else if (!strcmp(kv->key, "name"))
				name = kv->val;
		}

		if (!source || !name || !boot_index)
			break;
		if (!strcmp(source, "main"))
			latest_boot.source = HECATIA_BOOT_SOURCE_MAIN;
		else if (!strcmp(source, "more"))
			latest_boot.source = HECATIA_BOOT_SOURCE_MORE;
		else
			break;

		if (!_copy_entry_name(latest_boot.name, name))
			break;

		latest_boot.boot_index = boot_index;
		reference_valid = true;
		break;
	}

	ini_free(&ini_sections);
	return reference_valid;
}

static bool _resolve_latest_entry()
{
	LIST_INIT(ini_sections);
	const char *path = latest_boot.source == HECATIA_BOOT_SOURCE_MAIN ?
		"bootloader/hekate_ipl.ini" : "bootloader/ini";
	bool is_dir = latest_boot.source == HECATIA_BOOT_SOURCE_MORE;

	if (ini_parse(&ini_sections, path, is_dir))
	{
		ini_free(&ini_sections);
		return false;
	}

	ini_sec_t *name_match = NULL;
	u32 name_matches = 0;
	u8 boot_index = 0;
	u8 name_match_index = 0;
	ini_sec_t *resolved = NULL;

	LIST_FOREACH_ENTRY(ini_sec_t, ini_sec, &ini_sections, link)
	{
		if (ini_sec->type != INI_CHOICE ||
			!strcmp(ini_sec->name, "config"))
		{
			continue;
		}

		boot_index++;
		if (boot_index == latest_boot.boot_index &&
			!strcmp(ini_sec->name, latest_boot.name))
		{
			resolved = ini_sec;
			break;
		}

		if (!strcmp(ini_sec->name, latest_boot.name))
		{
			name_match = ini_sec;
			name_match_index = boot_index;
			name_matches++;
		}
	}

	if (!resolved && name_matches == 1)
	{
		resolved = name_match;
		latest_boot.boot_index = name_match_index;
	}
	if (!resolved)
	{
		ini_free(&ini_sections);
		return false;
	}

	latest_boot.payload = false;
	latest_boot.l4t = false;
	LIST_FOREACH_ENTRY(ini_kv_t, kv, &resolved->kvs, link)
	{
		if (!strcmp(kv->key, "payload"))
			latest_boot.payload = kv->val[0] != 0;
		else if (!strcmp(kv->key, "l4t"))
			latest_boot.l4t = atoi(kv->val) != 0;
	}

	ini_free(&ini_sections);
	return true;
}

static bool _load_latest_boot()
{
	if (latest_boot_loaded)
		return latest_boot_valid;

	latest_boot_loaded = true;
	latest_boot_valid = false;

	bool sd_mounted = sd_get_card_mounted();
	if (sd_mount())
		return false;

	if (_parse_latest_reference())
		latest_boot_valid = _resolve_latest_entry();

	if (!sd_mounted)
		sd_unmount();

	return latest_boot_valid;
}

static const char *_entry_source_name()
{
	return latest_boot.source == HECATIA_BOOT_SOURCE_MAIN ?
		"Main" : "More";
}

static const char *_entry_type_name()
{
	if (latest_boot.payload)
		return "Payload";
	if (latest_boot.l4t)
		return "L4T";
	return "Boot";
}

static void _show_message(const char *title, const char *message)
{
	lv_obj_t *dark_bg = lv_obj_create(lv_scr_act(), NULL);
	lv_obj_set_style(dark_bg, &mbox_darken);
	lv_obj_set_size(dark_bg, LV_HOR_RES, LV_VER_RES);

	static const char *mbox_btn_map[] = { "\251", "\222OK", "\251", "" };
	lv_obj_t *mbox = lv_mbox_create(dark_bg, NULL);
	lv_mbox_set_recolor_text(mbox, true);

	char text[320];
	s_printf(text, "#FF8000 %s#\n\n%s", title, message);
	lv_mbox_set_text(mbox, text);
	lv_mbox_add_btns(mbox, mbox_btn_map, nyx_mbox_action);
	lv_obj_set_width(mbox, LV_HOR_RES * 5 / 9);
	lv_obj_align(mbox, NULL, LV_ALIGN_CENTER, 0, 0);
	lv_obj_set_top(mbox, true);
}

static lv_res_t _confirm_latest_boot_action(lv_obj_t *btns, const char *txt)
{
	if (!lv_btnm_get_pressed(btns) && latest_boot_valid)
	{
		nyx_launch_boot_entry(latest_boot.boot_index,
			latest_boot.source == HECATIA_BOOT_SOURCE_MORE);
	}

	return nyx_mbox_action(btns, txt);
}

bool hecatia_get_latest_boot_summary(char *summary, u32 summary_size)
{
	if (!summary || !summary_size)
		return false;

	summary[0] = 0;
	if (!_load_latest_boot())
		return false;

	char text[HECATIA_ENTRY_NAME_SIZE + 48];
	s_printf(text, "%s  "SYMBOL_DOT"  %s",
		latest_boot.name, _entry_source_name());
	if (strlen(text) >= summary_size)
		return false;

	strcpy(summary, text);
	return true;
}

lv_res_t create_window_latest_boot(lv_obj_t *btn)
{
	(void)btn;

	if (!_load_latest_boot())
	{
		_show_message("Latest Boot",
			"No valid previous boot entry is available.\n"
			"Start an entry once from Launch.");
		return LV_RES_OK;
	}

	lv_obj_t *dark_bg = lv_obj_create(lv_scr_act(), NULL);
	lv_obj_set_style(dark_bg, &mbox_darken);
	lv_obj_set_size(dark_bg, LV_HOR_RES, LV_VER_RES);

	static const char *mbox_btn_map[] =
		{ "\221Latest Boot", "\221Cancel", "" };
	lv_obj_t *mbox = lv_mbox_create(dark_bg, NULL);
	lv_mbox_set_recolor_text(mbox, true);

	char text[320];
	s_printf(text,
		"#FF8000 Hecatia Latest Boot#\n\n"
		"Target: #96FF00 %s#\n"
		"Source: %s  "SYMBOL_DOT"  Type: %s\n\n"
		"Start this existing boot entry?",
		latest_boot.name, _entry_source_name(), _entry_type_name());

	lv_mbox_set_text(mbox, text);
	lv_mbox_add_btns(mbox, mbox_btn_map, _confirm_latest_boot_action);
	lv_obj_set_width(mbox, LV_HOR_RES * 6 / 9);
	lv_obj_align(mbox, NULL, LV_ALIGN_CENTER, 0, 0);
	lv_obj_set_top(mbox, true);

	return LV_RES_OK;
}
