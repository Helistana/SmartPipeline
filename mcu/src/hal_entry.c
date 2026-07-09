/*
 * SmartPipeline — Conveyor Belt Control + Colour Counting + OLED
 *
 * Hardware:
 *   P000 : IR receiver (input, pull-up)
 *   P014 : IR emitter (output HIGH = emit)
 *   P104 : Relay (output HIGH = ON)
 *   P111 : LED (output HIGH = blocked)
 *   P112 : Servo (GPT3 GTIOCB)
 *   P407 : OLED SDA (software I2C)
 *   P408 : OLED SCL (software I2C)
 *   P109 : SCI9 TXD → PC (CH340)
 *   P110 : SCI9 RXD ← PC (CH340)
 *
 * UART 115200 8N1: receives 'O'=ORN 'Y'=YEL 'B'=BLU 'P'=PNK from PC.
 */

#include "hal_data.h"
#include <string.h>

/* ========================================================================
 *  Software I2C — P407=SDA  P408=SCL
 * ======================================================================== */
#define OLED_ADDR 0x3CU

static void sda_low(void)
{ R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_04_PIN_07,
  (uint32_t)IOPORT_CFG_PORT_DIRECTION_OUTPUT|(uint32_t)IOPORT_CFG_PORT_OUTPUT_LOW); }
static void sda_high(void)
{ R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_04_PIN_07,
  (uint32_t)IOPORT_CFG_PORT_DIRECTION_INPUT); }
static void scl_low(void)
{ R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_04_PIN_08,
  (uint32_t)IOPORT_CFG_PORT_DIRECTION_OUTPUT|(uint32_t)IOPORT_CFG_PORT_OUTPUT_LOW); }
static void scl_high(void)
{ R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_04_PIN_08,
  (uint32_t)IOPORT_CFG_PORT_DIRECTION_INPUT); }
static uint8_t sda_read(void){ bsp_io_level_t l; R_IOPORT_PinRead(&g_ioport_ctrl,BSP_IO_PORT_04_PIN_07,&l); return (uint8_t)l; }
static void i2c_dly(void){ R_BSP_SoftwareDelay(5,BSP_DELAY_UNITS_MICROSECONDS); }
static void i2c_start(void){ sda_high(); scl_high(); i2c_dly(); sda_low(); i2c_dly(); scl_low(); }
static void i2c_stop(void){ sda_low(); scl_high(); i2c_dly(); sda_high(); i2c_dly(); }
static uint8_t i2c_wr(uint8_t b)
{
    uint8_t i;
    for(i=0U;i<8U;i++){ if(b&0x80U)sda_high();else sda_low(); i2c_dly(); scl_high(); i2c_dly(); scl_low(); b=(uint8_t)(b<<1U); }
    sda_high(); i2c_dly(); scl_high(); i2c_dly(); (void)sda_read(); scl_low(); i2c_dly(); return 0U;
}

/* OLED primitives */
static void ocmd(uint8_t c){ i2c_start(); i2c_wr((uint8_t)(OLED_ADDR<<1U)); i2c_wr(0x00U); i2c_wr(c); i2c_stop(); }
static void odata(const uint8_t *d,uint16_t n){ uint16_t i; i2c_start(); i2c_wr((uint8_t)(OLED_ADDR<<1U)); i2c_wr(0x40U); for(i=0U;i<n;i++)i2c_wr(d[i]); i2c_stop(); }

/* Framebuffer 128x64 */
#define OW 128U
#define OH 64U
#define OP 8U
static uint8_t fb[OW*OP];
static void fb_clr(void){ (void)memset(fb,0x00,sizeof(fb)); }
static void fb_px(uint8_t x,uint8_t y,uint8_t on)
{
    uint16_t idx;
    if(x>=OW||y>=OH)return;
    idx=(uint16_t)x+(uint16_t)((uint16_t)(y/8U)*OW);
    if(on)fb[idx]=(uint8_t)(fb[idx]|(uint8_t)(1U<<((uint8_t)(y&7U))));
    else   fb[idx]=(uint8_t)(fb[idx]&(uint8_t)(~(uint8_t)(1U<<((uint8_t)(y&7U)))));
}

/* 5x8 font: space, 0-9, A-Z */
static const uint8_t sf[37][5]={
 {0x00,0x00,0x00,0x00,0x00},{0x3E,0x51,0x49,0x45,0x3E},{0x00,0x42,0x7F,0x40,0x00},
 {0x42,0x61,0x51,0x49,0x46},{0x21,0x41,0x45,0x4B,0x31},{0x18,0x14,0x12,0x7F,0x10},
 {0x27,0x45,0x45,0x45,0x39},{0x3C,0x4A,0x49,0x49,0x30},{0x01,0x71,0x09,0x05,0x03},
 {0x36,0x49,0x49,0x49,0x36},{0x06,0x49,0x49,0x29,0x1E},{0x7E,0x11,0x11,0x11,0x7E},
 {0x7F,0x49,0x49,0x49,0x36},{0x3E,0x41,0x41,0x41,0x22},{0x7F,0x41,0x41,0x22,0x1C},
 {0x7F,0x49,0x49,0x49,0x41},{0x7F,0x09,0x09,0x01,0x01},{0x3E,0x41,0x41,0x51,0x32},
 {0x7F,0x08,0x08,0x08,0x7F},{0x00,0x41,0x7F,0x41,0x00},{0x20,0x40,0x41,0x3F,0x01},
 {0x7F,0x08,0x14,0x22,0x41},{0x7F,0x40,0x40,0x40,0x40},{0x7F,0x02,0x04,0x02,0x7F},
 {0x7F,0x04,0x08,0x10,0x7F},{0x3E,0x41,0x41,0x41,0x3E},{0x7F,0x09,0x09,0x09,0x06},
 {0x3E,0x41,0x51,0x21,0x5E},{0x7F,0x09,0x19,0x29,0x46},{0x46,0x49,0x49,0x49,0x31},
 {0x01,0x01,0x7F,0x01,0x01},{0x3F,0x40,0x40,0x40,0x3F},{0x1F,0x20,0x40,0x20,0x1F},
 {0x7F,0x20,0x18,0x20,0x7F},{0x63,0x14,0x08,0x14,0x63},{0x03,0x04,0x78,0x04,0x03},
 {0x61,0x51,0x49,0x45,0x43}};

static const uint8_t *fg(char c)
{
    if(c==' ')return sf[0];
    if(c>='0'&&c<='9')return sf[(uint8_t)(1U+(uint8_t)(c-'0'))];
    if(c>='A'&&c<='Z')return sf[(uint8_t)(11U+(uint8_t)(c-'A'))];
    return sf[0];
}

static void fb_ch(uint8_t x,uint8_t pg,char c){
    uint8_t cx,r,ln; const uint8_t *g=fg(c);
    for(cx=0U;cx<5U;cx++){ln=g[cx]; for(r=0U;r<8U;r++)if(ln&(uint8_t)(1U<<r))fb_px((uint8_t)(x+cx),(uint8_t)(pg*8U+r),1U);}
}

static uint8_t fb_s(uint8_t x,uint8_t pg,const char *s){
    uint8_t ox=x;
    while(*s){if(x>(uint8_t)(OW-6U))break; fb_ch(x,pg,*s); x=(uint8_t)(x+6U); s++;}
    return (uint8_t)(x-ox);
}

static void fb_col(uint8_t cx,uint8_t pl,uint8_t pc,const char *lb,int n)
{
    uint8_t lw,nd,nx,di; char bf[8]; int t;
    lw=(uint8_t)((uint8_t)strlen(lb)*6U);
    fb_s((lw>cx)?0U:(uint8_t)(cx-(uint8_t)(lw/2U)),pl,lb);
    t=n; nd=1U; if(t<0){t=-t;nd=2U;} while(t>=10){nd++;t/=10;}
    if(nd>(uint8_t)(sizeof(bf)-1U))nd=(uint8_t)(sizeof(bf)-1U);
    di=nd; bf[di]='\0'; t=n;
    if(t<0){bf[0]='-';t=-t;di=nd;while(di>1U){di--;bf[di]=(char)('0'+(char)(t%10));t/=10;}}
    else if(t==0){bf[0]='0';bf[1]='\0';nd=1U;}
    else{di=nd;while(di>0U){di--;bf[di]=(char)('0'+(char)(t%10));t/=10;}}
    nx=((nd*6U)>cx)?0U:(uint8_t)(cx-(uint8_t)((nd*6U)/2U));
    fb_s(nx,pc,bf);
}

static void oled_flush(void){
    ocmd(0x21U);ocmd(0x00U);ocmd((uint8_t)(OW-1U));
    ocmd(0x22U);ocmd(0x00U);ocmd((uint8_t)(OP-1U));
    odata(fb,(uint16_t)sizeof(fb));
}

static void oled_init(void)
{
    sda_high();scl_high();R_BSP_SoftwareDelay(20,BSP_DELAY_UNITS_MILLISECONDS);
    ocmd(0xAEU);ocmd(0xD5U);ocmd(0x80U);ocmd(0xA8U);ocmd(0x3FU);
    ocmd(0xD3U);ocmd(0x00U);ocmd(0x40U);ocmd(0x8DU);ocmd(0x14U);
    ocmd(0x20U);ocmd(0x00U);ocmd(0xA1U);ocmd(0xC0U);
    ocmd(0xDAU);ocmd(0x12U);ocmd(0x81U);ocmd(0xCFU);ocmd(0xD9U);ocmd(0xF1U);
    ocmd(0xDBU);ocmd(0x40U);ocmd(0xA4U);ocmd(0xA6U);
    fb_clr();oled_flush();ocmd(0xAFU);
}

/* ========================================================================
 *  SCI9 UART — 115200 8N1, P109=TXD, P110=RXD
 *  PCLKB=25MHz, SEMR.ABCS=1, BRR=26 → 115740 bps (0.5% err)
 * ======================================================================== */
static void sci9_init(void)
{
    uint16_t ps=R_SYSTEM->PRCR;
    R_SYSTEM->PRCR=(uint16_t)((uint16_t)0xA500U|(uint16_t)(1U<<1U));
    R_MSTP->MSTPCRB=(uint32_t)(R_MSTP->MSTPCRB&(uint32_t)(~(uint32_t)(1UL<<22UL)));
    R_SYSTEM->PRCR=ps;
    R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_09,
                    (uint32_t)IOPORT_CFG_PERIPHERAL_PIN|(uint32_t)IOPORT_PERIPHERAL_SCI1_3_5_7_9);
    R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_10,
                    (uint32_t)IOPORT_CFG_PERIPHERAL_PIN|(uint32_t)IOPORT_PERIPHERAL_SCI1_3_5_7_9);
    R_SCI9->SCR=0x00U;R_SCI9->SMR=0x00U;
    R_SCI9->SEMR=0x10U;  /* ABCS=1: double-speed async base clock */
    R_SCI9->BRR=26U;     /* PCLKB 25 MHz, ABCS=1 → 115740 bps */
    R_SCI9->SCR=0x30U;   /* RE=1, TE=1 */
}

static uint8_t sci9_rx(void)
{
    uint8_t s=R_SCI9->SSR;
    if(s&0x38U){(void)R_SCI9->RDR;R_SCI9->SSR=(uint8_t)(s&(uint8_t)(~(uint8_t)0x38U));return 0U;}
    if(s&0x40U)return R_SCI9->RDR;
    return 0U;
}

/* ========================================================================
 *  Main — relay + servo + UART colour count + OLED
 * ======================================================================== */
typedef enum { NORMAL, DELAY_OFF, OFF_PERIOD } state_t;

void hal_entry(void)
{
    bsp_io_level_t rx, prx=BSP_IO_LEVEL_LOW;
    state_t st=NORMAL;
    int tmr=0, cc=0;                   /* relay state machine */
    int servo_t=-1; uint32_t duty=25000; int stk=0;  /* servo 0° (0.5ms @ 50MHz) */
    int c[4]; uint8_t uch,och;          /* colour counters: ORN YEL BLU PNK */

    c[0]=0;c[1]=0;c[2]=0;c[3]=0;

    /* UART init FIRST (so we can debug if something hangs) */
    sci9_init();

    /* Enable GPT3 clock (MSTPCRB bit 17 = 0) */
    {
        uint16_t ps2 = R_SYSTEM->PRCR;
        R_SYSTEM->PRCR = (uint16_t)((uint16_t)0xA500U | (uint16_t)(1U << 1U));
        R_MSTP->MSTPCRB = (uint32_t)(R_MSTP->MSTPCRB & (uint32_t)(~(uint32_t)(1UL << 17UL)));
        R_SYSTEM->PRCR = ps2;
    }

    /* GPIO init */
    R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_11,
                    (uint32_t)IOPORT_CFG_PORT_DIRECTION_OUTPUT|(uint32_t)IOPORT_CFG_PORT_OUTPUT_LOW);
    R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_00_PIN_00,
                    (uint32_t)IOPORT_CFG_PORT_DIRECTION_INPUT);
    R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_00_PIN_14,
                    (uint32_t)IOPORT_CFG_PORT_DIRECTION_OUTPUT|(uint32_t)IOPORT_CFG_PORT_OUTPUT_HIGH);
    R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_04,
                    (uint32_t)IOPORT_CFG_PORT_DIRECTION_OUTPUT|(uint32_t)IOPORT_CFG_PORT_OUTPUT_HIGH);

    /* Servo GPT3 — fix PWM period for 50MHz PCLK: 1M counts = 20ms (50Hz) */
    R_GPT_Open(&g_timer0_ctrl,&g_timer0_cfg);
    R_GPT_Start(&g_timer0_ctrl);
    g_timer0_ctrl.p_reg->GTCCR[2]=1000000; /* period: 20ms @ 50MHz */
    g_timer0_ctrl.p_reg->GTCCR[3]=duty;    /* duty: 0.5ms → 0° */

    /* OLED */
    oled_init();
    fb_clr();
    fb_col(20U,0U,2U,"ORN",0); fb_col(52U,0U,2U,"YEL",0);
    fb_col(84U,0U,2U,"BLU",0); fb_col(116U,0U,2U,"PNK",0);
    oled_flush();

    for(;;)
    {
        /* IR sensor */
        R_IOPORT_PinRead(&g_ioport_ctrl,BSP_IO_PORT_00_PIN_00,&rx);
        if(rx==BSP_IO_LEVEL_HIGH&&prx==BSP_IO_LEVEL_LOW){cc++; if(servo_t==-1)servo_t=0;}

        /* Relay state machine (teammate's control logic) */
        switch(st){
        case NORMAL: if(cc>0){cc--;st=DELAY_OFF;tmr=0;} break;
        case DELAY_OFF: tmr++; if(tmr>=1000){R_IOPORT_PinWrite(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_04,BSP_IO_LEVEL_LOW);st=OFF_PERIOD;tmr=0;} break;
        case OFF_PERIOD: tmr++; if(tmr>=1000){R_IOPORT_PinWrite(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_04,BSP_IO_LEVEL_HIGH);tmr=0;
            if(cc>0){cc--;st=DELAY_OFF;}else if(rx==BSP_IO_LEVEL_HIGH)st=DELAY_OFF;else st=NORMAL;} break;
        }
        R_IOPORT_PinWrite(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_11,rx);
        prx=rx;

        /* Servo state machine */
        if(servo_t>=0){servo_t++; if(servo_t==1500){duty=41650;g_timer0_ctrl.p_reg->GTCCR[3]=duty;}
         else if(servo_t==1700){duty=25000;g_timer0_ctrl.p_reg->GTCCR[3]=duty;servo_t=-1;}}
        stk++; if(stk>=100){stk=0;g_timer0_ctrl.p_reg->GTCCR[3]=duty;}

        /* UART colour counting */
        och=0U; uch=sci9_rx();
        switch(uch){case 'O':c[0]++;och=1U;break;case 'Y':c[1]++;och=1U;break;case 'B':c[2]++;och=1U;break;case 'P':c[3]++;och=1U;break;default:break;}

        /* OLED update */
        if(och){
            uint16_t fi; for(fi=(uint16_t)(2U*OW);fi<(uint16_t)(4U*OW);fi++)fb[fi]=0x00U;
            fb_col(20U,0U,2U,"ORN",c[0]);fb_col(52U,0U,2U,"YEL",c[1]);
            fb_col(84U,0U,2U,"BLU",c[2]);fb_col(116U,0U,2U,"PNK",c[3]);
            oled_flush();
        }
        R_BSP_SoftwareDelay(1,BSP_DELAY_UNITS_MILLISECONDS);
    }
}
