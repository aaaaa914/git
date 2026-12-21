# 课程环境验证记录

2026-12-21 在同一台 Windows 宿主机和课程 Ubuntu 来宾内复核。源码版本 `553162a56aa8`，对照版本 `115ba73990aa`。本记录只覆盖实际执行的检查。

## M0 已完成

| 项目 | 结果 |
| --- | --- |
| 宿主机 | Windows 11 x64，Workstation Pro 26H2 build 25993741，安装包 Broadcom 签名有效 |
| 虚拟机 | Ubuntu 18.04.4 LTS，Linux 5.3.0-40-generic x86_64，2 vCPU，2 GiB 内存，外部网卡未连接 |
| 共享问题 | 起初主机路径存在但来宾的 /mnt/hgfs 为空。通过 vmrun 对当前 VM 启用专用共享，确认保存的 HGFS 开关和来宾中实际的 fuse.vmhgfs-fuse 挂载 |
| 验收 | host-preflight 与 guest-preflight 各为 0 失败、0 警告。来宾可读取导出版本的 examples/hello.c。没有重启验证跨启动持久性 |

## M1 编译已完成，实板运行待验证

- 来宾原生 gcc 7.4.0 编译并运行 hello-host，输出 `Hello, GEC!`。
- 课程 Buildroot 2016.11 的 arm-linux-gcc 5.4.0 报告 arm-none-linux-gnueabi。两份 ARM 可执行文件为 32 位小端 EABI5，soft-float ABI。readelf 显示解释器为 /lib/ld-linux.so.3。此处只描述产物。
- 用独立目录重建对照版本。新旧三份程序与来宾原有产物一一进行 cmp 比较，结果相同。将新版本复制回宿主机后逐项校验 SHA-256。

| 文件 | SHA-256 |
| --- | --- |
| hello-host | `0d6855fd729ea010a1a1303f0358a9e0d7f8c8f182a5dbb6e6a101e054ef62f5` |
| hello-arm | `80ab8fe8bbf177526f4fc3bde9f3ac6a4bbe207279cf4871c0b1e2e76c236eb1` |
| gec_board | `b44f2512c7d47834871c1a88f06ce5f9b51f9a763157f61cae4e43f64d899923` |

## 回归结果

| 验证 | 结果 |
| --- | --- |
| Windows MSVC Debug、Release | 各 7/7 通过，覆盖裁剪、行填充、事件归帧、坐标回放与参数错误 |
| Ubuntu 课程来宾 | 三组 C 单元测试通过。五点回放得到 5/5，BMP 和 Windows 同一五点回放逐字节相同 |
| Linux 设备路径 | 在 x86_64 上对 /dev/null 运行 --probe，返回 1 且未写入，符合预期 |
| sh tests/check-preflight.sh | 缺失编译器、错误源目录、误用原生 GCC 均被识别，板卡报告基本格式与敏感字段检查通过 |

## T3 串口联调

已识别 CH340，驱动版本 3.9.2024.9。原生接口能打开串口，GetCommState 返回 115200、8N1，重新设置参数时 SetCommState 报 Windows 错误 31。沿用已有配置时有输入回显，但没有看到 shell 提示符，标记命令也没有独立输出。不能仅凭回显认定命令已执行，也无法据此判定驱动是唯一原因。

尚未传输程序、写屏或更改板端启动项。下一步在板端可安全操作时采集串口启动日志，先辨认控制台和登录状态。若只看到回显，检查前台应用是否占用串口，核实串口线、接口和实际控制台。确认 shell 后依次执行只读普查、ABI 比对、板端 hello 与受控显示测试。原始日志留在本地。
