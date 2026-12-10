# Quard-Star / TimerOS 硕士秋招嵌入式复习与大厂面经指南

> [!NOTE]
> 本文档严格对应你的笔记 [quard_star.md](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md)（共 18 个一级章节）与补充问答 [面试问题.md](file:///E:/MarkdownFile/操作系统/quard-star/面试问题.md)，并结合牛客网、小红书等平台**大疆（DJI）、华为（海思/终端/车BU/通用软件）**近年的嵌入式/系统底层面经整理而成。

---

## 一、秋招投递视角：笔记章节优先级地图

你的项目覆盖了 **“Bootloader 搬运 → OpenSBI 固件（M 态 + PMP Domain） → 内核启动与设备树 → Sv39 虚拟内存 → Trap 与抢占调度 → VirtIO/UART 驱动 → EasyFS 文件系统 → 用户态 Shell”** 完整链路，对于华为（海思、OS 内核/鸿蒙底层、终端/车 BU）和大疆（车载、飞控/Linux 边缘平台）都是非常硬核的项目背景。

```mermaid
flowchart LR
    A["底层基石 (第1-4章)<br/>指令集 / Makefile / ELF / 链接脚本"] --> B["启动与固件 (第5-10章)<br/>QEMU / Boot / OpenSBI / PMP Domain"]
    B --> C["核心内核 (第11,15,16,17章)<br/>系统调用 / Sv39页表 / Trap / 抢占调度"]
    C --> D["驱动与存储 (第12,13,14,18章)<br/>设备树 / PLIC / UART / VirtIO / EasyFS / Shell"]
```

| 复习优先级 | 对应章节 | 大疆 / 华为考察比重 | 面试定位 |
| :--- | :--- | :--- | :--- |
| **P0（必背必深挖）** | 第 1、3、7、11、12、15、16、17 章 | ★★★★★ | 决定技术一/二面能否通过的核心：ELF/链接脚本、启动流程、中断与 PLIC、Sv39 虚实映射、Context Switch 与 Trap、驱动与阻塞唤醒 |
| **P1（项目亮点加分）** | 第 8、9、10、14、18 章 | ★★★★☆ | 体现你做过完整 OS 而非只写过裸机/FreeRTOS：OpenSBI ABI、PMP Domain 隔离、EasyFS 磁盘布局与锁序、`fork`/`exec` |
| **P2（工具与工程素养）** | 第 2、4、5、6、13 章 | ★★★☆☆ | Makefile 增量构建坑、交叉工具链 ABI、QEMU 板级外设建模、`printk` 可变参数与可重入陷阱 |

---

## 二、按章节复习与大疆/华为高频面试追问

---

### 第 1 章：RISC-V 指令集

* **笔记定位**：[quard_star.md#L1-L2350](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L1-L2350)

#### 核心知识点
1. **Load-Store 架构与数据加载**：
   * RV64 下 `lui` 会把 32 位结果符号扩展到 64 位，因此 `li sp, 0x80100000` 会被展开为 `lui + addiw + slli` 三条指令。
   * `lla` 永远生成 PC 相对寻址（`auipc + addi`）；`la` 在 `nopic` 下等价于 `lla`，在 `-fPIC` 下走 GOT 表加载。
2. **访存扩展与对齐**：
   * RV64 中 `lb`/`lh`/`lw` 读取后会**符号扩展**到 64 位，`lbu`/`lhu`/`lwu` 为**零扩展**；MMIO 访问通常不能依赖硬件非对齐访问，C 层 `volatile` 只阻止编译器优化，不能替代内存屏障（`fence`）。
3. **调用约定（psABI）与寄存器分类**：
   * Caller-saved：`ra (x1)`、`t0~t6`、`a0~a7`（参数与返回值）。
   * Callee-saved：`sp (x2)`（16 字节对齐）、`s0~s11`。这也是第 16 章 `switch.S` 中 `__switch` 只保存 `ra`、`sp`、`s0~s11` 的根本原因。
   * `tp (x4)`：Linux RISC-V 内核常将 `tp` 指向当前线程 `current`，但 **TimerOS 未实现用户态 TLS，而是通过全局 `current_slot` 获取当前线程**（虽然 `kerneltrap.S` 会保存/恢复 `x4`）。
4. **CSR 与特权级（M / S / U）**：
   * 核心异常 CSR：`m(s)tvec`（Direct 模式 vs Vectored 模式）、`m(s)epc`（`ecall` 时需软件手动 `+4`）、`m(s)cause`（最高位 1 为中断、0 为同步异常）、`m(s)tval`（出错地址或非法指令值）、`m(s)status`（`SIE`/`MIE` 全局开关、`SPIE`/`MPIE`、`SPP`/`MPP` 表示**返回目标特权级**而非当前模式）、`m(s)scratch`、`satp`。
   * `wfi` 是节能提示指令，规范允许伪唤醒或实现为 NOP，因此必须放在循环条件检查中；即便全局 `SIE=0`，局部使能（`sie`）且挂起（`sip`）的中断依然可以唤醒 `wfi`（如 `idle_main()` 的做法）。
5. **RISC-V vs ARM64 关键对照**：
   * 条件跳转：RISC-V 直接比较两个寄存器（`beq/blt/bge`），无状态标志位寄存器；ARM64 靠 `cmp` 设置 NZCV 后再 `b.eq`。
   * `mtvec` ↔ `VBAR_ELx`、`mepc` ↔ `ELR_ELx`、`mcause` ↔ `ESR_ELx`、`csrr/csrw` ↔ `mrs/msr`、`ra` ↔ `LR(x30)`。

#### 大疆 / 华为高频面试题
1. **（华为/海思高频）`volatile` 的作用是什么？在你的项目里用在了哪里？能保证原子性或防止 CPU 乱序吗？**
   * **答题要点**：`volatile` 防止编译器把寄存器读写缓存到通用寄存器或重排/合并访存，典型如 `uart_test.c` 中读 `UART_LSR`、写 `UART_THR`。它**不能**保证原子性（RMW 需靠关中断或 `AMO`/`LR-SC`），也**不能**阻止多核/总线硬件乱序（需 `fence` / 内存屏障）。
2. **（大疆/华为）函数调用时 Caller-saved 和 Callee-saved 寄存器是怎么配合的？为什么任务切换汇编只存 `s0~s11` 而 Trap 要存全套 31 个通用寄存器？**
   * **答题要点**：任务切换 `__switch` 是 C 函数主动调用，编译器已自动保护 caller-saved 寄存器，只需按 ABI 存 `ra, sp, s0~s11`；而 Trap（中断/异常）可能在任意指令边界异步发生，必须由 `__alltraps` 保存全部通用寄存器及 `sstatus`/`sepc`。

---

### 第 2 章：Makefile

* **笔记定位**：[quard_star.md#L2351-L2465](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L2351-L2465)

#### 核心知识点
1. **变量赋值区别**：`=` 递归展开、`:=` 立即展开、`?=` 未定义才赋值（如 `DEVICE_TREE ?= 1`、`IRQ_DEBUG ?= 1`）、`+=` 追加、`override` 强制覆盖命令行传参。
2. **自动变量与伪目标**：`$@`（目标）、`$<`（第一个正常前置依赖）、`$^`（去重后的全部正常依赖，不含 `|` 后的 order-only 依赖）；`.PHONY` 防止目录中同名文件干扰。
3. **项目构建踩坑点**：
   * 相对路径相对于**当前工作目录**（如 `make -C quard-star/os/user`），而非 Makefile 所在路径。
   * `os/user/Makefile` 中目标写 `time` 而产物输出到 `$(BIN_DIR)/time`，且未把 `user.ld` 与头文件列入依赖，导致无法靠时间戳精确增量更新（因此 `os/Makefile` 的 `build_app` 用了 `$(MAKE) -B -C ./user` 强制重建）。

#### 大疆 / 华为高频面试题
* **（华为工程实践）Makefile 里 `=` 和 `:=` 有什么区别？如何解决头文件修改后 `.c` 文件不重新编译的问题？**
  * **答题要点**：`=` 延时展开可能引发循环引用，`:=` 在定义时展开一次。头文件依赖通常结合 GCC 的 `-MMD -MP` 生成 `.d` 依赖文件并 `-include $(DEPS)` 引入。

---

### 第 3 章：程序是如何变成可执行文件的（编译链接、ELF 与 `.ld`）

* **笔记定位**：[quard_star.md#L2466-L3412](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L2466-L3412)

#### 核心知识点
1. **四阶段构建**：预处理（`-E`）→ 编译（`-S`）→ 汇编（`-c`，生成 `ET_REL` 可重定位 `.o`）→ 链接（生成 `ET_EXEC` 或 `ET_DYN`）。内核和裸机程序使用 `-nostdlib`，不链接系统 CRT 和 `libgcc`，需自行提供 `memcpy`/`memset` 等基础实现。
2. **ELF 节（Section）与段（Segment）**：
   * 链接视角看 Section（`.text`、`.rodata`、`.data`、`.bss` 为 `SHT_NOBITS` 在磁盘文件占 0 字节，节省 Flash 空间）。
   * 加载视角看 Program Header 中的 `PT_LOAD` Segment（`p_offset`、`p_vaddr`、`p_filesz`、`p_memsz`），内存多出的 `p_memsz - p_filesz` 对应 `.bss` 清零区。
   * **项目细节**：TimerOS 内核 `kvmmake()` 将 `etext` 之前映射为 `R|X`，`etext` 之后统一映射为 `R|W`，因此内核 `.rodata` 在硬件页表层面**并未写保护**；内核 `entry.S` 本身也没有清 `.bss` 的循环，而是依赖 `build.sh` 用 `/dev/zero` 初始化 32 MiB `fw.bin` 并由 `boot/start.s` 搬运固定 6 MiB 窗口。
3. **LMA vs VMA 与重定位**：
   * **LMA**（Load Memory Address，加载/烧录地址，如 STM32 Flash）vs **VMA**（Virtual/Execution Address，运行地址，如 RAM）。
   * 对比三种模式：
     * **STM32 裸机 XIP**：`.text` 的 LMA=VMA 在 Flash；`.data` 的 LMA 在 Flash、VMA 在 RAM，由 `Reset_Handler` 搬运并清零 `.bss`。
     * **Quard-Star 内核**：`os/os.ld` 将所有段 VMA=LMA 链接在 `0x80200000`（DRAM），`build.sh` 把 `os.bin` 放在 Flash 偏移 `0x800000`，由 `boot/start.s` 先搬到 DRAM 再执行。
     * **TimerOS 用户程序**：`loader.c::load_elf()` 解析 `PT_LOAD`，忽略 `p_paddr`，用 `kalloc()` 分配物理页（顺带清零），按 `p_vaddr` 和 `p_flags` 映射到用户页表。
   * `-mcmodel=medany` 生成 PC 相对代码寻址，但**不等价于 PIE/PIC**——`.data` 中的全局指针变量依然存储链接期绝对地址，必须有 `.rela.dyn`（`R_RISCV_RELATIVE`，`Result = B + A`）重定位才能真正位置无关运行。
4. **`os/os.ld` 关键符号**：定义 `ENTRY(_start)`，将 `.text.entry` 放最前，4K 对齐 `.text.trampoline`（`trampoline`），并在 `.rodata` 内用 `KEEP(*(.initcall.driver))` / `KEEP(*(.initcall.probe))` 收集驱动初始化表，最后 `PROVIDE(kernelend = .)` 作为物理页帧分配器起点。

#### 大疆 / 华为高频面试题
1. **（大疆/华为 P0 必考）从上电到 `main()` 经历了什么？`.data` 和 `.bss` 分别存在哪里，谁负责初始化？**
   * **答题要点**：先对比标准 MCU（`Reset_Handler` 搬 `.data`、清 `.bss`、配时钟树），再讲自己 Quard-Star 项目的启动链路：MROM → `boot/start.s` 搬运 `os.bin` 到 `0x80200000` → OpenSBI → `entry.S` 建 `boot_stack_top` → `os_main()`。主动点出项目里 `.bss` 靠镜像零填充 + 6 MiB 窗口搬运而非 `entry.S` 清零循环，体现对细节的掌控。
2. **（大疆高频）如果需要在链接脚本中把某个高频函数或 DMA 缓冲区放到指定内存区域（如 TCM / 指定 SRAM），怎么做？**
   * **答题要点**：在 `.ld` 的 `MEMORY` 与 `SECTIONS` 中声明自定义段名（如 `.fast_code`），配合 `KEEP` 或 LMA/VMA 重定向；代码里用 `__attribute__((section(".fast_code")))` 修饰函数或变量。
3. **（华为高频）动态链接与静态链接的区别？ELF 里 `.rela.dyn` / GOT / PLT 是干什么的？**
   * **答题要点**：结合第 3 章 `la` vs `lla` 和 OpenSBI `FW_PIC` 的 `R_RISCV_RELATIVE` 讲解符号解析与加载基址偏移（Bias `B + A`）。

---

### 第 4 章：配置工具链

* **笔记定位**：[quard_star.md#L3413-L3554](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L3413-L3554)

#### 核心知识点
1. **三元组（Triplet）**：`build`（编译工具链的机器）、`host`（运行工具链的机器）、`target`（生成代码的目标机器）。`riscv64-unknown-elf` 中的 `elf` 指代裸机/无 OS 目标约定（使用 Newlib），而非“只有裸机用 ELF”。
2. **ISA / ABI / Code Model**：
   * `-march` 决定允许生成的指令集（如 `rv64gc` vs `rv64imac_zicsr`）；`-mabi` 决定函数调用与栈传递规则（`lp64` vs `lp64d`）。注意 `lp64` 并不禁止生成浮点指令，只要 `-march` 允许即可。
   * 本地工具链（GCC 16.1.0 + Newlib 4.6.0）关闭了 multilib，默认库按 `rv64gc` + `lp64d` 编译，因此项目用 `-mcmodel=medany` 配合 `-nostdlib -ffreestanding` 编译内核与用户态，避免混用不匹配的 ABI 库。

#### 大疆 / 华为高频面试题
* **（华为/海思）`-ffreestanding` 和 `-nostdlib` 有什么区别？为什么内核不能直接调用标准 `libc` 的 `printf`？**
  * **答题要点**：`-ffreestanding` 告诉编译器不假定存在完整宿主环境（如 `main` 特殊语义和标准库行为）；`-nostdlib` 控制链接器不链接 `crt0` 和标准 `libc`/`libgcc`（因此内核要自己实现 `strlen`/`memcpy` 和 `printk`）。

---

### 第 5 章：自定义开发板（QEMU 11.1.1）

* **笔记定位**：[quard_star.md#L3555-L4152](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L3555-L4152)

#### 核心知识点
1. **QEMU 构建与 QOM 模型**：在 `hw/riscv/Kconfig`（仅支持 `bool`）和 `meson.build` 注册 `CONFIG_QUARD_STAR`；在 `quard_star.c` 通过 `TypeInfo` 与 `QuardStarState` 实例化 SoC（最多 8 harts）、pFlash、PLIC、ACLINT（SWI + MTIMER）、3 个 UART、Goldfish RTC 与 VirtIO-MMIO。
2. **核心物理内存映射（`quard_star_memmap`）**：
   * `MROM`: `0x0`（32 KiB，存放 `riscv_setup_rom_reset_vec` 复位指令与 `fw_dynamic_info`）
   * `CLINT/ACLINT`: `0x02000000`
   * `PLIC`: `0x0c000000`（大小 `0x210000`）
   * `UART0/1/2`: `0x10000000` / `0x10001000` / `0x10002000`
   * `VIRTIO0`: `0x10100000`
   * `FLASH (PFLASH_CFI01)`: `0x20000000`（32 MiB）
   * `DRAM`: `0x80000000`（1 GiB 硬编码，不随 `-m` 改变）
3. **关键概念辨析**：PLIC 的 **context** 指的是 `(hart, privilege_mode)` 组合的中断接收目标（如 hart0 S-mode 为 context 1），不是 CPU 寄存器上下文。

#### 大疆 / 华为高频面试题
* **（大疆/华为）板子刚上电时 CPU 执行的第一条指令在哪里？如果真机启动介质从 Flash 换成 eMMC/SD 卡，Reset 流程有什么不同？**
  * **答题要点**：结合 QEMU `MROM`（`0x0`）跳转到 Flash `0x20000000` 说明片内 BootROM 读取 Strapping 引脚/配置，把第二阶段 Bootloader 载入 SRAM/DDR 再跳转的通用原理。

---

### 第 6 章：制作测试固件验证 UART 打印

* **笔记定位**：[quard_star.md#L4153-L4264](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L4153-L4264)

#### 核心知识点
1. **M 态最小 Bring-up 固件（`test/uart/`）**：不依赖 OpenSBI 和 OS，直接在 Flash（`0x20000000`）上 XIP 执行。
2. **`start.S` 多核停泊**：读取 `mhartid`，非 0 核执行 `wfi; j .Lpark` 挂起，仅 0 号核设置 `sp = 0x80100000` 后进入 `uart_main()`。
3. **轮询发送**：写 `UART_THR` 前必须轮询 `UART_LSR & LSR_THRE`（bit 5），并将 `\n` 转为 `\r\n`。

#### 大疆 / 华为高频面试题
* **（华为 Bring-up 高频）新板子回来什么输出都没有（串口无打印），你怎么一步步排查？**
  * **答题要点**：供电与复位电平 → 时钟源/晶振与波特率分频（对应第 12 章提到的 `clock-frequency` / `divisor`）→ 串口引脚复用（PinMux）与 TX/RX 接反 → 链接脚本入口地址与 Boot 模式引脚 → 极简汇编点亮 LED 或直接轮询 LSR 写 THR 验证最小通路。

---

### 第 7 章：RISC-V 的分阶段启动流程

* **笔记定位**：[quard_star.md#L4265-L4577](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L4265-L4577)

#### 核心知识点
1. **实际启动链路**：`MROM (0x0)` → `Flash Loader (boot/start.s @ 0x20000000)` → `OpenSBI (FW_JUMP @ 0x80000000)` → `TimerOS (0x80200000)` → `initproc / user_shell`（U-Boot 阶段在本项目跳过）。
2. **`fw.bin`（32 MiB）Flash 布局与 `start.s` 搬运映射**：
   * `0x20080000` (512 KiB) → `0x82200000`：SBI DTB
   * `0x20100000` (512 KiB) → `0x82000000`：Kernel DTB（注意内核解析器上限为 64 KiB）
   * `0x20200000` (2 MiB) → `0x80000000`：OpenSBI (`fw_jump.bin`)
   * `0x20400000` (4 MiB) → `0xb0000000`：Trusted Domain 固件
   * `0x20800000` (6 MiB) → `0x80200000`：TimerOS (`os.bin`)
3. **跳转规范与项目瑕疵**：
   * `start.s` 跳转 OpenSBI 前设置 `a0 = mhartid`、`a1 = 0x82200000`（SBI DTB）。Kernel DTB 地址 `0x82000000` 并不在此处通过 `a1` 传，而是由 OpenSBI Domain 的 `next-arg1` 传给内核。
   * **多核瑕疵**：`start.s` 中所有核都会执行 `load_data`，非 0 核仅靠 `loop 0x1000` 延时，无真正的多核同步屏障（本项目常规配置 `-smp 1`）。

#### 大疆 / 华为高频面试题
1. **（大疆高频）为什么 Bootloader 通常分成 FSBL/SPL 和主 Bootloader 两阶段？如果产品要求上电 500ms 内完成启动，怎么优化？**
   * **答题要点**：片上 SRAM/BootROM 容量极小，Stage 1 只初始化时钟/DDR 并加载 Stage 2。启动优化可从：裁剪不必要外设探测、DMA/4线或QSPI Flash 提速、缩小搬运窗口（避免像固定 6 MiB 空搬全零区域）、跳过冗余串口打印/超时等待、XIP 或精简设备树入手。
2. **（大疆车载/无人机）如果做支持断电保护的 OTA 升级，Bootloader 怎么设计防变砖？**
   * **答题要点**：双分区 A/B Bank + 元数据状态标志（Trial/Valid）+ CRC/签名校验 + 硬件看门狗（Watchdog）超时自动回滚旧分区。

---

### 第 8 章：移植 OpenSBI

* **笔记定位**：[quard_star.md#L4578-L7895](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L4578-L7895)

#### 核心知识点
1. **SBI 定位与调用机制**：SBI 是规范，OpenSBI 是运行在 M 态的参考实现（类似 ARM 的 ATF）。S 态通过 `ecall`（异常码 9）向 M 态请求服务：`a7=EID`、`a6=FID`、`a0~a5` 为参数，返回 `sbiret{error(a0), value(a1)}`，handler 执行 `mepc += 4` 后 `mret` 返回。
2. **启动冷热核分离（`fw_base.S` & `sbi_init.c`）**：
   * Coldboot 抽奖（`amoadd.w` / `atomic_xchg`）选出一个 Boot Hart 执行全系统初始化（`sbi_scratch_init` → `sbi_domain_init` → 子系统初始化 → **`sbi_domain_finalize()` 必须在 `sbi_hart_pmp_configure()` 之前** → `wake_coldboot_harts()` 发 IPI 唤醒从核）。
   * Warmboot 核在 `wfi()` 中等待 `coldboot_done` 标志，唤醒后只初始化每核私有状态。
3. **M 态切入 S 态（`sbi_hart_switch_mode()`）**：设置 `mstatus.MPP = PRV_S`、`mepc = next_addr (0x80200000)`、清空 `sie`/`satp`（关闭分页进入裸物理模式）、置 `a0 = hartid`、`a1 = next_arg1 (0x82000000)`，最后执行 `mret`。
4. **固件模式**：`FW_PAYLOAD`、`FW_DYNAMIC`、`FW_JUMP`（本项目使用 `FW_JUMP`，`FW_TEXT_START=0x80000000`，跳板目标被 Domain 配置覆盖为 `0x80200000`）。

#### 大疆 / 华为高频面试题
1. **（华为 RISC-V / OS 岗高频）OpenSBI 在 RISC-V 系统里起什么作用？M 态是如何把特权级降到 S 态进入内核的？为什么不直接 `jr 0x80200000`？**
   * **答题要点**：`jr` 只能改 PC 不能改特权级；必须通过写 `mstatus.MPP = 1 (S-mode)`、`mepc = 内核入口`、初始化 S 态 CSR 后执行 `mret` 完成原子级特权切换与跳转。
2. **（华为多核启动）多核 SoC 下，主核（Boot Hart）和从核（Secondary Harts）是怎么协同启动的？**
   * **答题要点**：结合 OpenSBI 的原子抢占（lottery）+ `coldboot_done`（`smp_store_release`/`load_acquire`）+ 从核 `wfi` 等 IPI 唤醒 + HSM 扩展（`sbi_hart_start`）作答。

---

### 第 9 章：添加 Domain 机制

* **笔记定位**：[quard_star.md#L7896-L8192](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L7896-L8192)

#### 核心知识点
1. **硬件隔离基石是 PMP（Physical Memory Protection）**：OpenSBI 1.2 通过 `sbi_hart_pmp_configure()` 配置硬件 PMP 表项限制各 Domain 对内存和 MMIO 的 R/W/X 权限（`sbi_hartmask` 只是软件位图；并非 Smmtt/SDID）。重叠区域遵循**较小区域优先**原则，`order` 表示 $2^{\text{order}}$ 字节。
2. **双域配置（`dts/quard_star_sbi.dts`）**：
   * `trusted-domain`（`cpu7`，U-mode，`0xb0000000`）：`tmem`（256 MiB）、`tuart`（256 B，`UART2 @ 0x10002000`）均赋予 `0x7` 权限。
   * `untrusted-domain`（`cpu0..6`，S-mode，`0x80200000`，`next-arg1=0x82000000`）：对 `tmem` 和 `tuart` 权限为 `0x0`（禁止访问）。
3. **项目诚实边界（面试防穿帮必记！）**：
   * 配置中 `trusted-domain` 也包含 `&allmem 0x7`，所以并非严格的双向完全隔离。
   * 常规 QEMU 运行用 `-smp 1`（只有 `hart0`），因此 `hart7` 上的 `trusted_fw.bin` 在单核运行下不会实际调度，且该示例直接写 UART2 寄存器未轮询 THRE。

#### 大疆 / 华为高频面试题
* **（华为安全/海思/车载隔离）如果让你在一颗多核芯片上实现安全域（TEE）和非安全域（REE）的物理内存与外设隔离，硬件和固件层怎么做？**
  * **答题要点**：用 RISC-V 的 PMP（或 ARM 的 TrustZone/TZASC）按物理地址区间设置 R/W/X 权限；通过设备树声明 Domain 的 hart 归属与内存区域，注意在 OpenSBI `domain_finalize` 后下发 PMP，且必须考虑 **DMA 旁路风险**（需配合 IOPMP/SMMU 才能真正防外设 DMA 越权）。

---

### 第 10 章：调用 SBI 接口实现控制台输出（创建 OS）

* **笔记定位**：[quard_star.md#L8193-L8663](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L8193-L8663)

#### 核心知识点
1. **SBI v0.1 vs v0.2+**：
   * 本项目同时用到了 v0.1 遗留扩展（`SBI_EXT_0_1_CONSOLE_PUTCHAR = 1`、`CONSOLE_GETCHAR = 2`，返回值直接放 `a0`）与 v0.2+ 标准扩展（`SBI_EXT_TIME = 0x54494D45`, `FID=0` 设置定时器，返回 `a0=error, a1=value`）。
2. **`os_main(hart, dtb)` 启动全流程（`os/src/main.c`）**：
   `intr_off()` → `board_prepare(hart, dtb)`（解析 DTB / 探测驱动）→ `frame_alloctor_init()` → `kvminit()`（构建内核页表）→ `fs_sync_init()` & `binit()` → `procinit()` → `kvminithart()`（写 `satp` 开启 Sv39 分页）→ `set_kernel_trap_entry()` → `timer_init()` → `device_init()`（初始化 PLIC/UART/VirtIO）→ `fs_init()`（挂载 EasyFS）→ `load_initproc()` → `app_init()` → `run_first_task()`。

#### 大疆 / 华为高频面试题
* **（OS 基础必考）内核刚进 `os_main` 时为什么先 `intr_off()`？开启分页（`kvminithart`）为什么在设备驱动 `device_init` 之前？**
  * **答题要点**：启动早期 `stvec` 尚未指向内核处理入口且栈/锁未就绪，必须关中断；先建好包含内核 RAM 和 MMIO 区域的 `kernel_pagetable` 并开启 MMU 后，后续驱动访问 MMIO 才都在统一的内核页表映射下进行。

---

### 第 11 章：实现系统调用

* **笔记定位**：[quard_star.md#L8664-L9653](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L8664-L9653)

#### 核心知识点
1. **U → S 系统调用路径**：用户态 `syscall(id, a0, a1, a2)` 将调用号放 `a7`、参数放 `a0~a2` 执行 `ecall` → `__alltraps` 切换 `satp` 与内核栈 → `trap_handler()` 识别 `scause == 8` → **`cx->sepc += 4`** → `__SYSCALL()` 分发 → 结果写回 `cx->a0` → `trap_return()`。
2. **用户态与内核态指针安全边界（`os/src/syscall.c`）**：
   * 内核**绝不直接解引用用户传入的指针**。必须通过 `user_page(va, write, &pa)` 逐页查当前进程页表 `find_pte()`，验证 `va < TRAMPOLINE` 且满足 `PTE_V | PTE_U` 以及读/写权限（`PTE_R`/`PTE_W`），再转为物理地址通过 `copy_from_user()` / `copy_to_user()` 逐页拷贝。
   * 字符设备与阻塞路径规避死锁：`sys_read(FILE_STDIN)` 和 `sys_write(FILE_STDOUT)` 在阻塞等待或输出前**必须先释放 FS 锁**，防止持锁睡眠饿死整个文件系统的读写。
3. **关键系统调用实现细节与边界**：
   * `sys_fork()`：要求父进程为单活线程（`sole_main_thread`），复制地址空间 `uvmcopy()`、拷贝用户栈与 `TrapContext`，设子进程 `cx->a0 = 0`（返回值区分父子）、`cx->kernel_sp = newt->kstack`，子进程 `TaskContext` 从 `trap_return` 起跑（而非复制父核栈），共享父进程 `OpenFile` 引用。
   * `sys_exec()`：从 EasyFS 加载新 ELF 到临时 `LoadedImage`，成功后再切换页表、重置 `TrapContext`（`sepc=entry, sp=ustack`）并释放旧页表（不支持 `argv`/`envp`）。
   * `sys_exit()` & `sys_waitpid()`：禁止 PID 0 退出；主线程退出向同进程其他线程发 `exit_requested = true` 并唤醒等待队列；最后退出的线程关闭所有 `fds`、清理孤儿子进程关系，设为 `Zombie` 并唤醒父进程 `child_exit_wait`。注意 `sys_waitpid()` **不接收 pid 参数，返回的是子进程 PID 而非退出码**（第 18 章特别指出了此行为）。
4. **用户态 `printf()` 瑕疵**：`os/lib/printf.c` 使用静态 `1000` 字节缓冲区，既无 kernel `printk` 的溢出保护，也**不是线程安全/可重入的**。

#### 大疆 / 华为高频面试题
1. **（华为/大疆 Linux 内核岗必考）为什么内核不能直接解引用用户态传来的指针？`copy_from_user` / `copy_to_user` 解决了什么问题？**
   * **答题要点**：① 用户传入野指针、内核空间地址（`va >= TRAMPOLINE`）或只读页（对 `read` 而言）会导致内核越权读写或 Panic；② 用户缓冲区可能跨页且物理页不连续，必须逐页查用户页表校验 `PTE_V | PTE_U | R/W` 后分段拷贝。
2. **（OS 经典）`fork()` 为什么会“一次调用，两次返回”？子进程创建后第一次被调度时从哪里开始执行？**
   * **答题要点**：结合自己代码的 `cx->a0 = 0` 与 `tcx_init` 设置 `ra = trap_return` 讲解：子进程并非从 `__switch` 返回 `fork` 中途，而是从 `trap_return` → `__restore` 携带子进程页表和 `a0=0` 返回用户态 `ecall` 下一条指令（`sepc` 已在父进程 Trap 时 `+4`）。

---

### 第 12 章：I/O 设备管理（设备树、中断、PLIC、UART、VirtIO-blk）

* **笔记定位**：[quard_star.md#L9654-L11004](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L9654-L11004)

#### 核心知识点
1. **设备树（DT）与驱动匹配框架（`dt.c`, `platform.c`, `initcall.c`）**：
   * 启动时 `board_prepare()` 校验 8 字节对齐后，把不超过 64 KiB 的 DTB 拷贝进静态 `owned_blob`（因为原始 DTB 地址在 `0x82000000`，处于物理页分配器可分配 RAM 范围内！），然后两遍 `unflatten()` 到 128 KiB `arena` 构建节点树。
   * 链接脚本收集 `.initcall.driver` 与 `.initcall.probe`，根据 `compatible` 字符串匹配驱动（`riscv,plic0`、`ns16550a`、`virtio,mmio`），分 Phase 0（先初始化 PLIC）和 Phase 1（再注册 UART 与 VirtIO）进行 `probe`。编译选项 `DEVICE_TREE=0` 时切换为静态硬件资源表。
2. **RISC-V 中断与 PLIC 机制（`irq.c`, `trap.c`）**：
   * `scause`：软件中断（1）、时钟中断（5）、外部中断（9）；由 `sie`（`STIE`/`SEIE`）与 `sstatus.SIE` 两级控制（U 态运行时强制开中断，忽略 `sstatus.SIE`）。
   * PLIC 流程：外设拉高中断线 → PLIC 仲裁优先级（需 `priority >= 1` 且对应 context `enable` 置 1，大于 `threshold=0`）→ 拉高 CPU `SEIP` → 内核 `irq_handler()` 读 `claim` 寄存器取得中断号（UART0=10, UART1=11, VirtIO=1）→ 回调驱动 ISR → **写回 `complete` 寄存器通知 PLIC 结束**。
3. **NS16550 UART 驱动（`uart.c`）**：
   * 接收采用**中断 + 256 字节环形缓冲区 + 可中断 `WaitQueue`**：`uart_irq()` 循环读 `LSR & DR` 排空硬件 FIFO 写入 RingBuffer 并 `wake_one`；`uart_read()` 在无数据时通过 `sleep_on_interruptible` 挂起（断言不能处于硬中断上下文且当前线程未持锁）。
   * **待确认项（笔记本末尾记录）**：QEMU `quard_star_serial_create` 传的 `baudbase=399193`，而 DTS 写 `clock-frequency=3686400`、`current-speed=115200`（divisor=2），两者来源差异在笔记中标记为待确认。
4. **VirtIO-blk 磁盘驱动（`virtio_disk.c`）**：
   * 使用 Legacy MMIO（`VERSION=1`），基于**虚拟队列（Virtqueue）**三件套：`Descriptor Table`（8 个描述符）、`Available Ring`（驱动提交）、`Used Ring`（设备归还）。
   * 每次读写使用**三描述符链**：① `virtio_blk_req` 请求头（读/写/扇区号）→ ② 512B 数据缓冲区（依赖内核 RAM **恒等映射**，虚拟指针直接作物理地址填 `addr`）→ ③ 1 字节 `status` 状态区（带 `VRING_DESC_F_WRITE` 允许设备回写）。
   * 写 `QUEUE_NOTIFY = 0` 后线程在 `complete_wait` 睡眠（启动期无线程时用 `wfi` 轮询），`virtio_disk_intr()` 校验 `used->ring` 后 `wake_one`。当前仅支持单请求在途（`submit_lock` 串行），无超时重试，底层 `bio.c` 遇 I/O 错误直接 Panic。

#### 大疆 / 华为高频面试题
1. **（大疆/华为 P0 必考）讲一下从外设触发中断到驱动处理完毕的完整流程？为什么中断服务程序（ISR）里不能睡眠或调用阻塞函数？**
   * **答题要点**：外设 → PLIC（Priority/Enable/Threshold 仲裁）→ `SEIP` → 硬件保存 `sepc`/`scause` 跳 `stvec` → `__alltraps` 存现场 → `irq_handler` 读 `claim` → 驱动 `uart_irq()` 放进 RingBuffer 并唤醒线程 → 写 `complete` → 恢复现场。ISR 没有独立进程上下文且不能被调度切换，因此你在 `uart_read()` 专门加了 `assert(!in_hard_interrupt())`，在中断里只做“搬数据到 RingBuffer + `wake_one`”的快进快出操作（类似 Linux 上半部）。
2. **（大疆高频：DMA & RingBuffer）你的 VirtIO 和 UART 分别用到了环形队列和 DMA（设备直接读写内存）。如果带 D-Cache 的真实芯片上用 DMA / VirtIO，会遇到什么问题？怎么解决？**
   * **答题要点**：**Cache 一致性问题！** 设备写内存前若 CPU D-Cache 有脏数据未刷回，或设备写完后 CPU 读到 Cache 里的旧值，都会出错。发送前要对缓冲区做 **Cache Clean（写回）**，接收后要做 **Cache Invalidate（失效）**，或者把描述符与 DMA Buffer 放在 Non-cacheable 内存区；同时注意多核/设备之间的内存屏障（项目中提交描述符前加了屏障）。
3. **（大疆/华为高频）讲一下设备树（Device Tree）的作用以及驱动是如何与设备节点匹配的？**
   * **答题要点**：硬件描述与驱动代码解耦；通过 DTS → `dtc` → DTB，Bootloader/OpenSBI 把物理地址传给内核，内核 `unflatten` 后用 `compatible` 字符串匹配驱动注册表并调用 `probe()`。

---

### 第 13 章：封装 `printk` 函数

* **笔记定位**：[quard_star.md#L11005-L11097](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L11005-L11097)

#### 核心知识点
1. **x86 vs RISC-V 可变参数**：x86（32 位 cdecl）参数全在栈上，可按栈偏移推算；RV64（LP64D）前 8 个整数参数走 `a0~a7`，剩余才压栈，因此必须用编译器内置 `<stdarg.h>`（`va_list`/`va_start`/`va_arg`/`va_end`）。
2. **实现与限制**：`printk()` 经 `_vsnprintf()` 写入全局静态 `out_buf[1000]` 再走 `sbi_console_putchar()`。若格式化后溢出 1000 字节会打印错误并死循环；**非多核/中断重入安全**（这也正好呼应“中断里为什么不要随便调用 `printf`/`printk`”）。

#### 大疆 / 华为高频面试题
* **（大疆高频）为什么在嵌入式中断处理函数（ISR）里禁止调用 `printf` / `malloc`？**
  * **答题要点**：结合自己内核的 `printk`（静态全局 `out_buf[1000]` 无锁重入会踩踏缓冲，且串口轮询输出耗时极大破坏实时性）和 `malloc`（依赖堆锁，中断抢占持锁线程会导致死锁）。

---

### 第 14 章：文件系统（EasyFS）

* **笔记定位**：[quard_star.md#L11098-L11565](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L11098-L11565)

#### 核心知识点
1. **宿主与内核代码复用架构**：`EasyFs` 抽象出 `read`/`write` 函数指针与 `ctx`，使同一套 `easyfs.c` 既能链接在宿主机 `mkfs.out`（走 `fseeko/fread/fwrite`）打包 `fs.img`（32 MiB，每块 512B），也能运行在内核（走 `bio.c` 的 `bread/bwrite` 块缓存）。
2. **磁盘布局（兼容 rCore Tutorial v3）**：
   * `Block 0`：`EfsSuper`（24 字节，Magic `0x3b800001`，记录各区块数）
   * `Inode Bitmap`（1 块）→ `Inode Area`（1024 块，`EfsDiskInode` 128 字节，每块存 4 个）→ `Data Bitmap` → `Data Area`。
3. **文件块索引（混合索引）**：`EfsDiskInode` 含 28 个直接块（14 KiB）+ 1 个一级间接块 `indirect1`（128 块 = 64 KiB）+ 1 个二级间接块 `indirect2`（$128 \times 128$ 块 = 8 MiB），兼顾小文件快读与大文件容量。仅支持扁平单级根目录（Inode 0，目录项 32B：28B 文件名 + 4B inode ID）。
4. **锁序与持久性边界**：
   * 用一把全局 `SleepMutex`（FS 锁）串行化 EasyFS、块缓存与 FD 偏移；调用字符设备阻塞读前必须释放 FS 锁；严格遵守 **FS 锁 → 磁盘 `submit_lock`** 的加锁顺序防死锁。
   * **无日志（Journaling）与断电崩溃一致性**，掉电可能损坏位图或数据。

#### 大疆 / 华为高频面试题
1. **（华为存储/OS 岗）文件系统的 `inode` 和目录项（dentry）有什么区别？如果支持大文件怎么设计索引结构？**
   * **答题要点**：目录项只存“文件名 → inode 编号”的映射；inode 存文件元数据与数据块指针（你的项目采用直接块 + 一级/二级间接块）。
2. **（大疆/华为）你们的文件系统支持多任务并发读写吗？怎么防止死锁？怎么保证断电不丢数据？**
   * **答题要点**：先讲项目的全局 `SleepMutex` 串行化与“FS 锁 → `submit_lock`”全局固定锁序（以及 stdin 等待前先解锁），再坦诚说明目前无 WAL/Journaling 日志与磁盘 Flush 协议，若演进到工业级需要引入日志或写时复制（COW）。

---

### 第 15 章：物理内存管理、Sv39 虚拟内存与地址空间

* **笔记定位**：[quard_star.md#L11566-L13239](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L11566-L13239) + [面试问题.md](file:///E:/MarkdownFile/操作系统/quard-star/面试问题.md)

#### 核心知识点
1. **物理页帧分配器（XV6 vs RCore/TimerOS）**：
   * XV6 `kmem` 用空闲页自身头部构建侵入式自由链表 + `spinlock`；
   * TimerOS 用 `StackFrameAllocator` 维护连续区间 `[current, end)` 与回收栈 `recycled`（静态数组 `MAX_SIZE=10000`），分配时优先弹栈并 `memset` 清零 4 KiB（`PHYSTOP` 硬编码为 `0x80200000 + 128 MiB = 0x88200000`）。注意 `dealloc()` 未保存下界也不校验所有权，且回收栈满 10000 只打印返回。
2. **Sv39 三级分页（4 KiB 页）**：
   * 39 位虚拟地址只用低半区 `MAXVA = 1 << 38`（256 GiB）；三级索引各 9 位（$512 \times 512 \times 512$），页内偏移 12 位；`satp` 高 4 位为 `8`（Sv39 模式），低 44 位为根页表物理页号（PPN）。
   * 仅支持 4 KiB 叶子页，无大页、无按需缺页（Demand Paging）、无 Swap。提供带 OOM 回滚的 `PageTable_try_map()`。
3. **混合映射策略与跳板页（Trampoline）**：
   * **内核空间**：代码/数据/物理 RAM（`[KERNBASE, PHYSTOP)`）与 MMIO 采用**恒等映射（VA == PA）**，极大简化了 `find_pte()` 遍历下级页表（可直接强转 `PTE2PA` 为指针）和 VirtIO 描述符填物理地址；但**线程内核栈**不采用恒等映射，而是放到靠近 `MAXVA` 的高地址 `KSTACK(slot)`，并在下方设置未映射的**保护页（Guard Page）**捕获内核栈溢出。
   * **用户空间**：低地址放 ELF 各 `PT_LOAD` 段（从 `0x10000` 起）与多页间隔 Guard Page 的线程用户栈 `ustack_base + (2*tid + 1) * PAGE_SIZE`；高地址放所有地址空间共享同一物理页的 **`TRAMPOLINE`（`MAXVA - PAGE_SIZE`，`R|X`，无 `U` 权限）** 和各线程的 **`THREAD_TRAPFRAME(tid)`（`R|W`，无 `U` 权限）**。
   * **为什么需要跳板页（Trampoline）？** `__alltraps` 和 `__restore` 中包含 `csrw satp` 切换页表指令；如果代码所在虚拟地址在用户页表和内核页表中不是同一个 VA 映射到同一物理页，切完 `satp` 下一条 PC 取指就会瞬间 Page Fault！

#### 大疆 / 华为高频面试题
1. **（[面试问题.md](file:///E:/MarkdownFile/操作系统/quard-star/面试问题.md) 核心原题）你设计的内核为什么采用恒等映射？具体简化了哪部分代码？为什么内核栈不恒等映射？Linux 为什么不全用恒等映射？**
   * **答题要点**：
     * 简化页表遍历（`pagetable_t next = (pagetable_t)PTE2PA(*pte)` 无需 `phys_to_virt` 偏移转换）及开启分页前后的 PC 衔接；
     * 内核栈放高地址 + Guard Page 是为了安全拦截栈溢出（注意：如果同一物理页仍有恒等映射别名，Guard Page 只防通过内核栈 VA 的越界）；
     * Linux 采用高半区固定偏移线性映射 + `vmalloc` + KASLR 随机化，恒等映射本质只是“偏移量为 0 的直接映射”，在生产级内核中灵活性不足。
2. **（大疆/华为 OS 必考）Sv39 地址转换过程是怎样的？TLB 起什么作用？什么时候必须执行 `sfence.vma`？**
   * **答题要点**：虚拟地址拆成 `VPN[2]:9 | VPN[1]:9 | VPN[0]:9 | Offset:12`，MMU 查 TLB，未命中则由硬件从 `satp.PPN` 开始三步 Page Table Walk。修改页表项、回收映射（`reap_thread`）或切换进程 `satp`（若未用 ASID 区分）后必须执行 `sfence.vma` 刷新 TLB，否则 CPU 会用到旧缓存映射。
3. **（高频追问）切换用户态和内核态页表时，为什么不会在 `csrw satp` 之后“跑飞”？**
   * **答题要点**：直接抛出 **Trampoline（跳板页）设计**——用户页表和内核页表都在最高虚拟地址 `TRAMPOLINE` 处映射到同一物理页 `__alltraps`/`__restore`，保证切换 `satp` 前后 PC 对应的指令物理地址无缝衔接。

---

### 第 16 章：实现线程/进程调度与 Trap

* **笔记定位**：[quard_star.md#L13240-L14033](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L13240-L14033)

#### 核心知识点
1. **完整的 Trap 与任务切换双阶段架构**：
   * **Trap 上下文（`TrapContext`）**：存在独立物理页 `THREAD_TRAPFRAME(tid)`，保存 U 态全部通用寄存器、`sstatus`、`sepc` 以及 `kernel_satp`、`kernel_sp`、`trap_handler` 地址；通过 `csrrw sp, sscratch, sp` 进入。
   * **任务上下文（`TaskContext`）**：存在 `TaskControlBlock` 内，只存 `ra, sp, s0~s11`，用于内核态下 `schedule()` 调用 `__switch(old_cx, new_cx)` 切换线程内核栈。
2. **用户态 ↔ 内核态完整流转**：
   `U-mode` 触发 `ecall`/中断 → 硬件跳 `stvec (TRAMPOLINE)` → `__alltraps` 存 31 个 GPR + `sstatus`/`sepc`，切 `kernel_satp` 和 `kernel_sp`，跳转 `trap_handler()` → 改 `stvec` 为内核中断入口 `kernel_irq.S` → 分发处理 → `trap_return()` 切回 `stvec = TRAMPOLINE`，置 `a0=trap_cx_va, a1=user_satp` → `__restore` 切回用户页表、恢复寄存器、`sret` 回 U-mode。
3. **阻塞与等待队列（`WaitQueue`、`SleepMutex`、`idle`）**：
   * `waitqueue.c` 在 `SIE=0` 下入队、设 `Blocked` 后调用 `schedule()` 切走，唤醒方出队并置 `Ready`，被唤醒者必须在 `while` 循环中重查条件（防虚假唤醒）。
   * 仅保存整型通用寄存器（未保存浮点 F/D 或向量 V 状态）；内核态发生中断进入 `trap_from_kernel()`，**硬中断期间严禁任务切换**。

#### 大疆 / 华为高频面试题
1. **（大疆/华为 P0 必考）`TrapContext`（陷阱帧）和 `TaskContext`（任务上下文）有什么区别？为什么不合二为一？**
   * **答题要点**：`TrapContext` 服务于**特权级切换（U ↔ S）**，必须在异步边界完整保护用户所有寄存器（含 `sepc`/`sstatus`/`a0~a7`/`t0~t6`）；`TaskContext` 服务于**内核态线程调度（`__switch`）**，是在确定函数调用点发生，只需遵循 ABI 保存 `ra, sp, s0~s11`。分开设计既避免了调度时无谓保存几十个寄存器，也允许线程阻塞在内核任意深度的函数栈上等待唤醒。
2. **（大疆 RTOS 高频）如果任务 A 正在持有锁时被低/高优先级任务抢占，或发生优先级反转，怎么解决？**
   * **答题要点**：描述完整优先级反转链路（低持有锁 → 中抢占低 → 高被低阻塞），对比 Mutex（有所有权 + **优先级继承 PI** / 优先级天花板）与 Binary Semaphore（无所有权，只做同步，无法解决优先级反转）。补充说明当前 TimerOS 使用 `SleepMutex` + 轮转调度，若要改成实时调度需增加优先级位图与优先级继承机制。
3. **（大疆高频）任务栈大小怎么确定？怎么检测栈溢出？**
   * **答题要点**：结合第 15 章的 **Guard Page 硬件页异常检测**回答，并补充工程 MCU 无 MMU 时常用方法：静态调用链深度分析（`-fstack-usage`）、栈末尾填 Magic 数定时查水位线（Stack High Watermark，如 FreeRTOS）或 MPU 区域保护。

---

### 第 17 章：实现分时抢占式任务调度

* **笔记定位**：[quard_star.md#L14034-L14184](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L14034-L14184)

#### 核心知识点
1. **硬件定时器与配置顺序**：
   * ACLINT MTIMER（`mtime`/`mtimecmp` 为 MMIO，`CLOCK_FREQ = 10 MHz`），S 态通过 `rdtime` 读时间，通过 `sbi_set_timer(r_mtime() + CLOCK_FREQ / 100)` 设定 10 ms（100 Hz）一次触发。
   * **启动防死锁细节**：`timer_init()` 必须先调用 `set_next_trigger()` 把 `mtimecmp` 推迟到未来，再开启 `sie.STIE`，否则 QEMU 上电默认 `mtimecmp = 0 < mtime` 会立刻触发风暴。
2. **抢占模型**：
   * 当前仅在 **用户态发生时钟中断**（`scause` 中断 5）时，先清除硬中断深度并重设下一次触发，随后在 `trap_handler()` 调用 `schedule()` 剥夺 CPU；**内核态不抢占**（内核线程只在阻塞或主动让出时切换）。
   * **已知代码瑕疵**：`get_time_us()` 函数名写 `us`，实际除以 `100000` 返回的是 **10 ms tick 数**而非微秒；且使用绝对加法未补偿中断延迟，存在轻微时钟漂移。

#### 大疆 / 华为高频面试题
* **（大疆/华为）抢占式调度和协作式调度有什么区别？时间片轮转（RR）在内核里是如何触发的？**
  * **答题要点**：协作式依赖任务主动 `sys_yield()` 或阻塞让出；抢占式依靠硬件定时器周期中断（10 ms）打断当前执行流并在中断退出路径调用 `schedule()`。还可延展对比 Linux CFS（红黑树按 `vruntime` 调度）与 RTOS 固定优先级抢占。

---

### 第 18 章：实现 `user_shell` 与全系统验证记录

* **笔记定位**：[quard_star.md#L14185-L14319](file:///E:/MarkdownFile/操作系统/quard-star/quard_star.md#L14185-L14319)

#### 核心知识点
1. **用户态拉起链路**：`os_main` 加载 `initproc`（PID 0）→ `initproc` 调用 `sys_exec("user_shell")` 替换自身镜像 → `user_shell` 循环 `getchar()`（`sys_read(stdin, ...)` 阻塞于 UART 等待队列）。
2. **命令行执行与工程已知边界**：
   * 收到 `CR (0x0d)` 后 `sys_fork()` → 子进程 `sys_exec(line)`（失败退出码 127），父进程 `sys_waitpid()` 阻塞回收。
   * 笔记已诚实记录的现存局限（被问项目改进方向时可以直接拿来谈！）：① 未解析参数与管道；② 定义了 `LF`/`DL` 宏但未在 `switch` 中处理；③ 缓冲追加未做 1024 字节防溢出检查；④ `getchar()` 未检查 `sys_read` 返回值；⑤ `sys_waitpid()` 打印的 `status` 实际上是子进程 PID。

#### 大疆 / 华为高频面试题
* **（通用终面追问）回顾你这个 OS 内核项目，你觉得目前最大的架构局限或 Bug 隐患在哪里？如果给你一个月继续优化，你会改哪几点？**
  * **答题要点（直接甩出 4 个高含金量改进点，瞬间区别于纯背教程）**：
    1. **多核 SMP 支持**：完善 `boot/start.s` 的多核同步屏障，给物理页分配器、FS、调度就绪队列加细粒度 Spinlock 与 ASID 支持。
    2. **驱动与内存增强**：VirtIO-blk 支持多请求队列与中断批量处理，增加超时重传；`PHYSTOP` 改为从 DTB `/memory` 动态解析，内核 `.rodata` 细化为只读映射。
    3. **系统调用与 Shell 完善**：支持 `argv`/`envp` 传参、真正返回子进程退出码、补全 `user_shell` 缓冲区越界检查。
    4. **实时性与线程安全**：用户 `printf` 和内核 `printk` 改成线程安全/栈上缓冲或加锁序列化输出。

---

## 三、结合大疆 / 华为面经：你的“嵌入式补盲清单” & 手撕代码

虽然你的 OS 内核项目非常硬核，但大疆和华为嵌入式岗**除了 OS 内核，还会高频考察下面 4 块偏硬件/嵌入式工程与手撕代码的内容**，建议结合你的项目一并准备：

### 1. 必补的 4 个高频技术盲区
1. **串口不定长接收（DMA + 空闲中断 IDLE）**：大疆必问。如何配循环 DMA 缓冲区、如何在 IDLE 中断计算本次接收长度、双缓冲（Ping-Pong）怎么防新旧帧覆盖。
2. **常用总线协议时序（I2C / SPI）**：SPI 四种模式（CPOL/CPHA 极性与采样沿）、I2C 起始/停止/ACK/NACK 以及从机把 SDA 拉死不释放时驱动层如何发 9 个 SCL 时钟复位总线。
3. **Cache 一致性与内存屏障**：带 D-Cache 的芯片上，DMA/外设读写 RAM 前后如何做 Cache Clean / Invalidate，或配置 MPU/MMU 为 Non-cacheable。
4. **“最难定位的 Bug”STAR 故事准备**：提前把你在写这个内核时踩过的坑（例如：页表少映射跳板页引发 `Instruction Page Fault`、持 FS 锁读 stdin 导致死锁、或者 DTB 被物理页分配器踩坏导致设备探测失败）整理成 **“现象 → 假设排查 → 抓取现场（`sepc`/`scause`/`stval` + GDB 反汇编）→ 根因 → 长期防御性断言”** 的完整故事。

### 2. 嵌入式大厂手撕代码 Top 5（牛客/小红书高频）
建议直接用 C 语言在白板/无补全环境下写熟，**重点检查空指针、边界溢出、整数溢出与临界区安全**：
1. **无锁/循环缓冲区（RingBuffer）**：判空、判满（预留一格 vs 计数法，就像你 `uart.c` 里的 `UART_RX_CAPACITY`）、入队/出队。
2. **带内存重叠检查的 `memcpy` / `memmove`**：从后往前拷贝处理 `dst > src && dst < src + len` 的重叠情况（关联你第 11 章自己实现的内核 `memcpy`）。
3. **大小端判断 & 位域/寄存器位操作**：置位、清零、翻转、提取并修改寄存器的第 `m~n` 位而不影响其他位。
4. **单链表高频题**：反转链表、快慢指针找环/中点、合并两个有序链表。
5. **固定长度滑动窗口均值滤波 / 位图（Bitmap）分配器**：严禁使用 `malloc`，考察静态内存池思维。
