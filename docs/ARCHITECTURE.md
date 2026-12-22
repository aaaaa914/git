# 架构与接口

采用单进程、单事件循环、同步绘图。现阶段只在按下时重绘，避免后台轮询绘图、并发改写和额外线程。核心不持有文件描述符，也不依赖操作系统头文件。

```mermaid
flowchart LR
  CLI["电脑坐标回放"] --> T["GecTouch 事件归帧"]
  EV["Linux evdev"] --> T
  T -->|"GEC_PRESS"| D["五点命中状态"]
  T -->|"GEC_RESYNC"| EV
  D --> R["色条和靶点绘制"]
  R --> S["GecSurface 边界裁剪"]
  S --> B["内存画布与 BMP"]
  S --> F["Linux fbdev 映射"]
```

## 可复用接口

| 接口 | 约定 |
| --- | --- |
| gec_surface_init | 借用从可见窗口起点开始的字节区，调用方保证生命周期。宽高为像素，stride 和 bytes 为字节。成功返回 0，失败不应继续绘图 |
| gec_fill | 左上角为原点，矩形右边与下边不包含在内，超界裁剪。颜色输入 0x00RRGGBB，小端 RGB565 或 XRGB8888，高字节写满 |
| GecFont | 定宽点阵字库描述：字形按行存储，调用方负责提供至少 count × height × row_bytes 字节的有效存储。每行最高位为最左像素，row_bytes = (width + 7) / 8，末字节超出 width 的位忽略。内建 gec_font_ascii8x16 覆盖 0x20–0x7e，8×16 单元，步进 8 像素 |
| gec_text_draw_glyph | 在 (x, y) 绘制一个字形单元并按画布裁剪；code 被字库覆盖返回 1，否则 0 且不绘制 |
| gec_text_draw | 从 (x, y) 向右逐字节绘制文本，超出字库范围的字节只推进笔位不绘制；返回像素进给，最大为 INT_MAX |
| gec_text_width | 返回 gec_text_draw 的像素进给，用于排版对齐 |
| gec_touch_init | 使用驱动快照初始化 X、Y 的最小值、最大值、当前值和接触状态。若已按住，等抬起后再计数 |
| gec_touch_feed | X、Y 可分开到达，CONTACT 记录接触状态，REPORT 结束一帧。仅按下沿产生 GEC_PRESS，坐标钳位到视口并按最近像素取整 |
| GEC_DROPPED | 忽略至下一帧边界，返回 GEC_RESYNC。平台重新查询轴和按键快照并重新初始化，禁止猜测触点 |
| gec_diagnostic_press | 参数为已映射的合法屏幕坐标，命中半径为短边整除 14。位图记录已命中的五点，重复命中不加分 |

诊断布局范围为宽 320 至 16384、高 200 至 16384 像素。这是软件的显示限制。驱动上报的实际尺寸始终优先。每个实例由单个调用方串行操作，不保证多线程并发写入安全。

## 设备生命周期

1. `--probe` 只读打开设备，查询分辨率、行长、虚拟窗口、位域、按键和绝对坐标范围。不映射、不写屏。
2. `--run` 也执行探测。先验证行长与映射长度，再建立共享映射。只访问可见窗口，保存原画面，内存开销约为宽 × 高 × 每像素字节数，另有帧缓冲映射。分配失败时不绘图。
3. 在 poll 循环逐条读取 input_event，使用系统结构定义。输入设备断开或短读时停止。按下时重画并输出坐标。SIGINT、SIGTERM、SIGHUP 请求退出，随后恢复可见窗口、解除映射、关闭描述符。
4. 运行期间要求显示模式稳定，程序独占测试画面。暂不管理桌面合成器、VT 切换或其他同时写屏的程序，断电或 SIGKILL 无法保证恢复。

[Linux 内核帧缓冲接口](https://docs.kernel.org/fb/api.html)和[输入事件协议](https://docs.kernel.org/input/event-codes.html)用于核对驱动约定，具体板级参数按实测填写。

## 接入其他工程

```cmake
add_subdirectory(path/to/gec-panel)
target_link_libraries(your_app PRIVATE gec::core)
```

作为子目录引入时，默认仅生成静态库，测试与示例不会加入父工程。公开声明位于 include/gec，提供 C++ 链接保护。核心的公开结构体属于源码接口，变更后使用者应同步重编译。将来扩展多点或校准时保持按下事件语义，必要时新增接口并记录迁移方案。
