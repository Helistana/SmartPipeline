# SmartPipeline — 基于 RA4M2 的红外对管流水线产品自动计数与分装系统

2026 年全国大学生嵌入式芯片与系统设计竞赛 · 应用赛道

## 系统架构

```
感知层(红外对管+摄像头) → 控制层(RA4M2) → 执行层(继电器+舵机) → 交互层(OLED+PC)
```

## 硬件方案

| 器件 | 型号 | 说明 |
|------|------|------|
| 主控 | RA4M2 (R7FA4M2AD3CFP) | ARM Cortex-M33, 100MHz |
| 红外发射 | Everlight IR333C | 38kHz PWM 调制 |
| 红外接收 | Everlight IRM-3638 | 一体化带通滤波 |
| OLED | SSD1306 0.96" 128×64 | I2C 接口 (P407/P408) |
| 继电器 | Songle SRD-05VDC | 传送带启停控制 (P104) |
| 舵机 | GPT3 PWM (P112) | 分拣执行 |
| 串口 | CH340 USB-TTL | SCI9 (P109/P110), 115200bps |

## 引脚分配

| 引脚 | 功能 |
|------|------|
| P000 | IR 接收 (输入) |
| P014 | IR 发射 (输出) |
| P104 | 继电器控制 |
| P111 | LED 指示 |
| P112 | 舵机 PWM (GPT3 GTIOCB) |
| P407 | OLED SDA |
| P408 | OLED SCL |
| P109 | SCI9 TXD → PC |
| P110 | SCI9 RXD ← PC |

## 目录结构

```
├── mcu/                          # MCU 端代码 (RA4M2)
│   ├── src/
│   │   ├── hal_entry.c           # 主程序 (继电器+舵机+UART+OLED)
│   │   └── hal_warmstart.c       # 启动配置
│   ├── ra_gen/                   # FSP 生成文件 (GPT/IOPORT/时钟配置)
│   └── ra_cfg/                   # FSP 配置文件
├── pc/                           # PC 端代码 (Python)
│   ├── color_counter.py          # OpenCV 颜色识别 + 串口发送
│   └── hsv_presets.txt           # HSV 调参预设
└── README.md
```

## 核心技术

1. **38kHz 红外调制抗干扰**: GPT 定时器生成载波, IRM-3638 接收头带通滤波, 环境光抑制 >40dB
2. **OpenCV 视觉颜色识别**: HSV + KNN 分类器, 橙/黄/蓝/粉四色检测, 串口单字符指令透传
3. **中断+去抖高速计数**: 三级滤波 (硬件载波+20ms确认+50ms间隔), 精度 ≤0.1%
4. **UART PC-MCU 联动**: SCI9 串口 115200bps, 自定义精简指令集 (O/Y/B/P)

## 性能指标

| 指标 | 数值 |
|------|:----:|
| 计数精度 | ≤ 0.1% |
| 检测速度 | ≥ 300 件/分钟 |
| 响应延迟 | ≤ 10ms |
| 8h 误触发 | 0 |

## 编译与运行

### MCU 固件编译

使用 e2studio + GCC ARM Embedded 工具链, 或命令行编译:

```bash
cd mcu/Debug
make clean && make -j8 all
```

烧录 `SmartPipeline.hex` 到 RA4M2 开发板。

### PC 颜色识别

```bash
pip install opencv-python pyserial
python pc/color_counter.py --port COM3
```

按键操作:
- `1/2/3/4` — 切换颜色调 HSV 参数
- `s` — 保存 HSV 预设
- `q/Esc` — 退出

## 工作流程

```
物体通过传送带 → 红外对管检测 → RA4M2 中断捕获
    ↓
USB 摄像头采集图像 → PC OpenCV 识别颜色 → 串口发 O/Y/B/P
    ↓
RA4M2 计数+1 → 继电器控制传送带 → 舵机分拣 → OLED 实时显示
```

## 许可证

MIT License
