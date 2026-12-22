# 课程环境与验收顺序

先执行第 1 至 4 步。共享正常时跳过 VMware Tools 重装。准备电脑、编译出文件、在板上运行分别验收。保留每一步的版本、命令输出和失败原因，删去个人路径、账号及设备序列号后再提交记录。

## 1　宿主机与虚拟机

1. 盘点现有 Workstation Pro、Ubuntu 虚拟机、VS Code 和可用磁盘。课程包 GEC.zip 的 readme.png 将第 1、2 目录列为准备项。只在本地展开所需文件。
2. 参照 1.Ubuntu 内安装说明第 2 至 7 页。优先使用[博通官方修复版 Workstation Pro](https://support.broadcom.com/group/ecx/productdownloads?subfamily=VMware%20Workstation%20Pro&freeDownloads=true)。课件自带的 17.6.0 受[官方安全公告](https://brcm.tech/vmsa-2025-0004)影响。检查安装包数字签名，由本机用户确认许可、管理员授权和任何重启。保留现有系统安全设置。
3. 展开 Ubuntu18.04.4.rar，留足约 10 GiB 及后续增长空间。用 Workstation 打开 Ubuntu18.04.4-x64.vmx，出现选择时选“我已复制该虚拟机”。先断开虚拟网卡，不要把含预置账号的旧系统暴露在网络上。登录方式见安装说明第 10 页，密码不进仓库。
4. 在 Ubuntu 终端执行 `pwd`、`ls`、`uname -m`、`cat /etc/os-release`，记录发行版和机器架构。虚拟机架构只描述编译主机。

## 2　编辑器与共享目录

- 复用现有 VS Code，按 2.Code_Editor 的说明检查中文包和 Microsoft C/C++ 扩展。打开本仓库，不覆盖个人配置。
- 只将专用目录映射为 `share`，选择“总是启用”。删除镜像自带的失效共享项，避免把用户主目录、.git 或整个磁盘提供给来宾系统。
- 在 Windows 仓库根目录执行下列命令。按本机路径替换示例，该目录需预先存在。每个提交输出一个独立目录，重名时保留原目录。未提交的改动不会导出。

```powershell
.\tools\export-share.ps1 -Share 'D:\share'
```

在 Ubuntu 检查 `ls /mnt/hgfs/share`，进入上一步打印的版本目录，确认能看到 examples/hello.c。若目录为空，先核对虚拟机设置，再检查 `vmware-hgfsclient` 和 `command -v vmhgfs-fuse`。仍失败才按安装说明第 17 至 23 页排查 VMware Tools。

若目录在宿主机存在，但来宾看不到，检查本虚拟机“选项 → 共享文件夹”是否总是启用。已确认只暴露项目专用目录时，可用下列命令启用这台虚拟机已配置的共享。不要直接编辑正在运行的 VMX 或删除锁。命令中的变量应指向本机已安装的 vmrun.exe 和当前课程 VMX。

```powershell
& $vmrun -T ws list
& $vmrun -T ws checkToolsState $vmx
& $vmrun -T ws enableSharedFolders $vmx
```

来宾用 `findmnt -T "$PWD"` 核对实际文件系统。在已导出的源码目录运行 `sh tools/guest-preflight.sh "$PWD"`，检查挂载和源文件可读两项。普通本地目录中能看到 hello.c 不足以证明共享正常。

## 3　本机编译，再交叉编译

在共享目录中的版本根目录运行以下命令。构建文件默认写入来宾的 ~/gec-build，避免共享目录执行权限导致误判。

```sh
sh tools/course-check.sh
```

脚本先用 gcc 编译并运行 hello-host，检查输出 Hello, GEC!。随后用 arm-linux-gcc 生成 hello-arm，打印目标三元组、ELF 类型、浮点标志与解释器。默认按课程 ARM32 工具链验收。仅验证 Linux 主机时用 `sh tools/course-check.sh --host-only`。交叉编译器可通过 ARM_CC 指向另一份已核验的可执行文件。

运行 `sh tools/build-arm.sh` 会依次执行上述检查并生成 gec_board 和 SHA256SUMS。多人联调时建议每个版本用独立输出目录，避免覆盖上一版。

```sh
export GEC_OUT="$HOME/gec-build/$(basename "$PWD")"
sh tools/build-arm.sh
(cd "$GEC_OUT" && sha256sum -c SHA256SUMS)
```

以 `readelf -l` 确认完整加载器路径。镜像中的 file 可能只打印路径前缀。若串口只回显输入，用 `printf 'GEC_%d\n' 42` 检查是否另有一行 GEC_42。没有独立输出时，不继续粘贴长脚本或启动传输。先核实串口归属和启动日志。

## 4　接板与验证

按课程第 2 讲第 8 至 15 页检查实际板卡和串口。只在硬件已确认后配置终端，根据设备管理器选端口。记录板端 `uname -m`、`cat /proc/bus/input/devices`、`ls -l /dev/fb* /dev/input/event*`、`ls /lib/ld*`，对照 hello-arm 的 ELF 和动态加载器。条件允许时用 readelf 检查板上原生程序，确认 ABI。

选用已授权且支持 XMODEM 的终端。在开发板独立测试目录内选择未占用文件名，执行 `rx hello-arm`，发送同一文件，完成后 `chmod +x hello-arm` 和 `./hello-arm`。保存实际输出。未确认设备归属前不要写帧缓冲或安装串口驱动。

## 5　预检与普查脚本

可选的 Windows 采集工具为 tools/serial-capture.ps1。运行离线自测不打开设备。

~~~powershell
.\tools\serial-capture.ps1 -SelfTest
~~~

只有在明确获得端口独占权后，才可指定 -Port 和 -Seconds 被动接收。工具要求已有 8N1 无流控配置，不改线路参数，不清空队列。-Send 与 -SendFile 二选一，会向设备发出字节。先确认当前前台程序和命令提示符，不向未知应用发中断。-LogFile 必须为新文件，原始采集仅留本机。退出 0 表示收到了字节，1 表示打开或传输失败，2 表示参数或线路状态不符，3 表示未收到字节。仅有回显无法证明命令执行成功。


三个脚本都不安装软件、不改设备配置。宿主机和来宾预检输出 PASS、WARN、FAIL、INFO，有 FAIL 时返回 1。板卡普查按章节列出可读取的事实，未读取到的字段仍待确认。原始输出留在本地，提交前删除个人路径、用户名和标识符。

Windows 宿主机在仓库根目录运行，对应第 1、2 步。安装前带 `-Installer` 核对安装包，安装后去掉该参数再运行一次确认版本。`-Sha256` 只在拿到发布方摘要时使用。

```powershell
.\tools\host-preflight.ps1 -Installer 'D:\下载\VMware安装包.exe' -Vmx 'D:\GEC\1.Ubuntu\Ubuntu18.04.4\Ubuntu18.04.4-x64.vmx' -Share 'D:\share'
```

脚本报告系统位数与版本、内存、固件虚拟化、各盘剩余空间、Workstation 的版本与授权服务、安装包的数字签名和版本、课程镜像的磁盘文件与网卡及共享目录设置，以及 git、VS Code、CMake。电脑已启用 Hyper-V、内核隔离或 WSL2 时只提示 Workstation 将运行在较慢的兼容模式，不要求关闭这些功能。

课程虚拟机在共享目录内的版本根目录运行，对应第 1 节第 4 步和第 2 节。

```sh
sh tools/guest-preflight.sh "$PWD"
```

脚本报告发行版、架构、可用内存和磁盘、gcc 与 binutils、交叉编译器及其能否为板端找到 linux/fb.h 和 linux/input.h、共享目录是否已启用并可读，以及是否有网卡处于连接状态。

板卡对应第 4 节。串口出现命令提示符后，用文本编辑器打开 tools/board-survey.sh，全选复制并整段粘贴到串口终端，回车执行。出现丢字符时按小节分段粘贴。脚本只打印信息，用来在传输任何文件之前确认动态加载器、帧缓冲格式和触控协议，读法见[硬件依据](HARDWARE.md)。课件标注串口为 RS-232，实测前按 RS-232 电平对待：只用 RS-232 线缆或 USB 转 RS-232 转换器连接，不要把 TTL 电平的串口模块接到板载 DB9。
