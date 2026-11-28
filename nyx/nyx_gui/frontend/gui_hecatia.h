/*
 * Copyright (c) 2026 shinob1kai
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms and conditions of the GNU General Public License,
 * version 2, as published by the Free Software Foundation.
 */

#ifndef _GUI_HECATIA_H_
#define _GUI_HECATIA_H_

#include <libs/lvgl/lvgl.h>

bool hecatia_get_latest_boot_summary(char *summary, u32 summary_size);
lv_res_t create_window_latest_boot(lv_obj_t *btn);

#endif
