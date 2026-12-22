# GEC Panel · 屏幕与触控自检终端

面向 GEC6818 Linux 课程开发。首版用一屏验证颜色通道、触点位置和点击去重。在实板上依次点击四角与中心，命中点变绿，底部显示白、黄、青、绿、品红、红、蓝、黑八个色条。任意顺序均可。达到 5/5 只表示五处已命中，颜色和坐标误差仍需人工检查。

**状态**　旧版 553162a 已在一块 GEC6818 上通过自检。当前验收分支在 Windows 和 Linux 离线复核，保留原板端入口，尚未实板复测或发布。先读[验收记录](docs/ACCEPTANCE.md)、[交接说明](docs/HANDOVER.md)和[旧版实板记录](docs/BOARD_RUN_2026-12-21.md)。

## 新成员从这里开始

1. 阅读[项目计划和任务划分](docs/PLAN.md)，在任务上说明负责范围。
2. 按[环境搭建](docs/SETUP.md)完成虚拟机、共享目录、原生编译、交叉编译和板上 hello 验证。每台电脑、每个来宾和每块板先用 tools 中的预检脚本自检，见该文档第 5 节。
3. 参照[架构与接口](docs/ARCHITECTURE.md)选择模块，在电脑上运行下列检查。等待板卡时可先做主机测试。
4. 参照[板端验收表](docs/HARDWARE.md)联调。合并前执行[协作清单](CONTRIBUTING.md)。

## Windows 主机回放

安装有 C++ 工具链和 CMake 的 Visual Studio 环境可从仓库根目录执行。脚本会在 PATH 和 VS 安装目录中查找工具，验证时将项目警告视为错误。

```powershell
.\tools\check.ps1
.\build-host\Release\gec_preview.exe .\build-host\panel.bmp 100 120 700 120 400 240
```

示例生成 800 × 480 的 BMP，输出应为 3/5。尺寸仅供电脑测试。可继续追加坐标对，省略坐标则生成初始画面。使用独立输出路径，同名文件会被覆盖。单配置生成器的程序直接位于 build-host 下。

## Linux 主机与课程板端

已装 CMake 的 Linux 主机运行以下命令。第一组兼容 CMake 3.10。只用标准 C 库，Linux 适配需要系统 UAPI 头文件。

```sh
mkdir -p build
(cd build && cmake -DGEC_STRICT=ON .. && cmake --build . && ctest --output-on-failure)
./build/gec_preview build/panel.bmp 100 120 700 120 400 240
```

课程 Ubuntu 虚拟机无需 CMake。在已通过 hello 验证的版本目录执行 `sh tools/build-arm.sh`，默认产物为 `~/gec-build/gec_board`。脚本不会自动下发或访问硬件。

## 目录

| 路径 | 用途 |
| --- | --- |
| examples、tools | 环境验收、共享导出和构建脚本 |
| tools 下的预检与普查脚本 | 宿主机与来宾输出检查结果，板卡脚本分节采集只读信息，串口采集脚本收发控制台字节 |
| include/gec、src | 可复用的纯 C 绘图和输入模块 |
| demo | 自检规则、画面与电脑回放入口 |
| platform/linux | fbdev、evdev 设备适配与板端入口 |
| tests、.github/workflows | 回归测试与双平台检查 |
| docs | 规划、架构、环境与硬件验收 |

仓库不分发课程资料、虚拟机、编译器、驱动、账号或原始数据集。
