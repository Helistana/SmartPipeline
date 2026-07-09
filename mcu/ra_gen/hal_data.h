/* generated HAL header file - do not edit */
#ifndef HAL_DATA_H_
#define HAL_DATA_H_
#include <stdint.h>
#include "bsp_api.h"
#include "common_data.h"
#include "r_gpt.h"
FSP_HEADER
void hal_entry(void);
void g_hal_init(void);
extern gpt_instance_ctrl_t g_timer0_ctrl;
extern const timer_cfg_t   g_timer0_cfg;
extern const timer_instance_t g_timer0;
FSP_FOOTER
#endif /* HAL_DATA_H_ */
