# RISC-V 指令集

本章以项目使用的 **RV64（整数寄存器宽度 XLEN = 64）** 为背景。ARM64 对照用于帮助理解操作含义，具体编码、扩展规则和异常机制仍需分别区分。代码块中的等式、箭头和寄存器值列表是示意；带指令助记符的片段才是汇编写法。

> RISC-V 基本思想：数据先放寄存器，计算在寄存器之间进行；访问内存主要靠 `load`/`store`；控制流程靠 `branch`/`jump`。
>
> 看到一段陌生的 RISC-V 汇编时，优先把每条指令分类：
>
> ```
> 这是在搬数据？
> 这是在算？
> 这是在访问内存？
> 这是在判断？
> 还是在跳转？
> ```
>
> 绝大部分普通裸机代码很快就可以读懂。

## 数据移动 / 地址内存

### `li`：加载一个立即数的值（伪指令）

> load immediate

```assembly
li sp, 0x80100000

/* sp = 0x80100000 */
```

`li` 的作用非常直观：

> 把一个常数（立即数）放入寄存器。

例如：

```assembly
li a0, 10
/* a0 = 10 */
```

> `li` 是伪指令，而不是 RISC-V 基础 ISA 中真正的一条机器指令。

因为**一条 RISC-V 指令能够直接容纳的立即数位数有限，如果数字比较大，汇编器会自动拆成多条指令**。例如：

```assembly
li sp, 0x80100000
```

使用 GCC 16.1.0，指定 `-march=rv64im_zicsr -mabi=lp64`（不启用压缩指令）后，这个 RV64 示例展开为：

```assembly
lui   sp, 0x1
addiw sp, sp, -2047
slli  sp, sp, 20

/* sp = 0x80100000 */
```

这里不能只用 `lui sp, 0x80100`：RV64 的 `lui` 会把形成的 32 位结果符号扩展到 64 位，这样得到的是 `0xffffffff80100000`。具体展开会受立即数和启用的指令集影响，读代码时先记住它的最终效果：

```assembly
li rd, value

/* rd = value */
```

#### ARM64：`mov`

ARM64 中通常使用：

```assembly
mov x0, #10
```

所以可以这样记：

```assembly
RISC-V             ARM64

li a0, 10      ≈    mov x0, #10
```

对于较大的立即数，ARM64 同样可能需要 `movz`、`movk` 等多条指令组合完成。

### `mv`：寄存器之间复制数据（伪指令）

> move

```assembly
mv a0, a1

/* a0 = a1 */
```

> 把 `a1` 中的数据复制到 `a0`。

注意**这并不会改变 `a1`。**

`mv` 同样是伪指令。

```
mv a0, a1
```

按基础指令写法，等价于：

```assembly
addi a0, a1, 0

/* a0 = a1 + 0 */
```

因此实现了寄存器复制。启用压缩指令扩展时，实际编码也可能使用 `c.mv`；查看反汇编时要区分语义等价写法与最终编码。

#### ARM64：`mov`

ARM64 中：

```
mov x0, x1
```

因此：

```
RISC-V          ARM64

mv a0, a1   ≈   mov x0, x1
```

### `la`：加载一个符号的地址（伪指令）

> load address

```assembly
la a0, variable

/* a0 = &variable；这里 variable 是内存中的变量符号 */
```

> 将**某个符号**对应的**地址**放入寄存器。相当于 C 语言中：

```c
a0 = &variable;
```

对应汇编可以理解为：

```assembly
la a0, variable
```

再执行：

```assembly
lw a1, 0(a0)
```

才是：

```assembly
a1 = (int64_t)*(int32_t *)&variable
```

`la` 也是伪指令，汇编器通常会根据地址位置展开成 `auipc`、`addi` 等指令。

### `lla`：使用 PC 相对寻址加载本地符号地址

`lla rd, symbol` 的作用是**使用 PC 相对寻址（PC-relative addressing）**，将符号 `symbol` 的地址加载到寄存器 `rd` 中。

- **`lla`**：加载本地符号地址，汇编时使用带 PC 相对重定位的 `auipc + addi`，不经 GOT；链接器仍可能进行松弛优化（relaxation），因此最终机器码不一定保留这两条指令。
- **`la`**：在 GNU 汇编的 `.option nopic` 模式下使用与 `lla` 相同的形式；在 `.option pic` 模式下经 GOT 加载地址，RV64 通常为 `auipc + ld`。通过 GCC 编译汇编时，`-fPIC` 可以影响该模式，源文件中的 `.option` 也会切换模式。

项目 `quard-star/opensbi-1.2/firmware/fw_base.S` 中使用了 `lla`。两种伪指令的展开和重定位形式见 [RISC-V 汇编手册](https://github.com/riscv-non-isa/riscv-asm-manual/blob/main/src/asm-manual.adoc#load-address)。

RISC-V 属于典型的：

> Load-Store Architecture（加载—存储架构）

即：

> 算术运算通常只操作寄存器，访问内存主要通过 `load` 和 `store`。

因此通常是：

```assembly
内存
 ↓ load
寄存器
 ↓ 运算
寄存器
 ↓ store
内存
```

### `lb` / `lh` / `lw` / `ld`：从寄存器地址中读取数据

> load

最常见的：

```assembly
lb   → Load Byte       → 8 bit
lh   → Load Halfword   → 16 bit
lw   → Load Word       → 32 bit
ld   → Load Doubleword → 64 bit
```

例如：

```assembly
lw a0, 0(a1)

# a0 = *(int32_t *)(a1 + 0)
```

> 从 `a1` 保存的内存地址中读取 32 bit 数据，再符号扩展到 64 位放进 `a0`。

RV64 中，`lb`、`lh`、`lw` 都会**符号扩展**：在 RV64 中，`lw` 会把读出的值符号扩展到 64 位。若符号本身是表示 MMIO 基址的数值常量，应根据符号定义使用 `li`，不能把它当作存放在内存中的变量。

`lbu`、`lhu`、`lwu` 则零扩展。比如读取字节 `0xff`，`lb` 得到 `0xffffffffffffffff`，`lbu` 得到 `0x00000000000000ff`。`ld` 直接读取 64 位；`ld`、`lwu` 是 RV64 指令。

所以 RISC-V **内存寻址常见形式**：

```assembly
offset(base)

# 偏移量(基地址寄存器)
```

偏移量以**字节**为单位，编码为 12 位有符号立即数。访问还必须满足地址映射、权限和设备的访问宽度要求；不能假定任意未对齐访问都会成功，尤其是 MMIO。

#### ARM64：`ldrsb` /`ldrb`/`ldrsw`/`ldr`

```assembly
RISC-V                      ARM64
lb  a0,  0(a1)          ≈   ldrsb x0, [x1]
lbu a0,  0(a1)          ≈   ldrb  w0, [x1]
lw  a0,  8(a1)          ≈   ldrsw x0, [x1, #8]
lwu a0,  8(a1)          ≈   ldr   w0, [x1, #8]
ld  a0,  8(a1)          ≈   ldr   x0, [x1, #8]
```

这里对照的是加载后整个 64 位寄存器的数值。ARM64 写入 `w0` 会清零 `x0` 的高 32 位，所以 `ldr w0` 与 RV64 的 `lw` 不等价。参见 [RV64 加载/存储规则](https://docs.riscv.org/reference/isa/v20240411/unpriv/rv64.html)与 [Arm LDRSW 指令说明](https://support.arm.com/documentation/ddi0596/2020-12/Base-Instructions/LDRSW--immediate---Load-Register-Signed-Word--immediate--?lang=en)。

### `sb` / `sh` / `sw` / `sd`：向寄存器指定地址写数据

> store

对应：

```assembly
sb   → Store Byte       → 8 bit
sh   → Store Halfword   → 16 bit
sw   → Store Word       → 32 bit
sd   → Store Doubleword → 64 bit
```

例如：

```assembly
sw a0, 8(a1)
```

表示：

```
*(uint32_t *)(a1 + 8) = (uint32_t)a0
```

`sb`、`sh`、`sw` 分别只写入源寄存器的低 8、16、32 位，`sd` 写入 64 位；不会修改源寄存器的值。

一定要记住方向：

```
load：

内存 → 寄存器
store：

寄存器 → 内存
```

#### ARM64：`strb`/`str`

``` assembly
sb                    ≈   strb

sw a0, 8(a1)          ≈   str w0, [x1, #8]
sd a0, 8(a1)          ≈   str x0, [x1, #8]
```



### 一个 MMIO 的典型例子

项目 UART0 的默认物理基址为（见 `quard-star/test/uart/uart_test.c`）：

```assembly
0x10000000
```

下面省略初始化和发送就绪检查，只演示向 UART 发送寄存器写入字符 `'A'`：

```assembly
li t0, 0x10000000
li t1, 'A'
sb t1, 0(t0)
```

逐句解释：

```assembly
t0 = 0x10000000
t1 = 'A'
*(uint8_t *)t0 = t1
```

相当于 C：

```c
*(volatile uint8_t *)0x10000000 = 'A';
```

这就是：

> MMIO（Memory-Mapped I/O，内存映射 I/O）

**CPU 看起来像是在写内存`0x10000000`，实际上是在向 UART 外设寄存器写数据**。项目 UART 测试固件会先检查 LSR 的发送保持寄存器空闲位（bit 5），再进行字节写入。上面的裸地址片段只演示 MMIO 原理，不能替代驱动；内核开启分页后，还需要有效映射和访问权限。C 中的 `volatile` 用于保留相应访问，不能代替硬件要求的访问顺序或内存屏障。

## 算术运算

RISC-V 中算术运算通常采用：

```
操作 目标寄存器, rs1, rs2
```

所以：**RISC-V 通常是“目标寄存器写在最前面”**。

### `add`：寄存器相加

> add

```assembly
add a0, a1, a2

/* a0 = a1 + a2 */
```

例如：

```
a1 = 3
a2 = 5
```

执行：

```assembly
add a0, a1, a2
```

之后：

```
a0 = 8
```

#### ARM64：`add`

```assembly
add x0, x1, x2
```

因此：

```
RISC-V                 ARM64

add a0, a1, a2     ≈   add x0, x1, x2
```

二者写法相近。RV64 的 `add`、`sub` 按 64 位计算，超出宽度的高位被丢弃，不产生整数溢出异常；这与 C 语言有符号溢出的规则不能混为一谈。

### `addi`：寄存器加立即数

> add immediate

```assembly
addi a0, a1, 5

/* a0 = a1 + 5 */
```

区别是：

```
add   → 寄存器 + 寄存器
addi  → 寄存器 + 立即数
```

例如：

```
add a0, a1, a2
```

是：

```
a0 = a1 + a2
```

而：

```
addi a0, a1, 5
```

是：

```
a0 = a1 + 5
```

**`addi` 的立即数是 12 位有符号数，范围为 `-2048 ~ 2047`**；超出这个范围不能直接写进一条 `addi`，通常先用 `li` 装入另一个寄存器，再使用 `add`。

**其中结尾的`i`，就可以理解成`immediate`。**因此以后看到：

```
andi
ori
xori
slli
```

也可以用类似方式理解。

#### ARM64：`add`

ARM64 不需要额外把指令命名为 `addi`：

```assembly
add x0, x1, #5
```

因此：

```assembly
RISC-V                 ARM64

addi a0, a1, 5     ≈   add x0, x1, #5
```

### `sub`：寄存器减法

> subtract

```assembly
sub a0, a1, a2

/* a0 = a1 - a2 */
```

而不是反过来。

#### ARM64：`sub`

```assembly
sub x0, x1, x2
```

因此：

```
RISC-V                 ARM64

sub a0, a1, a2     ≈   sub x0, x1, x2
```

### `mul`：寄存器乘法

> multiply

```assembly
mul a0, a1, a2

/* a0 = a1 * a2 */
```

例如：

```
a1 = 3
a2 = 4
```

执行：

```
mul a0, a1, a2
```

得到：

```
a0 = 12
```

`mul` 在支持 **M 扩展（Integer Multiplication and Division）** 的实现上可用，也包含在仅提供整数乘法的 Zmmul 扩展中；不能仅凭处理器是 RISC-V 就假定支持。RV64 的 `mul` 保留乘积的低 64 位，高半部分需要其他乘法指令取得。

#### ARM64：`mul`

```assembly
mul x0, x1, x2
```

因此二者基本完全相同。

### `div`：寄存器有符号除法

> divide

```assembly
div a0, a1, a2

/* a0 = a1 / a2 */
```

例如：

```
a1 = 10
a2 = 2
```

得到：

```
a0 = 5
```

**无符号除法则使用`divu`**，其中：

```
u = unsigned
```

`div`、`divu` 需要 M 扩展，Zmmul 不包含除法。`div` 的商向零截断，例如 `-7 / 2 = -3`。在指令层面，除数为 0 时商的所有位为 1；最小有符号整数除以 `-1` 时商为该最小值，这两种情况均不触发整数除法异常。C 语言的除零及有符号溢出不能因此视为合法。参见 [M 扩展规范](https://docs.riscv.org/reference/isa/v20240411/unpriv/m-st-ext.html)。

#### ARM64：`sdiv/udiv`

ARM64：

```assembly
sdiv x0, x1, x2
```

表示有符号除法。

```assembly
udiv x0, x1, x2
```

表示无符号除法。因此：

```assembly
RISC-V         ARM64

div        ≈   sdiv
divu       ≈   udiv
```

## 逻辑运算

### `and`：按位与

> bitwise AND

```assembly
and a0, a1, a2

/* a0 = a1 & a2 */
```

常见用途：

> 屏蔽某些 bit、检查寄存器中的某个位。

#### ARM64: `and`

``` assembly
and x0, x1, x2
```

### `andi`：与立即数

```assembly
andi a0, a1, 0xff

/* a0 = a1 & 0xff */
```

例如：

```
andi a0, a1, 1
```

可以**用来检查最低位**：

```
a1 & 1
```

如果结果：

```
0 → 偶数
1 → 奇数
```

`andi`、`ori`、`xori` 也使用 **12 位有符号立即数，先符号扩展到 XLEN 位，再进行按位运算**。例如 `andi a0, a1, 0xff` 合法，但不能把 `0xffff` 当作一条 `andi` 的正立即数；`andi a0, a1, -1` 的掩码在 RV64 中是 64 个 1。参见 [基本整数指令规范](https://docs.riscv.org/reference/isa/v20240411/unpriv/rv32.html)。

### `or`：按位或

> bitwise OR

```assembly
or a0, a1, a2

/* a0 = a1 | a2 */
```

常见用途：

> 把某些 bit 设置为 1。

#### ARM64: `orr`

```assembly
orr x0, x1, x2

/* x0 = x1 | x2 */
```

### `xor`：按位异或

> exclusive OR
>
> 相同为 0，不同为 1。

```
xor a0, a1, a2

/* a0 = a1 ^ a2 */
```

异或规则：

```
0 ^ 0 = 0
0 ^ 1 = 1
1 ^ 0 = 1
1 ^ 1 = 0
```

#### ARM64: `eor`

```assembly
RISC-V        ARM64

xor       ≈   eor
```

## 移位

> RV32 使用低 5 位；RV64 的 `sll`、`srl`、`sra` 使用低 6 位。
>
> RV64 的立即数移位 `slli`、`srli`、`srai` 的移位量范围为 `0 ~ 63`。这里讨论的是指令行为，不能套用为 C 表达式对越界移位量的规则。

### `sll(i)`：逻辑左移

> Shift Left Logical

```assembly
sll a0, a1, a2
```

表示：

```c
a0 = a1 << (a2 & 63)    // RV64 的寄存器移位只使用 a2 的低 6 位
```

如果移动位数是**立即数**，则：

```assembly
slli a0, a1, 2

/* a0 = a1 << 2 */
```

可以粗略理解：

> 在没有丢失高位时，左移 n 位相当于乘以 2ⁿ；固定宽度寄存器左移时，高位移出会丢弃，低位补 0。

#### ARM：`lsl`

> Logical Shift Left

### `srl(i)`：逻辑右移

> Shift Right Logical

```assembly
srl a0, a1, a2
```

立即数版本：

```assembly
srli a0, a1, 2
```

**右边移出的 bit 被丢弃，左侧补**：

```
0
```

#### ARM：`lsr`

> Logical Shift Right

### `sra`：算术右移（有符号）

> Shift Right Arithmetic

```assembly
sra a0, a1, a2
```

立即数版本：

```assembly
srai a0, a1, 2
```

和 `srl` 最大区别是：

> `sra` **用原符号位填充左侧空位**，因此主要用于有符号数。

负数右移不总等价于有符号除法：RV64 中 `-7` 算术右移 1 位得到 `-4`，而 `div` 计算 `-7 / 2` 得到 `-3`。

#### ARM：`asr`

> Arithmetic Shift Right

```
RISC-V          ARM64

sra / srai  ≈   asr
```

## 控制流程 / 跳转

### `beq`：相等则跳转

> branch if equal

```assembly
beq a0, a1, label

/* if (a0 == a1)
       goto label; */
```

### `bne(z)`：不相等则跳转

> branch if not equal

```assembly
bne a0, a1, label

/* if (a0 != a1)
       goto label; */
```

```assembly
bnez a0, label
```

其实就是：

```assembly
bne a0, x0, label
```

### `blt` / `bltu`：小于则跳转

> branch if less than

```assembly
blt a0, a1, label

/* if (a0 < a1)
       goto label; */
```

`blt` 按有符号数比较，`bltu` 按无符号数比较。例如 RV64 中同样的位模式 `0xffffffffffffffff`，有符号解释是 `-1`，无符号解释则是 `2⁶⁴ - 1`，与 `1` 比较时结果相反。

### `bge` / `bgeu`：大于等于则跳转

> branch if greater than or equal

```assembly
bge a0, a1, label

/* if (a0 >= a1)
       goto label; */
```

`bge` 按有符号数比较，`bgeu` 按无符号数比较。地址与无符号长度通常需要无符号比较；项目 `quard-star/boot/start.s` 的 `load_data` 宏使用 `bgeu`、`bltu` 检查复制区间。

### RISC-V 与 ARM 条件跳转的重要区别

ARM64 经常使用：

```assembly
cmp x0, x1
b.eq label
```

逻辑是：

```
cmp
 ↓
设置 condition flags
 ↓
根据 flags 判断是否跳转
```

而 RISC-V 通常直接：

```assembly
beq a0, a1, label
```

即：

```
直接比较寄存器
+
直接决定是否跳转
```

所以可以记：

```assembly
cmp x0, x1
b.eq label
```

对应：

```
RISC-V：

beq a0, a1, label
```

RISC-V 没有 ARM 那种通用的 condition flags 设计。

### `jal`：跳转并保存返回地址

> Jump And Link

```assembly
jal ra, uart_main
```

主要完成两件事情：

```assembly
# ra = 当前 jal 指令地址 + 4
# PC = uart_main 的地址（由 PC 相对偏移得到）
```

因此可以理解为：

```
调用 uart_main()
```

> `ra(x1)` 是 ABI 约定的返回地址寄存器；硬件上的 `x1` 仍是通用寄存器，`jal` 也允许指定其他目标寄存器。

### `jalr`：跳转到偏移地址

> Jump And Link Register

`jal` 通常跳向一个直接给出的目标：

```assembly
jal ra, function
```

而 `jalr` 的目标地址来自**基址寄存器加立即数偏移**，再将结果的最低位清零。例如：

```assembly
jalr ra, 8(t0)

/* 使用旧 t0 计算 target = (t0 + 8) & ~1
   ra = 当前 jalr 指令地址 + 4
   PC = target */
```

### `j`：无条件跳转

> jump

```assembly
j label

/* goto label; */
```

> `j` 是伪指令。等价于：

```assembly
jal x0, label
```

原因：**`x0`是恒为 0 的特殊寄存器，对它写入的值会直接丢弃。**因此：

```assembly
jal x0, label
```

> 只跳转，不保存返回地址。

#### ARM64：`b`

```assembly
RISC-V          ARM64

j label     ≈   b label
```

### `call`：调用函数

```assembly
call uart_main
```

本质上是：

> 跳转到函数，同时保存返回地址。

`call` 是伪指令。在本项目使用的 GNU 工具链中，汇编阶段通常先生成带调用重定位的 `auipc + jalr` 序列：

```assembly
/* 结构示意：偏移由重定位和链接计算 */
auipc ra, # 高位偏移
jalr  ra, # 低位偏移(ra)
```

如果目标在可达范围内且允许链接松弛，链接器可将这对指令缩为：

```assembly
jal ra, uart_main
```

因此要区分 `.o` 的汇编结果与最终 ELF 的机器码；不是汇编器只根据“远近”就一定生成某一种固定形式。

#### ARM64：`bl`

> BL = Branch with Link

```assembly
bl uart_main
```

ARM 将返回地址放入：

```assembly
x30  # LR = Link Register
```

因此：

```assembly
RISC-V                 ARM64

ra = x1            ≈   lr = x30

call uart_main     ≈   bl uart_main
```


### `ret`：函数返回（伪指令）

> return

```
ret
```

表示**回到调用指令之后的继续执行位置**，不是重新执行调用指令。

> 本质上 `ret` 是伪指令，基础指令写法等价于：
>

```
jalr x0, 0(ra)
```

因为`ra`保存的是返回地址。所以`PC = ra`就可以回到调用者。

又因为不需要再次保存返回地址，所以目标寄存器使用`x0`直接将新产生的返回地址丢弃。

**`ret` 不会自动恢复栈和被调用者保存寄存器**；这些工作由函数返回前的代码完成。如果当前函数还要调用其他函数，且调用后需要返回原调用者，就必须保留自己的返回地址，因为后续 `call` 会覆盖 `ra`。

#### ARM64：`ret`

## CPU 控制

### `wfi`：等待中断

> Wait For Interrupt

**允许当前 hart 暂停执行，等待中断等事件，常用于空闲循环。**但不能把它理解为“必定睡眠且只有发生中断才会继续”：规范允许 `wfi` 因其他原因返回，也允许实现成 NOP，因此通常要放在循环中重新检查条件。

```assembly
.Lpark:
    wfi
    j .Lpark
```

即：

```c
while (1) {
    wait_for_interrupt();
}
```

项目 UART 测试固件 `quard-star/test/uart/start.S` 的启动代码中（不是 `boot/start.s` 的当前多核策略）：

```assembly
csrr a0, mhartid
bnez a0, .Lpark
```

#### ARM64：`wfi`

ARM64 同样具有：

```assembly
wfi
```

因此：

```assembly
RISC-V        ARM64

wfi       ≈   wfi
```
# RISC-V 寄存器

## CSR 寄存器

> Control and Status Register


而 CSR 用于：

```c
// 当前是哪个 CPU 核？
    
// 异常返回时回到哪个特权级？	（mstatus）
    
// 中断有没有开启？				（mstatus）

// 异常发生在哪里？				（mepc）
// 异常发生的原因？				（mcause）
// 异常发生时是否记录了额外信息？	（mtval）
// 异常发生了去哪里处理？		   （mtvec）
    
// 页表地址是什么？
    
// 当前时间/周期数是多少？
```

### 其他寄存器

#### `mhartid`（CPU id）

> Machine Hart ID

表示**当前 CPU hart 编号**；例如：

```assembly
csrr a0, mhartid
```

**常用于：多核启动区分、识别启动 hart、让其他 hart 等待。**hart ID 不保证连续，也不能把 hart 直接等同于物理 CPU 核。`mhartid` 是 M 模式只读 CSR，S 模式内核不能直接用这条指令读取它；本项目内核从入口参数 `a0` 接收 hart ID。

##### ARM：`MPIDR_EL1`

#### `m(s)status`（模式状态控制总开关）

`mstatus` 是 Machine Status Register；`sstatus` 是 Supervisor Status Register，提供 `mstatus` 部分字段的受限视图，两者不能只替换名字就混用。常见字段如下：

| 作用 | M 模式 | S 模式 |
| ---- | ------ | ------ |
| 当前处于该模式时的全局中断使能 | `MIE` | `SIE` |
| 进入该模式 Trap 前保存的中断使能 | `MPIE` | `SPIE` |
| 异常返回的目标特权级 | `MPP`，供 `mret` 使用 | `SPP`，供 `sret` 使用 |

`MPP`、`SPP` 记录之前的模式，也可由软件为异常返回设置；它们**不是“当前特权级”字段**。例如 TimerOS 使用 `sstatus.SPP=0` 配合 `sret` 返回 U 模式。

##### ARM64：`DAIF` / `SPSR_ELx`

`DAIF` 用于中断等屏蔽，`SPSR_ELx` 保存异常前的程序状态；具体字段与 RISC-V 不逐项对应。

#### `mscratch`（OpenSBI 中指向每个 hart 的`sbi_scratch`）

`mscratch` 是每个 hart 独有的一个 Machine-mode CSR；用途由 M 模式软件决定，不是硬件固定的结构体指针。项目 OpenSBI 的 `firmware/fw_base.S` 将该 hart 的 `sbi_scratch` 地址写入它；下面的 `0x81234000` 仅为示意地址。

``` assembly
hart0 的 mscratch
┌──────────────────┐
│ 0x81234000       │──────────┐
└──────────────────┘          │
                              ▼
                       hart0 scratch
                      ┌──────────────┐
                      │ fw_start     │
                      │ fw_size      │
                      │ next_arg1    │
                      │ next_addr    │
                      │ next_mode    │
                      │ warmboot_addr│
                      │ platform     │
                      │ ...          │
                      └──────────────┘
```

S 模式有对应的 `sscratch`。在本项目 `quard-star/os/src/kerneltrap.S` 中，返回用户态前将当前线程的 `TrapContext` 用户虚拟地址写入 `sscratch`；进入 `__alltraps` 时执行：

```assembly
csrrw sp, sscratch, sp
```

这样 `sp` 取得 `TrapContext` 地址，用户栈指针暂存在 `sscratch`，随后再保存进上下文。这个结构体与线程的内核栈是不同对象，不能仅因使用了 `sp` 就把它叫作“内核栈”。参见 [sscratch 定义](https://docs.riscv.org/reference/isa/v20240411/priv/supervisor.html)。

### 异常寄存器

#### `m(s)epc`（异常时的`PC`值）

> Machine / Supervisor Exception Program Counter

当 Trap 进入 M 模式时，`mepc` 保存被中断或发生同步异常的指令地址；进入 S 模式时对应的是 `sepc`。例如在地址 `0x20000100` 的指令发生同步异常并进入 M 模式：

```
mepc ≈ 0x20000100
```

**`mret` 从 `mepc` 指定的位置继续，`sret` 则使用 `sepc`；软件可以修改这个位置，CPU 不会自动跳过引起异常的指令。**例如 TimerOS 的 `trap_handler()` 处理 U 模式 `ecall` 时先将 `sepc` 加 4，返回后才会执行系统调用的下一条指令；若是可修复的页故障，处理方式可能是返回原指令重试。

##### ARM：`ELR_ELx`

#### `m(s)cause`（异常/中断原因）

> Machine / Supervisor Cause Register

表示**为什么进入异常/中断。**RV64 的 `mcause` / `scause` 最高位为 1 表示中断，为 0 表示同步异常，其余位表示原因编号。例如：

```
非法指令

访问错误

定时器中断
外部中断
软件中断
```

发生 trap 后，经常：

```assembly
csrr a0, mcause
```

然后判断到底发生了什么。所以：

```
mepc   → 在哪里出事
mcause → 为什么出事
```

这两个经常一起看。

##### ARM64：`ESR_ELx`

同步异常原因可类比 `ESR_ELx`；外部 IRQ 的中断源通常还需查询中断控制器，不能用它完整对应 `mcause/scause`。

#### `m(s)tval`（异常额外信息）

> Machine / Supervisor Trap Value

它通常用于**提供异常的额外信息**。例如出现非法地址访问：

```
访问了 0xDEADBEEF
```

那么`mtval`可能保存`0xDEADBEEF`；因此：

```
mcause → 什么错误
mtval  → 错误相关的附加值
```

例如：

```
mcause = Load Access Fault
mtval  = 出错地址
```

####  `m(s)tvec`（中断向量入口）

> Machine(Supervisor) Trap-Vector Base-Address Register

**M(S) 模式异常/中断入口地址。**例如：

```assembly
la a0, trap_handler
csrw mtvec, a0
```

就是：

```
mtvec = &trap_handler
```

只有 Trap 实际进入对应特权级时，CPU 才使用对应的 `mtvec` 或 `stvec`。寄存器低位的 MODE 决定入口方式：

- **Direct（MODE=0）**：异常和中断都进入 BASE。
- **Vectored（MODE=1）**：同步异常进入 BASE，中断进入 `BASE + 4 × 原因编号`。

BASE 需满足对齐要求。上面示例假定标签至少 4 字节对齐，因此写入后的 MODE=0。这里的标签应指向能保存上下文的汇编入口，不能把普通 C 函数地址直接当作完整 Trap 入口。

TimerOS 用 `stvec` 设置 S 模式入口；用户态入口为跳板页上的 `__alltraps`，并非由 `mtvec` 直接跳到 C 函数 `trap_handler()`。

##### ARM：`VBAR_ELx`

#### 四个寄存器一起理解异常

假设程序执行：

```assembly
lw a0, 0(t0)
```

假设该地址导致 Load Access Fault，且异常路由到 M 模式，CPU 会设置 `mepc/mcause`，`mtval` 则视实现是否提供故障地址而定：

```assembly
mepc   = # 出错的 lw 指令地址
mcause = # Load Access Fault
mtval  = # 非法访问地址（实现提供时；也可能为 0）
```

若 `mtvec` 使用 Direct 模式，则：

```c
PC → mtvec.BASE
```

所以整个过程：

```
正常程序
   ↓
发生异常
   ↓
mepc   = 出错 PC
mcause = 异常原因
mtval  = 附加信息
   ↓
PC = mtvec.BASE（Direct 模式）
   ↓
进入 trap_handler
```

若异常被委托给 S 模式，且来自 S/U 模式，则对应使用 `sepc/scause/stval/stvec`，不是同时写入两套 CSR。

### 中断寄存器

#### `m(s)ie`（中断子开关）

> Machine / Supervisor Interrupt Enable

`mie` 控制对应类型的中断使能，`sie` 是 S 模式可访问的中断使能视图；pending 状态分别查看 `mip`、`sip`。注意`mstatus.MIE`和`mie`不是同一个东西。可以理解：**mstatus.MIE = 总开关、mie = 各类中断的分开开关。**例如：

这个“总开关 + 子开关”的比喻适用于**当前就在目标特权级运行**的情况，还需满足 pending、委托和中断控制器等条件。

- 在 M 模式接收 M 模式中断，需要 `mstatus.MIE=1`；从更低模式进入 M 模式处理中断时，`MIE=0` 并不自动屏蔽它。
- 在 S 模式接收 S 模式中断，需要 `sstatus.SIE=1`；当前在 U 模式时，进入 S 模式处理中断不要求 `SIE=1`。

因此清除 SIE 是屏蔽本 hart 在 S 模式接收的相应中断，并不等于屏蔽机器的所有中断。

####  `m(s)ip`（哪些中断待处理）

> Machine / Supervisor Interrupt Pending

表示**当前有哪些中断正在等待处理。**例如：

```assembly
timer    interrupt pending	# 定时器中断需要处理
external interrupt pending	# 外部中断需要处理
software interrupt pending	# 有软件中断需要处理
```

### 页表寄存器

#### `satp`（地址转换和保护）

> Supervisor Address Translation and Protection

它在 S Mode 非常重要。主要负责：

- 虚拟内存；
- 页表；
- 地址翻译；

### 操作指令

CSR 指令属于 **Zicsr 扩展**。下面的 `csrr`、`csrw`、`csrs`、`csrc` 是常用伪指令；它们分别用真正的 CSR 读改写指令及 `x0` 组合实现：

| 伪指令 | 基础指令写法 |
| ------ | ------------ |
| `csrr rd, csr` | `csrrs rd, csr, x0` |
| `csrw csr, rs` | `csrrw x0, csr, rs` |
| `csrs csr, rs` | `csrrs x0, csr, rs` |
| `csrc csr, rs` | `csrrc x0, csr, rs` |

#### `csrr`：读取 CSR

> CSR Read

```assembly
csrr a0, mhartid
```

##### ARM：`mrs`

``` assembly
mrs x0, MPIDR_EL1
```

#### `csrw`：写入 CSR

> CSR write

```assembly
csrw mtvec, a0
```

可以理解为：

```assembly
mtvec = a0
```

 `mtvec` 是用于**指定 M Mode 异常和中断入口地址**。所以：

```assembly
la a0, trap_handler
csrw mtvec, a0
```

可以理解成：

```c
mtvec = &trap_handler
```

设置 **进入 M 模式的 Trap 入口**。这个示例仍假定地址按 4 字节对齐且使用 Direct 模式；`trap_handler` 在此表示汇编入口标签。

##### ARM：`msr`

ARM64 中写系统寄存器通常使用`msr`。例如：

```assembly
msr VBAR_EL1, x0
```

所以：

```assembly
RISC-V          ARM64

csrr        ≈   mrs
csrw        ≈   msr
```

可以直接成对记忆：

```assembly
RISC-V：

csrr → read CSR
csrw → write CSR
ARM：

mrs → read system register
msr → write system register
```
#### `csrs`：置某些位

> CSR Set

```assembly
csrs mstatus, a0
```

其逻辑近似：

```
mstatus = mstatus | a0;
```

也就是将 `a0` 中为 1 的那些 bit，在 `mstatus` 中设为 1。

#### `csrrw`：原子读 - 写

> Atomic Read/Write CSR。

在 `rd` 非 `x0` 时，`csrrw rd, csr, rs1` 将 CSR 的旧值读入 `rd`；然后把 `rs1` 的原值写入 CSR；若 `rd=x0`，则不读取 CSR，只执行写入。

##### 实现原子交换

``` assembly
csrrw tp, mscratch, tp
```

- 把 `mscratch` 的旧值读到 `tp`
- 把 `tp` **原来的值**写到 `mscratch`

**一条指令完成对本 hart 的这个 CSR 的读改写**，中间不会出现另一条指令或可见的中断处理过程。这在 Trap 保存上下文时非常有用；它不是对普通内存或多个 hart 的同步锁。

#### `csrc`：清除某些位

> CSR Clear

```assembly
csrc mstatus, a0
```

近似：

```
mstatus = mstatus & (~a0);
```

> 把 CSR 对应的 bit 清零。

## 普通寄存器

普通通用寄存器`x0 ~ x31`用于：

```c
// 加减乘除
// 函数参数
// 返回值
// 临时变量
// 地址
```

本项目采用的 RV64I 整数寄存器组有：

```assembly
x0 ~ x31
```

共 32 个整数寄存器。但是编写汇编时通常使用：

> ABI 名称。

几个最值得记忆的：

```assembly
x0   = zero	# 恒 0 寄存器
x1   = ra	# 返回地址
x2   = sp	# 栈指针

x5   = t0
x6   = t1
x7   = t2

x8   = s0

x10  = a0
x11  = a1
x12  = a2
...
```

完整的整数寄存器分组如下：

| 寄存器 | ABI 名称 | 用途 / 普通函数调用约定 |
| ------ | -------- | ---------------------- |
| `x0` | `zero` | 固定为 0 |
| `x1` | `ra` | 返回地址，调用后可能改变 |
| `x2` | `sp` | 栈指针，返回时恢复 |
| `x3` / `x4` | `gp` / `tp` | ABI 保留用途，不作为临时寄存器 |
| `x5 ~ x7` | `t0 ~ t2` | 临时寄存器，调用者按需保存 |
| `x8 ~ x9` | `s0 ~ s1` | 被调用者保存；`s0` 也可作 `fp` |
| `x10 ~ x17` | `a0 ~ a7` | 参数 / 返回值，调用后可能改变 |
| `x18 ~ x27` | `s2 ~ s11` | 被调用者保存 |
| `x28 ~ x31` | `t3 ~ t6` | 临时寄存器，调用者按需保存 |

参见 [psABI 整数寄存器约定](https://riscv-non-isa.github.io/riscv-elf-psabi-doc/#_integer_register_convention)。

### `zero(x0)`：零寄存器

> 永远读取为 0。

如果写数据：

```assembly
addi x0, a0, 1
```

计算结果会直接丢弃。因此 RISC-V 很多伪指令都会巧妙使用 `x0`。例如：

```assembly
bnez a0, label
```

实际：

```assembly
bne a0, x0, label
```

又如：

```assembly
j label
```

实际：

```assembly
jal x0, label
```

### `ra(x1)`：返回地址寄存器

> Return Address

**保存函数调用后的返回地址**。例如：

```assembly
call foo
```

会将返回位置保存进`ra`，之后`ret`利用 `ra` 回到调用者。

#### ARM64：`LR`

```
LR = x30
```

### `sp(x2)`：栈指针

> Stack Pointer

保存当前栈顶地址.例如启动代码：

```assembly
li sp, 0x80100000
```

表示`sp = 0x80100000`；即：为后面的 C 函数准备可用的栈。RISC-V 标准 ABI 的栈向低地址增长，`sp` 在函数入口须按 16 字节对齐，标准调用约定要求执行期间保持该对齐。

#### ARM64：`sp`

ARM架构中同样叫做 `sp` 寄存器。

### `gp(x3)`：全局指针

> `gp` = Global Pointer，全局指针。

标准 ABI 将它保留为全局指针，不作为普通临时寄存器使用。工具链可把部分全局数据访问松弛成相对 `gp` 的寻址；若使用这种形式，启动代码必须正确设置 `gp`，并在初始化它时防止该初始化本身被错误松弛。不能仅凭代码里没有显式写 `gp` 就假定生成的机器码不依赖它。

### `tp(x4)`：线程指针

> `tp` = Thread Pointer，中文一般叫“线程指针”。

标准 ABI 将它保留为线程指针，用于线程局部存储 TLS（**Thread-Local Storage**）。它与用户态线程控制块、TLS 数据的相对位置由 ABI 和运行时布局决定，不能直接等同于本项目内核的 `TaskControlBlock *`。支持 TLS 的多线程运行时可为每个线程提供独立的 `thread_local` / `__thread` 变量。

> 解决的核心问题是：**多线程程序里，有些数据不能所有线程共享，必须每个线程一份。**普通全局变量和静态变量是所有线程共享的：
>
> ```c
> int counter;   // 所有线程共用同一个 counter
> ```
>
> 如果两个线程同时改 `counter`，就需要加锁，否则会有数据竞争。但有些场景天然就是“每线程一份”：
>
> - `errno`：每个线程的错误码应该独立；
> - 线程 ID、线程名；
> - 线程私有的随机数种子；
> - 线程私有的缓存、连接池、日志上下文；
> - 某些库函数内部的状态。
>
> 这些数据如果做成全局变量，就会互相干扰；如果每次手动传结构体指针，又很麻烦。TLS 就是让编译器/运行时自动帮你做到“每线程一份”。

---

典型关系：

- 运行时为线程建立 TLS 区域，并设置该线程的 `tp`；
- 线程控制信息与 TLS 区域的具体位置由 ABI 和运行时决定；
- 访问 TLS 变量时，用 `tp + 偏移` 或 `tp - 偏移` 来寻址；
- 偏移由链接器或动态加载器确定。

---

在实现了这类 TLS 的系统中，切换用户线程时也要恢复相应的 `tp`：

- 保存当前线程的 `tp` 到它的上下文/TCB；
- 恢复下一个线程的 `tp`；
- 这样新线程才能访问自己的 TLS。

---

在 Linux/RISC-V 中：

- 用户态 `tp` 通常指向用户线程的 TCB/TLS；
- 进入内核时，内核会保存用户态 `tp`；
- 内核态中，Linux/RISC-V 常用 `tp` 保存当前 `task_struct` 指针，也就是 `current`；
- 返回用户态前，再恢复用户态 `tp`。

这是 Linux 的实现细节，不是 RISC-V 硬件强制规定。

**当前 TimerOS 的线程创建与切换代码没有建立用户 TLS 布局。**`task.c::current_thread()` 根据 `current_slot` 索引任务表获取当前线程；`kerneltrap.S` 则保存、恢复用户寄存器 `x4`。因此不能把 Linux 的 `tp → current` 关系套用到这里，也不能把保存 `tp` 本身当作已经实现 TLS。

### `a0 ~ a7(x10 ~ x17)`：函数参数寄存器

> `a` = argument

```assembly
a0 = x10
a1 = x11
...
a7 = x17
```

通常用于传递函数参数。例如 C：

```c
foo(1, 2, 3);
```

调用前通常类似：

```assembly
a0 = 1
a1 = 2
a2 = 3

call foo
```

**整数参数通常通过 `a0 ~ a7` 传递，参数装不下时还会使用栈；返回值按类型可能使用 `a0`，也可能使用 `a0/a1` 或间接返回。**它们不是被调用者保存寄存器，调用后不能假定原参数值仍然存在。浮点等类型另有 ABI 规则。参见 [RISC-V 调用约定](https://riscv-non-isa.github.io/riscv-elf-psabi-doc/#_integer_calling_convention)。

例如返回一个 `int`：

```c
int foo()
{
    return 5;
}
```

最终一般：

```assembly
a0 = 5
ret
```

#### ARM64：`x0 ~ x7`

```assembly
RISC-V        ARM64

a0        ≈   x0
a1        ≈   x1
a2        ≈   x2
...
```

### `t0 ~ t6`：临时寄存器（caller-saved）

> temporary registers

用于临时计算。例如：

```assembly
li t0, 0x10000000
li t1, 'A'
sb t1, 0(t0)
```

这里：

```
t0 → 临时保存 UART 地址
t1 → 临时保存字符
```

它们的特点是：

> 函数调用之后不能假定其原值仍然存在。

即属于 `caller-saved` 寄存器：**调用者若还需要调用前的值，就要自己在调用前保存、调用后恢复**，不需要保留的值无需保存。

### `s0 ~ s11`：保存寄存器（callee-saved）

> saved registers

如果被调用函数需要修改这些寄存器，就必须保证正常返回时恢复为进入函数时的值，因此称为 **callee-saved（被调用者保存）**。不修改时无需额外压栈；`s0(x8)` 还可以用作帧指针 `fp`，是否建立帧指针由编译选项和函数实现决定。

## 一个典型函数调用

例如：

```c
int add_num(int x, int y)
{
    return x + y;
}
```

在 RV64、标准 ABI、开启优化时，这个 `int` 加法函数可以编译为：

```assembly
add_num:
    addw a0, a0, a1
    ret
```

因为进入函数时：

```assembly
a0 = x
a1 = y
```

执行：

```assembly
addw a0, a0, a1
```

`int` 在这里为 32 位。RV64 的 `addw` 计算低 32 位，再把结果符号扩展到 64 位；如果函数使用 64 位 `long` 参数和返回值，才通常使用 `add`。这个叶函数不再调用其他函数，也不修改 `s` 寄存器，因此可以直接返回。

得到：

```
a0 = x + y
```

而 `a0` 同时就是返回值寄存器。因此直接`ret`即可。调用它：

```assembly
li a0, 3
li a1, 5
call add_num
```

执行之后`a0 = 8`。对应 C：

```c
int result = add_num(3, 5);
```

## RISC-V 与 ARM64 常用指令对照

| 功能           | RISC-V         | ARM64           |
| -------------- | -------------- | --------------- |
| 加载立即数     | `li a0, 1`     | `mov x0, #1`    |
| 寄存器复制     | `mv a0, a1`    | `mov x0, x1`    |
| 加法           | `add`          | `add`           |
| 加立即数       | `addi`         | `add ..., #imm` |
| 减法           | `sub`          | `sub`           |
| 乘法           | `mul`          | `mul`           |
| 有符号除法     | `div`          | `sdiv`          |
| 无符号除法     | `divu`         | `udiv`          |
| 按位与         | `and`          | `and`           |
| 按位或         | `or`           | `orr`           |
| 按位异或       | `xor`          | `eor`           |
| 左移           | `sll/slli`     | `lsl`           |
| 逻辑右移       | `srl/srli`     | `lsr`           |
| 算术右移       | `sra/srai`     | `asr`           |
| 读有符号 8 bit | `lb`           | `ldrsb x`       |
| 读无符号 8 bit | `lbu`          | `ldrb w`        |
| 写 8 bit       | `sb`           | `strb`          |
| 读有符号 32 bit | `lw`          | `ldrsw x`       |
| 读无符号 32 bit | `lwu`          | `ldr w`         |
| 写 32 bit      | `sw`           | `str w`         |
| 读 64 bit      | `ld`           | `ldr x`         |
| 写 64 bit      | `sd`           | `str x`         |
| 相等跳转       | `beq`          | `cmp + b.eq`    |
| 不相等跳转     | `bne`          | `cmp + b.ne`    |
| 等于 0 跳转    | `beqz`         | `cbz`           |
| 不等于 0 跳转  | `bnez`         | `cbnz`          |
| 无条件跳转     | `j`            | `b`             |
| 函数调用       | `call` / `jal` | `bl`            |
| 间接跳转（不保留返回地址） | `jr` / `jalr x0, ...` | `br` |
| 间接调用（保留返回地址） | `jalr ra, ...` | `blr` |
| 函数返回       | `ret`          | `ret`           |
| 读取系统寄存器 | `csrr`         | `mrs`           |
| 写系统寄存器   | `csrw`         | `msr`           |
| 等待中断       | `wfi`          | `wfi`           |

# Makefile

本项目使用 GNU make，根据 `Makefile` 中的规则组织编译、链接和其他构建操作。Makefile 负责描述**目标之间的依赖以及构建命令**，真正处理 C / 汇编代码的是命令中的编译器等工具。

## 规则与依赖

每个规则描述目标（target）、依赖（prerequisites）和构建配方（recipe）。下面是语法示意，`target`、`prerequisites`、`command` 都需要替换成实际内容：

```makefile
target: prerequisites
	command
```

**命令行默认必须以真正的 Tab 字符开头，不能用若干空格代替。**GNU make 可以通过 `.RECIPEPREFIX` 修改此前缀，本项目没有这样设置。

对于普通文件目标，make 通常在**目标不存在，或某个普通依赖比目标更新**时执行配方；它依据依赖图和文件修改时间决定是否需要重建，不是每次都顺序执行所有命令。目标的依赖应先完成，再执行该目标的配方。

未指定目标时，通常选择第一个普通规则的首个目标；`all` 只是惯用名称，并非有特殊构建功能的关键字。当前内核和用户程序 Makefile 都把 `all` 放在首个目标的位置。参见 [GNU make 规则说明](https://www.gnu.org/software/make/manual/html_node/Rules.html)及[规则语法](https://www.gnu.org/software/make/manual/make.pdf#page=35)。

## 变量与路径

变量用于复用编译器名称、编译选项和路径。引用 make 变量可以使用 `$(VAR)` 或 `${VAR}`，两种形式等价。

| 写法 | 含义 |
| ---- | ---- |
| `VAR = value` | 递归展开：保留右侧变量引用，在使用时展开 |
| `VAR := value` | 简单展开：在定义时展开右侧变量引用 |
| `VAR ?= value` | 仅在变量尚未定义时赋值；已定义为空也不会赋默认值 |
| `VAR += value` | 追加内容，展开时机沿用变量原有的赋值类型 |

例如 `CC = ${CROSS_COMPILE}gcc` 中，`CC` 使用时才展开工具链前缀。当前内核的 `DEVICE_TREE ?= 1`、`IRQ_DEBUG ?= 1` 使用条件赋值，相关编译选项则通过 `override CFLAGS += ...` 追加；`override` 使这些追加项也适用于从 make 命令行传入 `CFLAGS` 的情况。变量语义见 [GNU make 变量赋值](https://www.gnu.org/software/make/manual/html_node/Setting.html)。

用户程序 `quard-star/os/user/Makefile` 中的相关变量如下：

```makefile
CROSS_COMPILE = riscv64-unknown-elf-
CFLAGS = -nostdlib -fno-builtin -mcmodel=medany

CC = ${CROSS_COMPILE}gcc
OBJCOPY = ${CROSS_COMPILE}objcopy
OBJDUMP = ${CROSS_COMPILE}objdump
INCLUDE := -I../include

LIB = ../lib
BIN_DIR = ../../output/user/bin
```

`INCLUDE`、`LIB`、`BIN_DIR` 是项目自行定义的变量；编译器不会仅因它们存在就自动使用这些值，而是由配方把展开结果传给命令。这里的 `$(CC)` 最终为 `riscv64-unknown-elf-gcc`，工具链还需要能通过 `PATH` 找到。

**相对路径按命令执行时的工作目录解释，不自动相对于 Makefile 文件的位置。**从工作区根目录运行 `make -C quard-star/os/user ...` 时，make 先切换到该目录，因此 `../include` 指向 `quard-star/os/include`，`../lib` 指向 `quard-star/os/lib`，输出目录则为 `quard-star/output/user/bin`。

编译器处理 `#include "name.h"` 时，默认先查找**当前正在处理的文件所在目录**，再查找 `-I` 指定目录和系统头文件目录；`#include <name.h>` 不执行前面这一步相对文件目录查找，但同样会搜索 `-I` 目录。这里的 `-I../include` 使用户程序能包含 `<timeros/types.h>` 等项目头文件。其他选项也可改变搜索路径，见 [GCC 头文件搜索规则](https://gcc.gnu.org/onlinedocs/cpp/Search-Path.html)。

## 自动变量与模式规则

自动变量的值随当前正在执行的规则而改变，常在配方中使用：

| 自动变量 | 含义 |
| -------- | ---- |
| `$@` | 当前规则的目标名称 |
| `$<` | 第一个依赖；隐式规则中为该隐式规则添加的第一个依赖 |
| `$^` | 全部普通依赖，重复的名称只保留一次；不包含 `|` 后的顺序依赖 |

参见 [GNU make 自动变量说明](https://www.gnu.org/software/make/manual/make.pdf#page=143)。

例如，内核 `quard-star/os/Makefile` 中有下面的模式规则（其他定义与规则省略；此处 `SRC` 为 `./src`，`INCLUDE` 为 `-I./include`）：

```makefile
%.o : $(SRC)/%.c
	${CC} ${CFLAGS} $(INCLUDE) -c -o $@ $<
```

这里 `%` 匹配同一段文件名：构建 `main.o` 时，对应源文件是 `src/main.c`，配方中的 `$@` 为 `main.o`，`$<` 为 `src/main.c`。`-c` 告诉 GCC 只生成目标文件，不执行最终链接。

内核还通过 `$(OBJS): ...` 为这些目标文件追加了配置标记和头文件依赖，因此不能把这条节选理解成完整依赖关系；编译单个源文件时使用 `$<`，不会把那些额外依赖都作为编译输入传入。

## 结合用户程序看构建规则

下面是当前用户程序 Makefile 的目录规则和 `time` 规则，使用前面列出的变量；**这是源码节选，省略了 `all` 和其他程序的规则**：

```makefile
$(BIN_DIR):
	mkdir -p $@

time: time.c $(LIB)/*.c
	${CC} ${CFLAGS} $(INCLUDE) -T user.ld $^ -o $(BIN_DIR)/time
```

从工作区根目录单独构建 `time` 时，可以依次执行下面两条命令，先确保输出目录存在，再构建程序：

```sh
make -C quard-star/os/user ../../output/user/bin
make -C quard-star/os/user time
```

这里 `$(LIB)/*.c` 在依赖列表中展开为共享 C 源文件，`$^` 因而包含 `time.c`、`app.c`、`printf.c`、`string.c`、`vsprintf.c` 的相应路径。`-T user.ld` 指定链接脚本，`-o` 指定输出路径。

> **文件名后缀不会决定输出格式。**这里 GCC 链接得到的 `output/user/bin/time` 是 ELF 文件；即使将 `-o` 后的文件名写成 `time.bin`，也不会自动变成裸二进制。当前内核 Makefile 在生成 `os.elf` 后，另外执行 `${OBJCOPY} -O binary os.elf os.bin` 才得到裸二进制。

这段现有规则还要注意：

- 目标名是 `time`，实际输出却是 `$(BIN_DIR)/time`。在用户源码目录没有同名 `time` 文件时，再次执行 `make time` 仍会执行配方，不能将它当作按输出文件时间判断的增量构建规则。
- `user.ld` 和头文件没有列在这条规则的依赖中，make 不会仅因命令使用了 `-T user.ld` 或 C 文件包含了头文件，就自动把它们加入依赖。也不能直接给依赖列表加上链接脚本、仍把 `$^` 全部当作 C 输入，而不相应调整命令。
- `*.c` 放在规则依赖中会自动展开；若没有匹配文件，未匹配的模式会作为字面依赖保留。需要在变量赋值时取得匹配列表可使用 `$(wildcard ...)`，无匹配时其结果为空。参见 [GNU make 通配符函数](https://www.gnu.org/software/make/manual/html_node/Wildcard-Function.html)。

最后，当前内核通过下面的目标调用用户程序构建（相关声明和规则合并展示，其他内容省略）：

```makefile
.PHONY: build_app
build_app:
	$(MAKE) -B -C ./user
```

`.PHONY` 将 `build_app` 声明为伪目标，即使存在同名文件也不会据此跳过；`$(MAKE)` 用于递归调用 make，`-C ./user` 切换目录，`-B` 使所考虑的目标重新构建。当前默认内核目标 `all` 经 `fs-image` 依赖到 `build_app`，因此正常构建会包含用户程序构建。参见 [GNU make 伪目标说明](https://www.gnu.org/software/make/manual/html_node/Phony-Targets.html)。

# 程序是如何变成可执行文件的

CPU 本身并不认识 C 语言，CPU 能够执行的是其指令集规定的机器指令，例如 RISC-V 中的 `add`、`lw`、`jal` 等。那么，这段 C 程序怎样才能变成 CPU 能够执行的指令呢？一般需要经过四个阶段：

<img src="./assets/程序运行的四个阶段.png" alt="程序运行的四个阶段" style="zoom:67%;" />

下面前三步使用项目的 `riscv64-unknown-elf-gcc`，需要先将工作区 `toolchain/bin` 加入 `PATH`。示例文件放在独立实验目录，避免覆盖项目文件；“第四步”另用宿主 Linux 的 `gcc` 演示可直接运行的程序。

## 预处理

现在我们将程序稍作修改。`main.c`：

```c
#define NUM 10

int main(void)
{
    int a = NUM;
    return a;
}
```

注意：

```c
#define NUM 10
```

这是一条预处理指令。运行：

```sh
riscv64-unknown-elf-gcc -E main.c -o main.i
```

其中：

- `riscv64-unknown-elf-gcc`：调用项目的 RISC-V 裸机交叉工具链。
- `-E`：只执行预处理阶段。
- `-o main.i`：将结果写入 `main.i`。

打开 `main.i`，忽略预处理器添加的文件位置标记，你会看到核心代码已经变成：

```c
int main(void)
{
    int a = 10;
    return a;
}
```

核心理解：预处理器并没有把 C 代码转成机器指令。它只是按照预处理规则修改源代码文本。例如展开 `#include`，替换宏定义，处理 `#if` 等条件编译指令。

## 编译

接下来执行：

```shell
riscv64-unknown-elf-gcc -march=rv64im_zicsr -mabi=lp64 -O2 -S main.i -o main.s
```

`-S` 表示只执行到生成汇编代码的阶段。

上述命令明确指定 RISC-V 目标及 ABI，不要求宿主机本身是 RISC-V。用本机 GCC 16.1.0 编译，省略汇编指示后，函数体为：

```assembly
li a0, 10
ret
```

需要特别注意：**编译阶段生成的 `.s` 文件仍然是文本文件**。它只是使用汇编语言描述 CPU 应当执行的指令，并不是机器指令的二进制编码。

## 汇编

> 在 Linux/GCC 常用的 ELF 工具链中，`.o` 通常是一个 ELF 格式的可重定位目标文件（Relocatable Object File）。
>
> ELF 全称为：Executable and Linkable Format（可执行与可链接格式），ELF 是一种文件格式，它既可以用于保存可重定位目标文件，也可以用于保存可执行文件和共享库。这个容器不仅保存机器指令，还保存变量的初始数据、符号表、重定位信息等。
>

现在执行（这里输入的 `.s` 已是汇编文本，`-c` 使流程停在生成目标文件之后）：

```sh
riscv64-unknown-elf-gcc -march=rv64im_zicsr -mabi=lp64 -c main.s -o main.o
```

汇编器会将汇编指令编码成机器指令，生成目标文件（Object File）。例如：

```assembly
li a0, 10
```

最终会被编码成相应的机器指令。

> 既然 `.o` 文件已经包含机器指令，为什么不能直接把它当作完整程序运行？

因为目标文件通常还没有完成最终的链接工作。例如：

- 其他文件中的函数地址可能还不知道。
- 某些符号引用尚未解析。
- 各个代码段和数据段还没有被安排到最终的地址布局。

这就引出了第四个阶段。

## 链接

> 链接器（Linker）除了将不同目标文件中的符号关联起来，还需要进行：
>
> - 符号解析（Symbol Resolution）；
> - 节和地址布局（Section and Address Layout）；
> - 必要的重定位处理（Relocation）；

下面改用**本机 Linux 的 `gcc`**，在另一个实验目录准备两个文件；这里的 `main.c` 是链接演示的新示例，不再是前面的宏展开示例。

`main.c`：

```c
int add(int a, int b);

int main(void)
{
    return add(10, 20);
}
```

`add.c`：

```c
int add(int a, int b)
{
    return a + b;
}
```

分别编译成目标文件：

```shell
gcc -c main.c -o main.o
gcc -c add.c -o add.o
```

此时：

- `main.o` 包含 `main()` 的机器指令。
- `add.o` 包含 `add()` 的机器指令。

但是 `main.o` 中调用 `add()` 时，需要知道 `add()` 的实际地址。在目标文件生成时，这个地址可能还没有最终确定。于是运行：

```shell
gcc main.o add.o -o app
```

链接器会整合两个目标文件，解析 `add` 符号的引用，并完成所需的地址计算和修正，生成可执行程序。在 Linux 环境中，运行：

```
./app
echo $?
```

`echo $?` 应输出 `30`，即本例 `main()` 的返回值转成进程退出状态后的结果；它不是程序向终端打印了 30。这里紧接 `./app` 读取状态，避免先执行其他命令改变 `$?`。

**链接出 ELF 与为它准备好运行环境是两件事。**普通 Linux 的 GCC 链接通常加入启动文件和运行时库，程序从 ELF 入口（通常为 `_start`）开始，经运行时初始化后才调用 `main()`。RISC-V 裸机工具链生成的程序不能仅因文件名叫 `app` 就直接当作本机 Linux 程序运行。

项目内核自行提供 `entry.S` 和 `os.ld`，并使用 `-nostdlib` 链接；这个选项会省去默认启动文件及默认库，包括默认的 `libgcc` 链接。它不会代写启动代码，也不保证编译器不产生 `memcpy`、`memset` 或其他辅助调用，所需实现仍要由项目或显式链接的库提供。

## `.elf` 文件

ELF 全称为 **Executable and Linkable Format（可执行与可链接格式）**。它是容纳机器指令、数据及相关元信息的文件格式，不是“只能用于可执行程序”的格式，也不要求文件名以 `.elf` 结尾。

| ELF 类型 | 常见用途 |
| -------- | -------- |
| `ET_REL` | 可重定位目标文件，通常为尚待链接的 `.o` |
| `ET_EXEC` | 按链接布局装载的可执行文件，项目内核属于这一类 |
| `ET_DYN` | 共享对象；Linux 的 PIE 可执行程序也使用此类型 |

可用 `readelf -h` 查看类型、目标机器、32/64 位类别、字节序和入口地址，不能仅凭扩展名或一个 `ET_DYN` 就认定文件是共享库。

### 数据节

假设我们有这样的 `main.c`：

```c
int a = 10;

int b = 0;

int c;

const int d = 20;

int main(void)
{
    return a + b + c + d;
}
```

这段程序中，既有代码，也有各种类型的变量。编译器需要区分它们的不同性质。例如：

- `main()` 对应机器指令。
- `a` 是需要初始化的可写全局变量。
- `b` 和 `c` 的初始值为零。
- `d` 是只读的常量对象。

因此，ELF 通常会按照不同用途将内容放入不同的节（Section）。

<img src="./assets/ELF文件的节.png" alt="ELF文件的节" style="zoom:67%;" />

#### `.data`和`.rodata`

假设：

```c
const char message[] = "Hello";
int counter = 10;
```

通常将 `message` 放入 `.rodata`，而 `counter` 放入 `.data`。区分它们可让链接器、装载器和内存管理代码按用途设置权限：

- 只读数据在运行时通常不需要修改。
- 可写数据在运行时可能发生变化。

另外，在嵌入式系统中，**某些只读内容可以直接保留在适合读取的非易失性存储器中，而可写数据则通常需要位于 RAM**。

`const` 是 C 类型层面的限制，`.rodata` 是节的惯用名称；实际硬件写保护还需装载和页表等机制配合。当前 TimerOS 的 `address.c::kvmmake()` 将内核代码映射为可读可执行，而 `etext` 之后的内存映射为可读可写，没有单独把内核 `.rodata` 映射成只读，不能把上面的典型用途直接写成当前内核已经实施的保护。

#### `.data`和`.bss`

假设：

```c
int a = 10;
int b = 0;
int c;
```

通常情况下：`a` 在 `.data`，而 `b`、`c` 在 `.bss`。为什么不把三个变量都放在 `.data` 中呢？因为 `.bss` 有一个很重要的特点：

**它通常只在文件中记录空间需求，而不需要在文件中实际存储对应数量的零字节**。例如：

```c
int buffer[100000];
```

假设 `int` 占 4 字节，则 `buffer` 需要 400000 字节，也就是约 390.6 KiB 的内存。但这并不意味着 `.o` 文件必须为 `buffer` 保存 400000 个零字节。ELF 可以利用 `.bss` 的节信息说明：

> 程序运行时，需要为这个变量分配相应空间，并保证初始内容为零。

`.bss` 通常是 `SHT_NOBITS` 类型：它有运行时大小，却没有相应的文件内容；其文件偏移不能当作一串可读取的零字节。`.bss`、对齐填充、运行时栈等都使“固件文件大小”与“运行时内存占用”不能直接等同。

**谁来保证初始值为零？不是链接器在 CPU 上自动执行清零。**有 OS 时由装载流程提供零初始化语义；裸机则通常由启动代码清零。对于本项目，要分别看三条路径：

- OpenSBI 的 `firmware/fw_base.S` 有明确的 `_bss_zero` 循环。
- TimerOS 用户程序由 `os/src/loader.c::load_elf()` 分配页面并复制 `PT_LOAD` 的文件部分；`address.c` 的页分配器先清零新页，使未被文件内容覆盖的内存部分保持为零。
- 内核 `os/src/entry.S` 仅设置栈并调用 `os_main`，没有单独的 `.bss` 清零循环。当前 `build.sh` 先将 Flash 镜像填零，再写入 `os.bin`；`boot/start.s` 则将内核所在的固定 6 MiB 窗口复制到 DRAM。这条路径需要镜像中对应区域保持为零且复制窗口覆盖内核所需范围，不能将其描述为 ELF Loader 按 `.bss` 节逐项清零。

#### 节（Section）与段（Segment）

**Section 是链接组织单位，Segment 是 ELF 装载视图，两者不是一一对应。**例如一个可写 `PT_LOAD` 段可以同时包含 `.data` 和 `.bss`；装载器根据该段的文件大小和内存大小进行装载，不必逐个寻找名为 `.bss` 的节。

编译与链接时常用节头表、符号表、重定位表；运行时装载则重点看 ELF 文件头与程序头表。调试节和完整静态符号表通常不是 CPU 运行所必需的内容。下文再结合 `PT_LOAD` 说明具体地址关系。

### 符号表与重定位表

<img src="./assets/符号表和重定位表.png" alt="符号表和重定位表" style="zoom:80%;" />

#### `.symtab`：符号表

**定义（Definition）提供函数或对象；声明（Declaration）告知名字和类型，但未必在当前文件中提供定义。**例如 `int value = 10;` 定义对象，`extern int value;` 只声明对象。仅有声明而没有实际引用时，不保证目标文件中一定出现对应的未定义符号。

为使后面的符号与重定位输出对应同一份源码，下面另用 `symbols.c`：

```c
extern int value;
int add(int a, int b);

int counter = 10;
int buffer[1000];
const char message[] = "Hello";

int main(void)
{
    return add(value, 3);
}
```

另一个文件 `add_value.c` 提供定义：

```c
int value = 10;

int add(int a, int b)
{
    return a + b;
}
```

在本机 RISC-V 工具链下，为便于观察，关闭优化与小数据节，并使用 `medany` 代码模型：

```sh
riscv64-unknown-elf-gcc -march=rv64im_zicsr -mabi=lp64 -mcmodel=medany -fno-pic -fno-pie -O0 -fno-asynchronous-unwind-tables -msmall-data-limit=0 -c symbols.c -o symbols.o
riscv64-unknown-elf-gcc -march=rv64im_zicsr -mabi=lp64 -mcmodel=medany -fno-pic -fno-pie -O0 -fno-asynchronous-unwind-tables -msmall-data-limit=0 -c add_value.c -o add_value.o
riscv64-unknown-elf-readelf -sW symbols.o
```

本机 GCC 16.1.0 的关键输出如下（省略其他条目，编号和大小可能随工具链版本、选项变化）：

```text
 Num:    Value          Size Type    Bind   Vis      Ndx Name
  11: 0000000000000000     4 OBJECT  GLOBAL DEFAULT    3 counter
  12: 0000000000000000  4000 OBJECT  GLOBAL DEFAULT    4 buffer
  13: 0000000000000000     6 OBJECT  GLOBAL DEFAULT    5 message
  14: 0000000000000000    68 FUNC    GLOBAL DEFAULT    1 main
  15: 0000000000000000     0 NOTYPE  GLOBAL DEFAULT  UND value
  16: 0000000000000000     0 NOTYPE  GLOBAL DEFAULT  UND add
```

- `Type` 表示函数、数据对象等符号种类，`Bind` 表示 LOCAL、GLOBAL、WEAK 等绑定属性。
- `Ndx` 表示所属节的索引；`UND` 是 undefined，说明此目标文件引用但未提供定义。
- 在这个 `ET_REL` 文件中，普通已定义符号的 `Value` 是相对所属节的位置，不是最终运行地址。不同节中的符号都显示 0，并不表示它们将重叠在同一个物理地址。
- `GLOBAL` / `LOCAL` 是链接绑定属性，不能直接等同于 C 变量的全局或局部存储位置；C 的文件内 `static` 对象也可能有 LOCAL 符号，优化掉的对象则可能没有实体。

链接时，`add_value.o` 提供 `value` 和 `add` 的定义。符号表用于表达这些定义和引用，重定位记录则告诉链接器**哪些位置需要如何使用符号值**。参见 [ELF 符号表](https://gabi.xinuos.com/elf/05-symtab.html)。

#### 重定位表

##### `.rela.text`：目标文件中的静态重定位记录

编译器输出符号引用后，汇编器在目标文件中记录尚待链接处理的修正项。对同一份 `symbols.o` 执行：

```sh
riscv64-unknown-elf-readelf -rW symbols.o
riscv64-unknown-elf-objdump -dr -M no-aliases symbols.o
```

下面只保留 `.rela.text` 的偏移、类型及引用对象三列：

```text
Offset  Type                   Symbol + Addend
0x10    R_RISCV_PCREL_HI20      value + 0
0x10    R_RISCV_RELAX
0x14    R_RISCV_PCREL_LO12_I    .L0 + 0
0x14    R_RISCV_RELAX
0x24    R_RISCV_CALL_PLT        add + 0
0x24    R_RISCV_RELAX
```

其中：

- `0x10`、`0x14` 是 `.text` 内需要处理的位置，不是 `value` 的地址。高位重定位引用 `value`，低位重定位通过 `.L0` 指向配对的 `auipc` 位置，共同计算 PC 相对地址。
- `0x24` 对应调用 `add` 的 `auipc + jalr` 序列。`R_RISCV_CALL_PLT` 也可用于最终直接解析的函数调用，不能仅凭名字里有 PLT 就断定最终程序必然经动态链接器调用该函数。
- `R_RISCV_RELAX` 是允许链接器松弛优化的附加标记，不是一次独立的全局变量访问。

因此读取 `.o` 的反汇编时，需要连同重定位一起看；未链接的指令字段可能尚未填入最终值。静态链接完成后，这些记录通常已被消费，不要求保留在最终 ELF 中。具体计算方式依赖目标架构，本例应使用 RISC-V 重定位类型，不能拿 `R_X86_64_*` 的类型和偏移解释它。参见 [RISC-V psABI 重定位规则](https://riscv-non-isa.github.io/riscv-elf-psabi-doc/)。

##### `.rela.dyn`：运行时重定位表

> 这一部分要解决三个问题：
>
> 重定位信息保存在哪里？每一条记录代表什么？当 OpenSBI 构建启用 `FW_PIC` 时，其启动代码怎样使用这些记录修改地址？

从一个 C 语言指针开始，假设有这样的 C 程序：

```
int counter = 10;
int *ptr = &counter;
```

假设链接后的内存布局是：

| 对象         | 链接地址   |
| ------------ | ---------- |
| 程序起始位置 | 0x80000000 |
| `counter`    | 0x80001000 |
| `ptr`        | 0x80002000 |

注意，`ptr` 自身是一个变量，它有两个不同的地址概念。

一是 `ptr` 自己存放在哪里（地址关系示意）：

```text
&ptr 对应的地址 = 0x80002000
```

二是 `ptr` 内部存储了什么数值：

```text
ptr 保存的地址 = 0x80001000
```

因为 `ptr` 保存的是 `counter` 的地址。现在假设**整个程序移动**到 `0x80300000`，搬迁量为：$ \Delta=0x300000 $于是：

| 对象               | 搬迁前       | 搬迁后       |
| ------------------ | ------------ | ------------ |
| `counter` 的位置   | `0x80001000` | `0x80301000` |
| `ptr` 自身的位置   | `0x80002000` | `0x80302000` |
| `ptr` 应保存的数值 | `0x80001000` | `0x80301000` |

注意：将包含 `ptr` 的数据复制到新地址，不会自动修改 `ptr` 所保存的旧地址值。所以，如果选择在新地址原地运行并保留这种绝对指针，运行期就需要知道两件事：

第一，应该修改哪个内存位置？

第二，应该把什么新地址写进去？

---

在 RV64 的 ELF64 格式中，一条带显式附加值的重定位记录使用 `Elf64_Rela` 结构。

``` c
typedef struct {
    uint64_t r_offset;  // 待修正位置，具体解释取决于 ELF 类型
    uint64_t r_info;    // 低 32 位为类型，高 32 位为符号表索引
    int64_t  r_addend;  // 参与该类型重定位计算的显式加数
} Elf64_Rela;
```

每条记录占用：$ 8+8+8=\boxed{24\text{ 字节}} $。

例如：`R_RISCV_RELATIVE = 3`，这种重定位不需要根据某个命名符号查找最终地址，通常符号索引为 0。所以：

```
r_info = 0x0000000000000003
```

即低 32 位的重定位类型为 3，高 32 位的符号索引为 0。

`r_addend` 是用于重定位计算的显式加数，不能把所有重定位类型的 addend 都解释成“原来该位置保存的值”。`Rela` 将加数单独保存在记录中；`Rel` 则从待修正字段中取得隐式加数。

`r_offset` 也不是一律表示文件偏移：在 `ET_REL` 中，它表示被修改节内的字节偏移；在可执行文件或共享对象中，它表示待修正位置的虚拟地址。参见 [ELF 重定位记录定义](https://gabi.xinuos.com/elf/06-reloc.html)。

按照 RISC-V psABI，`R_RISCV_RELATIVE` 的计算规则是：$ \boxed{\text{Result}=B+A} $，其中：

- \(B\)：运行地址相对 ELF 链接布局的统一装载偏移（load bias）。这里不能直接等同于“搬到哪里就填哪里的地址”。
- \(A\)：重定位记录中的显式加数 `r_addend`。

例如沿用前面的非零链接起点：

```text
链接起点          = 0x80000000
实际运行起点      = 0x80300000
B = Δ             = 0x00300000
r_offset          = 0x80002000   // 原来 ptr 所在的位置
r_addend          = 0x80001000   // counter 的链接地址
实际待写位置      = B + r_offset = 0x80302000
应写入的指针数值  = B + r_addend = 0x80301000
```

只有当 ELF 的链接布局以 0 为基准时，这个装载偏移才会恰好等于实际映像起点；对上述非零链接起点，若再把 `0x80300000` 加到 `0x80001000` 上，就会把链接基址重复计算。基址定义见 [ELF Base Address](https://gabi.xinuos.com/elf/07-pheader.html)，计算类型见 [RISC-V psABI](https://riscv-non-isa.github.io/riscv-elf-psabi-doc/)。

项目 `quard-star/opensbi-1.2/firmware/fw_base.S` 的 `#ifdef FW_PIC` 分支正是先计算“当前 `_fw_start` 地址 − `_link_start` 保存的链接起点”，再分别把偏移加到待写位置和 addend 上；`fw_base.ldS` 用 `__rel_dyn_start`、`__rel_dyn_end` 标记表范围。这里介绍的是**源码提供的可选能力，不代表当前固件一定包含或执行该分支**。

当前本机的 `riscv64-unknown-elf` 链接器探测返回 `-pie not supported`。在未额外指定 `FW_PIC`、使用该工具链时，OpenSBI Makefile 的 PIE 探测得到 `n`，默认采用非 PIC 分支；加载地址与链接地址不同时，该分支先将固件复制到链接地址。工作区现有的 `fw_jump.elf` 也是 `ET_EXEC`，`readelf -rW` 显示没有重定位记录，这是已有产物的检查结果，并非本次重新构建了 OpenSBI。


### `readelf` 工具

`readelf` 读取 ELF 元信息，`objdump` 则适合配合观察机器指令。前面 RISC-V 对象的检查可使用带工具链前缀的命令：

| 目的 | 命令示例 | 重点字段 |
| ---- | -------- | -------- |
| 查看文件头 | `riscv64-unknown-elf-readelf -hW symbols.o` | Type、Machine、Entry point |
| 查看节头表 | `riscv64-unknown-elf-readelf -SW symbols.o` | 节名、类型、地址、文件偏移、大小 |
| 查看符号表 | `riscv64-unknown-elf-readelf -sW symbols.o` | Value、Size、Type、Bind、Ndx |
| 查看重定位 | `riscv64-unknown-elf-readelf -rW symbols.o` | Offset、Type、Symbol、Addend |
| 查看装载段 | `riscv64-unknown-elf-readelf -lW quard-star/os/os.elf` | PT_LOAD、虚拟地址、文件/内存大小、权限 |

前四行在 `symbols.o` 所在实验目录执行；最后一行从工作区根目录检查已有的内核 ELF 产物。`-W` 用于避免较长条目折行。

`readelf -h` 中的入口不一定叫 `main`；`.o` 也没有可供普通进程装载器直接使用的完整运行布局。原始 `.bin` 通常没有 ELF 头、程序头及符号表，不能对它使用这些命令期待恢复原 ELF 的装载信息。详见 [GNU readelf 文档](https://sourceware.org/binutils/docs/binutils/readelf.html)。

## `.ld`文件

链接脚本是链接器的输入，用来安排输入节、输出节、符号和地址。

### 程序如何被加载的？

| 概念 | 英文 | 含义 |
| ---- | ---- | ---- |
| 介质上的存储位置 | — | ELF / bin / 固件镜像在文件系统或 Flash 中的位置 |
| 文件内部偏移 | File Offset | 字节在某个具体文件内部的位置，需要说明是 ELF、bin 还是合成固件 |
| 节装载地址 | LMA | 链接器为该节安排的初始装载地址，可与 VMA 不同 |
| 节运行地址 | VMA | 程序运行时预期使用该节的地址 |

VMA、LMA 和文件偏移不能直接画等号，介质的文件系统位置更不是 LMA。对于 `objcopy -O binary`，在通常的线性镜像转换中，某个已复制节在 bin 中的偏移由“该节 LMA − 已复制节的最低 LMA”决定；它与该节在原 ELF 中的文件偏移是两回事。

#### LMA 与 VMA

> LMA 主要在需要区分程序初始装载位置与预期运行位置的场景中发挥作用，例如嵌入式固件、Bootloader 和部分内核启动过程。对于普通 Linux 用户态 ELF 程序，Linux 内核通常依据 Program Headers 中的虚拟地址和文件偏移进行装载，而不依赖 LMA。

考虑一个典型的嵌入式设备，它有两类存储器：

![VMA和LMA](./assets/VMA和LMA.png)

假设有一个变量：

```c
int counter = 10;
```

现在思考：如果设备断电后，RAM 的内容丢失了，那么下次上电时，程序怎么知道 `counter` 初始值应该是 10？

需要把初始值 10 保存在非易失性存储器（ROM、Flash）中，然后在启动时搬运到 RAM。因此，这个变量就涉及两个位置：

- 在 Flash 中保存初始值的位置。
- 在 RAM 中实际存放和访问变量的位置。

假设它们分别是：

```
Flash: 0x08001000
RAM:   0x20000000
```

那么：$\boxed{\mathrm{LMA}=0x08001000} $，$\boxed{\mathrm{VMA}=0x20000000} $​；启动代码：Flash → RAM，复制初始数据之后 CPU 通过 RAM 地址也就是 VMA 访问和修改 `counter`。

#### 裸机系统没有 OS 如何加载？

假设编译生成：`firmware.elf`，随后通过：

```shell
arm-none-eabi-objcopy -O binary firmware.elf firmware.bin
```

生成原始固件二进制文件。开发者使用 STM32CubeProgrammer 或其他烧录工具，将 `firmware.bin` **烧录** STM32 内部 Flash 的指定地址。假设：

```
Flash：0x08000000
RAM：  0x20000000
```

之后运行时不是 STM32 在运行时从磁盘上寻找 `firmware.elf`，**程序已经预先烧录到 Flash 中**。

<img src="./assets/STM32启动流程.png" alt="STM32启动流程" style="zoom: 80%;" />

如果从用户 Flash 启动，处理器会通过启动映射访问向量表，获得 `Reset_Handler` 的入口地址，这里不需要 Linux，也不一定需要独立的软件 Bootloader。

以 ST 官方的 [STM32F407 GCC 启动文件](https://github.com/STMicroelectronics/cmsis-device-f4/blob/master/Source/Templates/gcc/startup_stm32f407xx.s) 为例，`Reset_Handler` 包含从 Flash 复制 `.data` 到 SRAM、清零 `.bss`，并经相应初始化后调用 `main()` 的过程。这是 Cortex-M 芯片的对照示例，地址与启动映射不能套用到本项目的 RISC-V 板级模型。

假设链接脚本包含下面的节布局（片段，省略 `MEMORY` 和 `SECTIONS` 外层定义）：

```ld
.text :
{
    *(.text .text.*)
} > FLASH

.data :
{ 
    *(.data .data.*)
} > RAM AT> FLASH
```

程序中有：

```c
int counter = 10;
```

其内存布局可能是：

<img src="./assets/STM32内存分布.png" alt="STM32内存分布" style="zoom: 80%;" />

因此：

- `.text`：LMA 和 VMA 可以相同，都在 Flash。
- `.data`：LMA 位于 Flash，VMA 位于 RAM。
- `.bss`：在 RAM 预留空间，启动时清零，不需要从 Flash 复制一份零字节。

所以，不存在“先把整个 ELF 加载到 LMA，然后 VMA 才起作用”的普遍顺序。**XIP（Execute In Place，就地执行）指代码直接从映射的存储器取指**，不代表所有数据也都不需要复制；只有需要初始化或搬迁的数据和代码，才由启动流程进行相应处理。

本项目又是另一种布局：`os/os.ld` 为内核安排的起点是 `0x80200000`，没有为内核 `.data` 另指定 Flash LMA；`build.sh` 却将 `os.bin` 写到合成镜像偏移 `0x800000`，映射后的 Flash 地址为 `0x20800000`。随后 `boot/start.s` 将它复制到 DRAM `0x80200000`。因此**合成镜像中的临时存放地址，不必等于内核链接脚本里的 LMA**；低级引导自己知道这份 bin 的存放与目标地址，不能把这条路径说成在解析内核 ELF。

对于 bin 文件本身，ELF 的入口、符号和节头已经不在里面，Bootloader 不会仅靠 bin 内容自动知道入口地址；本项目通过复位向量、加载宏及 OpenSBI 的配置建立这些约定。

#### 有 OS 如何加载 ELF 程序？

现在假设在一台运行 Linux 的 x86-64 PC 上编译：

```sh
gcc main.c -o app
```

得到：`/home/user/app`，随后运行：`./app`。

##### **文件最初在哪里？**

一般保存在 SSD、HDD 等存储设备的文件系统中。例如：

```
SSD
 └── 文件系统
      └── /home/user/app
```

文件在 SSD 上的**存储位置由文件系统管理，通常与链接时的 VMA 没有直接对应关系**。Linux 不会认为：app 在 SSD 的某个物理地址，所以应该加载到同样数值的内存地址。相反，它需要读取 ELF 中的装载信息。

##### **Linux Loader 读取什么？**

ELF 的 Section Header 与 Program Header 是两套不同的信息。之前我们研究的是节（Section）：

```
.text
.data
.bss
.rodata
```

这些对链接器非常重要。但**加载可执行 ELF 时，更关键的是程序头表**（Program Header Table），它描述可装载段（Segment）。例如：

```
ELF
 ├── ELF Header
 ├── Program Header Table
 │    ├── PT_LOAD
 │    ├── PT_LOAD
 │    └── PT_INTERP
 ├── .text
 ├── .data
 └── ...
```

Linux 主要依据 `PT_LOAD` 描述需要映射的内容。每个 `PT_LOAD` 包含几个重要字段：

| 字段       | 含义                    |
| ---------- | ----------------------- |
| `p_offset` | 内容在 ELF 文件中的偏移 |
| `p_vaddr`  | 该段预期的虚拟地址      |
| `p_filesz` | 对应的文件内容长度      |
| `p_memsz`  | 运行时所需的内存长度    |
| `p_flags`  | 读、写、执行权限        |
| `p_align`  | 段的对齐约束 |
| `p_paddr`  | 系统相关的物理地址字段；不能普遍当成 Linux 用户程序的 RAM 地址 |

`p_filesz` 不应大于 `p_memsz`，文件内容范围也必须有效；段的虚拟地址与文件偏移还需满足相应对齐关系。这些都是装载器需要检查的约束。规范见 [ELF 程序头与装载](https://gabi.xinuos.com/elf/07-pheader.html)。我们假设某个 `PT_LOAD`：

```c
p_offset = 0x1000	// 在文件中的偏移位置
p_filesz = 0x2000	// 需要加载的大小
p_vaddr  = 0x400000	// 预期的 VMA
p_memsz  = 0x3000	// 运行时需要的内存大小
```

假设这是一个按固定地址装载的非 PIE 可执行程序。这意味着：

ELF 文件中从 `0x1000` 开始的 `0x2000` 字节内容，应当在进程虚拟地址空间中对应从 `0x400000` 开始的区域。此外，`p_memsz` 比 `p_filesz` 多出的部分，需要具有零初始化语义。这里出现了三个完全不同的位置：

<img src="./assets/三个地址.png" alt="三个地址" style="zoom:67%;" />

现代 Linux 通常使用按需分页（Demand Paging），不要求在程序启动时就把所有文件内容一次性复制进 RAM。Linux 可以先建立虚拟内存映射，之后在需要时把文件页调入物理内存。**Linux 内核是根据 ELF 的装载段信息建立进程虚拟地址空间，并通过 MMU 页表将虚拟地址映射到实际物理内存。**

##### **如何处理重定位？**

以普通动态链接 ELF 程序为例：

<img src="./assets/运行时重定位流程.png" alt="运行时重定位流程" style="zoom:67%;" />

对于动态链接程序，Linux 根据 ELF 的 `PT_INTERP` 找到动态链接器，并先从解释器入口执行；解释器处理共享库和必要的动态重定位后，再交给应用的 ELF 入口。动态链接器在装载时主要通过程序头及动态信息定位数据，不依赖节名字符串 `.rela.dyn` 本身。

普通 Linux 程序通常不需要自行编写类似 OpenSBI 的重定位汇编；但静态 PIE、动态链接器自身和特殊加载器有不同的初始化方式。**静态链接表示库代码等在链接时纳入程序，不等于一定没有运行期重定位；PIE 也不等于系统必然开启了 ASLR。**

#### TimerOS 怎样装载自己的用户程序？

当前 `quard-star/os/src/loader.c::load_elf()` 读取 easy-fs 中的 ELF 文件头与程序头，遍历 `PT_LOAD`，为 `p_vaddr` 对应的用户虚拟页分配物理页并复制 `p_filesz` 覆盖的文件内容，按 `p_flags` 生成页表权限，最后检查 `e_entry` 指向的页面可由用户态执行。

这个过程使用的是 `p_vaddr` 与 `p_offset`，不使用 `p_paddr` 来指定物理页；物理页由 `kalloc()` 分配。它也没有实现 Linux 那样的 `PT_INTERP` 动态链接器启动流程或通用动态重定位处理，因此不能把上面的 Linux 动态装载过程直接当作 TimerOS 已有能力。

用户链接脚本 `quard-star/os/user/user.ld` 的入口是 `ENTRY(main)`、布局起点是 `0x10000`；内核链接脚本则是 `ENTRY(_start)`。用户程序如何获得栈和初始寄存器由任务创建及 Trap 返回路径安排，不能假定使用了 Linux C 运行时的 `_start → main` 启动链。

### 链接脚本如何实现布局并合并 `.o` 文件？

假设多个目标文件都包含 `.text`、`.data`、`.bss` 等输入节，链接器需要把它们按规则组合成输出节，并为符号分配链接地址。下面使用**当前 `quard-star/os/os.ld`**（仅整理空行），避免把不同示例的地址和重复的 `.bss` 定义混在一起：

```ld
OUTPUT_ARCH(riscv)
ENTRY(_start)
BASE_ADDRESS = 0x80200000;
MEMORY
{ 
	ram (rxai!w) : ORIGIN = 0x80200000, LENGTH = 128M
}
SECTIONS
{
    skernel = ORIGIN(ram);    /* 定义内核起始内存地址 */
	.text : {
        *(.text.entry)
        . = ALIGN(4K);
        trampoline = .;
        *(.text.trampoline);
        . = ALIGN(4K);
		_strampoline = .;
		*(.text .text.*)
		. = ALIGN(4K);
		PROVIDE(etext = .);
	} >ram

	.rodata : {
        . = ALIGN(8);
        __driver_init_start = .;
        KEEP(*(.initcall.driver))
        __driver_init_end = .;
        __probe_init_start = .;
        KEEP(*(.initcall.probe))
        __probe_init_end = .;
		*(.rodata .rodata.*)
		. = ALIGN(4K);
	} >ram

	.data : {
		*(.sdata .sdata.*)
		*(.data .data.*)
		. = ALIGN(4K);
		PROVIDE(_data_end = .);
	} >ram

	.bss :{
		*(.sbss .sbss.*)
		*(.bss .bss.*)
		*(COMMON)
		. = ALIGN(4K);
	} >ram

	PROVIDE(kernelend = .);
}
```

结合代码，重点理解：

- `ENTRY(_start)` 设置 ELF 的入口值，不负责把 `_start` 放到最前，也不让 CPU 自动跳转。将 `.text.entry` 首先收集到 `.text` 是布局规则，复位向量和加载链则负责实际转移执行。参见 [GNU ld 入口说明](https://sourceware.org/binutils/docs/ld/Entry-Point.html)。
- `MEMORY` 描述链接器可用的地址区域与容量；`>ram` 把输出节放入该区域。这里没有使用 `AT` 或 `AT>` 为这些节另设装载地址；在本脚本布局中，内核已初始化节的 LMA 与 VMA 相同。它不代表程序实际已经被复制到 RAM，`ram` 的属性也不等于页表已经设置好硬件权限。
- `*(.text .text.*)` 中第一个 `*` 匹配输入文件，括号内匹配输入节名。`.text.*` 也可来自 `-ffunction-sections` 等选项，不能简单说成“优化后的函数”。节如何放入输出节由 `SECTIONS` 决定，见 [GNU ld 节布局](https://sourceware.org/binutils/docs/ld/SECTIONS.html)。
- `.` 是输出位置计数器；`ALIGN(4K)` 用于布局对齐，可能留下填充空间，不是在 CPU 上执行“内存对齐指令”。`PROVIDE(kernelend = .)` 按链接器规则提供边界符号，不会额外创建一个保存该数值的 C 变量。当前 `address.c` 通过 `extern char kernelend[]` 取得这个边界，用于设置页分配器的起点。见 [链接脚本符号的 C 引用方式](https://sourceware.org/binutils/docs/ld/Source-Code-Reference.html)。
- `*(COMMON)` 收集 common 符号的存储，不能把它当作名叫 `COMMON` 的普通输入节；`.bss` / `.sbss` 仍需相应匹配。`kernelend` 位于这些运行时空间之后，因此内存占用不能只用 `os.bin` 大小推算。
- `.initcall.driver`、`.initcall.probe` 收集驱动注册与探测函数指针；`KEEP(...)` 在启用 `--gc-sections` 时防止这些输入节因没有普通调用引用而被回收。定义这些表不等于自动调用，执行仍由内核 initcall 代码完成。见 [GNU ld KEEP 说明](https://sourceware.org/binutils/docs/ld/Input-Section-Keep.html)。设备树与驱动匹配部分在后续 I/O 章节展开。

没有被脚本显式匹配的输入节也不一定被丢弃，GNU ld 可能将其作为 orphan section 自动放置。检查实际布局时应结合 `readelf -SW`、`readelf -lW`、`objdump -h` 和链接 Map 文件，不能只凭脚本里列出的几个节猜测最终结果。参见 [GNU ld 未显式放置的节](https://sourceware.org/binutils/docs/ld/Orphan-Sections.html)。

### VMA 不等于 CPU 实际运行地址怎么办？

这里先区分**物理存放位置变了**与**CPU 实际使用的运行地址变了**：若 MMU 仍将程序使用的原 VMA 映射到新的物理页，普通符号引用不必仅因物理页更换而重定位。下面讨论没有这种地址转换帮助、代码实际从新地址取指的情况。假设程序被链接为：

```
VMA = 0x80000000
```

而 Loader 却将它放到了：

```
实际位置 = 0x80200000
```

如果 CPU 随后从 `0x80200000` 执行程序，会发生什么？**取决于机器指令如何引用地址**：

- 某些采用 PC 相对寻址的内部跳转，在整体移动后仍然可能正确。
- 某些已经按照 `0x80000000` 这一布局计算好的绝对地址引用，可能指向错误的位置。
- 其他代码或数据引用则取决于具体的寻址形式、链接方式和重定位处理。

所以，程序被放到另一个位置，并不意味着它一定可以在那里正确运行。这正是**运行期重定位问题。**

另外，VMA 名称中的 Virtual 也不意味着一定启用了 MMU 或虚拟内存。在某些裸机环境下，程序所使用的地址可以直接对应物理地址。

---

先假设这是一个没有开启 MMU 地址转换的 RISC-V 裸机环境。链接器原本认为程序位于：

```
.text 起始：0x80000000
.data 起始：0x80001000
```

但是，Loader 实际把代码和数据整体移动了 `0x200000` 字节：

```
.text 起始：0x80200000
.data 起始：0x80201000
```

<img src="./assets/地址不一样.png" alt="地址不一样"  />

我们定义：$\Delta = A_{\mathrm{actual}}-A_{\mathrm{linked}}$，本例：$ \boxed{\Delta=0x200000} $，你需要记住这个移动量，后面将反复用到。

#### 第一种情况：绝对寻址

假设代码需要读取全局变量 `counter`。它链接时的地址是：

```c
int counter = 10;
int *ptr = &counter;

/* 假设 counter 的链接地址为 0x80001000，即 &counter 对应该地址；
   counter 自身保存的值仍是 10。*/
```

我们考虑下面的 RISC-V 汇编：

```assembly
li t0, 0x80001000
lw t1, 0(t0)
```

`li t0, 0x80001000` 是伪指令，其作用是将绝对数值 `0x80001000` 装入 `t0`。

`lw t1, 0(t0)` 从 `t0` 指向的地址读取一个 32 位数据到 `t1`。假设执行这段代码时，程序确实运行在 `0x80000000` 附近，那么：

```
t0 = 0x80001000
```

CPU 从正确的位置读取 `counter`，没有问题。但现在将程序整体移动到 `0x80200000`。注意：我们只是移动已经生成的机器指令，并没有重新编译或修改指令内容。所以：

```assembly
li t0, 0x80001000
```

仍然产生：

```assembly
t0 = 0x80001000
```

但是 `counter` 的实际位置已经变成：

```
0x80201000
```

于是，CPU 访问了错误的内存地址。这可能导致读取错误数据、访问异常，或者其他错误行为。这就是为什么包含固定绝对地址引用的程序，在移动后往往需要修正相关地址。

严格来说，并不是所有绝对地址都应该修改。例如，固定 MMIO 寄存器的地址不会因为程序整体搬迁而改变。需要调整的是那些指向被移动对象的地址引用。

#### 第二种情况：PC 相对寻址

现在我们换一种方式访问同一个变量。先认识一条 RISC-V 指令：

```
auipc t0, 1
```

> `AUIPC` 的全称是：Add Upper Immediate to PC

它的功能是**以当前指令的 PC 为基准，加上一个由立即数字段高位构造（左移 12 位）的偏移值**。在这个例子中：

```
auipc t0, 1
```

等价于：$ t0 = PC + 0x1000 $，这是 RISC-V 指令集定义的行为。现在，假设 `auipc` 指令恰好位于 `.text` 起始地址，而 `counter` 位于其后 `0x1000` 字节处。在原来的地址执行：

```
PC = 0x80000000
```

执行：

```
auipc t0, 1
```

结果：$ t0=0x80000000+0x1000 $，$ \boxed{t0=0x80001000}$，这就是 `counter` 的地址。

---

把程序整体移动后执行：

```
PC = 0x80200000
```

注意，我们仍然没有修改 `auipc` 指令的任何字节。再次执行：

```
auipc t0, 1
```

结果：$ t0=0x80200000+0x1000 $，$\boxed{t0=0x80201000} $恰好是移动后的 `counter` 地址！

---

| 寻址方式        | 移动前       | 移动后             |
| --------------- | ------------ | ------------------ |
| 绝对地址 `li`   | `0x80001000` | `0x80001000`（旧） |
| PC 相对 `auipc` | `0x80001000` | `0x80201000`（新） |

这就解释了为什么 PC 相对寻址特别适合能够整体搬迁的程序。

因为它依赖的是：$ \boxed{\text{目标地址}=\text{当前PC}+\text{相对偏移}} $，只要指令和目标一起移动、相对距离保持不变，原来的偏移就仍然有效。

当然，真实程序的目标地址不一定刚好相距 `0x1000`。RISC-V 通常可以通过 `AUIPC` 配合 `ADDI`、`LW`、`LD` 等指令处理更一般的 PC 相对地址。具体的重定位方式由 RISC-V psABI 定义。

#### 第三种情况：函数跳转会怎样？

现在考虑 `JAL` 指令：

```
jal ra, func
```

> `JAL`（Jump And Link）通过 PC 相对偏移确定跳转目标，同时将返回地址写入 `ra`。

假设：

```
调用位置： 0x80000000
func地址：0x80000100
```

两者之间的距离：$ 0x80000100-0x80000000=0x100 $，因此，链接后这条指令可以使用 `0x100` 作为跳转偏移。

现在把程序整体移动 `0x200000`：

```
调用位置：0x80200000
func地址：0x80200100
```

新的偏移仍然是：$ 0x80200100-0x80200000=\boxed{0x100} $，所以这条已经正确编码的 `jal` 指令仍然能跳转到 `func`，不需要仅仅因为整体搬迁而重新修正这个偏移。

> RISC-V 的 `JAL` 使用 PC 相对寻址，对应的静态重定位 `R_RISCV_JAL` 也是按照符号地址和指令地址之间的相对差值计算的。

但是，这里存在两个前提：

1. `JAL` 已经在链接时完成了必要的静态重定位。
2. 函数相对于调用指令的位置没有变化，并且目标仍在指令可表示的跳转范围内。

因此：PC 相对寻址通常能够适应整体移动，但不能由此推断所有使用 PC 相对指令的程序都是完全位置无关的。


项目使用的 `-mcmodel=medany` 有助于生成 PC 相对引用，但**代码模型、PIC/PIE 与运行期重定位不是同一个概念**。例如代码通过 PC 相对方式找到 `ptr`，并不意味着 `ptr` 内保存的绝对指针也会自动改变；仍要看数据初始化形式及实际重定位流程。GCC 也明确说明 medany 生成的代码不保证在链接成 PIE 或共享库后总能正确运行，参见 [RISC-V 代码模型选项](https://gcc.gnu.org/onlinedocs/gcc/RISC-V-Options.html)。

前面 `R_RISCV_RELATIVE` 示例中的 \(B+A\) 正用于这类基址相关的指针修正：这里的 \(B\) 是相对 ELF 链接布局的装载偏移，不要与固件在 Flash 的暂存地址、运行起点或 ELF 文件偏移混为一谈。


# 配置工具链

## 交叉编译器

交叉编译器运行在开发机上，为另一个目标环境生成代码。例如本项目的 `riscv64-unknown-elf-gcc` 在开发机运行，输出的是 RISC-V 代码，并不要求开发机本身是 RISC-V。

构建编译器时还会遇到三个术语：**build** 是构建编译器的系统，**host** 是生成的编译器自身运行的系统，**target** 是它生成代码所面向的系统；不要把“编译器运行在哪里”与“编译出的程序运行在哪里”混为一谈。参见 [GCC 的 build、host、target 定义](https://gcc.gnu.org/install/configure.html)。

### 命名规则

GNU 目标名称通常按 **`cpu-vendor-os`** 描述，`os` 又可能写成 `kernel-system`，例如 `linux-gnu`。因此“三元组（triplet）”是惯用叫法，不能仅按连字符个数判断它必须恰好有三段；在编译器命令名后追加 `-gcc`，得到相应工具名。

| 字段 | 示例 | 含义 |
| ---- | ---- | ---- |
| CPU / 架构 | `riscv64` | 目标架构标识，具体允许的指令扩展还需看编译选项 |
| vendor | `unknown` | 未指定具体厂商，不表示工具链一定来自某个社区或一定没有定制 |
| os / 执行环境 | `elf`、`linux-gnu` | 裸机目标格式约定，或内核与用户运行环境等目标信息 |

简写形式可以省略 vendor，由 GNU 配置流程补全；例如 `riscv64-linux-gnu` 可规范化为 `riscv64-unknown-linux-gnu`。但安装包采用哪些命令前缀由打包方式决定，不能据此假定本机同时存在两个可互换的命令。参见 [GNU 配置名称说明](https://www.sourceware.org/autobook/autobook/autobook_17.html)。

原笔记涉及的三种命令应这样理解：

| 编译器名称 | 常见目标环境 | C 库与用途 |
| ---------- | ------------ | ---------- |
| `riscv64-linux-gnu-gcc` | RISC-V GNU/Linux | 通常配套目标 glibc，用于 Linux 程序等 |
| `riscv64-unknown-elf-gcc` | RISC-V 裸机 / 嵌入式环境 | 是否包含 C 库取决于构建；本机配套 newlib |
| `riscv64-unknown-linux-gnu-gcc` | RISC-V GNU/Linux | 与第一行可描述相同目标环境，但不保证版本和配置相同 |

这里 `elf` 出现在**目标名称**中，不是说“只有裸机程序才是 ELF”；Linux 可执行程序也通常使用 ELF 格式。`unknown-elf` 也不等于“没有标准 C 库”，不能只凭前缀判断库是否安装。RISC-V GNU 工具链上游支持构建不同的裸机与 Linux C 库，见 [riscv-gnu-toolchain](https://github.com/riscv-collab/riscv-gnu-toolchain)。

### 名称相近，不代表二进制一定兼容

`riscv64-linux-gnu-gcc` 与 `riscv64-unknown-linux-gnu-gcc` **不能概括成“随便选，生成的二进制一定通用”**。需要同时匹配：

- 指令集与扩展：目标 CPU 是否支持程序实际使用的指令。
- ABI：位宽、整数与浮点参数传递规则、字节序等是否相容。
- 运行环境：程序所需的操作系统接口、动态链接器和库版本是否存在。

动态或静态链接由实际编译、链接选项及库配置决定，不是仅由工具链名字决定。内核、Bootloader 使用哪套工具链也应遵循项目的构建约定，不能简单按“运行在裸机就只能用某一个前缀”分类。

本项目 `build.sh` 的 U-Boot 构建部分目前被注释，其中记录的 Linux 工具链前缀不能当作当前启动链已经在构建和运行 U-Boot 的证据。

## 本项目怎样找到工具链？

工作区已包含 `toolchain/`，与源码目录 `quard-star/` 同级。**从工作区根目录**可为当前 shell 设置：

```sh
export PATH="$PWD/toolchain/bin:$PATH"
command -v riscv64-unknown-elf-gcc
riscv64-unknown-elf-gcc --version
riscv64-unknown-elf-gcc -dumpmachine
```

这里的根目录是包含 `toolchain/`、`quard-star/`、`doc/` 的目录；不要进入源码子目录后仍把 `$PWD/toolchain/bin` 当作同一个位置。`build.sh` 自己按脚本所在目录设置 `../toolchain/bin`，因此不依赖从哪个目录调用它。

两个前缀变量的末尾也要区分，下面摘自当前构建文件：

```sh
# quard-star/build.sh：前缀本身不含最后的连字符
CROSS_PREFIX=riscv64-unknown-elf
# 使用形式：$CROSS_PREFIX-gcc、$CROSS_PREFIX-objcopy
```

```makefile
# quard-star/os/Makefile 和 os/user/Makefile：前缀包含末尾的连字符
CROSS_COMPILE = riscv64-unknown-elf-
CC = ${CROSS_COMPILE}gcc
OBJCOPY = ${CROSS_COMPILE}objcopy
OBJDUMP = ${CROSS_COMPILE}objdump
```

`gcc`、`objcopy`、`objdump` 等工具按相同前缀组成一套工具链。当前低级引导、OpenSBI、可信域、内核与用户程序使用 RISC-V 交叉工具；QEMU 本身和宿主机文件系统工具则由宿主编译器构建，因为它们运行在开发机上。

## 检查默认值、sysroot 与 C 库

名称只说明一部分信息，还要检查实际安装的配置。以下命令只查询信息，不会构建项目：

```sh
riscv64-unknown-elf-gcc -v
riscv64-unknown-elf-gcc -Q --help=target
riscv64-unknown-elf-gcc -print-sysroot
riscv64-unknown-elf-gcc -print-file-name=libc.a
riscv64-unknown-elf-gcc -print-libgcc-file-name
riscv64-unknown-elf-gcc -print-multi-lib
```

本次检查工作区这套工具链，得到：

| 项目 | 本机结果 |
| ---- | -------- |
| GCC 版本 | `16.1.0`，版本标识含 `g6afcc4f6d` |
| 目标名称 | `riscv64-unknown-elf` |
| 默认 ISA | 配置为 `rv64gc`；查询输出会展开为具体扩展列表 |
| 默认 ABI | `lp64d` |
| 默认代码模型 | `medlow` |
| C 库 | 存在 newlib `libc.a`，安装的版本头记录为 `4.6.0` |
| multilib | 构建时关闭；`-print-multi-lib` 只输出 `.;` |

这些是**当前安装内容的检查结果，不是所有同名前缀工具链的固定属性**。其中默认 ISA / ABI 来自 `gcc -v` 的构建配置，并用目标选项查询和目标文件头交叉核对；newlib 版本可在 `toolchain/riscv64-unknown-elf/include/_newlib_version.h` 中核对。

**sysroot** 是工具链查找目标系统头文件、库等文件所使用的根目录，不是当前宿主系统的 `/`。`-print-file-name=libc.a` 显示 GCC 找到的库路径，还应确认文件实际存在；不能把命令返回的一个库名本身当成已安装的证明。相关查询见 [GCC 配置信息查询选项](https://gcc.gnu.org/onlinedocs/gcc/Developer-Options.html)。

本机有 newlib，不代表 `printf()` 会自动经 OpenSBI 输出；C 库涉及的读写、堆扩展等平台接口仍需由运行环境适配，见 [newlib 系统接口说明](https://sourceware.org/newlib/libc.html)。当前内核和用户程序的 Makefile 使用 `-nostdlib`，不自动链接这份库，而是显式编入项目的相应实现；`-nostdlib` 控制链接，不等于禁止使用工具链头文件的 `-nostdinc`。

## ISA、ABI 与最小编译验证

`-march` 指定允许使用哪些指令，`-mabi` 指定二进制调用约定，`-mcmodel` 指定符号地址引用的代码模型，不能互相替代：

| 选项示例 | 重点含义 |
| -------- | -------- |
| `-march=rv64imac_zicsr` | 允许指定的 RV64 整数、乘除、原子、压缩与 CSR 指令扩展 |
| `-mabi=lp64` | `int` 为 32 位，`long` / 指针为 64 位；浮点参数不使用浮点寄存器传递 |
| `-mabi=lp64d` | 同样的整数数据模型，按相应规则使用浮点寄存器传递至多双精度的浮点参数 |
| `-mcmodel=medany` | 约束程序及静态符号的寻址范围与生成方式，详见上一章的地址引用说明 |

**`lp64` 不等于禁止浮点指令。**例如 ISA 允许 F/D 扩展时，即使选择 `lp64`，编译器仍可能使用浮点指令完成计算；反过来，只改 ABI 也不会让不支持相应扩展的 CPU 获得这些指令。参见 [GCC RISC-V 选项](https://gcc.gnu.org/onlinedocs/gcc/RISC-V-Options.html)。

当前内核与用户程序 Makefile 显式指定了 `-mcmodel=medany`，但没有显式指定 `-march` 和 `-mabi`，因而会继承所调用编译器的默认值。UART 测试 Makefile 则明确使用 `rv64imac_zicsr` / `lp64`。不能把某个测试的选项写成整个项目所有目标统一采用的配置。

multilib 表示为多组 ISA / ABI 预先构建相应库。当前只有默认库变体，本机 `libc.a` 中抽查的对象也标记为 double-float ABI；切换为 `lp64` 或 RV32 后，即使编译器能生成 `.o`，也不能直接假定默认库仍然匹配。前缀中的 `riscv64` 不是“绝对不能生成 RV32 目标文件”的保证，**能编译目标文件与能链接所需运行库是两个层次**。

可在独立实验目录创建 `probe.c`，验证工具能按明确选项生成目标文件：

```c
int add_int(int x, int y)
{
    return x + y;
}
```

在已配置 `PATH` 的 shell 中执行：

```sh
riscv64-unknown-elf-gcc -march=rv64imac_zicsr -mabi=lp64 -mcmodel=medany -ffreestanding -c probe.c -o probe.o
riscv64-unknown-elf-readelf -hW probe.o
riscv64-unknown-elf-readelf -AW probe.o
```

应能确认 ELF64、RISC-V、可重定位目标文件，以及 soft-float ABI 和相应的架构属性。这里的 `-ffreestanding` 指定独立运行环境的编译假设，并不负责在链接时移除启动文件和库；相关行为见 [GCC C 语言环境选项](https://gcc.gnu.org/onlinedocs/gcc/C-Dialect-Options.html)。

这项验证只编译到 `.o`，没有链接 newlib，也没有启动固件；完整运行仍需与目标环境匹配的入口、链接布局和装载流程。

# RISC-V 的 V 级启动流程

当前实际链路是 **MROM → Flash Loader → OpenSBI → TimerOS → 用户程序**。

下面保留通用五阶段的讲解，U-Boot 属于可选阶段；`build.sh` 中相关部分已注释，普通运行脚本使用单 hart。图片如含 U-Boot 或旧地址，应以本章表格和源码为准。

<img src="./assets/启动流程.jpg" alt="启动流程"  />

---

![quardstar启动流程](./assets/quardstar启动流程.jpg)

> 实心箭头表示加载操作，虚箭头表示跳转操作。

## 第一阶段：从 ROM 的复位向量开始

### 设置 CPU 每次复位后 `PC` 值

#### `qdev_prop_set_uint64()`：配置 CPU 复位 PC

``` c++
/*创建 CPU */
static void quard_star_cpu_create(MachineState *machine)
{
    /*...*/
    
    /* 设置每个 CPU 的复位 PC 值 */
	for (i = 0; i < riscv_socket_count(machine); i++) {
        /* Reset every hart directly to the MROM startup code. */
        qdev_prop_set_uint64(DEVICE(&s->soc[i]),
                             "resetvec",
                             quard_star_memmap[QUARD_STAR_MROM].base);
    }
}
```

### 跳转到 Flash

第一阶段从 MROM 的复位向量开始，**在M 模式下**指定跳转到 **Flash 起始地址`0x20000000`执行`fw.bin`(起始是`lowlevel_fw.bin)`二进制文件**：

``` c
// quard-star/qemu-11.1.1/hw/riscv/quard_star.c

/* 创建内存 */
static void quard_star_memory_create(MachineState *machine)
{
    /*...*/
    
    /* 从0号 cpu 开始加载复位程序，随后跳转到 flash位置开始执行*/
    riscv_setup_rom_reset_vec(machine,
                              &s->soc[0], 
                              quard_star_memmap[QUARD_STAR_FLASH].base,
                              quard_star_memmap[QUARD_STAR_MROM].base,
                              quard_star_memmap[QUARD_STAR_MROM].size,
                              0x0, 0x0);
}
```

#### `riscv_setup_rom_reset_vec()`：配置复位向量

![reset-vec](quard-star/reset-vec.png)

以下两个完整函数节选自 `qemu-11.1.1/hw/riscv/boot.c`，同文件宏 `CODE_WORDS=6`、`DATA_WORDS=4` 及头文件依赖省略。

```c
void riscv_setup_rom_reset_vec(MachineState *machine,
                               RISCVHartArrayState *harts,
                               hwaddr start_addr,
                               hwaddr rom_base, hwaddr rom_size,
                               uint64_t kernel_entry,
                               uint64_t fdt_load_addr)
{
    const bool rv32 = riscv_is_32bit(harts);
    const bool big_endian = harts->harts[0].cfg.big_endian;
    uint32_t reset_vec[CODE_WORDS + DATA_WORDS];

    /* .text (RISC-V instructions are always little-endian) */
    reset_vec[0] = const_le32(0x00000297);      /* 1:  auipc  t0, %pcrel_hi(fw_dyn) */
    reset_vec[1] = const_le32(0x02828613);      /*     addi   a2, t0, %pcrel_lo(1b) */
    reset_vec[2] = const_le32(0xf1402573);      /*     csrr   a0, mhartid  */
    reset_vec[3] = const_le32(0x0202b583);  /*     ld     a1, 32(t0) */
    reset_vec[4] = const_le32(0x0182b283);  /*     ld     t0, 24(t0) */
    reset_vec[5] = const_le32(0x00028067);  /*     jr     t0 */

    /* .data (must match the firmware's data endianness) */
    if (big_endian) {
        stq_be_p(&reset_vec[6], start_addr);    /* start:       .dword */
        stq_be_p(&reset_vec[8], fdt_load_addr); /* fdt_laddr:   .dword */
    } else {
        stq_le_p(&reset_vec[6], start_addr);
        stq_le_p(&reset_vec[8], fdt_load_addr);
    }

    rom_add_blob_fixed_as("mrom.reset", reset_vec, sizeof(reset_vec),
                          rom_base, &address_space_memory);
    
    riscv_rom_copy_firmware_info(machine, harts,
                                 rom_base, rom_size,
                                 sizeof(reset_vec),
                                 kernel_entry);
}
```

**等价于汇编代码：**

``` assembly
auipc t0, 0          # t0 = 0
addi  a2, t0, 40     # 动态固件信息地址
csrr  a0, mhartid	 # a0 = mhartid
ld    a1, 32(t0)     # a1 = 0
ld    t0, 24(t0)     # t0 = 0x20000000
jr    t0             # 跳到 Flash，保持 M 模式
 
.dword 0x20000000
.dword 0x00000000
```

**进入 Flash Loader 时 `a0 = hartid`、`a1 = 0`、`a2 =` 动态固件信息地址。**

---

`fw_dynamic_info`存储程序下一阶段启动的地址、魔数、下一阶段CPU处于S态**信息**。

本板给 `kernel_entry` 与 `fdt_load_addr` 传入的都是 0；结构体仍会创建，只是本项目的 `FW_JUMP` 链路不使用它。Loader 随后自行搬运 DTB，并在跳到 OpenSBI 前重新设置 `a1=0x82200000`。


```c
void riscv_rom_copy_firmware_info(MachineState *machine,
                                  RISCVHartArrayState *harts,
                                  hwaddr rom_base, hwaddr rom_size,
                                  uint32_t reset_vec_size,
                                  uint64_t kernel_entry)
{
    struct fw_dynamic_info32 dinfo32;
    struct fw_dynamic_info64 dinfo64;
    void *dinfo_ptr = NULL;
    size_t dinfo_len;
    const bool rv32 = riscv_is_32bit(harts);
    const bool be = harts->harts[0].cfg.big_endian;

    if (rv32) {
        dinfo32.magic = be ? cpu_to_be32(FW_DYNAMIC_INFO_MAGIC_VALUE)
                           : cpu_to_le32(FW_DYNAMIC_INFO_MAGIC_VALUE);
        dinfo32.version = be ? cpu_to_be32(FW_DYNAMIC_INFO_VERSION)
                             : cpu_to_le32(FW_DYNAMIC_INFO_VERSION);
        dinfo32.next_mode = be ? cpu_to_be32(FW_DYNAMIC_INFO_NEXT_MODE_S)
                               : cpu_to_le32(FW_DYNAMIC_INFO_NEXT_MODE_S);
        dinfo32.next_addr = be ? cpu_to_be32(kernel_entry)
                               : cpu_to_le32(kernel_entry);
        dinfo32.options = 0;
        dinfo32.boot_hart = 0;
        dinfo_ptr = &dinfo32;
        dinfo_len = sizeof(dinfo32);
    } else {
        dinfo64.magic = be ? cpu_to_be64(FW_DYNAMIC_INFO_MAGIC_VALUE)
                           : cpu_to_le64(FW_DYNAMIC_INFO_MAGIC_VALUE);
        dinfo64.version = be ? cpu_to_be64(FW_DYNAMIC_INFO_VERSION)
                             : cpu_to_le64(FW_DYNAMIC_INFO_VERSION);
        dinfo64.next_mode = be ? cpu_to_be64(FW_DYNAMIC_INFO_NEXT_MODE_S)
                               : cpu_to_le64(FW_DYNAMIC_INFO_NEXT_MODE_S);
        dinfo64.next_addr = be ? cpu_to_be64(kernel_entry)
                               : cpu_to_le64(kernel_entry);
        dinfo64.options = 0;
        dinfo64.boot_hart = 0;
        dinfo_ptr = &dinfo64;
        dinfo_len = sizeof(dinfo64);
    }

    /**
     * copy the dynamic firmware info. This information is specific to
     * OpenSBI but doesn't break any other firmware as long as they don't
     * expect any certain value in "a2" register.
     */
    if (dinfo_len > (rom_size - reset_vec_size)) {
        error_report("not enough space to store dynamic firmware info");
        exit(1);
    }

    rom_add_blob_fixed_as("mrom.finfo",
                           dinfo_ptr,
                           dinfo_len,
                           rom_base + reset_vec_size,
                           &address_space_memory);
}
```

### 指定 Loader 放在 Flash 初始处

本项目通过 QEMU 的`-drive if=pflash`命令把`fw.bin`连接到 pFlash 的`0x20000000`起始地址。

``` shell
# # 写入 lowlevel_fw.bin 偏移量地址为 0
dd of=fw.bin bs=1k conv=notrunc seek=0 if=$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.bin

#   默认 = 正式启动链 fw.bin (lowlevel_fw -> openSBI -> timeros/可信域)
FW_IMAGE="$SHELL_FOLDER/output/fw/fw.bin"
-drive if=pflash,bus=0,unit=0,format=raw,file=$FW_IMAGE \
```

## 第二阶段：Loader 加载固件（FSBL）

第二阶段为FSBL，运行在 **M 模式**下，对应到本项目就是 Flash 起始地址的`fw.bin`起始的`lowlevel_fw.bin`。

### 编写 `start.s`（loader）

`lowlevel_fw.bin`由`boot/start.s` Loader 代码编译而来，主要是**加载 OpenSBI 固件，加载设备树**，然后跳转到 OpenSBI 处执行（如果没有`OpenSBI`则直接加载`BootLOADER`）：

| 内容         | fw.bin 偏移 | Flash 源区间 `[起点, 终点)` | DRAM 目标区间              | 搬运长度 |
| ------------ | ----------- | --------------------------- | -------------------------- | -------- |
| OpenSBI      | `0x200000`  | `[0x20200000, 0x20400000)`  | `[0x80000000, 0x80200000)` | 2 MiB    |
| SBI DTB      | `0x80000`   | `[0x20080000, 0x20100000)`  | `[0x82200000, 0x82280000)` | 512 KiB  |
| trusted 固件 | `0x400000`  | `[0x20400000, 0x20800000)`  | `[0xb0000000, 0xb0400000)` | 4 MiB    |
| 内核 DTB     | `0x100000`  | `[0x20100000, 0x20180000)`  | `[0x82000000, 0x82080000)` | 512 KiB  |
| TimerOS      | `0x800000`  | `[0x20800000, 0x20e00000)`  | `[0x80200000, 0x80800000)` | 6 MiB    |

搬运顺序见下方完整汇编。但实际终点寄存器为 `0x80800000`，此处以指令为准。内核 DTB 的解析上限另为 64 KiB，不能把搬运窗口当作解析器容量。

<img src="quard-star/移植opensbi.png" alt="移植opensbi" style="zoom:80%;" />

``` assembly
	.macro loop,cunt
    li		t1,	0xffff
    li		t2,	\cunt
1:
	nop
	addi    t1, t1, -1
	bne		t1, x0, 1b
    li		t1,	0xffff
	addi    t2, t2, -1
	bne		t2, x0, 1b
	.endm
```
定义按字遍历的宏：`load_data` 用 `lw/sw` 每次搬 4 字节，以上边界均 4 字节对齐。每个 hart 都会先执行搬运，非零 hart 只是在末尾延时；这不是多核同步屏障，也没有保证其他 hart 等待 hart0 完成。本项目正常 TimerOS 配置为 `-smp 1`。
```assembly
# 一个字一个字的循环加载固件到 DRAM 处
	.macro load_data,_src_start,_dst_start,_dst_end
	bgeu	\_dst_start, \_dst_end, 2f
1:
	lw      t0, (\_src_start)
	sw      t0, (\_dst_start)
	addi    \_src_start, \_src_start, 4
	addi    \_dst_start, \_dst_start, 4
	bltu    \_dst_start, \_dst_end, 1b
2:
	.endm

	.section .text
	.globl _start
	.type _start,@function
```
搬运`opensbi_fw.bin `：
```assembly
_start:
	# load opensbi_fw.bin 
	# [0x20200000:0x20400000] --> [0x80000000:0x80200000]
    li		a0,	0x202
	slli	a0,	a0, 20      # a0 = 0x20200000
    li		a1,	0x800
	slli	a1,	a1, 20      # a1 = 0x80000000
    li		a2,	0x802
	slli	a2,	a2, 20      # a2 = 0x80200000
	load_data a0,a1,a2
```
搬运`qemu_sbi.dtb`：
```assembly
	# load qemu_sbi.dtb
	# [0x20080000:0x20100000] --> [0x82200000:0x82280000]
    li		a0,	0x2008
	slli	a0,	a0, 16       # a0 = 0x20080000
    li		a1,	0x822
	slli	a1,	a1, 20       # a1 = 0x82200000
    li		a2,	0x8228
	slli	a2,	a2, 16       # a2 = 0x82280000
	load_data a0,a1,a2
```
搬运`trusted_fw.bin`：
```assembly
	# load trusted_fw.bin
	# [0x20400000:0x20800000] --> [0xb0000000:0xb0400000]
    li		a0,	0x204
	slli	a0,	a0, 20      # a0 = 0x20400000
    li		a1,	0xb00
	slli	a1,	a1, 20      # a1 = 0xb0000000
    li		a2,	0xb04
	slli	a2,	a2, 20      # a2 = 0xb0400000
	load_data a0,a1,a2
	
	# Independent kernel DTB: flash [0x20100000,0x20180000) -> DRAM.
    li a0, 0x20100000
    li a1, 0x82000000
    li a2, 0x82080000
    load_data a0,a1,a2
```
搬运`os.bin`：
```assembly
	# load os.bin
	# [0x20800000:0x20C00000] --> [0x80200000:0x80600000]
    li		a0,	0x208
	slli	a0,	a0, 20      //a0 = 0x20800000
    li		a1,	0x802
	slli	a1,	a1, 20      //a1 = 0x80200000
    li		a2,	0x808
	slli	a2,	a2, 20      //a2 = 0x80800000
	load_data a0,a1,a2
```
**跳转到`t0 = 0x80000000`，也就是 openSBI**，**通过 a1 传递 设备树地址**：

```assembly
    csrr    a0, mhartid
    li		t0,	0x0     
	beq		a0, t0, _no_wait
	loop	0x1000
_no_wait:
    li		a1,	0x822
	slli	a1,	a1, 20       //a1 = 0x82200000
    li	    t0,	0x800
	slli	t0,	t0, 20       //t0 = 0x80000000
    jr      t0

    .end
```

跳到 OpenSBI 前重新读取 `mhartid` 到 `a0`、设置 `a1=0x82200000`、`t0=0x80000000` 后 `jr t0`。内核 DTB 不通过这次 `a1` 传递，而由 SBI DTB 的 `untrusted-domain.next-arg1` 提供。

### 编写`boot.lds`

```c
OUTPUT_ARCH( "riscv" )  /*输出可执行文件平台*/

ENTRY( _start )         /*程序入口函数*/

MEMORY                  /*定义内存域*/
{ 
    /*定义名为flash的内存域属性以及起始地址，大小等*/
	flash (rxai!w) : ORIGIN = 0x20000000, LENGTH = 512k 
}

SECTIONS                /*定义段域*/
{
  .text :               /*.text段域*/
  {
    KEEP(*(.text))      /*将所有.text 段链接在此域内，keep是保持防止优化，即无论如何都保留此段*/
  } >flash              /*段域的地址(LMA和VMA相同)位于名为flash内存域*/
}
```

### 编写`build.sh`

- 编译得到`fw.bin`固件和`lowlevel_fw.bin` Loader 固件：

  - 先创建存放固件的文件夹：

    ``` shell
    #!/usr/bin/env bash
    set -e
    
    # 获取当前脚本文件所在的目录
    SHELL_FOLDER=$(cd "$(dirname "$0")";pwd)
    
    # 将 RISC-V 交叉工具链加入 PATH（工具链位于仓库同级的 toolchain/bin 目录）
    export PATH=$SHELL_FOLDER/../toolchain/bin:$PATH
    
    if ! command -v dtc >/dev/null 2>&1; then
        echo "缺少 dtc(device-tree-compiler),无法生成 quard_star_sbi.dtb" >&2
        exit 1
    fi
    
    if [ ! -d "$SHELL_FOLDER/output" ]; then  
    mkdir $SHELL_FOLDER/output
    fi  
    ```

  - 把`start.s`**汇编**得到`start.o`：

    ```sh
    # -x 指定输入为带预处理的汇编；-c 只编译，不链接
    cd  $SHELL_FOLDER/boot
    $CROSS_PREFIX-gcc -x assembler-with-cpp -c start.s -o $SHELL_FOLDER/output/lowlevelboot/start.o
    ```

  - 再通过**链接**把`start.o`链接生成`lowlevel_fw.elf`：

    ```sh
    # -nostartfiles 不使用默认启动文件；-Wl 把选项传给链接器
    $CROSS_PREFIX-gcc -nostartfiles -T ./boot.lds \
        -Wl,-Map="$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.map" \
        -Wl,--gc-sections "$SHELL_FOLDER/output/lowlevelboot/start.o" \
        -o "$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.elf"
    ```

  - 最后通过**`objcopy`**生成`.bin`文件：

    ``` shell
    $CROSS_PREFIX-objcopy -O binary -S "$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.elf" "$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.bin"
    ```

  - 生成反汇编`lowlevel_fw.lst`：

    ```sh
    $CROSS_PREFIX-objdump --source --demangle --disassemble --reloc --wide \
        "$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.elf" \
        > "$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.lst"
    ```

    这个文件用于看最终生成了哪些机器指令。

- 把`lowlevel_fw.bin `写入`fw.bin`：

  ``` shell
  # 创建 32 MiB 的 Flash 镜像
  mkdir -p "$SHELL_FOLDER/output/fw"
  dd of="$SHELL_FOLDER/output/fw/fw.bin" bs=1k count=32k if=/dev/zero
  
  # seek=0：从 Flash 镜像偏移 0 开始写
  dd of="$SHELL_FOLDER/output/fw/fw.bin" bs=1k conv=notrunc seek=0 \
      if="$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.bin"
  ```


在`run.sh`启动 QEMU 时把`fw.bin`作为 pFlash ：

``` shell
-drive if=pflash,bus=0,unit=0,format=raw,file="$SHELL_FOLDER/output/fw/fw.bin"
```

## 第三阶段：SBI 配置

第三阶段就是 OpenSBI 了，对于 OpenSBI 官方 firmware，**前一级启动阶段通常通过寄存器传入**：

```assembly
a0 = hartid
a1 = Device Tree Blob 地址
```

这是 OpenSBI 官方 firmware 明确定义的启动参数。然后跳转到`BootLOADER`处执行（也可以直接是内核，本项目中直接跳转到内核）；

> OpenSBI 初始化完成之后要干什么？(假设直接跳转到内核)	

假设现在：

```c
OpenSBI
M-mode

↓ 初始化完成

准备启动 Linux
Linux入口 = 0x80200000
```

OpenSBI 面临一个问题：我现在在 M-mode，但 Linux 应该在 S-mode 运行。不能简单`jr 0x80200000`，因为如果只是普c通 jump 无法改变 CPU 的特权级。所以 OpenSBI 要完成两个操作：

```c
1. PC → Linux入口地址

2. privilege：M-mode → S-mode
```

RISC-V 提供的**修改特权级的 CSR **：

```assembly
mepc		# M 模式发生异常时的 PC 值，执行 mret 后会跳过去
mstatus.MPP # mret 之后应该去哪个特权级
mret        # 异常反馈指令
```

`objects.mk` 选择 `FW_JUMP`，设置 OpenSBI 自身的 `FW_TEXT_START=0x80000000` 和默认 `FW_JUMP_ADDR=0`；本项目有效下一阶段入口由 Domain 配置覆盖为 `0x80200000`，参数为内核 DTB `0x82000000`。

### `fw_base.S`（处理 C 代码运行环境 / Trap处理框架）

> **核心职责：在进入 C 语言代码之前，建立 OpenSBI 的基本运行环境，包括固件重定位、多核同步、栈、Scratch Space 和 Trap 入口。**

`fw_base.S` 是 `fw_jump`、`fw_dynamic` 和 `fw_payload` 共享的汇编启动基础。

![openSBI入口函数](assets/openSBI入口函数.png)

整个启动过程体现了多核系统的基本设计原则：**Global Initialization（全局初始化）只执行一次，Per-hart Initialization（每核初始化）由各 Hart 独立执行。**读懂这个文件的前提是要理解 OpenSBI 的几个设计：

**Boot HART（引导核）**：多核系统上电后所有核同时跑 `_start`，但重定位、清 BSS、初始化 scratch 这些**"全局只做一次"的工作**，只能由**一个**核来做，这个核就叫 Boot Hart，其余核要等它做完。

**Cold boot VS Warm boot**：

- `_start` = 冷启动入口（第一次上电）
- `_start_warm` = 热启动入口（后续核、或核被唤醒时进入）

**Scratch space（每核私有数据区）**：每个 hart 有一块 `SBI_SCRATCH_SIZE` 大小的内存，保存它的**下一阶段参数**、**trap 出口**、**平台指针**等。固件运行和 trap 入口通过 `mscratch` 及 `tp` 交换机制定位它，不能认为低特权级运行时 `tp` 永远被 OpenSBI 占用。

**重定位（Relocation）**：`FW_PIC=n` 时必要的搬运以链接地址为目标；`FW_PIC=y` 时在装载地址处理受支持的动态重定位。并不是任何构建都可以随意加载到任意地址。

#### 辅助宏（搬运`a0-a4`，保存上一级传递的数据）

``` assembly
# 一次搬移3个/5个寄存器，用于保护a0-a4参数
.macro	MOV_3R __d0, __s0, __d1, __s1, __d2, __s2
	add	\__d0, \__s0, zero
	add	\__d1, \__s1, zero
	add	\__d2, \__s2, zero
.endm
```

上一级 Bootloader 通过寄存器向 OpenSBI 传递启动参数。

| 寄存器 | 启动参数                     |
| ------ | ---------------------------- |
| `a0`   | Hart ID                      |
| `a1`   | FDT / DTB 地址               |
| `a2`   | 额外启动信息，取决于固件类型 |

> 根据 RISC-V ABI：
>
> - `a0-a7`、`t0-t6`：Caller-saved，调用函数后不保证原值不变。
> - `s0-s11`：Callee-saved，被调用函数负责保持原值。
>


因此，OpenSBI **在调用函数（`call`指令）会破坏 `a0-a4`，需要通过 `MOV_3R`、`MOV_5R` 等宏将需要保留的启动参数暂存至 `s` 寄存器，调用结束后再恢复**。

#### 选取引导核

> Hart（Hardware Thread）是 RISC-V 中能够独立执行指令的硬件线程，拥有独立的寄存器状态。

重定位、BSS 清零等操作**涉及共享资源，因此只能由一个 Hart 完成**。OpenSBI 支持通过 `fw_boot_hart()` 指定优先参与启动的 Hart，并使用原子操作进行选举

。核心指令：

``` assembly
lla      a6, _relocate_lottery
li       a7, 1
amoadd.w a6, a7, (a6)
bnez     a6, _wait_relocate_copy_done
```

`amoadd.w` 是原子的读—修改—写操作（Atomic Read-Modify-Write）。

<img src="assets/选取引导核.png" alt="选取引导核" style="zoom: 67%;" />

只有第一个执行成功的 Hart 能读到旧值 0，从而成为 Boot Hart。其他 Hart 通过检查共享状态 `_boot_status` 等待初始化完成。

#### **固件重定位**

> OpenSBI 被上级 Loader 加载的真实地址和编译时指定的 VMA 可能不一致，而此时还属于启动阶段（没有Linux的程序 Loader），因此需要自行进行重定位检测

<img src="assets/固件重定位.png" alt="固件重定位" style="zoom: 80%;" />

| 对比         | 非 PIC（`FW_PIC=n`） | PIC（`FW_PIC=y`）        |
| ------------ | -------------------- | ------------------------ |
| 基本思想     | 将固件搬运至链接地址 | 在实际加载位置运行       |
| 是否搬运固件 | 地址不一致时需要     | 不需要                   |
| 地址处理     | 使固件位于预期地址   | 处理受支持的动态重定位项 |
| 其他 Hart    | 等待搬运完成后跳转   | 在原位置等待初始化完成   |

重定位过程中，必须避免其他 Hart 提前执行尚未复制完成的指令。关键同步标志：

- `BOOT_STATUS_RELOCATE_DONE`：固件复制阶段完成。
- `BOOT_STATUS_BOOT_HART_DONE`：汇编阶段全局初始化完成。

另外，需要理解两个不同的同步指令：

| 指令           | 作用                                                 |
| -------------- | ---------------------------------------------------- |
| `fence rw, rw` | 对相关内存读写操作建立顺序约束                       |
| `fence.i`      | 同步当前 Hart 的指令获取与此前对其可见的相关内存写入 |

固件代码搬运后，需要考虑指令获取与新写入代码之间的一致性。`fence.i` 本身并不会自动完成所有 Hart 的指令同步。

**本项目实际情况：**现有 `fw_jump.elf` 为 `ET_EXEC`，未发现动态重定位项，PIC 分支属于源码学习内容，而不是已经验证的实际运行路径。

#### Boot Hart 全局初始化

Boot Hart 负责为 OpenSBI 建立基本的运行环境。

| 初始化操作           | 目的                                    |
| -------------------- | --------------------------------------- |
| `_reset_regs`        | 清理相关寄存器状态，执行 `fence.i`      |
| BSS 清零             | 满足 C 语言静态存储期对象的零初始化要求 |
| 设置临时 `mtvec`     | 正式 Trap 环境建立前，提供最小异常入口  |
| 设置临时 `sp`        | 为后续 C 函数调用提供栈空间             |
| `fw_save_info()`     | 保存上一级启动信息                      |
| `fw_platform_init()` | 完成平台相关的早期准备                  |
| `_scratch_init`      | 为各 Hart 初始化私有运行数据            |
| FDT 重定位           | 必要时调整设备树存放位置                |

完成后，设置 `_boot_status`，通知其他 Hart 可以继续启动。

> **为什么在进入 C 语言之前必须初始化 BSS 和栈？**

因为 C 语言代码依赖于正确的运行环境。BSS 中的静态存储期对象需要具有正确初值，而栈用于函数调用、局部变量、寄存器保存等操作。在裸机环境下，没有操作系统自动为程序完成这些工作，因此必须由启动代码负责。

#### 分配 Scratch Space（每核私有数据区）

OpenSBI 需要在多核环境下维护每个 Hart 独立的运行状态，因此为每个 Hart 分配一块 Scratch Space。Scratch 中主要保存：

| 数据                  | 用途                              |
| --------------------- | --------------------------------- |
| `fw_start`、`fw_size` | OpenSBI 固件内存范围              |
| `next_addr`           | **下一阶段软件入口地址**          |
| `next_mode`           | **下一阶段特权级**                |
| `next_arg1`           | **下一阶段启动参数**，如 DTB 地址 |
| `warmboot_addr`       | Warm Boot 入口                    |
| `platform_addr`       | 平台信息                          |
| `trap_exit`           | Trap 退出入口                     |
| `tmp0`                | Trap 处理临时存储                 |

当前学习版本中，各 Hart 的栈和 Scratch 连续分配在固件末尾之后。

<img src="assets/scratch_space内存分布.png" alt="scratch_space内存分布" style="zoom:80%;" />

**每个 Hart 通过自己的 `mscratch` CSR 快速定位 Scratch Space**。需要区分：

- **Stack：**保存函数调用和临时执行上下文。
- **Scratch：**保存 OpenSBI 每个 Hart 相对持久的运行管理数据。

另外，硬件 Hart ID 不一定连续，因此需要通过 Hart ID 与 Hart Index 之间的映射定位对应的内存空间。

> **知识迁移：**Scratch Space 本质上体现了 Per-CPU Data（每核私有数据）的设计思想。Linux 内核中的 per-CPU 变量也采用类似思想，减少多核之间不必要的共享和竞争。

#### 移动 / 内嵌 FDT

OpenSBI 可以通过两种方式获得 FDT：

| 方式     | 实现                                           |
| -------- | ---------------------------------------------- |
| 外部传入 | 上一级 Bootloader 通过 `a1` 传递 DTB 地址      |
| 固件内嵌 | 编译时通过 `FW_FDT_PATH` 和 `.incbin` 嵌入 DTB |

如果上一启动阶段传了设备树地址（a1 ≠ 0），且**平台指定了新的 FDT 存放地址，就把设备树从源地址拷到目标地址**。

或者`fw_fdt_bin`：当定义了 `FW_FDT_PATH` 时，用 `.incbin` 把设备树的`.bin`直接嵌进固件。

``` assembly
#ifdef FW_FDT_PATH
	.section .rodata
	.align 4
	.globl fw_fdt_bin
fw_fdt_bin:
	.incbin FW_FDT_PATH
	
#ifdef FW_FDT_PADDING
	.fill FW_FDT_PADDING, 1, 0
#endif

#endif
```

本项目没有定义 `FW_JUMP_FDT_ADDR`，当前 `fw_next_arg1()` 返回原来的 `a1`，因此该阶段不会搬运 FDT。

#### `_start_warm`：每核运行环境初始化

全局初始化完成后，参与启动的各 Hart 进入 `_start_warm`，建立自己的运行环境。

<img src="assets/每核通用初始化.png" alt="每核通用初始化" style="zoom: 50%;" />

核心代码可以简化为：

``` assembly
csrw mscratch, tp       # 本核 Scratch 地址
mv   sp, tp             # 建立本核栈

lla  a4, _trap_handler
csrw mtvec, a4          # 安装 Trap 入口

csrr a0, mscratch       # 传入 Scratch 指针
call sbi_init
```

**`sbi_init()` 正常情况下不会返回。至此，OpenSBI 已经具备执行 C 语言代码的基本条件。**

#### Trap 处理框架

OpenSBI 作为运行在 M-mode 的固件，为运行在 S-mode 的 Linux、RTOS 等操作系统提供 SBI（Supervisor Binary Interface）服务。S-mode 无法直接执行某些需要 M-mode 特权的操作，因此通过 `ecall` 指令主动陷入 M-mode，请求 OpenSBI 代为完成。

``` c++
S-mode
    sbi_ecall()
        │
        │ ecall
════════╪══════════════════════
        ▼
M-mode
    _trap_handler
        │
        │ 保存上下文、切换栈
        ▼
    sbi_trap_handler()
        │
        ▼
    sbi_ecall_handler()
        │
        ▼
    SBI Extension Handler
        │
        │ 更新返回值、mepc += 4
        ▼
    _trap_exit
        │
        │ 恢复上下文、mret
════════╪══════════════════════
        ▼
S-mode
    继续执行
```

**核心寄存器变化**

| 寄存器        | 执行 ECALL 后                      | 返回 S-mode 时            |
| ------------- | ---------------------------------- | ------------------------- |
| `PC`          | `mtvec.BASE`                       | 原 ECALL 地址 + 4         |
| `mepc`        | ECALL 指令地址                     | 更新为下一条指令地址      |
| `mcause`      | 9                                  | 无需恢复                  |
| `mstatus.MPP` | S                                  | `mret` 根据其确定返回模式 |
| `sp`          | 硬件不修改，由汇编切换至 M-mode 栈 | 软件恢复原始栈            |
| `a0`          | 调用参数                           | SBI 错误码                |
| `a1`          | 调用参数                           | SBI 返回值                |

> **为什么需要切换栈？**

S-mode 的栈属于操作系统，OpenSBI 不应该依赖低特权级软件提供的栈，因此通过 `mscratch` 找到自己的每核私有数据区，并切换至 M-mode 栈。

> **为什么需要** `mepc += 4`**？**

ECALL 是一条32位指令。发生 ECALL 时，硬件将 ECALL 本身的地址保存到 `mepc`。如果处理完成后不修改返回地址，执行 `mret` 就会再次执行 ECALL，导致重复陷入。

> **为什么必须使用** `mret`**，而不是** `ret`**？**

`ret` 只能完成普通函数返回，而 `mret` 能够根据 `mepc` 和 `mstatus` 恢复控制流、目标特权级以及相关中断状态。

这里有一个前提：S-mode ECALL 未被委托至 S-mode，即 `medeleg[9] = 0`。另外，你当前提供的 `fw_base.S` 主要涉及 Trap 的汇编入口与出口，中间 SBI 服务分发部分依据 SBI 规范和 OpenSBI 公开源码补充，具体实现将在后续学习 `sbi_trap.c` 和 `sbi_ecall.c` 时展开。

**ECALL 负责进入 M-mode，OpenSBI 负责执行服务，MRET 负责返回 S-mode。**

### `sbi_init.c`：Runtime 全局初始化

源码位置：`lib/sbi/sbi_init.c`

``` c
void __noreturn sbi_init(struct sbi_scratch *scratch)
```

在前面的 `fw_base.S` 中，已经完成：

- 固件重定位及 BSS 初始化。
- 汇编阶段 Boot Hart 选举。
- 平台早期准备。
- 各 Hart 的 Scratch 分配。
- 各 Hart 的栈和 Trap 入口初始化。

随后，参与启动的各 Hart 进入 `_start_warm`：

```
csrr a0, CSR_MSCRATCH
call sbi_init
```

因此，`sbi_init()` 接收到的参数就是当前 Hart 的 `sbi_scratch` 指针。进入该函数之前，需要满足：

1. `mscratch` 指向当前 Hart 的 Scratch。
2. `sp` 已经初始化。
3. `mstatus` 中的全局中断使能关闭。
4. `mie` 中的中断使能关闭。

#### **整体初始化流程**

![sbi_init](assets/sbi_init.png)

这里最重要的区别是：

- Coldboot Hart：负责 OpenSBI Runtime 的全局初始化。
- Warmboot Hart：等待全局初始化完成，再完成自己的初始化。

注意，这里的 Coldboot/Warmboot 与 `fw_base.S` 中的重定位阶段选举不是同一个概念。

#### Coldboot Hart 选举

> 为什么需要第二次选举？

第一次在 `fw_base.S` 中选出 Boot Hart，是为了完成汇编启动阶段的全局初始化。但进入 `sbi_init()` 后，还需要选择一个 Hart 负责初始化 OpenSBI Runtime 的全局数据结构和子系统。因此，OpenSBI 使用第二次选举：

```c
static atomic_t coldboot_lottery = ATOMIC_INITIALIZER(0);

if (next_mode_supported &&
    atomic_xchg(&coldboot_lottery, 1) == 0)
    coldboot = TRUE;
```

这里使用 `atomic_xchg()` 完成原子交换：

- 读取变量原值。
- 将变量设置为 1。
- 返回原值。

只有第一个将原值读取为 0 的 Hart 能够成为 Coldboot Hart。

> **为什么需要检查** `next_mode_supported`**？**

OpenSBI 最终需要将当前 Hart 交给下一阶段软件，因此必须确保当前 Hart 支持目标特权级。

| `next_mode` | 检查条件                   |
| ----------- | -------------------------- |
| `PRV_M`     | 直接支持                   |
| `PRV_S`     | 检查 `misa_extension('S')` |
| `PRV_U`     | 检查 `misa_extension('U')` |
| 其他        | 进入异常挂起处理           |

例如，如果下一阶段是运行在 S-mode 的 Linux，那么当前 Hart 必须支持 S-mode。因此，Coldboot Lottery 只允许满足下一阶段特权级要求的 Hart 参与竞争。这里的 `next_mode_supported` 是当前 Hart 的能力检查结果，而不是整个系统所有 Hart 的统一能力判断。

> **两次选举的区别**

| 对比      | 第一次选举                 | 第二次选举                    |
| --------- | -------------------------- | ----------------------------- |
| 所在位置  | `fw_base.S`                | `sbi_init.c`                  |
| 选举对象  | Boot Hart                  | Coldboot Hart                 |
| 主要任务  | 固件重定位、汇编阶段初始化 | OpenSBI Runtime 全局初始化    |
| 选举依据  | 重定位启动协议             | 原子变量 + next_mode 支持检查 |
| 其他 Hart | 等待汇编阶段初始化完成     | 进入 Warmboot 流程            |

**面试重点：为什么 OpenSBI 需要两次 Hart 选举？**

因为两个阶段承担不同层次的初始化责任，不能将固件启动阶段与 Runtime 初始化阶段混为一谈。

#### `init_coldboot()`**：全局初始化**

Coldboot Hart 负责建立 OpenSBI Runtime 的全局运行环境。这一部分不需要记忆所有函数，但需要理解初始化顺序。

``` mermaid
flowchart TD
    A["init_coldboot()"] --> B["sbi_scratch_init()"]
    B --> C["sbi_domain_init()"]
    C --> D["分配 init_count_offset"]
    D --> E["初始化各个 OpenSBI 子系统"]
    E --> F["sbi_domain_finalize()"]
    F --> G["sbi_hart_pmp_configure()"]
    G --> H["sbi_platform_final_init()"]
    H --> I["wake_coldboot_harts()"]
```

##### **scratch 初始化**

首先执行：

```c
sbi_scratch_init(scratch);
sbi_domain_init(scratch, hartid);
```

两者分别负责：

| 函数                 | 职责                                   |
| -------------------- | -------------------------------------- |
| `sbi_scratch_init()` | 初始化 SBI Runtime 的 Scratch 管理机制 |
| `sbi_domain_init()`  | 建立 Domain 管理体系及初始 Domain      |

注意：这里不是重新分配 `fw_base.S` 中的每 Hart 基础 Scratch 内存，而是进入 SBI Runtime 后进一步初始化其管理机制。

##### **初始化 OpenSBI 子系统**

随后，Coldboot Hart 初始化各个核心子系统。

| 初始化函数                  | 主要职责                    |
| --------------------------- | --------------------------- |
| `sbi_hsm_init()`            | Hart 状态及启动管理         |
| `sbi_platform_early_init()` | 平台早期初始化              |
| `sbi_hart_init()`           | Hart、CSR 和 ISA 相关初始化 |
| `sbi_console_init()`        | 控制台初始化                |
| `sbi_pmu_init()`            | 性能监控单元初始化          |
| `sbi_irqchip_init()`        | 中断控制器初始化            |
| `sbi_ipi_init()`            | 核间中断初始化              |
| `sbi_tlb_init()`            | TLB 管理与同步初始化        |
| `sbi_timer_init()`          | 定时器初始化                |
| `sbi_ecall_init()`          | 注册 SBI ECALL 服务         |

这些函数中，很多带有 `cold_boot` 参数：

```c
sbi_hsm_init(scratch, hartid, TRUE);
sbi_hart_init(scratch, TRUE);
sbi_pmu_init(scratch, TRUE);
```

它们通过这个参数区分全局初始化和当前 Hart 的初始化。

这里需要注意：`cold_boot` 参数的具体行为由各个子系统自己定义，不应该机械地认为所有函数都是完全相同的 Global/Per-Hart 两阶段结构。**需要记住的设计思想：全局资源只初始化一次，每个 Hart 仍然需要建立自己的硬件运行环境。**

##### 唤醒其他 Hart

Coldboot Hart 完成初始化后，调用：

```
wake_coldboot_harts(scratch, hartid);
```

它负责发布 Coldboot 完成状态，并通过 IPI 唤醒正在等待的其他 Hart。这就引出了 Warmboot Hart 的同步机制。

#### `init_warmboot()`**：其他 Hart 的初始化**

Warmboot Hart 不负责重新初始化整个 OpenSBI Runtime，而是等待 Coldboot Hart 完成全局初始化，然后建立自己的运行环境。

##### **使用 WFI + IPI + Release/Acquire**

Warmboot Hart 首先执行：

```c
wait_for_coldboot();
```

它的核心逻辑可以概括为：

```c
// 允许接收相关核间中断
csr_set(CSR_MIE, MIP_MSIP | MIP_MEIP);

// 将当前 Hart 注册到等待集合
spin_lock(&coldboot_lock);
sbi_hartmask_set_hart(hartid, &coldboot_wait_hmask);
spin_unlock(&coldboot_lock);

// 等待全局初始化完成
while (!__smp_load_acquire(&coldboot_done)) {
    wfi();
    // 被唤醒后重新检查条件
}
```

Coldboot Hart 完成初始化后：

```c
__smp_store_release(&coldboot_done, 1);

// 发送 IPI 唤醒等待的 Hart
sbi_ipi_raw_send(hartid);
```

这里有三个重要机制：

| 机制            | 作用                                               |
| --------------- | -------------------------------------------------- |
| `WFI`           | 让当前 Hart 等待，避免持续忙等待                   |
| IPI             | 通知并唤醒其他 Hart                                |
| Release/Acquire | 保证初始化写操作与其他 Hart 后续读取之间的同步关系 |



``` mermaid
sequenceDiagram
    participant C as Coldboot Hart
    participant W1 as Warmboot Hart 1
    participant W2 as Warmboot Hart 2

    W1->>W1: 注册到等待集合
    W2->>W2: 注册到等待集合

    W1->>W1: WFI
    W2->>W2: WFI

    C->>C: 初始化 OpenSBI Runtime
    C->>C: Store-Release coldboot_done = 1
    C->>W1: 发送 IPI
    C->>W2: 发送 IPI

    W1->>W1: 从 WFI 唤醒
    W1->>W1: Load-Acquire coldboot_done
    W2->>W2: 从 WFI 唤醒
    W2->>W2: Load-Acquire coldboot_done

    W1->>W1: 执行每核初始化
    W2->>W2: 执行每核初始化
```

需要区分两个概念：

- IPI 解决的是唤醒问题。
- Release/Acquire 解决的是共享内存同步问题。

仅仅发送 IPI，并不能替代正确的内存同步。

##### **Warm Startup 与 Warm Resume**

Warmboot Hart 等待结束后，还需要根据 HSM（Hart State Management）状态判断当前属于哪种启动情况。

| 对比                     | Warm Startup                | Warm Resume                       |
| ------------------------ | --------------------------- | --------------------------------- |
| 含义                     | Hart 第一次正常加入 Runtime | 已经运行过的 Hart 从 Suspend 恢复 |
| 之前是否初始化过         | 否                          | 是                                |
| 初始化方式               | 执行每核初始化              | 恢复运行环境                      |
| 典型函数                 | `sbi_hart_init()`           | `sbi_hart_reinit()`               |
| 是否重新初始化全局子系统 | 否                          | 否                                |

Warm Resume 的关键过程：

```c
sbi_hsm_hart_resume_start(scratch);

sbi_hart_reinit(scratch);

sbi_hart_pmp_configure(scratch);

sbi_hsm_hart_resume_finish(scratch);
```

可以这样理解：

```c
Warm Startup：
第一次启动 Hart
    ↓
初始化当前 Hart 的运行环境

Warm Resume：
Hart 已经启动过
    ↓
Suspend
    ↓
恢复运行环境
```

这里需要记住的是：**多核启动与多核恢复是两条不同的生命周期路径。**

#### `sbi_hart_switch_mode()`**：交接下一阶段软件* **

这是 `sbi_init()` 的最终阶段。OpenSBI 完成自身初始化后，需要将当前 Hart 从 M-mode 交给下一阶段软件，例如 Linux（S-mode）。函数：

```c
sbi_hart_switch_mode(
    hartid,
    scratch->next_arg1,
    scratch->next_addr,
    scratch->next_mode,
    FALSE
);
```

其中：

| 参数        | 含义                              |
| ----------- | --------------------------------- |
| `hartid`    | 当前 Hart ID                      |
| `next_arg1` | 下一阶段启动参数，通常为 DTB 地址 |
| `next_addr` | 下一阶段入口地址                  |
| `next_mode` | 下一阶段运行特权级                |

这个函数不会正常返回。

##### **设置目标特权级（`mstatus.MPP`）**

```assembly
mstatus.MPP = next_mode;
```

`MPP` 决定执行 `mret` 时要进入的目标特权级。

##### **设置返回地址（`CSR_MEPC`）**

```assembly
csr_write(CSR_MEPC, next_addr);
```

执行 `mret` 后，PC 将跳转到 `next_addr`。

##### **初始化下一阶段的 S-mode CSR（`STVEC`、`SSCRATCH`、`SIE`、`SATP`）**

当下一阶段为 S-mode 时：

```assembly
csr_write(CSR_STVEC, next_addr);
csr_write(CSR_SSCRATCH, 0);
csr_write(CSR_SIE, 0);
csr_write(CSR_SATP, 0);
```

这些操作为下一阶段提供初始的 S-mode CSR 状态。其中：

- `STVEC`：设置交接时的初始 Trap 入口值，并非 Linux 最终的 Trap 处理入口。
- `SSCRATCH`：清零 S-mode Scratch。
- `SIE`：关闭 S-mode 中断使能。
- `SATP`：设置为 0，即 Bare 地址转换模式，暂不启用 S-mode 页表。

Linux 后续建立自己的页表和异常处理环境。

##### **准备启动参数（`a0`、`a1`寄存器）**

```assembly
a0 = hartid
a1 = next_arg1
```

对于典型 RISC-V Linux 启动，通常为：

- `a0`：Hart ID。
- `a1`：DTB 物理地址。

##### **执行** `mret`

```
mret
```

CPU 根据 `mepc` 和 `mstatus.MPP` 完成控制流和特权级切换。

## 第四阶段：U-Boot 配置

通用链路可由 U-Boot 加载内核、准备参数并跳转。本项目当前跳过此阶段，直接进入 TimerOS。

## 第五阶段：OS启动

TimerOS 的 `os/src/entry.S` 保留 `a0/a1`，建立启动栈后调用 `os_main(reg_t hart, reg_t dtb)`。内核先解析板级资源，再建立页表、trap 和设备，挂载 easy-fs 并加载 initproc。

# 自定义开发板

## `Kconfig`配置

### 基本语法

本章对应 `quard-star/qemu-11.1.1/`；`VERSION` 为 11.1.1。以下板级函数以当前源码为依据，结构体字段摘要和 API 列表明确作为节选或示意。

最基本单元，定义一个配置符号（节选 `hw/riscv/Kconfig` 中的完整 `QUARD_STAR` 条目）：

```Kconfig
config QUARD_STAR
    bool
    default y
    depends on RISCV64
    select RISCV_NUMA
    select SERIAL_MM
    select PFLASH_CFI01
    select RISCV_ACLINT
    select RISCV_APLIC
    select SIFIVE_PLIC
    select GOLDFISH_RTC
```

- 本项目 QEMU 的 Kconfig 使用 `bool`。Linux Kconfig 还支持 `tristate`、`string`、`int`、`hex`，不要把它们全部套用到 QEMU 的简化解析器。
- `depends on`：依赖表达式不成立时，当前符号被约束为关闭。
- `select`：当前符号开启时，强制开启另一个符号；QEMU 对依赖冲突的处理比 Linux 更严格。
- `default`：指定默认值，也可附带条件。QEMU 还使用 `imply` 表达可被关闭的弱依赖。

`QUARD_STAR` 选择了若干设备模型，但是否创建具体设备，还要看 `quard_star_machine_init()` 的调用。比如选中了 APLIC 的代码，并不等于该板运行时已经实例化 APLIC。详见本地 `docs/devel/kconfig.rst` 和 `scripts/minikconf.py`。

### 配置宏

> Meson 调用 `scripts/minikconf.py` 解析 Kconfig，生成目标对应的设备配置文件，再读取其中的配置项生成 C 头文件。本项目构建目录中可以看到 `riscv64-softmmu-config-devices.mak` 和 `riscv64-softmmu-config-devices.h`，其中分别包含 `CONFIG_QUARD_STAR=y` 和 `#define CONFIG_QUARD_STAR 1`。

**Kconfig 本身不需要 “编译”**，它是一套「配置描述语言」，由专门的解析工具读取、处理依赖关系、最终生成配置产物。整个过程叫**配置解析**，不是编译。

本项目配置生成流程会输出两类产物：**纯文本配置文件**（给构建系统读）和 **C 语言头文件**（给源代码读）。

> Kconfig 就是告诉 QEMU：编译时，开启 QUARD_STAR 这块开发板，需要满足什么条件、自动带上哪些外设。

## Meson构建

Meson 读取构建描述，通常生成 Ninja 构建规则；Ninja 再执行编译与链接。配置阶段 Meson 也会运行编译器完成能力检测，因此不能说 Meson 从不调用编译器。本项目入口仍是 `configure`，后续交给 Meson/Ninja。

### 两个核心文件

| 文件名              | 作用                                           | 类比 Kconfig             |
| ------------------- | ---------------------------------------------- | ------------------------ |
| `meson.build`       | 构建描述文件，每个目录一个，顶层文件为项目入口 | 各级 Kconfig 文件        |
| `meson_options.txt` | 自定义构建选项，定义开关、参数及默认值         | Kconfig 的 config 配置项 |


```meson
# 顶层 meson.build
project('hello_demo', 'c')
executable('hello', 'hello.c')
```

- `project()`：每个项目的入口，声明项目名和使用的编程语言；
- `executable()`：定义一个可执行文件目标，指定源文件。

- **目标定义**：`executable()`（可执行文件）、`shared_library()`（动态库）、`static_library()`（静态库）；
- **依赖检测**：`dependency('glib-2.0')` 通过 pkg-config、CMake 等受支持的方法查找依赖，并不等于自动安装系统软件包；
- **条件分支**：`if` / `elif` / `else`，根据平台、配置选项切换构建逻辑；
- **子目录包含**：`subdir('src')` 加载子目录的 `meson.build`；
- **读取选项**：`get_option('enable_gui')` 获取用户配置的自定义选项。

### 添加编译

``` meson
riscv_ss = ss.source_set()
riscv_ss.add(files('aia.c'))
riscv_ss.add(files('boot.c'))
riscv_ss.add(files('fdt-common.c'))
riscv_ss.add(when: 'CONFIG_RISCV_NUMA', if_true: files('numa.c'))
riscv_ss.add(files('riscv_hart.c'))
riscv_ss.add(when: 'CONFIG_OPENTITAN', if_true: files('opentitan.c'))
riscv_ss.add(when: 'CONFIG_RISCV_VIRT', if_true: files('virt.c'))
riscv_ss.add(when: 'CONFIG_SHAKTI_C', if_true: files('shakti_c.c'))
riscv_ss.add(when: 'CONFIG_SIFIVE_E', if_true: files('sifive_e.c'))
riscv_ss.add(when: 'CONFIG_SIFIVE_U', if_true: files('sifive_u.c'))
riscv_ss.add(when: 'CONFIG_SPIKE', if_true: files('spike.c'))
riscv_ss.add(when: 'CONFIG_MICROCHIP_PFSOC', if_true: files('microchip_pfsoc.c'))
riscv_ss.add(when: 'CONFIG_TENSTORRENT', if_true: files('tt_atlantis.c'))
riscv_ss.add(when: 'CONFIG_ACPI', if_true: files('virt-acpi-build.c'))
riscv_ss.add(when: 'CONFIG_RISCV_IOMMU', if_true: files(
	'riscv-iommu.c', 'riscv-iommu-pci.c', 'riscv-iommu-sys.c', 'riscv-iommu-hpm.c'))
riscv_ss.add(when: 'CONFIG_MICROBLAZE_V', if_true: files('microblaze-v-generic.c'))
riscv_ss.add(when: 'CONFIG_XIANGSHAN_KUNMINGHU', if_true: files('xiangshan_kmh.c'))
riscv_ss.add(when: 'CONFIG_RISCV_MIPS_CPS', if_true: files('cps.c'))
riscv_ss.add(when: 'CONFIG_MIPS_BOSTON_AIA', if_true: files('boston-aia.c'))
riscv_ss.add(when: 'CONFIG_K230', if_true: files('k230.c'))

riscv_ss.add(when: 'CONFIG_QUARD_STAR', if_true: files('quard_star.c'))

hw_arch += {'riscv': riscv_ss}
```




![板载资源](quard-star/板载资源.png)

`quard_star.h`中的`QuardStarState`保存 CPU hart 数组、Flash 和 PLIC 设备；其结构体定义见下文。

## 自定义文件

### `quard_star.h`

#### 枚举定义外设索引和中断号

通过`enum`来对内存分配表数组的索引进行枚举，方便访问：

``` c
enum {
    QUARD_STAR_MROM,
    QUARD_STAR_SRAM,
    QUARD_STAR_CLINT,
    QUARD_STAR_PLIC,
    QUARD_STAR_UART0,
    QUARD_STAR_UART1,
    QUARD_STAR_UART2,
    QUARD_STAR_RTC,
    QUARD_STAR_VIRTIO0,
    QUARD_STAR_FLASH,
    QUARD_STAR_DRAM,
};
```

#### 设备硬件结构体(`MachineState`)

**QOM 继承机制**：第一个成员 `MachineState parent` 表示 `QuardStarState` **继承** 自 `MachineState`。这是 QEMU 对象模型（QOM）的核心 —— 通过 C 结构体嵌套实现面向对象继承。

`RISCVHartArrayState` 是 QEMU 内置的 RISC-V CPU 核数组设备，管理一组 hart（硬件线程）。

`PFlashCFI01` 是 CFI01 标准的并行 Flash 设备模型。

``` c
#define QUARD_STAR_SOCKETS_MAX 8

struct QuardStarState {
    /*< private >*/
    MachineState parent;  // 一种仿继承的手法

    /*< public >*/
    RISCVHartArrayState soc[QUARD_STAR_SOCKETS_MAX];	// CPU 核数组（最多8个socket）
    PFlashCFI01 *flash;									// Flash 设备指针
    DeviceState *plic[QUARD_STAR_SOCKETS_MAX];			// 每个socket一个PLIC
};
```

#### 开发板的类描述(`MachineClass`)

`MachineClass` 是 QEMU 中所有开发板的**类描述**，最后通过这个类来注册一个开发板。其关键字段包括：

``` c
// include/hw/core/boards.h 字段节选；省略其他成员，非完整定义
struct MachineClass {
    const char *desc;              // 开发板描述文字
    
    void (*init)(MachineState *);  // ★ 核心回调：硬件初始化函数
    
    int max_cpus;                  // 最大 CPU 数
    
    const char *default_cpu_type;  // 默认 CPU 类型
    
    // ... NUMA 相关回调 ...
    const CPUArchIdList *(*possible_cpu_arch_ids)(MachineState *);
    CpuInstanceProperties (*cpu_index_to_instance_props)(MachineState *, unsigned);
    int64_t (*get_default_cpu_node_id)(const MachineState *, int);
    bool numa_mem_supported;       // 是否支持 NUMA 内存
};
```

### `quard_star.c`

#### 内存映射表

> **S(static)RAM** 在供电期间不需要时常刷新（CPU中的cache，内存）。
>
> **D(dynamic)RAM** 在供电期间需要时常刷新（内存）。
>
> 真实 Mask ROM 在制造时固定内容；QEMU 这里用 ROM MemoryRegion 加入复位代码，是软件模拟。

**`MemMapEntry`** 是 QEMU 定义的结构体：

```c
typedef struct MemMapEntry {
    hwaddr base;   // 物理基地址
    hwaddr size;   // 映射大小
} MemMapEntry;
```

这个表相当于**开发板的地址空间规划蓝图**，后续创建每个外设时都从此表取地址。因此完整的内存分配表为：

``` c
static const MemMapEntry quard_star_memmap[] = {  // 使用了enum，因此不需要指定数组大小
    [QUARD_STAR_MROM]  = {        0x0,        0x8000 },   
    [QUARD_STAR_SRAM]  = {     0x8000,        0x8000 },
    [QUARD_STAR_CLINT] = { 0x02000000,       0x10000 },
    [QUARD_STAR_PLIC]  = { 0x0c000000,      0x210000 },
    [QUARD_STAR_UART0] = { 0x10000000,        0x1000 },
    [QUARD_STAR_UART1] = { 0x10001000,        0x1000 },
    [QUARD_STAR_UART2] = { 0x10002000,        0x1000 },
    [QUARD_STAR_RTC]   = { 0x10003000,        0x1000 },
    [QUARD_STAR_VIRTIO0] = { 0x10100000,      0x1000 },
    [QUARD_STAR_FLASH] = { 0x20000000,     0x2000000 },   
    [QUARD_STAR_DRAM]  = { 0x80000000,    0x40000000 },   
};
```

DRAM 在此实现中固定分配 `0x40000000` 字节（1 GiB），没有使用 `machine->ram_size`。因此不能仅修改 `-m` 就认定板卡 DRAM 及设备树会同步改变。该板也没有自动生成本项目的两份 DTS/DTB。

#### 注册板卡
##### 创建注册信息

```c
/* qom/object.h 定义 TypeInfo；这里直接节选板卡的完整注册定义。 */
static const TypeInfo quard_star_machine_typeinfo = {
    .name       = MACHINE_TYPE_NAME("quard-star"),
    .parent     = TYPE_MACHINE,
    .class_init = quard_star_machine_class_init,
    .instance_init = quard_star_machine_instance_init,
    .instance_size = sizeof(QuardStarState),
    .interfaces = (const InterfaceInfo[]) {
         { TYPE_HOTPLUG_HANDLER },
         { TYPE_TARGET_RISCV64_MACHINE },
         { }
    },
};

static void quard_star_machine_init_register_types(void)
{
    type_register_static(&quard_star_machine_typeinfo);
}

type_init(quard_star_machine_init_register_types)
```

##### 创建`MachineClass`

```c
static void quard_star_machine_class_init(ObjectClass *oc, const void *data)
{
    MachineClass *mc = MACHINE_CLASS(oc);

    mc->desc = "RISC-V Quard Star board";
    mc->init = quard_star_machine_init;
    mc->max_cpus = QUARD_STAR_CPUS_MAX;
    mc->default_cpu_type = TYPE_RISCV_CPU_BASE;
    mc->pci_allow_0_address = true;
    mc->possible_cpu_arch_ids = riscv_numa_possible_cpu_arch_ids;
    mc->cpu_index_to_instance_props = riscv_numa_cpu_index_to_props;
    mc->get_default_cpu_node_id = riscv_numa_get_default_cpu_node_id;
    mc->numa_mem_supported = true;
}

static void quard_star_machine_init(MachineState *machine)
{
    //创建CPU
    quard_star_cpu_create(machine);
   // 创建主存
    quard_star_memory_create(machine);
    //创建flash
    quard_star_flash_create(machine);
    //创建PLIC
    quard_star_plic_create(machine);
    //创建RISCV_ACLINT
    quard_star_aclint_create(machine);
    // 创建串口设备
    quard_star_serial_create(machine);
    // 创建 RTC
    quard_star_rtc_create(machine);
    // 创建 virtio-mmio
    quard_star_virtio_mmio_create(machine);
}
```

#### 创建CPU

核心API：

``` c
// API 用途示意，省略具体实参；完整调用见下方函数
// QOM API，在 parent 下创建一个名为 name 的子对象，类型为 type，状态存储在 ptr 中
object_initialize_child(parent, name, ptr, type);

// 设置 QOM 对象的属性（类似面向对象的 setter）
object_property_set_str/int()
    
// 实例化（realize）设备。QOM 分两步：先 initialize（初始化对象及其属性），再 realize（实现设备功能）；这里 soc 存储已嵌入 QuardStarState
sysbus_realize()
    
// 预定义的 RISC-V CPU 数组类型，管理一组 CPU hart
TYPE_RISCV_HART_ARRAY
```



```c
static void quard_star_cpu_create(MachineState *machine)
{
    int i, base_hartid, hart_count;
    char *soc_name;
    QuardStarState *s = RISCV_VIRT_MACHINE(machine);

    if (QUARD_STAR_SOCKETS_MAX < riscv_socket_count(machine)) {
        error_report("number of sockets/nodes should be less than %d",
            QUARD_STAR_SOCKETS_MAX);
        exit(1);
    }

    for (i = 0; i < riscv_socket_count(machine); i++) {
        if (!riscv_socket_check_hartids(machine, i)) {
            error_report("discontinuous hartids in socket%d", i);
            exit(1);
        }

        base_hartid = riscv_socket_first_hartid(machine, i);
        if (base_hartid < 0) {
            error_report("can't find hartid base for socket%d", i);
            exit(1);
        }

        hart_count = riscv_socket_hart_count(machine, i);
        if (hart_count < 0) {
            error_report("can't find hart count for socket%d", i);
            exit(1);
        }

        soc_name = g_strdup_printf("soc%d", i);
        object_initialize_child(OBJECT(machine), soc_name, &s->soc[i],
                                TYPE_RISCV_HART_ARRAY);
        g_free(soc_name);
        object_property_set_str(OBJECT(&s->soc[i]), "cpu-type",
                                machine->cpu_type, &error_abort);
        object_property_set_int(OBJECT(&s->soc[i]), "hartid-base",
                                base_hartid, &error_abort);
        object_property_set_int(OBJECT(&s->soc[i]), "num-harts",
                                hart_count, &error_abort);
        sysbus_realize(SYS_BUS_DEVICE(&s->soc[i]), &error_abort);
    }
}
```

#### 创建内存 / 指定复位向量

##### `riscv_setup_rom_reset_vec()`：在 ROM 中生成复位向量

``` c
#define CODE_WORDS 6
#define DATA_WORDS 4

void riscv_setup_rom_reset_vec(
    MachineState *machine,		// QEMU 虚拟机状态
    RISCVHartArrayState *harts,	// RISC-V CPU 集合，包含各个 Hart 的配置
    hwaddr start_addr,			// Reset Vector 执行后首先跳转的地址，通常是 OpenSBI 入口
    hwaddr rom_base,			// ROM 的物理起始地址
    hwaddr rom_size,			// ROM 的大小
    uint64_t kernel_entry,		// 下一阶段程序的入口地址，通常是 Linux Kernel 入口
    uint64_t fdt_load_addr		// FDT（Flattened Device Tree）设备树在内存中的地址
)
```

##### `quard_star_memory_create()`：分配板级内存

依据前文定义的内存映射表创建内存。

```c
static void quard_star_memory_create(MachineState *machine)
{
    QuardStarState *s = RISCV_VIRT_MACHINE(machine);
    MemoryRegion *system_memory = get_system_memory();
    //分配三片存储空间 dram sram mrom
    MemoryRegion *dram_mem = g_new(MemoryRegion, 1);  //DRAM
    MemoryRegion *sram_mem = g_new(MemoryRegion, 1);  //SRAM
    MemoryRegion *mask_rom = g_new(MemoryRegion, 1);  //MROM  


    memory_region_init_ram(dram_mem, NULL, "riscv_quard_star_board.dram",
                           quard_star_memmap[QUARD_STAR_DRAM].size, &error_fatal);
    memory_region_add_subregion(system_memory, 
                                quard_star_memmap[QUARD_STAR_DRAM].base, dram_mem);

    memory_region_init_ram(sram_mem, NULL, "riscv_quard_star_board.sram",
                           quard_star_memmap[QUARD_STAR_SRAM].size, &error_fatal);
    memory_region_add_subregion(system_memory, 
                                quard_star_memmap[QUARD_STAR_SRAM].base, sram_mem);

    memory_region_init_rom(mask_rom, NULL, "riscv_quard_star_board.mrom",
                           quard_star_memmap[QUARD_STAR_MROM].size, &error_fatal);
    memory_region_add_subregion(system_memory, 
                                quard_star_memmap[QUARD_STAR_MROM].base, mask_rom);
    
    /* 从0号cpu开始加载复位程序，随后跳转到 flash 位置开始执行*/
    riscv_setup_rom_reset_vec(machine, &s->soc[0], 
                              quard_star_memmap[QUARD_STAR_FLASH].base,
                              quard_star_memmap[QUARD_STAR_MROM].base,
                              quard_star_memmap[QUARD_STAR_MROM].size,
                              0x0,
                              0x0);
}
```

#### 创建 Flash

```c
static void quard_star_flash_create(MachineState *machine)
{
    #define QUARD_STAR_FLASH_SECTOR_SIZE (256 * KiB)  //0x40000
    QuardStarState *s = RISCV_VIRT_MACHINE(machine);
    MemoryRegion *system_memory = get_system_memory();
    DeviceState *dev = qdev_new(TYPE_PFLASH_CFI01);

    qdev_prop_set_uint64(dev, "sector-length", QUARD_STAR_FLASH_SECTOR_SIZE);
    qdev_prop_set_uint8(dev, "width", 4);
    qdev_prop_set_uint8(dev, "device-width", 2);
    qdev_prop_set_bit(dev, "big-endian", false);
    qdev_prop_set_uint16(dev, "id0", 0x89);
    qdev_prop_set_uint16(dev, "id1", 0x18);
    qdev_prop_set_uint16(dev, "id2", 0x00);
    qdev_prop_set_uint16(dev, "id3", 0x00);
    qdev_prop_set_string(dev, "name","quard-star.flash0");

    object_property_add_child(OBJECT(s), "quard-star.flash0", OBJECT(dev));
    object_property_add_alias(OBJECT(s), "pflash0",
                              OBJECT(dev), "drive");

    s->flash = PFLASH_CFI01(dev);
    pflash_cfi01_legacy_drive(s->flash,drive_get(IF_PFLASH, 0, 0));

    hwaddr flashsize = quard_star_memmap[QUARD_STAR_FLASH].size;
    hwaddr flashbase = quard_star_memmap[QUARD_STAR_FLASH].base;

    assert(QEMU_IS_ALIGNED(flashsize, QUARD_STAR_FLASH_SECTOR_SIZE));
    assert(flashsize / QUARD_STAR_FLASH_SECTOR_SIZE <= UINT32_MAX);
    qdev_prop_set_uint32(dev, "num-blocks", flashsize / QUARD_STAR_FLASH_SECTOR_SIZE);
    sysbus_realize_and_unref(SYS_BUS_DEVICE(dev), &error_fatal);

    memory_region_add_subregion(system_memory, flashbase,
                                sysbus_mmio_get_region(SYS_BUS_DEVICE(dev),
                                                       0));
}
```

#### 创建 ACLINT

Advanced Core Local Interruptor,是RISC-V架构中的一种高级**本地**中断控制器。主要功能为提供**多处理器(HART)之间的中断**与**定时器中断/软件中断**功能。

- IPI功能允许一个HART向另一个HART发送中断信号。

- 每个HART都有一个时间比较寄存器（MTIMECMP），与全局的固定频率计数器（MTIME）进行比较，以生成定时器中断。

---

```c
static void quard_star_aclint_create(MachineState *machine)
{
    int i , hart_count,base_hartid;
    int socket_count = riscv_socket_count(machine);
    // 每个 socket 创建一组 ACLINT，覆盖其 hart
    for ( i = 0; i < socket_count; i++) {

        base_hartid = riscv_socket_first_hartid(machine, i);
        hart_count = riscv_socket_hart_count(machine, i);

        riscv_aclint_swi_create(
        quard_star_memmap[QUARD_STAR_CLINT].base + i *quard_star_memmap[QUARD_STAR_CLINT].size,
        base_hartid, hart_count, false);
        riscv_aclint_mtimer_create(quard_star_memmap[QUARD_STAR_CLINT].base +
             + i *quard_star_memmap[QUARD_STAR_CLINT].size+ RISCV_ACLINT_SWI_SIZE,
            RISCV_ACLINT_DEFAULT_MTIMER_SIZE, base_hartid, hart_count,
            RISCV_ACLINT_DEFAULT_MTIMECMP, RISCV_ACLINT_DEFAULT_MTIME,
            RISCV_ACLINT_DEFAULT_TIMEBASE_FREQ, true);
    }
}
```


板级 MMIO/IRQ 的实际值及内核消费方式见“I/O 设备管理”。其中 PLIC 的 context 是某个 hart/特权级的中断目标，不保存 CPU 通用寄存器；寄存器保存由 trap 汇编完成。


> **本章校对记录（本轮）**：已核对 Kconfig/Meson、QOM 注册与复位指令布局，修正固定 RAM 和 PLIC context 含义。依据：`qemu-11.1.1/hw/riscv/quard_star.c、hw/riscv/boot.c、include/hw/riscv/quard_star.h`。验证：源码对照；复位到 Flash 的链路由独立 UART 固件启动验证。

# 制作测试固件验证 UART 打印

本章使用现存的独立测试 `quard-star/test/uart/` 验证 UART0。它直接从 Flash 执行，不经过 OpenSBI/TimerOS；正式 `boot/start.s` 现在是固件搬运 Loader。

## 测试固件



<img src="quard-star/测试固件内存布局.png" alt="测试固件内存布局" style="zoom:50%;" />

`test/uart/start.S` 设置 hart0 的栈顶为 `0x80100000`，调用 `uart_main()`；其他 hart 在 WFI 循环等待。下方为该入口完整源码：

```asm
/*
 * quard-star UART 测试固件的复位入口
 *
 * CPU 复位后从 MROM(0x0) 的复位向量跳转到 Flash 基址 0x20000000 执行本代码
 * （见 quard_star.c 的 riscv_setup_rom_reset_vec）。此时处于 M 模式，
 * 可直接 MMIO 访问 0x10000000 的 UART，无需任何 PMP/PMA 配置。
 */
    .section .text.init
    .globl _start
    .type  _start, @function
_start:
    /* 多核时只让 hart0 打印，其余核原地停机，避免输出交错 */
    csrr    a0, mhartid
    bnez    a0, .Lpark

    /* 在 DRAM(0x80000000) 里给 C 代码准备一段栈：栈顶 = 0x80100000 */
    li      sp, 0x80100000

    /* 进入 C 主逻辑（不返回） */
    call    uart_main

.Lpark:
    wfi
    j       .Lpark
    .size   _start, . - _start
```

`test/uart/uart_test.c` 直接访问 16550 兼容的字节寄存器，发送前轮询 LSR.THRE（bit 5），再写 THR。以下为函数节选，宏定义见源码：

```c
static void uart_putchar(char c)
{
    while ((UART_LSR & LSR_THRE) == 0) {
        /* busy wait */
    }
    UART_THR = (uint8_t)c;
}
```

`uart_puts()` 将 LF 补成 CR/LF；这项转换属于本测试，不代表后面的公共字符设备写接口也转换换行。

## 链接脚本

`test/uart/uart.lds` 把入口、其余 `.text*` 和 `.rodata*` 链接到 Flash；`ENTRY(_start)` 设置 ELF 入口，`KEEP(*(.text.init))` 确保入口位于镜像最前面：

```ld
OUTPUT_ARCH( "riscv" )

ENTRY( _start )

MEMORY
{
    /* 与 boot/boot.lds 一致：固件在 Flash 基址 0x20000000 就地执行(XIP) */
    flash (rxai!w) : ORIGIN = 0x20000000, LENGTH = 512k
}

SECTIONS
{
    .text : {
        KEEP(*(.text.init))   /* 复位入口 _start 必须排在最前 */
        *(.text*)
    } >flash

    .rodata : { *(.rodata*) } >flash
}
```

## 编写`build.sh`

实际测试由 `test/uart/Makefile` 构建，不需要改正式 `build.sh`。其流程是 C/汇编 → ELF → objcopy 原始二进制 → 32 MiB 零填充 pFlash 镜像，再在偏移 0 写入二进制。下面是使用方法，不是新的项目构建脚本：

```sh
export PATH="$PWD/toolchain/bin:$PATH"  # 从外层工作区根目录执行
make -C quard-star/test/uart
```

显式 ISA/ABI 为 `rv64imac_zicsr/lp64`，并使用 `medany`。`-nostdlib` 和 `-ffreestanding` 分别控制链接默认库与编译环境假设，不能混为同一开关。

## 编写`run.sh`

测试运行命令：

```sh
make -C quard-star/test/uart run
```

对应 Makefile 的 `run` 配方如下（节选；QEMU 与 FLASH_IMG 已在文件中定义）：

```sh
$(QEMU) -M quard-star -smp 1 -m 1G -bios none \
		-drive if=pflash,bus=0,unit=0,format=raw,file=$(FLASH_IMG) \
		-display none -serial mon:stdio -serial null -serial null
```

`-bios none` 禁止默认 BIOS，pFlash 设备的板级映射仍为 `0x20000000`。预期输出含 `[uart-test] hello`、连续数字和 `done.`；这只是验收特征，是否通过须以本次运行日志为准。


> **本章校对记录（本轮）**：测试示例统一到现存 test/uart，区分正式 Loader 和独立裸机测试。依据：`test/uart/start.S、uart_test.c、uart.lds、Makefile`。验证：临时输出目录真实构建，QEMU 打印连续0..9并到达 [uart-test] done.。

# 移植 OpenSBI


本章以仓库内 `quard-star/opensbi-1.2/` 为版本依据；Linux 用作 SBI 调用概念示例，本项目实际的 S 模式客户是 TimerOS。汇编中的 `/.../` 表示省略，示意流程不能直接作为可编译源码。

## SBI

> **SBI 是一套接口规范（Specification），OpenSBI 是这套接口规范的开源实现（Implementation）。**

OpenSBI ：它是 RISC-V **Supervisor Binary Interface（SBI）规范的开源参考实现**。

主要运行于 **M-mode**，为运行于 S-mode/HS-mode 的 bootloader、hypervisor 或 **OS 提供服务**。这些接口服务由`SBI`规范定义。如运行在S模式的操作系统通过`SBI`来调试`M`模式的硬件资源。是**M模式与S模式之间的桥梁**。

OpenSBI 为 OS 提供更底层的系统接口（不同的 SBI 函数）其**通过`ecall`指令进行调用。**

> `ecall` 是 **RISC-V 指令（instruction）**，不是“调用 SBI 的专用命令”。`ecall` 的含义是“向当前执行环境的上层环境发起调用”，当 Linux 在 S-mode 下执行它时，会产生一次 **Environment Call from S-mode** 的 Exception，随后进入更高特权级处理；也就是 M-mode 下的 OpenSBI。

![opensbi的作用](quard-star/opensbi的作用.png)

---

SBI 可出现在普通监管者环境，也可由 hypervisor 为虚拟机提供。图中虚拟化场景用于解释分层，不表示本项目启用了 H 扩展或运行虚拟机。

![SBI架构](quard-star/SBI架构.png)

`Guest Applications`是运行在虚拟化U模式下的应用程序；`Guest Kernel`是操作系统的一部分：提供基本的系统服务、处理系统调用等，例如进程管理、内存管理、设备驱动。

### Linux 不直接管所有硬件

在 RISC-V 中：**S-mode 并不是最高权限。**一些事情属于 M-mode 管理。比如举几个典型例子：

```
设置某些 machine-level timer
跨 hart 发送 IPI
启动 / 停止其他 hart
系统 reset / shutdown
访问某些 M-mode CSR
管理某些底层机器资源
```

S-mode Linux **不能随便访问所有 M-mode CSR**，因为权限不够。对于 Linux 这种 rich OS 来说把 M-mode firmware 和 S-mode OS 分开有明显好处。第一是**权限隔离**：

```
M-mode
  ↓
管理机器最底层资源

S-mode
  ↓
运行 OS

U-mode
  ↓
运行用户程序
```

形成清晰的 privilege hierarchy。

第二是**硬件抽象**：

```
Linux
  ↓
统一 SBI
  ↓
不同机器实现
```

第三是**OS 可移植性**。Linux 不需要知道每个平台 machine-level 的所有实现细节。这也正是 SBI 这种接口存在的意义。这也产生了一个问题：

```
Linux
   ↓
想：帮我启动 CPU 1
   ↓
但我运行在 S-mode
   ↓
没权限
```

怎么办？找 M-mode 帮忙。于是：

```
Linux(S-mode)
      |
      | “请帮我启动 hart 1”
      |
      ↓
   OpenSBI
   (M-mode)
      |
      ↓
操作底层硬件
```

这就是 **SBI** 存在的重要原因。SBI 全称：

> **Supervisor Binary Interface**

可以翻译成：监管者级二进制接口，你可以把它理解成：**S-mode 软件向更高权限环境请求服务的一套标准协议。**比如 Linux 想设置 timer，**不应该要求 Linux 针对每一家 RISC-V SoC 都自己写**：

```c
if (sifive)
    ...
else if (thead)
    ...
else if (starfive)
    ...
else if (...)
```

更好的方式是统一规定：

```
SBI：设置 timer
SBI：发送 IPI
SBI：启动 hart
SBI：停止 hart
SBI：reset system
...
```

Linux 只需要知道：“我要调用 SBI。”至于下面是什么芯片，可以由 M-mode firmware 处理。没有 SBI 时：

```
Linux
 │
 ├── 知道 SoC A 的 timer
 ├── 知道 SoC B 的 timer
 ├── 知道 SoC A 的 IPI
 ├── 知道 SoC B 的 IPI
 └── 各种 machine-specific 细节
```

很混乱。有 SBI 以后：

```
                   ┌── SoC A
Linux ── SBI ── firmware
                   ├── SoC B
                   └── SoC C
```

Linux 只面对：SBI 标准接口，下面的平台差异由 firmware/OpenSBI 消化。

### OS 如何调用 SBI 服务

> SBI 调用，本质上是 Linux 把“我要什么服务、参数是什么”放进寄存器，然后执行 `ecall`，CPU 陷入 M-mode，由 OpenSBI 根据这些寄存器完成服务，最后再返回 Linux。

完整路径：

``` c
                                        Linux
                                        S-mode
                                          │
                                          │ // 设置 a0~a7
                                          │
                                          │ // ecall
                                          ▼
                                        CPU 产生异常
                                          │
                                          │ // mcause / mepc / mstatus
                                          ▼
                                        OpenSBI trap handler
                                        M-mode
                                          │
                                          │ // 根据 a7 / a6 找 SBI 服务
                                          │ // 根据 a0~a5 取得参数
                                          │ // 执行服务
                                          ▼
                                  // 返回值放 a0/a1
                                          │
                                          │ // mret
                                          ▼
                                        Linux
                                        S-mode
```

#### 调用约定

> 假设 Linux 想调用某个 SBI 服务。总不能只执行`ecall`，然后 OpenSBI 猜：你是想设置定时器？启动 CPU？关机？

##### EID 和 FID

SBI 把服务分组：

```
TIME Extension
    └── set_timer

IPI Extension
    └── send_ipi

HSM Extension
    ├── hart_start
    ├── hart_stop
    ├── hart_get_status
    └── hart_suspend

SRST Extension
    └── system_reset
```

OpenSBI 当前源码里就能看到这些 Extension ID，例如：

```c
SBI_EXT_TIME
SBI_EXT_IPI
SBI_EXT_HSM
SBI_EXT_SRST
SBI_EXT_PMU
...
```

以及各自的 Function ID。所以：

```
a7：先找哪个“部门”

a6：再找这个部门里的哪个“业务”
```

##### 标准调用约定

所以**在执行 `ecall` 之前，Linux 要把请求编码在寄存器中。**现代 SBI 的标准调用约定是：

```c
a7 = EID // Extension ID = 我要调用哪一类 SBI 服务
a6 = FID // Function ID  = 这一类服务里的哪一个函数

a0
a1
a2
a3
a4
a5 = 参数
```

SBI 官方规范明确规定：`a7` 保存 EID，`a6` 保存 FID，`a0~a5` 用于传递参数。假设`timer_set(1000);`概念上可以理解为：

```
Extension：
TIME

Function：
SET_TIMER

Argument：
1000
```

然后`ecall`。

---

SBI 规范规定返回值主要使用：

```
a0 = error
a1 = value
```

概念上类似：

```c
struct sbiret {
    long error;
    long value;
};
```

例如`a0 = 0`通常表示：`SBI_SUCCESS`；如果服务有额外返回值：`a1` = 返回的数据。调用后：

```
a0 = error
a1 = value
```

#### `ecall`的本质（触发一次 Trap）

> `ecall` 本身并不知道 SBI。`ecall` 是 RISC-V ISA 里的：**Environment Call**。它做的事情只是：“我要向执行环境发起调用。”至于**是谁处理，由当前特权级和 trap 配置决定**。

**`ecall` 其实会产生一个异常（exception）**，这是理解 OpenSBI 的第一个大转折点：**SBI call 不是普通函数调用,例如`jal opensbi_function`**，而是：

```
ecall
↓
产生 synchronous exception
```

如果 `ecall` 是从 S-mode 执行的，它的异常原因是：

```c
Environment call from S-mode
// 对应 exception code：9
```

RISC-V 特权规范明确规定了这个异常码。所以 CPU 实际发生的是：

```
Linux：

ecall
  ↓
CPU：

“发生了异常，原因 = S-mode ECALL”
```

#### CPU 去哪里处理异常？(`mtvec`)

> 这里出现一个新的 CSR：mtvec（Machine Trap-Vector Base-Address Register）

现在可以简单理解为：**M-mode trap handler 的入口地址。**比如 OpenSBI 初始化的时候设置：

```
mtvec = OpenSBI_trap_entry
```

假设`mtvec = 0x80001000`，那么发生一个需要 M-mode 处理的 trap 后：

```
PC
↓
跳到
0x80001000
```

那里就是 OpenSBI 的 trap 入口代码。

```assembly
mepc  = “返回以后去哪”
mtvec = “发生 M-mode trap 以后去哪处理”
```

#### `ecall` 发生时 CPU 自动保存什么？(`mepc、mcause、mstatus`)

> CPU 不自动把通用寄存器压栈。接收 trap 的固件入口负责保存需要的寄存器，本例是 OpenSBI 的汇编入口。

假设执行 `ecall` 之前：

```
mode = S

PC = 0x80201234
```

发生 trap，进入 M-mode 时，CPU 会更新一系列 CSR。最重要的是三个：

```
mepc
mcause
mstatus
```

##### `mcause`（什么异常）

`mcause`寄存器 保存：

```
mcause = 9
```

意思：Environment call from S-mode。`mcause` 的作用就是：

> 告诉 trap handler：“你为什么被叫过来了？”区分出这是一个 SBI 调用，转发给 SBI 处理。

因此 OpenSBI 可以：

```c
switch (mcause) {

case supervisor_ecall:
    ...
    break;

case illegal_instruction:
    ...
    break;

case timer_interrupt:
    ...
    break;
}
```

概念上就是这样。

##### `mepc`（处理完毕在哪继续执行）

CPU 保存`mepc = 0x80201234`也就是**谁导致了这次 trap**？对于 ECALL，就是 ECALL 指令本身的地址。

RISC-V 规范明确说明，当 trap 进入 M-mode 时，`mepc` 会记录被中断或者导致 exception 的指令地址，方便`mret`之后回来继续执行。注意为了避免死循环，在返回之前需要让返回地址跳过 `ecall`。`ecall` 是**一条 32-bit 指令**，所以：

```
mepc = mepc + 4
```

返回之后：

```
Linux：

ecall
      ← 不再执行

下一条指令
      ← 从这里继续
```

这一步特别重要。

##### `mstatus.MPP`（处理完毕回到什么特权级）

CPU还需要记住：**刚才是谁调用我的？**刚刚 Linux 在`S-mode`，所以：

```
mstatus.MPP = S
```

这样将来：`mret`CPU 才知道：“处理完以后应该回 S-mode。”



## OpenSBI

OpenSBI 是：**用 C + RISC-V Assembly 写出来的一套 SBI 实现。**所以：

```
SBI = 标准 / 协议 / specification

OpenSBI = SBI 的一种具体 implementation
```

> OpenSBI 是驻留在更高特权级 M-mode 中的 firmware/runtime，Linux 在需要某些 machine-level 服务时向它发出 SBI call。

### 平台无关 和 平台相关 隔离架构

> OpenSBI 自己也不是所有东西都知道。

OpenSBI 分成了两部分思想：

```
              OpenSBI

        ┌─────────────────┐
        │  通用 SBI 逻辑   │
        │    libsbi.a     │
        └────────┬────────┘
                 │
          platform hooks
                 │
        ┌────────▼────────┐
        │ 平台相关代码     │
        │ SoC / Board     │
        └────────┬────────┘
                 │
        ┌────────▼────────┐
        │ Hardware        │
        └─────────────────┘
```

OpenSBI 官方也明确将**核心实现为平台无关的`libsbi.a`**。而**平台需要提供对应的 platform-specific hooks**；官方支持的平台则可以形成相应的 `libplatsbi.a`。这实际上是 OpenSBI 开发里非常漂亮的架构。比如：

```c
sbi_timer_event_start(next_event)  /* lib/sbi/sbi_timer.c 中的实际接口 */
```

上层 SBI 逻辑可以是通用的。但是：“你这块 SoC 的 timer **寄存器到底在哪？**”这就可能是 platform-specific。所以开发一块新的 RISC-V SoC 时，通常不是：把整个 OpenSBI 重写一遍。而是：

> **让 OpenSBI 的通用逻辑接上你的 platform-specific 实现。**

官方的平台移植指南也是这个设计：平台通过 `struct sbi_platform` 等机制向 OpenSBI 提供平台操作。

### 三种固件类型（如何跳转下一级）

> OpenSBI 最大的问题其实只有：**“我完成OpenSBI的配置后，下一步跳到哪里？”**

`OpenSBI`有三种 `Firmware`类型:

- `FW_JUMP`：该固件假定**下一级**引导阶段入口（如引导加载程序或操作系统内核）**具有固定地址**，跳转到此地址。

- `FW_PAYLOAD`：将**下一级镜像直接打包**进 OpenSBI 固件，例如 U-Boot 或 Linux 内核。

- `FW_DYNAMIC`：由**上一级阶段通过`a2`传入`fw_dynamic_info`结构体**，告知 OpenSBI 下一级入口等信息。

本项目采用的OpenSBI为`FW_JUMP`类型，其`fw_jump.bin` 文件存储在`Flash`内，初始化时会被加载到`DRAM 0x80000000`，因此 ROM 内的`fw_dynamic_info`用不到。

> `platform/quard_star/objects.mk` 的 `FW_TEXT_START` 指定 **OpenSBI 自身链接/执行基址**，不是下一级入口。`FW_JUMP_ADDR` 是 fw_jump 的默认下一跳，本项目随后由 FDT Domain 配置提供 TimerOS 的实际入口。

``` assembly
#
# SPDX-License-Identifier: BSD-2-Clause
#

# Compiler flags
platform-cppflags-y =
platform-cflags-y =
platform-asflags-y =
platform-ldflags-y =

# Objects to build
platform-objs-y += platform.o

# Blobs to build
FW_JUMP=y
FW_TEXT_START=0x80000000
FW_JUMP_ADDR=0x0
```

需自行编写设备树编译，并**通过`a1`寄存器传递设备树的地址**给 OpenSBI，在`start.s`代码的末尾写入了：

``` assembly
li		a1,	0x822
slli	a1,	a1, 20       //a1 = 0x82200000
```


## OpenSBI 源码架构

> **firmware 负责进门，lib/sbi 负责干活，platform 和 lib/utils 负责跟具体硬件打交道。**

现在我们先不逐行读代码。你需要先建立一个非常重要的源码地图：

```c
OpenSBI
│
├── firmware/
│      // “程序怎么启动起来？”
│
├── lib/sbi/
│      // “OpenSBI 核心逻辑是什么？”
│
├── lib/utils/
│      // “UART、timer、IPI、FDT 等硬件辅助代码”
│
├── platform/
│      // “这到底是哪一块板子 / 哪个平台？”
│
├── include/
│      // “各种结构体、宏、接口定义”
│
└── docs/
       // “官方说明”
```

### `frameware/`

#### `sbi_ecall.c`

OpenSBI 1.2 的分派器用 a7/a6 找扩展，调用 handle 时传入 out_val 和 trap 指针；本版本没有这里旧笔记所写的 `struct out` 参数。以下为完整函数，扩展表注册逻辑省略：

源码：`quard-star/opensbi-1.2/lib/sbi/sbi_ecall.c`，以下为 `sbi_ecall_handler()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int sbi_ecall_handler(struct sbi_trap_regs *regs)
{
	int ret = 0;
	struct sbi_ecall_extension *ext;
	unsigned long extension_id = regs->a7;
	unsigned long func_id = regs->a6;
	struct sbi_trap_info trap = {0};
	unsigned long out_val = 0;
	bool is_0_1_spec = 0;

	ext = sbi_ecall_find_extension(extension_id);
	if (ext && ext->handle) {
		ret = ext->handle(extension_id, func_id,
				  regs, &out_val, &trap);
		if (extension_id >= SBI_EXT_0_1_SET_TIMER &&
		    extension_id <= SBI_EXT_0_1_SHUTDOWN)
			is_0_1_spec = 1;
	} else {
		ret = SBI_ENOTSUPP;
	}

	if (ret == SBI_ETRAP) {
		trap.epc = regs->mepc;
		sbi_trap_redirect(regs, &trap);
	} else {
		if (ret < SBI_LAST_ERR) {
			sbi_printf("%s: Invalid error %d for ext=0x%lx "
				   "func=0x%lx\n", __func__, ret,
				   extension_id, func_id);
			ret = SBI_ERR_FAILED;
		}

		/*
		 * This function should return non-zero value only in case of
		 * fatal error. However, there is no good way to distinguish
		 * between a fatal and non-fatal errors yet. That's why we treat
		 * every return value except ETRAP as non-fatal and just return
		 * accordingly for now. Once fatal errors are defined, that
		 * case should be handled differently.
		 */
		regs->mepc += 4;
		regs->a0 = ret;
		if (!is_0_1_spec)
			regs->a1 = out_val;
	}

	return 0;
}
```

成功/普通错误会将 mepc 前移4。遇 SBI_ETRAP 需按重定向流程处理，不能无条件把每次故障都当成正常返回；legacy EID 的 a1 保留，而现代扩展在 a0/a1 返回 error/value。

####  `sbi_timer.c`、`sbi_ipi.c` 等

假设：

```
Linux

a7 = TIME
a6 = SET_TIMER
ecall
```

进入：

```
sbi_ecall_handler()
```

然后 TIME Extension 对应的 handler 会进一步调用 timer 相关核心逻辑。

所以你可以理解成：

```
sbi_ecall.c
   │
   │“你要什么 SBI 服务？”
   │
   ├───────────┐
   ▼           ▼
sbi_timer.c   sbi_ipi.c
              ...
```

也就是说：

```
sbi_ecall.c
=
前台接待 / dispatcher
```

而：

```
sbi_timer.c
sbi_ipi.c
sbi_hsm.c
```

才是不同业务部门。这跟你刚刚说的“a7 找部门”完全对应。但这里马上出现一个问题假设：

```
sbi_timer.c
```

知道我要设置 timer。但是它怎么知道：

```
QEMU virt 的 timer 在哪？

SiFive 的 timer 在哪？

你的 FPGA timer 又在哪？
```

如果 `libsbi` 里面直接写：

```
if (qemu)
    ...
else if (sifive)
    ...
else if (my_board)
    ...
```

那整个 OpenSBI 会非常难维护。所以 OpenSBI 必须再做一层抽象。这就是：

```
platform
+
drivers / utils
```

### `platform/`（板子信息）

官方的设计就是：

```
platform-independent libsbi
       ↓
platform-specific hooks
       ↓
具体平台
```

官方文档明确说明，平台通过 `struct sbi_platform` 以及 platform operations 提供平台相关操作。于是可以想成：

```
             libsbi

      “我要初始化 timer”
               │
               ▼
       platform abstraction
               │
        “这个平台怎么办？”
               │
               ▼
          hardware driver
```

这些尽量交给平台层和设备树驱动。

#### `generic`

你以后很可能首先使用：

```
PLATFORM=generic
```

尤其 QEMU `virt`。OpenSBI 官方的 Generic Platform 是：

> **基于 FDT / Device Tree 的通用平台。**

它读取前一级传进来的 Device Tree，然后根据设备树决定当前平台有什么硬件。官方说明 Generic Platform 能让同一套 OpenSBI firmware 用于不同 emulator、simulator、FPGA 和 board。这和我们第二层讲的：

```
a1 = DTB 地址
```

又连起来了。现在你终于知道：

> OpenSBI 为什么那么在意 `a1`。

因为 Generic Platform 会：

```
a1
 ↓
FDT
 ↓
看看 CPU 有几个
看看 timer 是什么
看看 interrupt controller 是什么
看看 UART 是什么
```

当前 `platform/generic/platform.c` 里甚至直接：

```c
const void *fdt = (void *)arg1;
```

然后开始解析：

```
/cpus
/chosen
timer
irqchip
serial
...
```

### `lib/utils/`（硬件相关代码）

> 真正操作 UART、timer 的代码。

这一层你先把它理解为：

> **OpenSBI 提供的一批可复用底层驱动与辅助设施。**

例如 Generic Platform 官方文档直接提到：

```
lib/utils/ipi
lib/utils/timer
```

以及基于 FDT 的各种 driver。

当前 `platform/generic/platform.c` 也能看到：

```c
#include <sbi_utils/serial/fdt_serial.h>
#include <sbi_utils/timer/fdt_timer.h>
#include <sbi_utils/irqchip/fdt_irqchip.h>
```

然后：

```c
.timer_init   = fdt_timer_init
.irqchip_init = fdt_irqchip_init
```

所以最终就形成了非常漂亮的一层层调用。

## 移植步奏

> 在移植之前需要明确几个东西:
>
> - 我们采用 OpenSBI 固件是 `FW_JUMP` 类型的，`OpenSBI`会被加载到 DRAM 处即 0x80000000 执行，因此需要编写在 Flash 上运行的代码来将 OpenSBI 固件加载到 DRAM 处，然后跳转执行。
> - 需要自行编写设备树编译将设备树的地址传递给 OpenSBI，ROM 上的 fw_dynamic_info 用不到。

可按照下面步骤添加名为`<xyz>`的新平台支持：

在`platform/`目录下创建名为`<xyz>`的文件夹。

在`platform/<xyz>/`目录下创建平台配置文件：`Kconfig` 与 `configs/defconfig`。 这些配置文件用于为待编译源码**提供编译期配置。**

创建`platform/<xyz>/objects.mk`文件，用来**列出需要编译的平台目标文件**。该文件同时提供平台专属编译参数，并选择固件相关选项。

创建`platform/<xyz>/platform.c`文件，在其中**定义一个`struct sbi_platform`结构体实例**。

编写设备树信息。  

### OpenSBI 的前置环境

- CPU 处于 M-mode；
- OpenSBI 代码已经加载到可执行内存；
- `a0` 携带 Hart ID、`a1` 携带有效 DTB 地址，以及进入 OpenSBI 前的中断与地址转换状态；
- 不同固件类型对 `a2` 的使用不一样。

### 第一步：创建平台配置文件（`Kconfig、configs、defconfig`）

#### `Kconfig`文件

Kconfig 文件的内容，这里照着 generci 中的内容 copy 了过来，看样子是选择使用 FDT 以及支持 fdt 的 domain 配置和 fdt 的 pmu 配置。

```makefile
# SPDX-License-Identifier: BSD-2-Clause

config PLATFORM_QUARD_STAR
	bool
	select FDT
	select FDT_DOMAIN
	select FDT_PMU
	default y
```

#### `defconfig`文件

defconfig 的内容是指定配置支持哪些硬件，这里也是把 generic 中的内容 copy 了过来，虽然现在 quard_star 的硬件比较少，但是不管，先把所有的都添加进去。

### 第二步：创建`objects.mk`文件（指定固件类型）

objects 的内容比较简单，**配置固件为 JUMP 类型，同时指定固件基址和默认 jump 地址。**

在 OpenSBI v1.2 的 `firmware/fw_jump.S` 中，`fw_next_addr()` 会读取 `_jump_addr`，而 `_jump_addr` 保存的正是 `FW_JUMP_ADDR`，这里 `0x0` 只是初始 scratch 的默认值。

随后 `quard_star_domains_init()` 从 SBI DTB 建立 Domain，sbi_domain_finalize 对 cold hart 的 scratch 写入当前 Domain 的 `next_addr/next_arg1/next_mode`，对其他域的 boot hart 则通过 `sbi_hsm_hart_star` 设置；`sbi_hsm_prepare_next_jump` 负责 HSM 状态从 START_PENDING 改为 STARTED，所以 untrusted-domain 实际进入 `0x80200000` 的 TimerOS，而非 0 地址。

```makefile
#
# SPDX-License-Identifier: BSD-2-Clause
#

# Compiler flags
platform-cppflags-y =
platform-cflags-y   =
platform-asflags-y  =
platform-ldflags-y  =

# Objects to build
platform-objs-y += platform.o

# Blobs to build
FW_JUMP=y
FW_TEXT_START=0x80000000	# 固件自身的链接运行地址
FW_JUMP_ADDR=0x0			# jump固件类型的jump地址
```

### 第三步：创建`platform.c`

#### `sbi_platform` 结构体

类型为`struct sbi_platform`，用于描述平台的相关信息和配置。

```c
struct sbi_platform platform = {
	.opensbi_version	= OPENSBI_VERSION,
	.platform_version	= SBI_PLATFORM_VERSION(0x0, 0x01),
	.name			= "Quard-Star",
	.features		= SBI_PLATFORM_DEFAULT_FEATURES,
	.hart_count		= SBI_HARTMASK_MAX_BITS,
	.hart_index2id		= quard_star_hart_index2id,
	.hart_stack_size	= SBI_PLATFORM_DEFAULT_HART_STACK_SIZE,
	.platform_ops_addr	= (unsigned long)&platform_ops
};
```

#### `fw_platform_init()`（解析设备树）

**五个`args`依次对应上级启动阶段传递过来的参数，`a0` :存放`hartid`; `a1`:设备树的地址;`arg1`被强制转换为一个指向设备树的指针即`FDT`。**

1.首先解析设备树的"model"来获取平台的模型名称，并将其存储在`platform.name`中。

2.在设备树的"/cpus"路径下遍历处理器节点，获取每个处理器的`hartid`。

3.依据获取的`hartid`，将其存储在`quard_star_hart_index2id`数组中，并增加`hart_count`变量的计数。

4.最后设置`platform.hart_count`，表示平台上处理器的数量。

```c
unsigned long fw_platform_init(unsigned long arg0, unsigned long arg1,
				unsigned long arg2, unsigned long arg3,
				unsigned long arg4)
{
	const char *model;
	void *fdt = (void *)arg1;
	u32 hartid, hart_count = 0;
	int rc, root_offset, cpus_offset, cpu_offset, len;

	root_offset = fdt_path_offset(fdt, "/");
	if (root_offset < 0)
		goto fail;

	model = fdt_getprop(fdt, root_offset, "model", &len);
	if (model)
		sbi_strncpy(platform.name, model, sizeof(platform.name));

	cpus_offset = fdt_path_offset(fdt, "/cpus");
	if (cpus_offset < 0)
		goto fail;

	fdt_for_each_subnode(cpu_offset, fdt, cpus_offset) {
		rc = fdt_parse_hart_id(fdt, cpu_offset, &hartid);
		if (rc)
			continue;

		if (SBI_HARTMASK_MAX_BITS <= hartid)
			continue;

		quard_star_hart_index2id[hart_count++] = hartid;
	}

	platform.hart_count = hart_count;

	/* Return original FDT pointer */
	return arg1;

fail:
	while (1)
		wfi();
}
```

#### `platform_ops` 函数指针结构体（指向平台操作函数）

结构体内的成员全部为**函数指针。**

这些函数是平台特定的操作函数，**用于在 OpenSBI 初始化过程中进行特定的操作和配置**。每个函数在相应的阶段被调用，以完成与平台相关的初始化、配置和资源管理等工作。通过定义这个结构体并填充相应的函数指针，OpenSBI 可以根据平台的特性和需求，调用适当的操作函数，以确保其在不同平台上的正确运行和适配性。

```c
const struct sbi_platform_operations platform_ops = {
	.early_init		= quard_star_early_init,             //早期初始化，不需要
	.final_init		= quard_star_final_init,            //最终初始化，需要
	.early_exit		= quard_star_early_exit,            //早期退出，不需要
	.final_exit		= quard_star_final_exit,            //最终退出，不需要
	.domains_init		= quard_star_domains_init,      //从设备树填充域，需要
	.console_init		= fdt_serial_init,              //初始化控制台
	.irqchip_init		= fdt_irqchip_init,             //初始化中断
	.irqchip_exit		= fdt_irqchip_exit,             //中断退出
	.ipi_init		= fdt_ipi_init,
	.ipi_exit		= fdt_ipi_exit,
	.ipi_init		= fdt_ipi_init,                     
	.ipi_exit		= fdt_ipi_exit,
	.pmu_init		= quard_star_pmu_init,              //需要
	.pmu_xlate_to_mhpmevent = quard_star_pmu_xlate_to_mhpmevent,
	.get_tlbr_flush_limit	= quard_star_tlbr_flush_limit, //需要
	.timer_init		= fdt_timer_init,
	.timer_exit		= fdt_timer_exit,
};
```

#### 定义平台操作函数

```c
static int quard_star_early_init(bool cold_boot)
{

		return 0;

}

static int quard_star_final_init(bool cold_boot)
{
	void *fdt;

	if (cold_boot)
		fdt_reset_init();
	if (!cold_boot)
		return 0;

	fdt = sbi_scratch_thishart_arg1_ptr();

	fdt_cpu_fixup(fdt);
	fdt_fixups(fdt);
	fdt_domain_fixup(fdt);

	return 0;
}

static void quard_star_early_exit(void)
{

}

static void quard_star_final_exit(void)
{

}

static int quard_star_domains_init(void)
{
	return fdt_domains_populate(fdt_get_address());
}

static int quard_star_pmu_init(void)
{
	return fdt_pmu_setup(fdt_get_address());
}

static uint64_t quard_star_pmu_xlate_to_mhpmevent(uint32_t event_idx,
					       uint64_t data)
{
	uint64_t evt_val = 0;

	/* data is valid only for raw events and is equal to event selector */
	if (event_idx == SBI_PMU_EVENT_RAW_IDX)
		evt_val = data;
	else {
		/**
		 * Generic platform follows the SBI specification recommendation
		 * i.e. zero extended event_idx is used as mhpmevent value for
		 * hardware general/cache events if platform does't define one.
		 */
		evt_val = fdt_pmu_get_select_value(event_idx);
		if (!evt_val)
			evt_val = (uint64_t)event_idx;
	}

	return evt_val;
}
static u64 quard_star_tlbr_flush_limit(void)
{
	return SBI_PLATFORM_TLB_RANGE_FLUSH_LIMIT_DEFAULT;
}
```

`quard_star_domains_init()` 使用 `fdt_get_address()` 获取固件输入树（`0x82200000`）；cold boot 的 `quard_star_final_init()` 使用当前 scratch 的下一阶段参数指针，修整要交给内核的树（此处 `0x82000000`）。两份树职责不同，详见“I/O 设备管理”。

`platform_ops` 源码中 `.ipi_init/.ipi_exit` 各重复指定了一次且值相同；这是结构体初始化的重复指定，不代表初始化时调用两遍。笔记仅说明现状，不修改项目代码。

### 第四步：编写设备树

> DTS 是一种描述系统硬件拓扑和配置信息的**文本格式**，需要按照解析的约束来编写节点名称。
>
> ``` c
> DTS（文本文件）
>     │
>     │ dtc 编译器
>     ▼
> DTB（Flattened Device Tree Blob，二进制数据） // 解析的是二进制数据
>     │
>     │ Loader 加载到 RAM
>     ▼
> OpenSBI
>     │
>     │ 从 FDT 解析硬件与 Domain 配置
>     │
>     │ 修改必要的设备树信息
>     ▼
> Linux / 其他下一级程序
> ```

#### 节点/属性格式

设备树是一种树形结构，**用代码来描述设备的各种信息**，如设备的类型、地址、中断、时钟等。这些代码通常保存在后缀为`.dts`或`.dtsi`的文件中。它提供了一种与平台无关的方式来描述硬件，**将硬件信息从内核代码中分离出来**。这样当硬件发生变化时只需修改设备树文件，而不必重新编译整个内核，提高了系统的可移植性和可维护性。

---

**节点（Node）与属性（Property）**：这是设备树的基本元素。

- **节点**：代表一个总线或设备。例如：

  -  `/` 是根节点；
  - `i2c1`、`uart0` 是子节点；
  - `chosen`节点通常用做给内核启动传递信息；
  - `cpus` 节点：用于描述 CPU 的相关信息，如 CPU 的数量、型号、频率等。
  - `memory` 节点：用于描述系统内存的信息，如内存的起始地址和大小。由于不同的开发板使用的内存大小可能不同，所以这个节点通常需要板厂根据实际情况进行设置。

  ``` json
  // label 		是标号，用于在设备树中其他位置方便地引用该节点，可选；通过 &label 来引用该节点
  // unitaddress 	是单元地址，用于标识设备的实例，也是可选的.
  // nodename 是节点名；同一父节点下完整的 node-name@unit-address 必须唯一；
  (label) : nodename@(unitaddress){
      
  }
  ```

- **属性**：描述节点的特性，是 `property = "value" or <0x0 0xb0000000>;` 格式，尤其注意：`<...>` 并不是 C 语言的数组语法，而是 DTS 的 cell 列表语法。 每一个普通 cell 为 32 位，OpenSBI 将其按高 32 位和低 32 位组合，得到：

  $ \begin{aligned} A &= (\text{high}\ll32)\ |\ \text{low} =\texttt{0x00000000B0000000} \end{aligned} $

  - `model`：用来准确地定义这个硬件是什么。与`compatible`属性类似，但`compatible`属性表示兼容哪些驱动，`model`属性则**明确设备的具体型号**。

  - `reg`：描述设备**在父总线地址空间**内的**起始地址和占据大小**。如果**父节点**规定：

    ``` json
    #address-cells = <2>;
    #size-cells = <2>;
    ```

    在子总线中定义：

    ``` json
    uart0: uart0@10000000 {
        reg = <0x0 0x10000000 0x0 0x100>;
    };
    ```

    则 `reg` 的四个 cell 分别表示：**<地址高32位 地址低32位 大小高32位 大小低32位>**，即：起始地址：0x10000000，区域大小：0x100（256 字节）。

    ```json
    base = <0x0 0x10002000>;
    order = <8>;
    ```

    属于 OpenSBI Domain 自己定义的 binding 规则，不是所有设备树节点都可以使用的通用属性。

  - `status`：设备状态，如 `"okay"`（启用）、`"disabled"`（禁用）。

  - `compatible`：**最重要的属性！** **用于让软件识别节点应该由哪一种解析逻辑处理。**软件不是仅凭节点叫 `trusted-domain`、`tmem` 还是 `opensbi-domains` 决定如何解析，而是结合对应的 `compatible` 属性。

    外设节点的`compatible`驱动通过这个属性的值（字符串）来匹配设备，也是 OpenSBI Domain 内存区域定义节点，例如：

    ``` json
    // 表示这是 OpenSBI Domain 配置节点
    compatible = "opensbi,domain,config";
    
    // 表示这是 OpenSBI Domain 内存区域定义节点
    compatible = "opensbi,domain,memregion";
    
    // 表示这是一个具体的 OpenSBI Domain 实例
    compatible = "opensbi,domain,instance";
    ```

  - `interrupts`：由 interrupt-parent 的 `#interrupt-cells` 和 binding 解释的中断描述，不一定只是单个数字。本板 PLIC 子设备使用一个 cell 的源编号。

#### 编写`quard_star_sbi.dts`

```dts
/dts-v1/;

/ {
	#address-cells = <0x2>;
	#size-cells = <0x2>;
	compatible = "riscv-quard-star";
	model = "riscv-quard-star,qemu";

	chosen {
		stdout-path = "/soc/uart0@10000000";

		opensbi-domains {  /* 定义opensbi-domains描述节点 */
		    compatible = "opensbi,domain,config"; /* 节点名称 */

            tmem: tmem {   /* 定义内存节点 */
                compatible = "opensbi,domain,memregion";  /* 节点名称 */
                base = <0x0 0xb0000000>; /* 起始地址注意64位地址哦 */
                order = <28>; /* 内存大小即size=2^28 */
            };

            tuart: tuart {  /* 定义mmio节点 */
                compatible = "opensbi,domain,memregion";  /* 节点名称 */
                base = <0x0 0x10002000>; /* 起始地址 */
                order = <8>; /* size=2^8 */
                mmio;  /* mmio属性 */
                devices = <&uart2>; /* 关联到设备节点上 */
            };

		    allmem: allmem { /* 定义内存节点，这个节点保护所有地址 */
		        compatible = "opensbi,domain,memregion";
		        base = <0x0 0x0>;
		        order = <64>;
		    };

            tdomain: trusted-domain { /* 定义domian节点 */
                compatible = "opensbi,domain,instance";  /* 节点名称 */
                possible-harts = <&cpu7>; /* dumian中允许使用的cpu core */
                regions = <&tmem 0x7>, <&tuart 0x7>, <&allmem 0x7>;/* 各个内存/mmio区域的权限，3bit读写运行权限 0x7拥有全部权限 */
                boot-hart = <&cpu7>; /* domian中用于boot的core */
                next-arg1 = <0x0 0x00000000>; /* 下级程序的参数 */
		        next-addr = <0x0 0xb0000000>; /* 下级程序的起始地址 */
		        next-mode = <0x0>; /* 下级程序的允许模式 0为U模式，1为S模式 */
                system-reset-allowed; /* 允许复位 */
            };

		    udomain: untrusted-domain {
		        compatible = "opensbi,domain,instance";
		        possible-harts = <&cpu0 &cpu1 &cpu2 &cpu3 &cpu4 &cpu5 &cpu6>;
		        regions = <&tmem 0x0>, <&tuart 0x0>, <&allmem 0x7>;
				boot-hart = <&cpu0>;
    			next-arg1 = <0x0 0x82000000>; /* 这两个地址之所以改为这个原因是因为默认的riscv64_smode_defconfig配置uboot使用了这两个地址，我们先使用默认配置跑起来uboot，后续会重新规划内存分配 */
    			next-addr = <0x0 0x80200000>; 
		        next-mode = <0x1>;
		        system-reset-allowed;
		    };
		};
	};

	memory@80000000 {
		device_type = "memory";
		reg = <0x0 0x80000000 0x0 0x40000000>;
	};

	cpus {
		#address-cells = <0x1>;
		#size-cells = <0x0>;
		timebase-frequency = <0x989680>;

		cpu0: cpu@0 {
			phandle = <0xf>;
			device_type = "cpu";
			reg = <0x0>;
			status = "okay";
			compatible = "riscv";
			opensbi-domain = <&udomain>;
			riscv,isa = "rv64imafdcsu";
			mmu-type = "riscv,sv48";

			interrupt-controller {
				#interrupt-cells = <0x1>;
				interrupt-controller;
				compatible = "riscv,cpu-intc";
				phandle = <0x10>;
			};
		};

		cpu1: cpu@1 {
			phandle = <0xd>;
			device_type = "cpu";
			reg = <0x1>;
			status = "okay";
			compatible = "riscv";
			opensbi-domain = <&udomain>;
			riscv,isa = "rv64imafdcsu";
			mmu-type = "riscv,sv48";

			interrupt-controller {
				#interrupt-cells = <0x1>;
				interrupt-controller;
				compatible = "riscv,cpu-intc";
				phandle = <0xe>;
			};
		};

		cpu2: cpu@2 {
			phandle = <0xb>;
			device_type = "cpu";
			reg = <0x2>;
			status = "okay";
			compatible = "riscv";
			opensbi-domain = <&udomain>;
			riscv,isa = "rv64imafdcsu";
			mmu-type = "riscv,sv48";

			interrupt-controller {
				#interrupt-cells = <0x1>;
				interrupt-controller;
				compatible = "riscv,cpu-intc";
				phandle = <0xc>;
			};
		};

		cpu3: cpu@3 {
			phandle = <0x9>;
			device_type = "cpu";
			reg = <0x3>;
			status = "okay";
			compatible = "riscv";
			opensbi-domain = <&udomain>;
			riscv,isa = "rv64imafdcsu";
			mmu-type = "riscv,sv48";

			interrupt-controller {
				#interrupt-cells = <0x1>;
				interrupt-controller;
				compatible = "riscv,cpu-intc";
				phandle = <0xa>;
			};
		};

		cpu4: cpu@4 {
			phandle = <0x7>;
			device_type = "cpu";
			reg = <0x4>;
			status = "okay";
			compatible = "riscv";
			opensbi-domain = <&udomain>;
			riscv,isa = "rv64imafdcsu";
			mmu-type = "riscv,sv48";

			interrupt-controller {
				#interrupt-cells = <0x1>;
				interrupt-controller;
				compatible = "riscv,cpu-intc";
				phandle = <0x8>;
			};
		};

		cpu5: cpu@5 {
			phandle = <0x5>;
			device_type = "cpu";
			reg = <0x5>;
			status = "okay";
			compatible = "riscv";
			opensbi-domain = <&udomain>;
			riscv,isa = "rv64imafdcsu";
			mmu-type = "riscv,sv48";

			interrupt-controller {
				#interrupt-cells = <0x1>;
				interrupt-controller;
				compatible = "riscv,cpu-intc";
				phandle = <0x6>;
			};
		};

		cpu6: cpu@6 {
			phandle = <0x3>;
			device_type = "cpu";
			reg = <0x6>;
			status = "okay";
			compatible = "riscv";
			opensbi-domain = <&udomain>;
			riscv,isa = "rv64imafdcsu";
			mmu-type = "riscv,sv48";

			interrupt-controller {
				#interrupt-cells = <0x1>;
				interrupt-controller;
				compatible = "riscv,cpu-intc";
				phandle = <0x4>;
			};
		};

		cpu7: cpu@7 {
			phandle = <0x1>;
			device_type = "cpu";
			reg = <0x7>;
			status = "okay";
			compatible = "riscv";
			opensbi-domain = <&tdomain>;
			riscv,isa = "rv64imafdcsu";
			mmu-type = "riscv,sv48";

			interrupt-controller {
				#interrupt-cells = <0x1>;
				interrupt-controller;
				compatible = "riscv,cpu-intc";
				phandle = <0x2>;
			};
		};

		cpu-map {

			cluster0 {

				core0 {
					cpu = <0xf>;
				};

				core1 {
					cpu = <0xd>;
				};

				core2 {
					cpu = <0xb>;
				};

				core3 {
					cpu = <0x9>;
				};

				core4 {
					cpu = <0x7>;
				};

				core5 {
					cpu = <0x5>;
				};

				core6 {
					cpu = <0x3>;
				};

				core7 {
					cpu = <0x1>;
				};
			};
		};
	};

	soc {
		#address-cells = <0x2>;
		#size-cells = <0x2>;
		compatible = "simple-bus";
		ranges;

		uart0: uart0@10000000 {
			interrupts = <0xa>;
			interrupt-parent = <0x11>;
			clock-frequency = <0x384000>;
			reg = <0x0 0x10000000 0x0 0x1000>;
			compatible = "ns16550a";
		};

		uart1: uart1@10001000 {
			interrupts = <0xb>;
			interrupt-parent = <0x11>;
			clock-frequency = <0x384000>;
			reg = <0x0 0x10001000 0x0 0x1000>;
			compatible = "ns16550a";
		};

        uart2: uart2@10002000 {
			interrupts = <0xc>;
			interrupt-parent = <0x11>;
			clock-frequency = <0x384000>;
			reg = <0x0 0x10002000 0x0 0x1000>;
			compatible = "ns16550a";
		};

		plic@c000000 {
			phandle = <0x11>;
			riscv,ndev = <126>;
			reg = <0x0 0xc000000 0x0 0x210000>;
			interrupts-extended = <0x10 0xb 0x10 0x9 0xe 0xb 0xe 0x9 0xc 0xb 0xc 0x9 0xa 0xb 0xa 0x9 0x8 0xb 0x8 0x9 0x6 0xb 0x6 0x9 0x4 0xb 0x4 0x9 0x2 0xb 0x2 0x9>;
			interrupt-controller;
			compatible = "riscv,plic0";
			#interrupt-cells = <0x1>;
			#address-cells = <0x0>;
		};

		clint@2000000 {
			interrupts-extended = <0x10 0x3 0x10 0x7 0xe 0x3 0xe 0x7 0xc 0x3 0xc 0x7 0xa 0x3 0xa 0x7 0x8 0x3 0x8 0x7 0x6 0x3 0x6 0x7 0x4 0x3 0x4 0x7 0x2 0x3 0x2 0x7>;
			reg = <0x0 0x2000000 0x0 0x10000>;
			compatible = "riscv,clint0";
		};
	};
};
```


## 修改`build.sh`

`fw_jump.bin`由本项目的 OpenSBI 编译生成；`build.sh`把它写入`fw.bin`的 0x200000 偏移，`run.sh`把整个镜像接到 pFlash。

```sh
#!/usr/bin/env bash
set -e

# 获取当前脚本文件所在的目录
SHELL_FOLDER=$(cd "$(dirname "$0")";pwd)

# 将 RISC-V 交叉工具链加入 PATH（工具链位于仓库同级的 toolchain/bin 目录）
export PATH=$SHELL_FOLDER/../toolchain/bin:$PATH

if ! command -v dtc >/dev/null 2>&1; then
    echo "缺少 dtc(device-tree-compiler),无法生成 quard_star_sbi.dtb" >&2
    exit 1
fi

if [ ! -d "$SHELL_FOLDER/output" ]; then  
mkdir $SHELL_FOLDER/output
fi  

QEMU_BUILD_DIR="$SHELL_FOLDER/../qemu-build"
if [ ! -x "$SHELL_FOLDER/output/qemu/bin/qemu-system-riscv64" ]; then
    mkdir -p "$QEMU_BUILD_DIR"
    cd "$QEMU_BUILD_DIR"
    "$SHELL_FOLDER/qemu-11.1.1/configure" --prefix="$SHELL_FOLDER/output/qemu" --target-list=riscv64-softmmu --enable-gtk --enable-vte --disable-gio --disable-docs
    make -j"$(nproc)"
    make install
fi


# # 编译 lowlevelboot
CROSS_PREFIX=riscv64-unknown-elf
if [ ! -d "$SHELL_FOLDER/output/lowlevelboot" ]; then  
mkdir $SHELL_FOLDER/output/lowlevelboot
fi  
cd  $SHELL_FOLDER/boot
$CROSS_PREFIX-gcc -x assembler-with-cpp -c start.s -o $SHELL_FOLDER/output/lowlevelboot/start.o
$CROSS_PREFIX-gcc -nostartfiles -T./boot.lds -Wl,-Map=$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.map -Wl,--gc-sections $SHELL_FOLDER/output/lowlevelboot/start.o -o $SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.elf
# 使用gnu工具生成原始的程序bin文件
$CROSS_PREFIX-objcopy -O binary -S $SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.elf $SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.bin
# 使用gnu工具生成反汇编文件，方便调试分析（当然我们这个代码太简单，不是很需要）
$CROSS_PREFIX-objdump --source --demangle --disassemble --reloc --wide $SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.elf > $SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.lst



#编译 opensbi
if [ ! -d "$SHELL_FOLDER/output/opensbi" ]; then  
mkdir $SHELL_FOLDER/output/opensbi
fi  
cd $SHELL_FOLDER/opensbi-1.2
make CROSS_COMPILE=$CROSS_PREFIX- PLATFORM=quard_star
cp -r $SHELL_FOLDER/opensbi-1.2/build/platform/quard_star/firmware/*.bin $SHELL_FOLDER/output/opensbi/

# 生成sbi.dtb
cd $SHELL_FOLDER/dts
dtc -I dts -O dtb -o $SHELL_FOLDER/output/opensbi/quard_star_sbi.dtb quard_star_sbi.dts


#编译trusted_domain
if [ ! -d "$SHELL_FOLDER/output/trusted_domain" ]; then  
mkdir $SHELL_FOLDER/output/trusted_domain
fi  
cd $SHELL_FOLDER/trusted_domain
$CROSS_PREFIX-gcc  -x assembler-with-cpp -c startup.s -o $SHELL_FOLDER/output/trusted_domain/startup.o
$CROSS_PREFIX-gcc  -nostartfiles -T./link.lds -Wl,-Map=$SHELL_FOLDER/output/trusted_domain/trusted_fw.map -Wl,--gc-sections $SHELL_FOLDER/output/trusted_domain/startup.o -o $SHELL_FOLDER/output/trusted_domain/trusted_fw.elf
$CROSS_PREFIX-objcopy -O binary -S $SHELL_FOLDER/output/trusted_domain/trusted_fw.elf $SHELL_FOLDER/output/trusted_domain/trusted_fw.bin
$CROSS_PREFIX-objdump --source --demangle --disassemble --reloc --wide $SHELL_FOLDER/output/trusted_domain/trusted_fw.elf > $SHELL_FOLDER/output/trusted_domain/trusted_fw.lst

# # 编译uboot
# if [ ! -d "$SHELL_FOLDER/output/uboot" ]; then  
# mkdir $SHELL_FOLDER/output/uboot
# fi  
# cd $SHELL_FOLDER/u-boot-2023.04
# make CROSS_COMPILE=riscv64-unknown-linux-gnu- qemu-riscv64_smode_defconfig
# make CROSS_COMPILE=riscv64-unknown-linux-gnu-  -j16
# cp $SHELL_FOLDER/u-boot-2023.04/u-boot $SHELL_FOLDER/output/uboot/u-boot.elf
# cp $SHELL_FOLDER/u-boot-2023.04/u-boot.map $SHELL_FOLDER/output/uboot/u-boot.map
# cp $SHELL_FOLDER/u-boot-2023.04/u-boot.bin $SHELL_FOLDER/output/uboot/u-boot.bin
# riscv64-unknown-linux-gnu-objdump --source --demangle --disassemble --reloc --wide $SHELL_FOLDER/output/uboot/u-boot.elf > $SHELL_FOLDER/output/uboot/u-boot.lst

# # 生成uboot.dtb
# cd $SHELL_FOLDER/dts
# dtc -I dts -O dtb -o $SHELL_FOLDER/output/uboot/quard_star_uboot.dtb quard_star_uboot.dts

# 编译os
if [ ! -d "$SHELL_FOLDER/output/os" ]; then  
mkdir $SHELL_FOLDER/output/os
fi
cd $SHELL_FOLDER/os
# 编译用户程序、easy-fs 镜像和内核
make compile-commands
make
cp $SHELL_FOLDER/os/os.bin $SHELL_FOLDER/output/os/os.bin
make clean




# 合成firmware固件
if [ ! -d "$SHELL_FOLDER/output/fw" ]; then  
mkdir $SHELL_FOLDER/output/fw
fi  
cd $SHELL_FOLDER/output/fw
rm -rf fw.bin
# 填充 32 MiB 的0（笔记更正源码此处的旧注释）
dd of=fw.bin bs=1k count=32k if=/dev/zero   
# # 写入 lowlevel_fw.bin 偏移量地址为 0
dd of=fw.bin bs=1k conv=notrunc seek=0 if=$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.bin
# 写入 quard_star_sbi.dtb 地址偏移量为 512K，因此 fdt的地址偏移量为 0x80000
dd of=fw.bin bs=1k conv=notrunc seek=512 if=$SHELL_FOLDER/output/opensbi/quard_star_sbi.dtb
# Kernel DTB is independent of the OpenSBI domain/device description.
dtc -I dts -O dtb -o "$SHELL_FOLDER/output/os/quard_star_kernel.dtb" "$SHELL_FOLDER/dts/quard_star_kernel.dts"
dd of=fw.bin bs=1k conv=notrunc seek=1024 if="$SHELL_FOLDER/output/os/quard_star_kernel.dtb"
# 写入 fw_jump.bin 地址偏移量为 2K*1K= 0x200000，因此 fw_jump.bin的地址偏移量为  0x200000
dd of=fw.bin bs=1k conv=notrunc seek=2k if=$SHELL_FOLDER/output/opensbi/fw_jump.bin
# 写入 trusted_domain.bin,地址偏移量为 1K*4K = 0x400000，因此 trusted_domain.bin的地址偏移量为  0x400000
dd of=fw.bin bs=1k conv=notrunc seek=4K if=$SHELL_FOLDER/output/trusted_domain/trusted_fw.bin
# 写入 uboot.bin,地址偏移量为 1K*8K =  0x800000
#dd of=fw.bin bs=1k conv=notrunc seek=8K if=$SHELL_FOLDER/output/uboot/u-boot.bin
# 写入 os.bin,地址偏移量为 1K*8K =  0x800000
dd of=fw.bin bs=1k conv=notrunc seek=8K if=$SHELL_FOLDER/output/os/os.bin


# os/Makefile creates or updates output/disk/fs.img without replacing user files.
```


本章规范依据：仓库内 `docs/firmware/fw.md`、`docs/domain_support.md`、`firmware/fw_base.S`、`lib/sbi/sbi_init.c`、`lib/sbi/sbi_ecall.c`。标准 SBI 的寄存器规则与 legacy 返回规则应分开理解，见 [SBI 官方规范仓库](https://github.com/riscv-non-isa/riscv-sbi-doc)。


源码中的 BOOT_STATUS_RELOCATE_DONE 当前定义为 **10**，BOOT_STATUS_BOOT_HART_DONE 为 **2**（firmware/fw_base.S）。这是源码现状，不把旧注释里的1当成当前常量；本次普通运行只验证单 hart，不据此声称多 hart 搬运和等待协议已通过。


> **本章校对记录（本轮）**：修正 FW_TEXT_START/Domain 下一跳、PIE 分支、scratch、FDT 和 SBI 分派接口。依据：`opensbi-1.2/firmware、lib/sbi、platform/quard_star 与随附 docs`。验证：源码及现存 ELF 对照；本次没有重新编译 OpenSBI，QEMU 使用现有固件中的 OpenSBI。

# 添加 Domain 机制

Domain 的下一阶段入口、参数和权限由 SBI DTB 定义，OpenSBI 解析后把它们用于当前 hart 的启动。域是否实际运行还取决于 hart 是否由 QEMU 创建、是否分配给该域以及启动条件。普通脚本 `-smp 1` 只有 hart0，不会同时运行 hart7 的 trusted 程序。

![添加domain](quard-star/添加domain.png)

## Domain机制

Domain 描述一组 hart 及其可访问的 RAM/MMIO 区域，OpenSBI 再借助平台保护机制实施访问限制。它不凭名字自动提供安全性；内存权限、保护寄存器能力以及设备/DMA 路径都影响隔离结果。

## 硬件基石

本项目 OpenSBI 1.2 的实现依据是 **PMP**，入口包括 `sbi_hart_pmp_configure()` 和 Domain 内存区域检查；源码没有使用笔记原先描述的 SDID/MTT/Smmtt 机制。`sbi_hartmask` 是软件管理 hart 集合的位图，不是一个硬件 Domain ID 寄存器。

具体规则见 `opensbi-1.2/docs/domain_support.md`、`lib/sbi/sbi_domain.c`、`lib/sbi/sbi_hart.c` 和 `lib/utils/fdt/fdt_domain.c`。较小的重叠区域优先，区域的 `order` 表示 `2^order` 字节；`regions` 每项是 phandle 与 R/W/X 等权限位的配对。

## 通过设备树划分 Domain（修改设备树）

使用**设备树**来基于 OpenSBI 划分 Domain。**默认情况**下所有 Hart 都划分给 Root Domain。本板在 `domains_init` 回调里调用 `fdt_domains_populate()`，随后完成 domain finalize；不是单纯把 DTB 放在内存中就会生效。

```dts
	chosen {
		stdout-path = "/soc/uart0@10000000";

		opensbi-domains {  /* 定义opensbi-domains描述节点 */
		    compatible = "opensbi,domain,config"; /* 节点名称 */

            tmem: tmem {   /* 定义内存节点 */
                compatible = "opensbi,domain,memregion";  /* 节点名称 */
                base = <0x0 0xb0000000>; /* 起始地址注意64位地址哦 */
                order = <28>; /* 内存大小即size=2^28 */
            };

            tuart: tuart {  /* 定义mmio节点 */
                compatible = "opensbi,domain,memregion";  /* 节点名称 */
                base = <0x0 0x10002000>; /* 起始地址 */
                order = <8>; /* size=2^8 */
                mmio;  /* mmio属性 */
                devices = <&uart2>; /* 关联到设备节点上 */
            };

		    allmem: allmem { /* 定义内存节点，这个节点保护所有地址 */
		        compatible = "opensbi,domain,memregion";
		        base = <0x0 0x0>;
		        order = <64>;
		    };

            tdomain: trusted-domain { /* 定义domian节点 */
                compatible = "opensbi,domain,instance";  /* 节点名称 */
                possible-harts = <&cpu7>; /* dumian中允许使用的cpu core */
                regions = <&tmem 0x7>, <&tuart 0x7>, <&allmem 0x7>;/* 各个内存/mmio区域的权限，3bit读写运行权限 0x7拥有全部权限 */
                boot-hart = <&cpu7>; /* domian中用于boot的core */
                next-arg1 = <0x0 0x00000000>; /* 下级程序的参数 */
		        next-addr = <0x0 0xb0000000>; /* 下级程序的起始地址 */
		        next-mode = <0x0>; /* 下级程序的允许模式 0为U模式，1为S模式 */
                system-reset-allowed; /* 允许复位 */
            };

		    udomain: untrusted-domain {
		        compatible = "opensbi,domain,instance";
		        possible-harts = <&cpu0 &cpu1 &cpu2 &cpu3 &cpu4 &cpu5 &cpu6>;
		        regions = <&tmem 0x0>, <&tuart 0x0>, <&allmem 0x7>;
				boot-hart = <&cpu0>;
    			next-arg1 = <0x0 0x82000000>; /* 这两个地址之所以改为这个原因是因为默认的riscv64_smode_defconfig配置uboot使用了这两个地址，我们先使用默认配置跑起来uboot，后续会重新规划内存分配 */
    			next-addr = <0x0 0x80200000>; 
		        next-mode = <0x1>;
		        system-reset-allowed;
		    };
		};
	};

	memory@80000000 {
		device_type = "memory";
		reg = <0x0 0x80000000 0x0 0x40000000>;
	};
```

当前配置的两个域：

| 域 | possible-harts | 下一跳 / 模式 / a1 | 区域权限 |
| --- | --- | --- | --- |
| trusted | hart7 | `0xb0000000` / U / 0 | tmem、tuart、allmem 都为 `0x7` |
| untrusted | hart0–6 | `0x80200000` / S / `0x82000000` | tmem、tuart 为 0，allmem 为 `0x7` |

`tmem` 是 `[0xb0000000,0xc0000000)` 的 256 MiB；`tuart` 是 `[0x10002000,0x10002100)` 的 256 字节，虽然 QEMU 为 UART2 保留了 4 KiB 槽位，两者不是同一长度。`allmem` 的 order=64 覆盖 RV64 地址空间；trusted 目前也获此大范围权限，因此不能把本配置描述成“trusted 只能访问 tmem 和 UART2”或已经证明双向完整隔离。固件自身保护区域还由 OpenSBI 加入。

## 编写 `t_domain` 中运行的程序

### 编写`start_up.s`

此汇编文件经过汇编链接生成`trusted_domain.bin`固件，会被加载到`0xb000 0000`处。

```asm
	.section .text
	.globl _start
	.type _start,@function

_start:
	li		t0,	0x100
	slli	t0,	t0, 20
	li		t1,	0x200
	slli	t1,	t1, 4
	add     t0, t0, t1
	li		t1,	'H'
	sb		t1, 0(t0)
	li		t1,	'e'
	sb		t1, 0(t0)
	li		t1,	'l'
	sb		t1, 0(t0)
	li		t1,	'l'
	sb		t1, 0(t0)
	li		t1,	'o'
	sb		t1, 0(t0)
	li		t1,	' '
	sb		t1, 0(t0)
	li		t1,	'Q'
	sb		t1, 0(t0)
	li		t1,	'u'
	sb		t1, 0(t0)
	li		t1,	'a'
	sb		t1, 0(t0)
	li		t1,	'r'
	sb		t1, 0(t0)
	li		t1,	'd'
	sb		t1, 0(t0)
	li		t1,	' '
	sb		t1, 0(t0)
	li		t1,	'S'
	sb		t1, 0(t0)
	li		t1,	't'
	sb		t1, 0(t0)
	li		t1,	'a'
	sb		t1, 0(t0)
	li		t1,	'r'
	sb		t1, 0(t0)
	li		t1,	' '
	sb		t1, 0(t0)
	li		t1,	'b'
	sb		t1, 0(t0)
	li		t1,	'o'
	sb		t1, 0(t0)
	li		t1,	'a'
	sb		t1, 0(t0)
	li		t1,	'r'
	sb		t1, 0(t0)
	li		t1,	'd'
	sb		t1, 0(t0)
	li		t1,	'!'
	sb		t1, 0(t0)
	li		t1,	'\r'
	sb		t1, 0(t0)
	li		t1,	'\n'
	sb		t1, 0(t0)
_loop:
	j		_loop

    .end
```

### 编写链接脚本

指定此汇编程序运行的入口函数,以及**关闭地址翻译时直接使用的执行地址**。

```ld
OUTPUT_ARCH( "riscv" )

ENTRY( _start )

MEMORY
{ 
	ddr (rxai!w) : ORIGIN = 0xb0000000, LENGTH = 256M
}

SECTIONS
{
  .text :
  {
    KEEP(*(.text))
  } >ddr
}
```

## 修改`build.sh`

```sh
# 完整构建流程见上一章引用的 quard-star/build.sh。
#编译trusted_domain
if [ ! -d "$SHELL_FOLDER/output/trusted_domain" ]; then  
mkdir $SHELL_FOLDER/output/trusted_domain
fi  
cd $SHELL_FOLDER/trusted_domain
$CROSS_PREFIX-gcc  -x assembler-with-cpp -c startup.s -o $SHELL_FOLDER/output/trusted_domain/startup.o
$CROSS_PREFIX-gcc  -nostartfiles -T./link.lds -Wl,-Map=$SHELL_FOLDER/output/trusted_domain/trusted_fw.map -Wl,--gc-sections $SHELL_FOLDER/output/trusted_domain/startup.o -o $SHELL_FOLDER/output/trusted_domain/trusted_fw.elf
$CROSS_PREFIX-objcopy -O binary -S $SHELL_FOLDER/output/trusted_domain/trusted_fw.elf $SHELL_FOLDER/output/trusted_domain/trusted_fw.bin
$CROSS_PREFIX-objdump --source --demangle --disassemble --reloc --wide $SHELL_FOLDER/output/trusted_domain/trusted_fw.elf > $SHELL_FOLDER/output/trusted_domain/trusted_fw.lst
```

## 修改`start.s`（加载`t_domain`固件）

```asm
	.macro loop,cunt
    li		t1,	0xffff
    li		t2,	\cunt
1:
	nop
	addi    t1, t1, -1
	bne		t1, x0, 1b
    li		t1,	0xffff
	addi    t2, t2, -1
	bne		t2, x0, 1b
	.endm

# 一个字一个字的循环加载固件到 DRAM处
	.macro load_data,_src_start,_dst_start,_dst_end
	bgeu	\_dst_start, \_dst_end, 2f
1:
	lw      t0, (\_src_start)
	sw      t0, (\_dst_start)
	addi    \_src_start, \_src_start, 4
	addi    \_dst_start, \_dst_start, 4
	bltu    \_dst_start, \_dst_end, 1b
2:
	.endm

	.section .text
	.globl _start
	.type _start,@function

_start:
	//load opensbi_fw.bin 
	//[0x20200000:0x20400000] --> [0x80000000:0x80200000]
    li		a0,	0x202
	slli	a0,	a0, 20      //a0 = 0x20200000
    li		a1,	0x800
	slli	a1,	a1, 20      //a1 = 0x80000000
    li		a2,	0x802
	slli	a2,	a2, 20      //a2 = 0x80200000
	load_data a0,a1,a2

	//load qemu_sbi.dtb
	//[0x20080000:0x20100000] --> [0x82200000:0x82280000]
    li		a0,	0x2008
	slli	a0,	a0, 16       //a0 = 0x20080000
    li		a1,	0x822
	slli	a1,	a1, 20       //a1 = 0x82200000
    li		a2,	0x8228
	slli	a2,	a2, 16       //a2 = 0x82280000
	load_data a0,a1,a2

	//load trusted_fw.bin
	//[0x20400000:0x20800000] --> [0xb0000000:0xb0400000]
    li		a0,	0x204
	slli	a0,	a0, 20      //a0 = 0x20400000
    li		a1,	0xb00
	slli	a1,	a1, 20      //a1 = 0xb0000000
    li		a2,	0xb04
	slli	a2,	a2, 20      //a2 = 0xb0400000
	load_data a0,a1,a2
	
	// Independent kernel DTB: flash [0x20100000,0x20180000) -> DRAM.
    li a0, 0x20100000
    li a1, 0x82000000
    li a2, 0x82080000
    load_data a0,a1,a2

	//load os.bin
	// [0x20800000,0x20e00000) --> [0x80200000,0x80800000)
	// 笔记更正源码旧注释；实际 li a2,0x808 决定 6 MiB 搬运长度
    li		a0,	0x208
	slli	a0,	a0, 20      //a0 = 0x20800000
    li		a1,	0x802
	slli	a1,	a1, 20      //a1 = 0x80200000
    li		a2,	0x808
	slli	a2,	a2, 20      //a2 = 0x80800000
	load_data a0,a1,a2


    csrr    a0, mhartid
    li		t0,	0x0     
	beq		a0, t0, _no_wait
	loop	0x1000
_no_wait:
    li		a1,	0x822
	slli	a1,	a1, 20       //a1 = 0x82200000
    li	    t0,	0x800
	slli	t0,	t0, 20       //t0 = 0x80000000
    jr      t0

    .end
```


以上为对应文件的完整汇编/链接脚本，以及 trusted 构建节选。trusted 示例直接向 UART2 发送字符后原地循环，没有 OS、调度和 SBI 调用，也没有轮询 THRE；不能据此推导通用可靠串口驱动。其是否在多 hart 配置实际运行，需另行运行验证，本次不据单核测试声称已验证。


> **本章校对记录（本轮）**：用 PMP/实际 Domain 配置替换不适用的 Smmtt 解释，列出 allmem 权限和 hart7 限制。依据：`dts/quard_star_sbi.dts、trusted_domain、lib/utils/fdt/fdt_domain.c、lib/sbi/sbi_domain.c`。验证：DTS 实际编译与单 hart 启动通过；未执行多 hart trusted 域隔离验收。

# 调用 SBI 接口实现控制台输出（创建 OS）

在`untrusted-domain`中运行自己写的操作系统。

## 系统调用

本节讲的是 S→M 的 SBI 调用；后文“实现系统调用”讲 U→S 的 TimerOS 应用接口。两者都使用 ecall，但异常码、目标处理者和调用号约定不同。

下面区分 legacy v0.1 调用与从 v0.2 引入的现代调用约定；SBI 还有后续版本，并非只有两个大版本。为了保持兼容性，SBI 扩展ID`(EID)`和SBI 函数ID`(FID)`被编码为**有符号的 32 位整数**。通过 ID 来调用 SBI 函数。在v0.2版本中，函数调用规则如下：

- 在 S 模式下的软件程序也就是操作系统和 M 模式下的 SBI 之间使用`ecall`作为控制传输指令。
- `a7`寄存器编码`EID`；
- `a6`寄存器编码`FID`；
- 在 SBI 调用期间，除了`a0`和`a1`寄存器（用于返回值）外，所有其他寄存器都必须由被调用方（SBI）保留（这是 SBI 接口的保留要求，具体保存方式由实现决定）。
- SBI函数必须在`a0`和`a1`寄存器中返回一对值，其中`a0`寄存器返回错误代码，类似于返回 C 结构体。
``` c
struct sbiret{
	long error;  // 错误代码
    long value;  // 返回值(额外信息)
}
```

<img src="quard-star/SBI返回类.png" alt="SBI返回类" style="zoom:50%;" />

---

通过`FID`与`EID`共同决定调用什么函数；其中基本拓展函数如下：（EID都为`0x10`）

<img src="quard-star/V1.0SBI函数.png" alt="V1.0SBI函数" style="zoom: 50%;" />

传统的SBI扩展 v0.1与SBI v0.2规范相比，略有不同，其中：

- `a6`寄存器中的的`FID`字段被忽略，因为这些被编码为多个`EID`.
- `a1`寄存器不返回任何值。
- 在SBI调用期间，除`a0`寄存器外的所有寄存器都必须由被调用者（SBI）保留。
- `a0`寄存器返回的值不同于上表，是特定于SBI传统扩展的。
- SBI实现在监管者（操作系统）访问内存时发生的页面和访问故障会被重定向回监管者（操作系统），并且`sepc`寄存器指向故障的`ECALL`指令。

<img src="quard-star/传统SBI指令.png" alt="传统SBI指令" style="zoom:50%;" />

## 修改`ut_domain`的起始地址

修改`untrusted_domain`的下级程序起始地址，`0x80200000`作为OS的起始地址；`next-arg1` 必须是 Loader 已搬运的内核 DTB 地址 `0x82000000`，因为当前内核会验证并解析它，不能任意填值。

``` c
next-arg1 = <0x0 0x82000000>;
next-addr = <0x0 0x80200000>;
```

## 编写 OS

以下统一到现存 `quard-star/os/`。早期仅打印字符串的程序已经演变为完整启动流程，当前函数与构建规则以对应源码为准。

```text
Makefile  os.ld
src/entry.S  src/main.c  src/sbi.c
include/timeros/sbi.h
```
### 编写`entry.s`（入口函数，初始化栈）

**定义栈并初始化`sp`寄存器**！

```asm
     .section .text.entry
     .globl _start
_start:
    la sp, boot_stack_top
    call os_main

    .section .bss.stack
    .globl boot_stack_lower_bound
boot_stack_lower_bound:
    .space 4096 * 16
    .globl boot_stack_top
boot_stack_top:
```
入口不负责显式清 BSS，也未主动保存 a0/a1；`la sp` 和 `call os_main` 保留了这两个参数。当前零初始化依赖 Flash 零填充与 Loader 的固定拷贝窗口，见可执行文件章节；不能笼统写成入口已清 BSS。

### 编写`.c/.h`程序
#### 编写`sbi.h`（定义调用号）

```c
#ifndef TOS_SBI_H__
#define TOS_SBI_H__

enum sbi_ext_id {
	SBI_EXT_0_1_SET_TIMER = 0x0,
	SBI_EXT_0_1_CONSOLE_PUTCHAR = 0x1,
	SBI_EXT_0_1_CONSOLE_GETCHAR = 0x2,
	SBI_EXT_0_1_CLEAR_IPI = 0x3,
	SBI_EXT_0_1_SEND_IPI = 0x4,
	SBI_EXT_0_1_REMOTE_FENCE_I = 0x5,
	SBI_EXT_0_1_REMOTE_SFENCE_VMA = 0x6,
	SBI_EXT_0_1_REMOTE_SFENCE_VMA_ASID = 0x7,
	SBI_EXT_0_1_SHUTDOWN = 0x8,
	SBI_EXT_BASE = 0x10,
	SBI_EXT_TIME = 0x54494D45,
	SBI_EXT_IPI = 0x735049,
	SBI_EXT_RFENCE = 0x52464E43,
	SBI_EXT_HSM = 0x48534D,
	SBI_EXT_SRST = 0x53525354,
	SBI_EXT_PMU = 0x504D55,
};

enum sbi_ext_time_fid {
	SBI_EXT_TIME_SET_TIMER = 0,
};

#define SBI_FID_SET_TIMER		SBI_EXT_TIME_SET_TIMER
/* sbi 返回结构体*/
struct sbiret {
	long error;
	long value;
};

/* SBI 调用封装 (定义见 sbi.c), 在此统一声明, 避免调用方隐式声明 */
void sbi_console_putchar(int ch);
int  sbi_console_getchar(void);




#endif
```
#### 编写`sbi.c`（定义系统调用 API）

本质是通过 S 模式 `ecall` 转发给 OpenSBI。console put/get 使用 legacy EID 1/2，其中 getchar 的返回字节或 -1 在 a0，因此封装取 `ret.error`；这不是现代 SBI error 语义。定时器使用现代 TIME 扩展。

```c
#include <timeros/types.h>
#include <timeros/sbi.h>
struct sbiret sbi_ecall(int ext, int fid, unsigned long arg0,
			unsigned long arg1, unsigned long arg2,
			unsigned long arg3, unsigned long arg4,
			unsigned long arg5)
{
	struct sbiret ret;

    //使用GCC的扩展语法，用于将一个值存储到RISC-V架构中的寄存器a0中。
	register uintptr_t a0 asm ("a0") = (uintptr_t)(arg0);
	register uintptr_t a1 asm ("a1") = (uintptr_t)(arg1);
	register uintptr_t a2 asm ("a2") = (uintptr_t)(arg2);
	register uintptr_t a3 asm ("a3") = (uintptr_t)(arg3);
	register uintptr_t a4 asm ("a4") = (uintptr_t)(arg4);
	register uintptr_t a5 asm ("a5") = (uintptr_t)(arg5);
	register uintptr_t a6 asm ("a6") = (uintptr_t)(fid);
	register uintptr_t a7 asm ("a7") = (uintptr_t)(ext);
	asm volatile ("ecall"
		      : "+r" (a0), "+r" (a1)
		      : "r" (a2), "r" (a3), "r" (a4), "r" (a5), "r" (a6), "r" (a7)
		      : "memory");
	ret.error = a0;
	ret.value = a1;

	return ret;
}


/**
 * sbi_console_putchar() - Writes given character to the console device.
 * @ch: The data to be written to the console.
 *
 * Return: None
 */
void sbi_console_putchar(int ch)
{
	sbi_ecall(SBI_EXT_0_1_CONSOLE_PUTCHAR, 0, ch, 0, 0, 0, 0, 0);
}

/**
 * sbi_console_getchar() - Reads a byte from console device.
 *
 * Returns the value read from console.
 */
int sbi_console_getchar(void)
{
	struct sbiret ret;

	ret = sbi_ecall(SBI_EXT_0_1_CONSOLE_GETCHAR, 0, 0, 0, 0, 0, 0, 0);

	return ret.error;
}

/**
 * sbi_set_timer() - Program the timer for next timer event.
 * @stime_value: The value after which next timer event should fire.
 *
 * Return: None
 */
void sbi_set_timer(uint64_t stime_value)
{
	sbi_ecall(SBI_EXT_TIME, SBI_FID_SET_TIMER, stime_value,
		  0, 0, 0, 0, 0);
}
```
#### 编写`main.c`（系统调用测试程序）

```c
void os_main(reg_t hart, reg_t dtb)
{
   intr_off();
   printk("hello timer os!\n");

   reg_t boot_start = r_mtime();
   int board_error = board_prepare(hart, dtb);
   if (board_error) { printk("board prepare failed: %d\n", board_error); panic("board preparation failed"); }

   // 内存分配器初始化
   frame_alloctor_init();
   
   //初始化内存
   kvminit();

   // 软件同步状态不依赖设备；设备在页表和 trap 就绪后初始化。
   fs_sync_init();
   binit();

   //初始化进程控制块
   procinit();

   //映射内核
   kvminithart();

   //trap初始化
   set_kernel_trap_entry();
   timer_init();
   device_init();
   printk("BOOT_READY dt=%d ticks=%ld timebase=10000000\n", TIMEROS_DEVICE_TREE, (long)(r_mtime()-boot_start));

#ifdef TIMEROS_SCHED_SELFTEST
   selftest_boot(); /* Separate firmware; each suite chooses its disk fixtures. */
#endif

   // 设备中断就绪后再执行磁盘 I/O。
   fs_init();
   load_initproc();
   app_init();

   run_first_task();

}
```
### 编写`os.ld`链接脚本
```ld
OUTPUT_ARCH(riscv)
ENTRY(_start)
BASE_ADDRESS = 0x80200000;
MEMORY
{ 
	ram (rxai!w) : ORIGIN = 0x80200000, LENGTH = 128M
}
SECTIONS
{
    skernel = ORIGIN(ram);    /* 定义内核起始内存地址 */
	.text : {
        *(.text.entry)
        . = ALIGN(4K);
        trampoline = .;
        *(.text.trampoline);
        . = ALIGN(4K);
		_strampoline = .;
		*(.text .text.*)
		. = ALIGN(4K);
		PROVIDE(etext = .);
	} >ram



	.rodata : {
        . = ALIGN(8);
        __driver_init_start = .;
        KEEP(*(.initcall.driver))
        __driver_init_end = .;
        __probe_init_start = .;
        KEEP(*(.initcall.probe))
        __probe_init_end = .;
		*(.rodata .rodata.*)
		. = ALIGN(4K);
	} >ram


	
	.data : {
		*(.sdata .sdata.*)
		*(.data .data.*)
		. = ALIGN(4K);
		PROVIDE(_data_end = .);
	} >ram

	.bss :{
		*(.sbss .sbss.*)
		*(.bss .bss.*)
		*(COMMON)
		. = ALIGN(4K);
	} >ram
	


	PROVIDE(kernelend = .);
}
```
### 编写 makefile 文件

以下是 Makefile 的生产构建部分节选，测试等目标省略。`DEVICE_TREE` 默认 1；切换 0 选择静态资源，具体行为见设备树章节。用户程序存入独立 `fs.img`，不再生成 `link_app.S` 嵌入内核。
```make
CROSS_COMPILE = riscv64-unknown-elf-
CFLAGS = -nostdlib -fno-builtin -mcmodel=medany -g
IRQ_DEBUG ?= 1
DEVICE_TREE ?= 1
ifneq ($(DEVICE_TREE),0)
ifneq ($(DEVICE_TREE),1)
$(error DEVICE_TREE must be 0 or 1)
endif
endif
override CFLAGS += -DTIMEROS_DEVICE_TREE=$(DEVICE_TREE) -I./lib/libfdt
ifneq ($(IRQ_DEBUG),0)
ifneq ($(IRQ_DEBUG),1)
$(error IRQ_DEBUG must be 0 or 1)
endif
endif
override CFLAGS += -DTIMEROS_IRQ_DEBUG=$(IRQ_DEBUG)

GDB = riscv64-unknown-elf-gdb
# riscv64-unknown-elf-gcc 工具链可以同时编译汇编和 C 代码
CC = ${CROSS_COMPILE}gcc
OBJCOPY = ${CROSS_COMPILE}objcopy
OBJDUMP = ${CROSS_COMPILE}objdump

SRCS_ASM = \
	entry.S \
	kerneltrap.S \
	kernel_irq.S \
	switch.S

SRCS_C = \
	sbi.c \
	main.c \
	printk.c \
	trap.c \
	syscall.c \
	string.c \
	app.c \
	timer.c \
	stack.c \
	address.c \
	task.c \
	waitqueue.c \
	irqstate.c \
	mutex.c \
	assert.c \
	vsprintf.c \
	printf.c \
	loader.c \
	virtio_disk.c \
	board.c \
	device.c \
	irq.c \
	uart.c \
	bio.c \
	easyfs.c \
	fs.c

ifeq ($(DEVICE_TREE),1)
SRCS_C += dt.c platform.c initcall.c fdt.c fdt_ro.c fdt_strerror.c
endif

INCLUDE:=-I./include
SRC:=./src
LIB:=./lib

# 将源文件替换为 .o 文件结尾的文件名
OBJS = $(SRCS_ASM:.S=.o)
OBJS += $(SRCS_C:.c=.o)


all: fs-image os.elf

# Update only when the option changes: every object must share the TCB layout.
.PHONY: FORCE
.irq-debug-config: FORCE
	@old=$$(cat $@ 2>/dev/null); if [ "$$old" != "$(IRQ_DEBUG)/$(DEVICE_TREE)" ]; then echo "$(IRQ_DEBUG)/$(DEVICE_TREE)" > $@; fi

$(OBJS): .irq-debug-config $(wildcard include/timeros/*.h) $(wildcard lib/libfdt/*.h)

os.elf: ${OBJS} os.ld
	${CC} ${CFLAGS} -T os.ld -Wl,-Map=os.map -o os.elf $(OBJS)
	${OBJCOPY} -O binary os.elf os.bin

%.o : $(SRC)/%.c
	${CC} ${CFLAGS} $(INCLUDE) -c -o $@ $<

%.o : $(LIB)/%.c
	${CC} ${CFLAGS} $(INCLUDE) -c -o $@ $<

%.o : $(LIB)/libfdt/%.c
	${CC} ${CFLAGS} $(INCLUDE) -c -o $@ $<

%.o : $(SRC)/%.S
	${CC} ${CFLAGS} $(INCLUDE) -c -o $@ $<

build_app:
	$(MAKE) -B -C ./user

mkfs.out: tools/mkfs.c src/easyfs.c include/timeros/easyfs.h
	gcc -std=c11 -Wall -Wextra -I./include tools/mkfs.c src/easyfs.c -o $@

fs-image: build_app mkfs.out
	mkdir -p ../output/disk
	./mkfs.out ../output/disk/fs.img ../output/user/bin

fs-reset: build_app mkfs.out
	mkdir -p ../output/disk
	./mkfs.out ../output/disk/fs.img ../output/user/bin --reset

test_easyfs.out: tools/test_easyfs.c src/easyfs.c include/timeros/easyfs.h
	gcc -std=c11 -Wall -Wextra -I./include tools/test_easyfs.c src/easyfs.c -o $@

fs-test: test_easyfs.out
	./test_easyfs.out
```
### 修改`build.sh`

![添加os的内存·布局](quard-star/添加os的内存·布局.png)

```sh
# 节选 quard-star/build.sh；完整脚本见“移植 OpenSBI”。
# 编译os
if [ ! -d "$SHELL_FOLDER/output/os" ]; then  
mkdir $SHELL_FOLDER/output/os
fi
cd $SHELL_FOLDER/os
# 编译用户程序、easy-fs 镜像和内核
make compile-commands
make
cp $SHELL_FOLDER/os/os.bin $SHELL_FOLDER/output/os/os.bin
make clean




# 合成firmware固件
if [ ! -d "$SHELL_FOLDER/output/fw" ]; then  
mkdir $SHELL_FOLDER/output/fw
fi  
cd $SHELL_FOLDER/output/fw
rm -rf fw.bin
# 填充 32 MiB 的0（笔记更正源码此处的旧注释）
dd of=fw.bin bs=1k count=32k if=/dev/zero   
# # 写入 lowlevel_fw.bin 偏移量地址为 0
dd of=fw.bin bs=1k conv=notrunc seek=0 if=$SHELL_FOLDER/output/lowlevelboot/lowlevel_fw.bin
# 写入 quard_star_sbi.dtb 地址偏移量为 512K，因此 fdt的地址偏移量为 0x80000
dd of=fw.bin bs=1k conv=notrunc seek=512 if=$SHELL_FOLDER/output/opensbi/quard_star_sbi.dtb
# Kernel DTB is independent of the OpenSBI domain/device description.
dtc -I dts -O dtb -o "$SHELL_FOLDER/output/os/quard_star_kernel.dtb" "$SHELL_FOLDER/dts/quard_star_kernel.dts"
dd of=fw.bin bs=1k conv=notrunc seek=1024 if="$SHELL_FOLDER/output/os/quard_star_kernel.dtb"
# 写入 fw_jump.bin 地址偏移量为 2K*1K= 0x200000，因此 fw_jump.bin的地址偏移量为  0x200000
dd of=fw.bin bs=1k conv=notrunc seek=2k if=$SHELL_FOLDER/output/opensbi/fw_jump.bin
# 写入 trusted_domain.bin,地址偏移量为 1K*4K = 0x400000，因此 trusted_domain.bin的地址偏移量为  0x400000
dd of=fw.bin bs=1k conv=notrunc seek=4K if=$SHELL_FOLDER/output/trusted_domain/trusted_fw.bin
# 写入 uboot.bin,地址偏移量为 1K*8K =  0x800000
#dd of=fw.bin bs=1k conv=notrunc seek=8K if=$SHELL_FOLDER/output/uboot/u-boot.bin
# 写入 os.bin,地址偏移量为 1K*8K =  0x800000
dd of=fw.bin bs=1k conv=notrunc seek=8K if=$SHELL_FOLDER/output/os/os.bin


# os/Makefile creates or updates output/disk/fs.img without replacing user files.
```


> **本章校对记录（本轮）**：入口、SBI 封装、链接与构建例子统一到当前 TimerOS。依据：`os/src/entry.S、main.c、sbi.c、os.ld、Makefile、build.sh`。验证：四组合内核链接并进入 shell，核对 a0/a1 和加载窗口。

# 实现系统调用

以应用程序调用`sys_write()`函数为例：传入`fd`, `buf`, `len`等相关信息与系统调用号`__NR_write`，`sys_write()`本质上是`syscall()`系统调用的封装，将系统调用号传入`a7`寄存器，参数传入`a0,a1,a2`寄存器：

``` c
size_t sys_wirte(size_t fd, const char* buf, size_t len)
{
    syscall(__NR_write, fd, buf, len);  // 传入__NR_write系统调用号，在trap_handler中对此调用号进行处理
}
```

随后执行 `ecall` 产生同步异常；当前跳板入口名为 `__alltraps`：

- `csrrw sp, sscratch, sp` 取得当前线程 TrapFrame 的用户页表虚拟地址，先在 **TrapFrame 物理页**中保存通用寄存器和 CSR；这里尚未使用内核栈。
- 从 TrapContext 读入内核 satp、内核栈顶和处理函数，切换页表/栈后跳到无参数的 `trap_handler()`。
- `trap_handler()` 用 `get_current_trap_cx()` 定位保存的现场；用户 ecall 的原因码为 8，先将 sepc 加 4，再调用 `__SYSCALL(cx->a7, cx->a0, cx->a1, cx->a2)`，返回值写回 a0。

本章用户接口源码为 `os/lib/app.c`，内核分派和地址复制在 `os/src/syscall.c`，进程操作在 `os/src/task.c`。编号借用了部分 Linux 名称，但参数和行为是 TimerOS 自己的 ABI，不能视为 Linux 兼容。

## 系统调用号分发

将系统调用号传入到`a7`寄存器，然后将传入的三个参数分别传入到`a0,a1,a2`寄存器，然后调用`ecall`指令进入内核的异常处理程序，调用完成后内核会将返回值放在`a0`寄存器中。

```c
uint64_t syscall(size_t id, reg_t arg1, reg_t arg2, reg_t arg3) {

    register uintptr_t a0 asm ("a0") = (uintptr_t)(arg1);
    register uintptr_t a1 asm ("a1") = (uintptr_t)(arg2);
    register uintptr_t a2 asm ("a2") = (uintptr_t)(arg3);
    register uintptr_t a7 asm ("a7") = (uintptr_t)(id);

    asm volatile ("ecall"
		      : "+r" (a0)
		      : "r" (a1), "r" (a2), "r" (a7)
		      : "memory");
    return a0;
}

uint64_t __SYSCALL(size_t id, reg_t arg1, reg_t arg2, reg_t arg3)
{
    task_exit_if_requested();
    char name[EFS_NAME_MAX + 1];
    switch (id) {
    case __NR_write:
        return syscall_write(arg1, arg2, arg3);
    case __NR_read:
        return syscall_read(arg1, arg2, arg3);
    case __NR_open:
        return user_name(arg1, name) < 0 ? (u64)-1 :
               (u64)(long)fs_open(current_proc(), name, arg2);
    case __NR_close:
        return fs_close(current_proc(), arg1);
    case __NR_sched_yield:
        schedule();
        return 0;
    case __NR_gettimeofday:
        return get_time_us();
    case __NR_exit:
        exit_current_and_run_next(arg1);
        return 0;
    case __NR_clone:
        return __sys_fork();
    case __NR_execve:
        return user_name(arg2, name) < 0 ? (u64)-1 : (u64)(long)exec(name);
    case __NR_waitid:
        return wait();
    case __NR_getpid:
        return current_proc()->pid;
    case __NR_thread_create:
        return thread_create(arg1, arg2, arg3);
    case __NR_gettid:
        return current_thread()->tid;
    case __NR_waittid:
        return waittid(arg1);
    case __NR_thread_exit:
        thread_exit((int)arg1);
        return 0;
    default:
        return (u64)-1;
    }
}
```

## 实现`strlen()`/`memcpy()`

创建`string.c`：

```c
#include <timeros/string.h>
//计算字符串的长度 
size_t strlen(const char *str)
{
    char *ptr = (char *)str;
    while (*ptr != EOS)
    {
        ptr++;
    }
    return ptr - str;
}

//把 lhs 所指向的字符串和 rhs 所指向的字符串进行比较
int strcmp(const char *lhs, const char *rhs)
{
    while (*lhs == *rhs && *lhs != EOS && *rhs != EOS)
    {
        lhs++;
        rhs++;
    }
    return *lhs < *rhs ? -1 : *lhs > *rhs;
}

//将 src 的前 n 个字符拼接到 dest 末尾, 并以 '\0' 结尾
void strncat(char *dest, const char *src, int n)
{
    while (*dest)
    {
        dest++;
    }
    while (n > 0 && *src)
    {
        *dest++ = *src++;
        n--;
    }
    *dest = '\0';
}

// 从存储区 src 复制 n 个字节到存储区 dest。
void* memcpy(void *dest, const void *src, size_t count)
{
    char *ptr = dest;
    while (count--)
    {
        *ptr++ = *((char *)(src++));
    }
    return dest;
}


//复制字符 ch（一个无符号字符）到参数 dest 所指向的字符串的前 n 个字符。
void* memset(void *dest, int ch, size_t count)
{
    char *ptr = dest;
    while (count--)
    {
        *ptr++ = ch;
    }
    return dest;
}
/* Freestanding read-only libfdt support. */
size_t strnlen(const char *s, size_t n) { size_t i=0; while(i<n && s[i]) ++i; return i; }
int memcmp(const void *a, const void *b, size_t n) { const unsigned char *x=a,*y=b; for(size_t i=0;i<n;++i) if(x[i]!=y[i]) return x[i]<y[i]?-1:1; return 0; }
void *memchr(const void *s,int c,size_t n) { const unsigned char *p=s; for(size_t i=0;i<n;++i) if(p[i]==(unsigned char)c) return (void *)(p+i); return 0; }
void *memmove(void *d,const void *s,size_t n) { unsigned char *to=d; const unsigned char *from=s; if((uintptr_t)to<(uintptr_t)from) { for(size_t i=0;i<n;++i) to[i]=from[i]; } else { while(n) { --n; to[n]=from[n]; } } return d; }
char *strrchr(const char *s,int c) { const char *last=0; do { if(*s==(char)c) last=s; } while(*s++); return (char *)last; }
```

## 用户虚拟地址空间 <-> 内核虚拟地址空间（可以优化）

### `user_page()`：查找物理地址

它负责**把单个用户虚拟地址翻译成一个内核可以解引用的指针**，并在翻译的同时完成**权限校验**。可以把它看作 `user_copy` 每页循环里调用的“单页翻译器”。

| 参数       | 含义                                                         |
| :--------- | :----------------------------------------------------------- |
| `va`       | 用户虚拟地址（`user_copy` 里传入的是 `va + done`，即当前页内起点） |
| `write`    | 是否需要**写权限**（1 = 要写该页；0 = 只读）                 |
| `physical` | **输出参数**：成功时写入可直接访问的地址（物理基址 + 页内偏移） |

```c
static int user_page(u64 va, int write, unsigned char **physical)
{
    if (va >= TRAMPOLINE)
        return -1;
    PageTableEntry *pte = find_pte(&current_proc()->pagetable,
                                   floor_virts(virt_addr_from_size_t(va)));
    u64 required = PTE_V | PTE_U | (write ? PTE_W : PTE_R);
    if (!pte || (pte->bits & required) != required) return -1;
    *physical = (unsigned char *)(PTE2PA(pte->bits) + (va & (PAGE_SIZE - 1)));
    return 0;
}
```

### `copy_from_user()`：按页搬运数据到内核虚拟地址

**按页搬运**数据，把用户态虚拟地址的数据搬运到内核的虚拟地址中去：

```c
static int copy_from_user(void *dst, u64 src, size_t len)
{
    size_t done = 0;
    while (done < len) {
        unsigned char *physical;
        if (user_page(src + done, 0, &physical) < 0) return -1;
        size_t n = PAGE_SIZE - ((src + done) & (PAGE_SIZE - 1));
        if (n > len - done) n = len - done;
        memcpy((unsigned char *)dst + done, physical, n);
        done += n;
    }
    return 0;
}
```

### `copy_to_user()`：按页搬运数据到用户虚拟地址

**按页搬运**数据，把内核态虚拟地址的数据搬运到用户的虚拟地址中去：

```c
static int copy_to_user(u64 dst, const void *src, size_t len)
{
    size_t done = 0;
    while (done < len) {
        unsigned char *physical;
        if (user_page(dst + done, 1, &physical) < 0) return -1;
        size_t n = PAGE_SIZE - ((dst + done) & (PAGE_SIZE - 1));
        if (n > len - done) n = len - done;
        memcpy(physical, (const unsigned char *)src + done, n);
        done += n;
    }
    return 0;
}
```

### `user_range()`：检查地址是否合法

 "**预算式预检**"：一次性确认"`[va, va+len)` 这一段用户地址，每一页都合法、都属于用户、权限都够"，但**不搬运任何数据**。

```c
static int user_range(u64 va, size_t len, int write)
{
    if (va >= TRAMPOLINE || len > TRAMPOLINE - va)
        return -1;
    for (u64 page = va & ~(PAGE_SIZE - 1); page < va + len; page += PAGE_SIZE) {
        unsigned char *physical;
        if (user_page(page, write, &physical) < 0) return -1;
    }
    return 0;
}
```

### `user_name()`：读取用户态的字符串

**`user_name`** = "**逐字节读一个 C 字符串**"：从用户态读文件名，遇到 `\0` 停，最多 `EFS_NAME_MAX + 1` 字节。

```c
static int user_name(u64 va, char name[EFS_NAME_MAX + 1])
{
    for (int i = 0; i <= EFS_NAME_MAX; ++i) {
        if (copy_from_user(&name[i], va + i, 1) < 0) return -1;
        if (!name[i]) return i ? 0 : -1;
    }
    return -1;
}
```

## `sys_read()`系统调用

### 通过`fd`区分读取源

依据传入的`fd`不同来区别从哪个文件读取数据。（例如`stdin`标准输入定向为从串口读取数据）

```c
int sys_read(size_t fd ,const char* buf , size_t len)
{
    return syscall(__NR_read,fd,(reg_t)buf, len);
}
```

### `syscall_read()`：读取执行函数

```c
static efs_ssize syscall_read(size_t fd, u64 user, size_t len)
{
    if (fd >= MAX_FD || user_range(user, len, 1) < 0 || fs_lock_interruptible() < 0) return -1;
    int kind = fs_fd_kind_locked(current_proc(), fd);
    if (kind < 0 || !len || kind != FILE_DISK) {
        fs_unlock();
        if (kind < 0) return -1;
        if (!len) return 0;
        if (kind != FILE_STDIN) return -1;
        Device *dev;
        unsigned char byte;
        if ((dev = board_console()) == 0 || char_device_read(dev, &byte, 1) != 1) return -1;
        return copy_to_user(user, &byte, 1) < 0 ? -1 : 1;
    }
    unsigned char buf[EFS_BLOCK_SIZE];
    efs_ssize result = 0;
    size_t done = 0;
    while (done < len) {
        size_t n = len - done;
        if (n > sizeof(buf)) n = sizeof(buf);
        efs_ssize got = fs_read_locked(current_proc(), fd, buf, n);
        if (got < 0) { result = done ? (efs_ssize)done : -1; goto out_read; }
        if (got && copy_to_user(user + done, buf, got) < 0) { result = -1; goto out_read; }
        done += got;
#ifdef TIMEROS_SCHED_SELFTEST
        if (test_fs_chunk_action) test_fs_chunk_action();
#endif
        if ((efs_size)got < n) break;
    }
    result = done;
out_read:
    fs_unlock();
    return result;
}
```

### `fs_read()`：依据`fd`执行读取函数

`fs_read`中依据`fd`来对`read`操作进行分发，当前 `fs_read()` 的字符分支从 `board_console()` 读取；系统调用实际先判别 fd 类型，并在字符等待之前释放 FS 锁：

```c
efs_ssize fs_read(ProcessControlBlock *p, int fd, void *dst, efs_size len)
{
    if (!p || p->exiting) return -1;
    if (fs_lock_interruptible() < 0) return -1;
    int kind = fs_fd_kind_locked(p, fd);
    if (kind == FILE_DISK) {
        efs_ssize n = fs_read_locked(p, fd, dst, len);
        fs_unlock();
        return n;
    }
    fs_unlock();
    if (kind != FILE_STDIN) return -1;
    if (!len) return 0;
    Device *dev;
    dev = board_console();
    if (!dev) return -1;
    long n = char_device_read(dev, dst, len);
    return n < 0 ? -1 : n;
}
```

### 串口读取函数

源码：`quard-star/os/lib/app.c`，以下为 `getchar()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
char getchar()
{
    char data[1];
    sys_read(stdin,data,1);
    return data[0];
}
```

内核输入由 `board_console()` 选中的 UART 设备提供，空缓冲区通过可取消的等待队列阻塞；`uart0_getchar()` 是兼容名称，底层也取 board_console，而不是固定 UART0。

源码：`quard-star/os/src/uart.c`，以下为 `uart0_getchar()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int uart0_getchar(void)
{
    Device *dev;
    u8 byte;
    dev = board_console();
    if (char_device_read(dev, &byte, 1) != 1) return -1;
    return byte;
}
```

### 调用 SBI 读取控制台函数

源码：`quard-star/os/src/sbi.c`，以下为 `sbi_console_getchar()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int sbi_console_getchar(void)
{
	struct sbiret ret;

	ret = sbi_ecall(SBI_EXT_0_1_CONSOLE_GETCHAR, 0, 0, 0, 0, 0, 0, 0);

	return ret.error;
}
```

该封装仍存在，legacy 接口没有输入时可返回 -1。但当前 stdin 路径是 `syscall_read → char_device_read → uart_read`，不调用它。旧的 `__sys_read` SBI 轮询示例已不适用。

## `sys_write()`系统调用

<img src="./assets/sys_write调用链.png" alt="sys_write调用链" style="zoom: 80%;" />



本质是应用层调用 `syscall()`，将 `fd`、`buf`、`len` 分别放入 `a0`、`a1`、`a2`，将系统调用号 `64` 放入 `a7`，然后执行 `ecall`，`__alltraps`保存寄存器，切换 `satp` 到内核页表，再跳转到 `trap_handler()`。`trap_handler()`识别用户态 `ecall`，将保存的寄存器参数交给 `__SYSCALL()`，分发器找到 `__NR_write` 后调用 `syscall_write(fd, buf, len)`：

```c
uint64_t sys_write(size_t fd, const char* buf, size_t len)
{
    return syscall(__NR_write,fd,(reg_t)buf, len);
}
```

#### `syscall_write()`：写入执行函数

```c
static efs_ssize syscall_write(size_t fd, u64 user, size_t len)
{
    unsigned char buf[EFS_BLOCK_SIZE];
    if (fd >= MAX_FD || user_range(user, len, 0) < 0 || fs_lock_interruptible() < 0) return -1;
    int kind = fs_fd_kind_locked(current_proc(), fd);
    if (kind < 0 || !len || kind != FILE_DISK) {
        fs_unlock();
        if (kind < 0) return -1;
        if (!len) return 0;
        if (kind != FILE_STDOUT) return -1;
        size_t done = 0;
        while (done < len) {
            size_t n = len - done;
            if (n > sizeof(buf)) n = sizeof(buf);
            if (copy_from_user(buf, user + done, n) < 0) return -1;
            for (size_t i = 0; i < n; ++i) sbi_console_putchar(buf[i]);
            done += n;
        }
        return done;
    }
    efs_ssize result = 0;
    size_t done = 0;
    while (done < len) {
        size_t n = len - done;
        if (n > sizeof(buf)) n = sizeof(buf);
        if (copy_from_user(buf, user + done, n) < 0) { result = -1; goto out_write; }
        efs_ssize put = fs_write_locked(current_proc(), fd, buf, n);
        if (put < 0) { result = done ? (efs_ssize)done : -1; goto out_write; }
        done += put;
#ifdef TIMEROS_SCHED_SELFTEST
        if (test_fs_chunk_action) test_fs_chunk_action();
#endif
        if ((efs_size)put < n) break;
    }
    result = done;
out_write:
    fs_unlock();
    return result;
}
```

#### `fs_write()`：依据`fd`执行写入函数

```c
efs_ssize fs_write(ProcessControlBlock *p, int fd, const void *src, efs_size len)
{
    if (!p || p->exiting) return -1;
    if (fs_lock_interruptible() < 0) return -1;
    int kind = fs_fd_kind_locked(p, fd);
    if (kind == FILE_DISK) {
        efs_ssize n = fs_write_locked(p, fd, src, len);
        fs_unlock();
        return n;
    }
    fs_unlock();
    if (kind != FILE_STDOUT) return -1;
    const unsigned char *buf = src;
    for (efs_size i = 0; i < len; ++i) sbi_console_putchar(buf[i]);
    return len;
}
```

#### 调用 SBI 写入控制台函数

``` c
void sbi_console_putchar(int ch)
{
	sbi_ecall(SBI_EXT_0_1_CONSOLE_PUTCHAR, 0, ch, 0, 0, 0, 0, 0);
}
```



## `sys_fork()`系统调用

`sys_fork()` 是一次**复制父进程地址空间并创建子进程主线程，并让父子进程从同一个位置继续执行**的操作。用户态 `sys_fork()` 发出编号为 `__NR_clone` 的 `ecall`，内核将它分派给 `__sys_fork()`。

```c
int sys_fork()
{
    return syscall(__NR_clone,0,0,0);
}
```

`__sys_fork()` **只支持由进程中唯一存活的 TID 0 线程调用**；如果还有其他线程（包括尚未回收的线程），返回 `-1`。

```c
static int sole_main_thread(ProcessControlBlock *p)
{
    if (current_thread()->tid != 0 || p->live_threads != 1) return 0;
    for (int i = 0; i < MAX_THREADS; i++)
        if (tasks[i].process == p && &tasks[i] != current_thread()) return 0;
    return 1;
}
```

### `allocproc`：子进程分配`PID`

调用 `allocproc()`，为**子进程分配新 `PID`、新 PCB 和新用户页表**：

``` c
// 为新进程分配 PID、页表
ProcessControlBlock *child = allocproc();
if (!child) return -1;
```

### 复制`PID`中记录的信息

然后复制父进程记录的**ELF 映射区结束范围、栈基址和入口地址**，并设置父子关系：

``` c
// 子进程继承父进程的 ELF 映射区结束地址（页对齐）
child->base_size = parent->base_size;
// 用户栈起始地址
child->ustack_base = parent->ustack_base;
// 入口函数地址
child->entry = parent->entry;
// 设置父子关系
child->parent = parent;
```

### 按页复制可加载段

把父进程的可加载的段进行复制和映射：

- 首先**逐页**遍历父进程用户地址空间 [0, base_size)；
- 通过`PTE`和页表**找到每页对应的物理地址**和页属性；
- 分配一页新的内存，通过`memcpy`函数**把父进程页的内容复制到子进程当前分配的页中**； 
- 在子进程的页表下，映射一页的虚拟地址和分配的物理地址；

```c
int uvmcopy(PageTable* old, PageTable* new, u64 sz)
{
    PageTableEntry* pte;
    u64 i;
    u8 flags;

    for (i = 0; i < sz; i+=PAGE_SIZE)
    {
        VirtPageNum vpn = floor_virts(virt_addr_from_size_t(i));
        pte = find_pte(old,vpn);

        if (pte != 0)
        {
            /* 将PTE 转换为物理地址*/
            u64 phyaddr = PTE2PA(pte->bits);
            /* 得到PTE的映射 flags */
            flags = PTE_FLAGS(pte->bits);
            /* 分配一页内存 */
            PhysPageNum ppn = kalloc();
            if (!ppn.value) return -1;
            u64 paddr = phys_addr_from_phys_page_num(ppn).value;
            /* 拷贝内存 */
            memcpy((void*)paddr,(void*)phyaddr,PAGE_SIZE);

            /* 映射内存 */
            if (PageTable_try_map(new, i, paddr, flags & ~PTE_V) < 0) {
                kfree(ppn);
                return -1;
            }
        }
    }
    return 0;
}
```

### **给子进程创建线程**

分配子进程的 0 号线程的用户栈、内核栈和 TrapContext。

``` c
// make_thread() 给子进程创建 TID 0，
TaskControlBlock *newt = make_thread(child, child->entry, 0, 0);
if (!newt) {
    freeproc(child);
    return -1;
}
```

### 复制父线程的用户栈和`TrapContext`

完整 fork 实现如下。它先拿 FS 锁，创建独立页表与物理页，最后设置父子关系并克隆 fd 引用；失败时回滚未启动的子进程。

源码：`quard-star/os/src/task.c`，以下为 `__sys_fork()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int __sys_fork(void)
{
    ProcessControlBlock *parent = current_proc();
    TaskControlBlock *old = current_thread();
    if (parent->exiting || !sole_main_thread(parent)) return -1;
    if (fs_lock_interruptible() < 0) return -1;
    ProcessControlBlock *child = allocproc();
    if (!child) { fs_unlock(); return -1; }
    child->base_size = parent->base_size;
    child->ustack_base = parent->ustack_base;
    child->entry = parent->entry;
    if (uvmcopy(&parent->pagetable, &child->pagetable, child->base_size) < 0) {
        discard_unstarted(child);
        fs_unlock();
        return -1;
    }
    TaskControlBlock *newt = make_thread(child, child->entry, 0, 0);
    if (!newt) { discard_unstarted(child); fs_unlock(); return -1; }
    PageTableEntry *src = find_pte(&parent->pagetable,
        floor_virts(virt_addr_from_size_t(old->ustack - PAGE_SIZE)));
    PageTableEntry *dst = find_pte(&child->pagetable,
        floor_virts(virt_addr_from_size_t(newt->ustack - PAGE_SIZE)));
    memcpy((void *)PTE2PA(dst->bits), (void *)PTE2PA(src->bits), PAGE_SIZE);
    memcpy((void *)newt->trap_cx_paddr, (void *)old->trap_cx_paddr, sizeof(TrapContext));
    ((TrapContext *)newt->trap_cx_paddr)->a0 = 0;
    ((TrapContext *)newt->trap_cx_paddr)->kernel_sp = newt->kstack;
    child->parent = parent;
    fs_fd_clone_locked(child, parent);
    fs_unlock();
    return child->pid;
}
```

### 为什么父子返回值不同，却从同一位置继续？

> 父线程走完当前这次内核调用，子线程跳过父线程的内核调用过程，直接从复制好的用户态现场开始。

复制 `TrapContext` 时，父线程的 `sepc` 已指向 `ecall` **之后**；因此子线程恢复用户态后也从 `sys_fork()` 后面继续。内核显式把**子线程** `TrapContext` 的 `a0` 设为 `0`，而 `__sys_fork()` 向**父线程**返回子 PID，由 Trap 处理器写入父线程的 `a0`。

```text
同一条 ecall 之后
├─ 父进程：sys_fork() 返回子 PID
└─ 子进程：sys_fork() 返回 0
```

子线程的**内核 `TaskContext` 没有从父线程复制**：`make_thread()` 已将其初始化为“首次调度时进入 `trap_return`”。调度器选中子线程后，它会用子进程的用户页表和刚复制的用户 TrapContext 恢复现场。

## `sys_exec()`系统调用

用户程序调用 `sys_exec("user_shell")` 时，`sys_exec` 把系统调用号 `221` 放入 RISC-V 的 `a7`，把程序名指针放入 `a1`，然后执行 `ecall`。

```c
int sys_exec(char* name)
{
    return syscall(__NR_execve,0,(reg_t)name,0);
}
```

陷入内核后，`trap_handler()`先将保存的 `sepc` 加 4，跳过 `ecall` 指令；`__SYSCALL()`再按调用号分派。分派器用 `user_name(arg2, name)` 逐字节复制有界程序名，再调用 `exec(name)`，不是直接解引用用户地址。

```c
/* 节选 os/src/syscall.c::__SYSCALL 的 exec 分支 */
case __NR_execve:
    return user_name(arg2, name) < 0 ? (u64)-1 : (u64)(long)exec(name);
```

### 依据`app_name`查找 ELF 文件

当前从 easy-fs 根目录按名字 `efs_lookup()` 获取 inode，再调用 `load_elf()`；旧的 `AppMetadata/get_app_data_by_name()` 内嵌应用表不参与现有实现。此段查找在 FS 锁下完成。

### 替换应用程序

源码：`quard-star/os/src/task.c`，以下为 `exec()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int exec(const char *name)
{
    ProcessControlBlock *p = current_proc();
    TaskControlBlock *t = current_thread();
    if (p->exiting || !sole_main_thread(p) || fs_lock_interruptible() < 0) return -1;
    LoadedImage image = {0};
    efs_u32 inode;
    int loaded = -1;
    if (efs_lookup(fs_instance(), name, &inode) == 0 &&
        new_pagetable(&image.pagetable) == 0)
        loaded = load_elf(inode, &image);
    fs_unlock(); /* No full image rollback, stack work or commit under FS. */
    if (loaded < 0) goto fail_image;
#ifdef TIMEROS_SCHED_SELFTEST
    if (test_exec_stack_action) test_exec_stack_action();
#endif

    u64 new_stack = image.ustack_base + PAGE_SIZE;
    PhysPageNum stack_page = {.value = 0};
    bool stack_mapped = false, trap_mapped = false;
    stack_page = kalloc();
    if (!stack_page.value || new_stack + PAGE_SIZE >= t->trap_cx_va) goto fail_stack;
    if (PageTable_try_map(&image.pagetable, new_stack,
            phys_addr_from_phys_page_num(stack_page).value, PTE_R | PTE_W | PTE_U) < 0)
        goto fail_stack;
    stack_mapped = true;
    if (PageTable_try_map(&image.pagetable, t->trap_cx_va,
            t->trap_cx_paddr, PTE_R | PTE_W) < 0) goto fail_stack;
    trap_mapped = true;
#ifdef TIMEROS_SCHED_SELFTEST
    if (test_exec_precommit_action && test_exec_precommit_action()) goto fail_stack;
#endif
    if (t->exit_requested) goto fail_stack;
    PageTable old_pt = p->pagetable;
    u64 old_size = p->base_size, old_stack = t->ustack - PAGE_SIZE;
    p->pagetable = image.pagetable;
    p->base_size = image.base_size;
    p->ustack_base = image.ustack_base;
    p->entry = image.entry;
    t->ustack = new_stack + PAGE_SIZE;
    TrapContext *cx = (TrapContext *)t->trap_cx_paddr;
    memset(cx, 0, sizeof(*cx));
    cx->sstatus = (r_sstatus() & ~SSTATUS_SPP) | SSTATUS_SPIE;
    cx->sepc = p->entry;
    cx->sp = t->ustack;
    cx->kernel_satp = kernel_satp;
    cx->kernel_sp = t->kstack;
    cx->trap_handler = (u64)trap_handler;
    uvmunmap(&old_pt, floor_virts(virt_addr_from_size_t(old_stack)), 1, 1);
    uvmunmap(&old_pt, floor_virts(virt_addr_from_size_t(t->trap_cx_va)), 1, 0);
    proc_freepagetable(&old_pt, old_size);
    return 0;

fail_stack:
    if (trap_mapped)
        uvmunmap(&image.pagetable, floor_virts(virt_addr_from_size_t(t->trap_cx_va)), 1, 0);
    if (stack_mapped)
        uvmunmap(&image.pagetable, floor_virts(virt_addr_from_size_t(new_stack)), 1, 1);
    else if (stack_page.value) kfree(stack_page);
fail_image:
    if (image.pagetable.root_ppn.value) proc_freepagetable(&image.pagetable, image.base_size);
    return -1;
}
```

`exec()` 只允许唯一存活且无其他未回收线程的 TID 0 调用。它先在临时 LoadedImage 中加载 ELF，建立新栈和对现有 TrapFrame 的借用映射，检查退出请求后再提交。提交前任何失败都只清理新映射，旧程序继续运行并得到 -1；借用的 TrapFrame 必须以 do_free=0 解除，不能误释放。

提交后重置同一 TrapContext 的用户 PC、SP 和内核字段，释放旧用户映射；PID、当前 TCB 和 fd 仍属于同一进程。没有实现 argv/envp。`load_elf()` 的段验证与零页策略见内存管理章节。

## `sys_exit()`系统调用

此系统调用目的是：**退出当前进程**。

把退出码放入`a0`，通过`ecall`进入内核态。系统调用分派随后调用`void exit_current_and_run_next(u64 exit_code)`。

```c
int sys_exit(u64 exit_code)
{
    return syscall(__NR_exit,exit_code,0,0);
}
```

### 如果是 0 号进程

PID 0 充当 init/shell，整体退出请求禁止针对它；最后一个线程退出也会 panic，避免失去收养孤儿和回收子进程的主体。普通子进程整体退出由以下函数发起：

源码：`quard-star/os/src/task.c`，以下为 `exit_current_and_run_next()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
void exit_current_and_run_next(u64 exit_code)
{
    intr_off();
    TaskControlBlock *self = current_thread();
    mutex_assert_unheld(self);
    irq_assert_thread_clean(self);
    request_process_exit(self->process, (int)exit_code);
    thread_exit(self->process->exit_code);
}
```

### 把尚未退出的线程标记为`Zombie`

当前实现先 **请求退出**，不是直接把所有兄弟线程改成 Zombie。首次请求保存进程退出码，对各活线程置 `exit_requested` 并中断可取消等待；持有资源或有在途磁盘请求的线程完成操作、解锁后在安全边界响应。以下分别是请求函数和单线程完成退出的实现：

源码：`quard-star/os/src/task.c`，以下为 `request_process_exit()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static void request_process_exit(ProcessControlBlock *p, int code)
{
    assert(!intr_get() && !in_hard_interrupt() && p && p->used && p->pid != 0);
    if (p->zombie) return;
    if (!p->exiting) { p->exiting = true; p->exit_code = code; }
    for (int i = 0; i < MAX_THREADS; ++i)
        if (tasks[i].process == p && tasks[i].task_state != Zombie) {
            tasks[i].exit_requested = true;
            wait_queue_interrupt(&tasks[i]);
        }
}
```

源码：`quard-star/os/src/task.c`，以下为 `thread_exit()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
void thread_exit(int code)
{
    intr_off();
    TaskControlBlock *t = current_thread();
    ProcessControlBlock *p = t->process;
    mutex_assert_unheld(t);
    irq_assert_thread_clean(t);
    assert(t->task_state == Running && !t->wait_entry && !t->wait_interruptible);
    if (p->pid == 0 && p->live_threads == 1) panic("init exiting");
    if (p->exiting) code = p->exit_code;
    if (p->live_threads == 1) {
        /* Keep this thread Running/live while final close sleeps on FS.
         * Parents cannot observe Zombie or free this active kernel stack. */
        fs_fd_close_all(p);
        mutex_assert_unheld(t);
        irq_assert_thread_clean(t);
        p->cleanup_done = true;
        children_proc_clear(p);
    }
    if (p->exiting) code = p->exit_code; /* Request may arrive during final close. */
    t->exit_code = code;
    t->task_state = Zombie;
    --p->live_threads;
    if (!p->live_threads) {
        assert(p->cleanup_done);
        if (!p->exiting) p->exit_code = code;
        p->zombie = true;
        if (p->parent) wake_all(&p->parent->child_exit_wait);
    }
    schedule();
    panic("thread_exit returned");
}
```

最后一个线程先关闭 fd、收养子进程，清理完成后才发布进程 Zombie 并唤醒父进程。这样父进程不会回收一个仍在做最终清理的内核栈。

### 调用`schedule()`切换可运行线程

退出线程设为 Zombie 后调用 `schedule()`，不会再次被选择；资源由另一个线程执行 wait/reap 回收。没有 Ready 线程时进入 idle，不能把 Blocked 或 Zombie 临时当成可运行线程。完整调度器见调度章节。

## `sys_waitpid()`系统调用

``` c
#define __NR_waitid 95

/* 等待任一子进程退出, 返回其 pid */
int sys_waitpid()
{
    return syscall(__NR_waitid,0,0,0);
}


case __NR_waitid:
    return __sys_wait();


int __sys_wait()
{
    return wait();
}
```

### 遍历进程表，找到僵尸子进程

源码：`quard-star/os/src/task.c`，以下为 `wait()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int wait(void)
{
    assert(!in_hard_interrupt() && current_thread() && !current_thread()->held_count);
    ProcessControlBlock *p = current_proc();
    reg_t sie = irq_save();
    int result = -1;
    for (;;) {
        if (current_thread()->exit_requested) break;
        bool havekids = false;
        for (int i = 0; i < MAX_TASKS; i++) {
            ProcessControlBlock *child = &processes[i];
            if (!child->used || child->parent != p) continue;
            havekids = true;
            if (child->zombie) {
                result = child->pid;
                freeproc(child);
                goto out_wait;
            }
        }
        if (!havekids) break;
#ifdef TIMEROS_SCHED_SELFTEST
        if (test_wait_before_sleep_action) test_wait_before_sleep_action();
#endif
        if (sleep_on_interruptible(&p->child_exit_wait) < 0) break;
    }
out_wait:
    irq_restore(sie);
    return result; /* Cancellation unwinds to the caller's safe boundary. */
}
```

`sys_waitpid()` 无参数，等待任意子进程，成功返回回收的 **PID**；无子进程或取消返回 -1。有活子进程时在 `child_exit_wait` 队列阻塞，唤醒后重新检查，不以循环 yield 轮询。它不返回退出码，也不能指定某个 PID。

### 删除进程

源码：`quard-star/os/src/task.c`，以下为 `freeproc()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
void freeproc(ProcessControlBlock *p)
{
    if (!p || !p->used || p == current_proc()) panic("freeproc: active");
    reg_t sie = irq_save();
    for (int i = 0; i < MAX_THREADS; i++)
        if (tasks[i].process == p) mutex_assert_unheld(&tasks[i]);
    assert(p->zombie && p->cleanup_done && p->live_threads == 0);
    for (int i = 0; i < MAX_THREADS; i++)
        if (tasks[i].process == p) {
            irq_assert_thread_clean(&tasks[i]);
            assert(tasks[i].task_state == Zombie);
            assert(!tasks[i].wait_entry && !tasks[i].wait_queue && !tasks[i].wait_interruptible);
        }
    assert(list_empty(&p->child_exit_wait.head));
    for (int i = 0; i < MAX_FD; ++i) assert(!p->fds[i]);
    for (int i = 0; i < MAX_THREADS; i++)
        if (tasks[i].process == p) reap_thread(&tasks[i]);
    proc_freepagetable(&p->pagetable, p->base_size);
    memset(p, 0, sizeof(*p));
    irq_restore(sie);
}
```

## `sys_waittid()`系统调用

``` c
int sys_waittid(int tid) { return (int)syscall(__NR_waittid, tid, 0, 0); }


    case __NR_waittid:
        return waittid(arg1);
```

### 遍历线程表，找到当前进程的`TID`线程

TID 属于进程内部，必须同时匹配 `t->process`；它与全局 tasks[] 槽号不同。`waittid` 仍是非阻塞查询：未结束返回 -2，无效/自身返回 -1；已结束则回收并返回线程退出码。

源码：`quard-star/os/src/task.c`，以下为 `waittid()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int waittid(u64 tid)
{
    ProcessControlBlock *p = current_proc();
    if (tid >= MAX_THREADS || tid == (u64)current_thread()->tid || !p->tid_used[tid])
        return -1;
    for (int i = 0; i < MAX_THREADS; i++) {
        TaskControlBlock *t = &tasks[i];
        if (t->process != p || (u64)t->tid != tid) continue;
        if (t->task_state != Zombie) return -2;
        int code = t->exit_code;
        reap_thread(t);
        return code;
    }
    return -1;
}
```

### 删除线程

源码：`quard-star/os/src/task.c`，以下为 `reap_thread()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static void reap_thread(TaskControlBlock *t)
{
    ProcessControlBlock *p = t->process;
    if (!p || t == current_thread()) panic("reap running thread");
    reg_t sie = irq_save();
    mutex_assert_unheld(t);
    irq_assert_thread_clean(t);
    assert(t->task_state == Zombie);
    assert(!t->wait_entry && !t->wait_queue && !t->wait_interruptible);
    wait_queue_remove(t);
    u64 stack_bottom = t->ustack - PAGE_SIZE;
    uvmunmap(&p->pagetable, floor_virts(virt_addr_from_size_t(stack_bottom)), 1, 1);
    uvmunmap(&p->pagetable, floor_virts(virt_addr_from_size_t(t->trap_cx_va)), 1, 1);
    uvmunmap(&kernel_pagetable, floor_virts(virt_addr_from_size_t(t->kstack - PAGE_SIZE)), 1, 1);
    sfence_vma();
    p->tid_used[t->tid] = false;
    memset(t, 0, sizeof(*t));
    irq_restore(sie);
}
```

## 用户态 printf 实现

用户 `printf()` 用 `os/lib/vsprintf.c` 格式化，再调用 `sys_write(stdout,...)`。内核 stdout 分支逐字节调用 `sbi_console_putchar()`，并不经过 `printk()`。内核 `printk()` 是另一条共享格式化器的日志接口。

源码：`quard-star/os/lib/printf.c`，以下为 `printf()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int printf(const char* s, ...)
{
	int res = 0;
	va_list vl;
	va_start(vl, s);
	res = vprintf(s, vl);
	va_end(vl);
	return res;
}
```

两个文件各有静态 1000 字节输出缓冲区；用户 vprintf 当前没有与内核相同的长度保护，也没有提供多线程重入保证，不能把它写成完整安全的 libc printf。

# I/O 设备管理

## 设备树

本项目的机器是自定义的 **quard-star**，普通运行参数为 `-M quard-star -smp 1 -m 1G`；`-cpu` 选择 CPU 类型，`-smp` 指定数量。不能套用 QEMU `virt` 自动生成 DTB 的行为：本板的 RAM 固定分配 1 GiB，两份设备树由 `quard-star/dts/` 的手写 DTS 编译，板级代码没有替我们生成它们。

<img src="./assets/典型设备树.png" alt="典型设备树" style="zoom:80%;" />

### DTS、DTB 与内核节点树

DTS 是硬件描述的文本源码，DTB/FDT blob 是编译后的二进制格式。TimerOS 再把 DTB 展开成可遍历的 `DtNode/DtProperty` 节点树；三者不能都叫“文本文件”。DT 描述硬件和启动约定，本身不会创建 QEMU 设备，也不会改变实际接线。

规范中的 `reg` cell 数量由父节点规定，`compatible` 可为按具体到通用顺序排列的字符串列表，`phandle` 标识节点引用；DTS 的 `label:` 是源码标签，`&label` 可被 dtc 编为 phandle，不能假设标签名就是内核路径或 alias。规范入口：[DTSpec 设备树基础](https://devicetree-specification.readthedocs.io/en/stable/devicetree-basics.html)、[DTB 二进制布局](https://devicetree-specification.readthedocs.io/en/stable/flattened-format.html)。

| 表示 | 本项目位置 | 使用者与职责 |
| --- | --- | --- |
| SBI DTS → SBI DTB | `dts/quard_star_sbi.dts` → `output/opensbi/quard_star_sbi.dtb` | OpenSBI 解析 CPU、UART、PLIC/CLINT 和 Domain；输入地址 `0x82200000` |
| 内核 DTS → 内核 DTB | `dts/quard_star_kernel.dts` → `output/os/quard_star_kernel.dtb` | TimerOS 的单 hart Sv39、PLIC、UART0/1、VirtIO 和控制台/磁盘别名；输入地址 `0x82000000` |
| DTB 副本与节点树 | `os/src/dt.c` 的 owned_blob、arena、tree | 内核拥有并保留整个启动期，查询不依赖原输入缓冲区继续存在 |

SBI 树列出八个 hart、mmu-type 为 sv48，不能据此认定 TimerOS 开启 Sv48 或普通脚本已经创建八核。内核树只描述 hart0、mmu-type 为 sv39，实际页表模式还由内核 MAKE_SATP 实现决定。

### 从构建到入口参数

以下是 `quard-star/build.sh` 中 DT 相关命令节选，SHELL_FOLDER 为内层 `quard-star/` 的绝对路径，目录准备等省略：

```sh
dtc -I dts -O dtb -o "$SHELL_FOLDER/output/opensbi/quard_star_sbi.dtb" "$SHELL_FOLDER/dts/quard_star_sbi.dts"
dtc -I dts -O dtb -o "$SHELL_FOLDER/output/os/quard_star_kernel.dtb" "$SHELL_FOLDER/dts/quard_star_kernel.dts"
dd of=fw.bin bs=1k conv=notrunc seek=512 if="$SHELL_FOLDER/output/opensbi/quard_star_sbi.dtb"
dd of=fw.bin bs=1k conv=notrunc seek=1024 if="$SHELL_FOLDER/output/os/quard_star_kernel.dtb"
```

`fw.bin` 是 32 MiB 的 pFlash 原始镜像，物理基址 `0x20000000`。固件偏移、Flash 地址、DRAM 地址是三个不同的数：

| DTB | 文件偏移 | Flash 地址 | Loader 目标窗口 |
| --- | --- | --- | --- |
| OpenSBI | `0x80000` | `0x20080000` | `[0x82200000,0x82280000)` |
| TimerOS | `0x100000` | `0x20100000` | `[0x82000000,0x82080000)` |

`boot/start.s` 用 load_data 每次 4 字节拷贝固定的 512 KiB 窗口；不是 dtc 直接把 DTB 放到 DRAM，也不是 Loader 将 DTS 解析成节点。

```text
Loader: a0=mhartid, a1=0x82200000 → OpenSBI @0x80000000
  fw_platform_init(arg0..arg4): arg1 为 SBI DTB，返回原 arg1
  domains_init: fdt_domains_populate(fdt_get_address())
  untrusted-domain: next-addr=0x80200000, next-mode=1, next-arg1=0x82000000
  final_init(cold): 对 scratch 下一阶段参数指向的内核树做 fixup
  sbi_hart_switch_mode: a0=hartid, a1=next_arg1，mret → S
TimerOS entry.S: 设置 sp，call os_main(hart, dtb)
  board_prepare → dt_load → 注册驱动 → platform_prepare → 绑定资源
```

`FW_JUMP_ADDR=0` 不覆盖上述 Domain 的有效下一跳。OpenSBI 接收树和交给内核的树在本项目中是两个独立缓冲区；不能把固件 FDT fixup 和 TimerOS 的 unflatten 当成同一过程。

### DTB 副本、校验和展开

源码为 `os/include/timeros/dt.h`、`os/src/dt.c`，解析原语来自仓库随附的只读 libfdt。`board_prepare()` 先检查入口 DTB 8 字节对齐、位于内核可访问 DRAM，并保证读 64 KiB 不越过 PHYSTOP；地址 0、Flash 或越界地址不会直接解引用。

`dt_load(blob, bytes)` 的顺序：

1. 清空树元数据，读取 header 中的大端 totalsize，拒绝超出输入长度或 64 KiB 上限的 blob。
2. 先复制 totalsize 字节到内核 `owned_blob`，再对副本执行 `fdt_check_full()`，检查整体结构与边界；这不是签名认证或校验和验证。
3. 第一次 `unflatten(true)` 只计算节点和属性结构所需 arena，检查深度/容量；第二次实际建立 parent、child、sibling、全节点 next 链与属性链，比较用量并检查边界哨兵。
4. 拒绝同节点重复属性，以及无效、重复、长度错误或 `phandle/linux,phandle` 不一致的引用标识；失败返回负错误码，调用方停止使用该树。

容量限制为 **blob 64 KiB、arena 128 KiB、深度编号小于 32**，不是动态无限扩容。节点/属性结构放在 arena，属性名、值和节点名仍引用 owned_blob；它们具有启动期生命周期。没有运行期热插拔、overlay、卸载、引用计数或修改树接口；重新调用 dt_load 也不能保持旧查询指针有效。

结构节选（成员含义与源码一致，类型依赖见 dt.h）：

```c
typedef struct dt_property {
    const char *name;
    const void *value;
    unsigned length;
    struct dt_property *next;
} DtProperty;
typedef struct dt_node {
    const char *name;
    u32 phandle;
    struct dt_node *parent, *child, *sibling, *next;
    DtProperty *properties;
} DtNode;
```

### 属性、路径、别名与 phandle 查询

| 接口（`dt.h/dt.c`） | 实际语义 |
| --- | --- |
| `dt_property(node,name)` | 返回属性描述，缺失返回空指针；value 是原始字节 |
| `dt_read_u32 / dt_read_u32_array` | 检查长度/索引，按大端读取 32 位 cell，0 成功、负值失败 |
| `dt_read_string / dt_string_at` | 读取首字符串或列表第 index 项，校验终止符，不能把任意属性当字符串 |
| `dt_read_bool` | 属性存在即为真，适用于 DTS 的 `interrupt-controller;` 等存在性标记 |
| `dt_find_path` | 按绝对路径逐级匹配完整节点名，包含 @unit-address |
| `dt_resolve_path` | 绝对路径或 `/aliases` 中的别名；去掉输入的 `:options` 后查路径，长度受 256 字节临时数组限制 |
| `dt_find_phandle` | 按非零、非 0xffffffff 的 ID 查节点；不是按字符串标签查询 |
| `dt_available` | 本节点及祖先的 status 缺失或为 ok/okay 才可用；disabled 或坏字符串使其不可用 |

下面是查询示意，依赖成功的 dt_load，不是独立应用程序：

```c
DtNode *chosen = dt_find_path("/chosen");
const char *path;
if (dt_read_string(chosen, "stdout-path", &path) == 0) {
    DtNode *console_node = dt_resolve_path(path);
    /* 检查 console_node 和 dt_available() 后再使用。 */
}
DtNode *serial = dt_resolve_path("serial0");
/* reg/interrupt-parent 等应使用 dt_get_reg()/dt_get_irq() 继续解析。 */
```

默认 `/chosen/stdout-path` 是 `/soc/uart@10000000:115200n8`，路径解析器仅去掉后缀，**不会解析后缀并据此设置波特率**。非控制台 UART 的参数来自 `clock-frequency/current-speed`；控制台保留固件线路设置。

### compatible 匹配、资源与 initcall/probe

`os/include/timeros/platform.h` 区分两层：PlatformDriver 用 DtMatch 表匹配节点；Device/Driver 则提供字符/块设备操作。`platform_match()` 按节点 compatible 列表顺序，逐个查已注册驱动的匹配表，不通过驱动名字兜底。

| 节点 compatible | 平台驱动 | probe 后的作用 |
| --- | --- | --- |
| `riscv,plic0` | board.c 的 plic_driver | 初始化公共 IRQ 控制器 |
| `ns16550a` | uart.c 的 uart_platform_driver | 注册/初始化字符 Device，绑定 UART 私有实例 |
| `virtio,mmio` | virtio_disk.c 的 virtio_platform_driver | 注册/初始化根块设备 Device |

注册函数通过 `DRIVER_INITCALL` 放入 `.initcall.driver`，probe 入口通过 `PROBE_INITCALL` 放入 `.initcall.probe`；`os.ld` 用 KEEP 保留，`initcall.c` 在指定启动阶段遍历函数指针。它不是 ELF 构造函数自动执行机制，也不依赖源码目录的遍历顺序。

```text
os_main（SIE=0）
  board_prepare
    dt_load → 检查根 compatible=riscv-quard-star
    initcall_run_drivers → 注册 PLIC/UART/VirtIO 匹配表
    platform_prepare → 枚举、匹配、解析并检查资源；此时不 probe 设备
    prepare_devices → 别名/控制台绑定，建立 BoardResource 与 Device
  frame_alloctor_init → kvminit（按相同资源快照映射 MMIO）
  fs_sync_init → binit → procinit → kvminithart
  set_kernel_trap_entry → timer_init → device_init
    board_probe → initcall_run_probes → platform_probe_all
      phase 0: PLIC；phase 1: UART/VirtIO
      device_register → device_initialize → init/IRQ 注册/READY/start/IRQ enable
  fs_init → load_initproc → app_init → run_first_task
```

`platform_prepare()` 从根的子节点出发，仅继续递归具有 `simple-bus` 的可用总线；无 compatible 或 disabled 节点不作为设备枚举，未知 compatible 可被记录并打印 unmatched，**不会调用驱动**。未知节点也消耗枚举表容量。上限为 16 个平台节点、8 个驱动。

`dt_get_reg()` 只支持父节点 1/2 个地址 cell 和 1/2 个 size cell、单个 reg tuple，以及沿途明确为空的 ranges（恒等地址）；非空/缺失 ranges 的中间总线、多 reg 范围等返回不支持。`dt_get_irq()` 支持可继承 interrupt-parent、一个 interrupt cell 的 interrupts；普通设备的 interrupts-extended 当前不支持。PLIC 自身则由专用逻辑解析 interrupts-extended，从匹配启动 hart 且 IRQ=9 的条目**位置**推导 S context；不是把 phandle 或 IRQ 9 本身当 context 编号。

资源检查包括溢出、空长度、MMIO 位于低地址且不侵入 DRAM、单资源不超过 64 MiB、按页区间重叠、重复 IRQ、唯一 PLIC、源数 1..126、context 寄存器落在 reg 范围内，以及各设备 IRQ 指向该 PLIC。UART 允许字节寄存器基址，PLIC/VirtIO 还要求 4 字节对齐。资源错误会先打印节点和错误，然后由 os_main panic；没有带坏资源继续 probe 的路径。

### 别名、MMIO、IRQ 和控制台

`prepare_devices()` 要求 serial0、serial1、disk0 和 stdout-path 可解析；两串口 alias 必须不同，控制台必须指向其中一个且可用，disk0 必须可用。设备名称 uart0/uart1 跟随 alias，底层私有实例下标可跟随枚举顺序；不能把两者混为一个编号。允许禁用非控制台 UART1，但不能省掉所需别名定义或禁用所选控制台。

| 默认内核设备 | MMIO / 长度 | PLIC ID | 使用方式 |
| --- | --- | --- | --- |
| PLIC | `0x0c000000 / 0x210000` | CPU 的 SEIP，非外设源号 | hart0 S context=1，有效源1..126 |
| UART0 | `0x10000000 / 0x1000` | 10 | serial0，默认 stdin；保留固件线路配置 |
| UART1 | `0x10001000 / 0x1000` | 11 | serial1，可选的第二字符设备 |
| VirtIO-MMIO | `0x10100000 / 0x1000` | 1 | disk0，根块设备；仅一个实例 |

这些 MMIO 区域由 `kvmmake()` 通过 board 快照映射，IRQ 层同样从 board_plic 计算寄存器，驱动从 Device.resource 获取基址和 IRQ。PLIC 先就绪，再允许 UART/VirtIO 使能中断。UART 各有独立缓冲/等待队列；VirtIO init 失败时不进入磁盘挂载。

需要保留的现状差异：QEMU `serial_mm_init()` 的 baudbase 实参为 **399193**；DTS 与静态板级参数为 `clock-frequency=3686400`、`current-speed=115200`，UART1 按后者算出 divisor=2。两者数值约定不一致，源码注释也明确保留了该差异；笔记不猜测其物理波特率是否准确。DT console 选择用于 TimerOS 字符输入与 Device 绑定；`printk` 和当前 sys_write 的 stdout 仍经 SBI console，它们的路由由 **SBI 树**选定，不会自动随内核 stdout-path 改到另一串口。

### DEVICE_TREE=1/0 与失败处理

`os/Makefile` 默认 `DEVICE_TREE=1`，只接受 0/1，并定义 `TIMEROS_DEVICE_TREE`。为 1 才编译 dt/platform/initcall 和必要的只读 libfdt 单元；为 0 时 `board_prepare()` 忽略 hart/DTB 参数，使用 board.c 中静态的 PLIC、UART0/1、VirtIO 资源，仍走公共设备/IRQ 接口。配置记录同时包含 IRQ_DEBUG/DEVICE_TREE，开关改变会让对象重编译。

```sh
# 在外层工作区根目录执行；会在项目输出目录生成构建产物
make -C quard-star/os DEVICE_TREE=1
make -C quard-star/os DEVICE_TREE=0
```

静态模式是编译选择，**不是 DT 失败后的自动回退**。DT 模式入口/结构/资源错误立即停止启动；非控制台 UART 初始化失败可保留为 FAILED 并继续，控制台与根磁盘属于 required，失败则停止。platform_probe_all 分两轮保证 PLIC 优先，避免节点重排改变依赖顺序；不支持共享 IRQ、延迟 probe、运行期注册或多实例 VirtIO。

### 验证示例与证据范围

下面是现有验证入口，命令用途按实际脚本核对；运行结果应以本次日志为准：

```sh
python3 quard-star/test/dt/host.py
make -C quard-star/os dt-test
make -C quard-star/os dt-demo
```

宿主 host.py 使用生产 dt.c/platform.c 和真实 dtc，覆盖损坏/截断 DTB、cell/字符串、phandle、深度/容量、IRQ/MMIO/context 等。QEMU 矩阵在同一内核 ELF 下替换 DTB，覆盖禁用可选串口、节点重排/alias 交换、未知节点和必需资源失败；还覆盖原始 DTB 地址后再查询，验证 owned_blob 的寿命，并实际执行 UART/磁盘 I/O。正常固件演示再启动 shell 运行文件测试。失败场景须匹配预期诊断，超时不能算通过。

辅助材料见 [设备树实现与验收笔记](../quard-star-device-tree-plan.md)、`quard-star/test/README.md` 和 `doc/quard-star-fdt-evidence/`；其中已有的数量、哈希和耗时均是**历史记录**，除本轮明确重跑并注明的项目外，不当作本轮执行结论。BOOT_READY 的计时窗口还包含诊断输出，不代表纯 DT 解析耗时或真实硬件性能。


## RISC-V 架构中的中断

在 RISC-V 架构语境下， **中断** (Interrupt) 和 **异常**（包括程序错误导致或执行 Trap 类指令如用于系统调用的 `ecall` ）**一样都是一种 Trap **，但是它们被触发的原因却是不同的。对于某个处理器核而言， 异常与当前 CPU 的指令执行是 **同步** (Synchronous) 的，异常被触发的原因一定能够追溯到某条指令的执行；而中断则 **异步** (Asynchronous) 于当前正在进行的指令，也就是说中断来自于哪个外设以及中断如何触发完全与处理器正在执行的当前指令无关。

### 中断分类

在不考虑指令集拓展的情况下，RISC-V 架构中定义了如下中断：

| Interrupt | Exception Code | Description                   |
| --------- | -------------- | ----------------------------- |
| 1         | 1              | Supervisor software interrupt |
| 1         | 3              | Machine software interrupt    |
| 1         | 5              | Supervisor timer interrupt    |
| 1         | 7              | Machine timer interrupt       |
| 1         | 9              | Supervisor external interrupt |
| 1         | 11             | Machine external interrupt    |

RISC-V 的中断可以分成三类：

- **软件中断** (Software Interrupt)：由软件控制发出的中断；
- **时钟中断** (Timer Interrupt)：由时钟电路发出的中断；
- **外部中断** (External Interrupt)：由外设发出的中断；

另外，相比于异常，中断和特权级之间的联系更为紧密，可以看到**这三种中断每一个都有 M/S 特权级两个版本**。中断的特权级可以决定该中断是否会被屏蔽，以及需要 Trap 到 CPU 的哪个特权级进行处理。

### 中断屏蔽机制

对于已委托到 S 模式、并在 `sip` 中 pending 的中断，还须相应 `sie` 位开启：当前在 S 模式时另受 `sstatus.SIE` 总开关限制；当前在 U 模式时，S 模式中断不受该总开关限制；当前在 M 模式时，S 模式中断不能抢占。不能统一写成“所有情况下两个开关都必须为 1”。

```c
#define SSTATUS_SIE (1UL << 1)
#define SIE_STIE (1UL << 5)
#define SIE_SEIE (1UL << 9)
```

接收特权级由委托和当前模式共同决定。OpenSBI 的配置使本项目 U 模式 ecall 进入 TimerOS，而 S 模式 SBI ecall 进入 OpenSBI。TimerOS 接收 STIP 与 SEIP；目前未给软件中断增加业务处理分支。

**默认情况下**，当中断产生并进入某个特权级之后，**在中断处理的过程中同特权级的中断都会被屏蔽**。中断产生后，硬件会完成如下事务：

- 当中断发生时，`sstatus.sie` 字段会被保存在 `sstatus.spie` 字段中，同时把 `sstatus.sie` 字段置零，这样软件在进行后续的中断处理过程中，所有 S 特权级的中断都会被屏蔽；
- 当软件执行中断处理完毕后，会执行 `sret` 指令返回到被中断打断的地方继续执行，硬件会把 `sstatus.sie` 字段恢复为 `sstatus.spie` 字段内的值。

也就是说，如果不去手动设置 `sstatus` CSR ，在只考虑 S 特权级中断的情况下，是不会出现 **嵌套中断** (Nested Interrupt) 的。嵌套中断是指在处理一个中断的过程中再一次触发了中断。由于默认情况下，在软件开始响应中断前， 硬件会自动禁用所有同特权级中断，自然也就不会再次触发中断导致嵌套中断了。

> **嵌套中断与嵌套 Trap**
>
> 嵌套中断可以分为两部分：在处理一个中断的过程中又被同特权级/高特权级中断所打断。默认情况下硬件会避免同特权级再次发生，但更高特权级中断是否进入还取决于 pending、单项使能等条件；低特权级总开关不能一并屏蔽它。
>
> 嵌套 Trap 则是指处理一个 Trap（可能是中断或异常）的过程中又再次发生 Trap ，嵌套中断是嵌套 Trap 的一个特例。在内核开发时我们需要仔细权衡哪些嵌套 Trap 应当被允许存在，哪些嵌套 Trap 又应该被禁止，这会关系到内核的执行模型。

## 平台级中断控制器：PLIC

> **中断控制器（Interrupt Controller）**
>
> 计算机中的中断控制器是一种硬件，可帮助处理器处理来自多个不同I/O设备的中断请求（Interrupt Request，简称IRQ）。这些中断请求可能同时发生，并首先经过中断控制器的处理，即中断控制器根据 IRQ 的优先级对同时发生的中断进行排序，然后把优先级最高的IRQ传给处理器，让操作系统执行相应的中断处理例程 （Interrupt Service Routine，简称ISR）。

> 数值越大，优先级越高。
>
> 如果优先级相同，标准 PLIC 规范规定较小的中断 ID 优先。

claim 返回本目标可领取的最高优先级 pending ID，原子清除该源 pending；没有可领取请求返回0。threshold 控制通知资格，不是 CPU 通用寄存器现场，也不控制 claim 操作本身。规范见 [RISC-V PLIC 的 claim/completion](https://github.com/riscv/riscv-plic-spec/blob/master/riscv-plic.adoc)。

### 工作原理

<img src="./assets/PLIC示意图.png" alt="PLIC示意图" style="zoom:80%;" />

在RISC-V中，与外设连接的 I/O 控制器的一个重要组成是平台级中断控制器（Platform-Level Interrupt Controller，PLIC），它的**一端汇聚了各种外设的中断信号，另一端连接到CPU的外部中断引脚上**。当一个外部设备发出中断请求时，PLIC 会将其转发给 RISC-V CPU, CPU 会执行对应的中断处理程序来响应中断。可以把一个 RISC-V 系统中的中断处理分成三个层次：

| 层次             | 主要职责                              | 典型组件                    |
| ---------------- | ------------------------------------- | --------------------------- |
| 外设层           | 产生中断请求                          | UART、VirtIO、GPIO          |
| 中断控制层       | 汇总、筛选、仲裁、分发中断            | PLIC                        |
| CPU 与操作系统层 | 进入 Trap、保存现场、调用中断处理程序 | CPU、Trap Handler、驱动程序 |

<img src="./assets/外设中断处理流程.png" alt="外设中断处理流程" style="zoom: 80%;" />

**CPU 负责响应中断，PLIC 负责分发中断，驱动程序负责处理外设事件。**假设操作系统正在 S-mode 运行，并且相应的中断条件都满足。CPU 响应 Supervisor External Interrupt，进入由 `stvec` 选择的入口：用户现场走 `__alltraps`，内核/idle 现场走 `kernel_trap_entry`；入口汇编保存被打断的现场，随后进入操作系统的 `Trap Handler`，在 RISC-V 中：

- `scause` 的中断原因码为 `9`：Supervisor External Interrupt。
- `mcause` 的中断原因码为 `11`：Machine External Interrupt。

这里的原因码只表示中断类型，不表示具体是哪一个外设。因此外设产生中断后，CPU并不知道具体是哪个设备传来的中断，因此随后需要通过读 PLIC 的 `Claim` 寄存器来了解， **Claim 返回当前目标可领取的最高优先级中断 ID**，没有可领取请求时读 Claim 返回0；随后进入对应中断的处理函数；`Complete`（完成）：操作系统处理完相应中断后，**将该中断 ID 写回同一寄存器**，通知 PLIC 对应的 Gateway 中断处理已经完成。

> 需要特别注意：Claim 和 Complete 使用的是同一个寄存器地址，但通过不同的访问操作实现不同的语义——读用于领取，写用于完成。

---

因此如果要让操作系统处理外设（如 UART 或 VirtIO；本板定时器走 ACLINT/OpenSBI，不经过 PLIC）产生的中断，就需要对中断控制器进行初始化设置。

通过 RISC-V 的 `mie` 寄存器中的 `meie` 位，可以控制这个引脚**是否接收外部中断信号**。当然，通过RISC-V中 M Mode 的中断委托机制，也可以在 RISC-V 的 S Mode下，通过 `sie` 寄存器中的 `seie` 位，对中断信号是否接收进行控制。

**阈值**决定当前上下文允许接收哪些优先级的中断。假设：

- UART 优先级为 1。
- VirtIO 优先级为 3。
- 当前上下文的阈值设置为 1。

那么，UART 中断不会触发该上下文的通知，而 VirtIO 中断可以。标准 PLIC 的判断条件是：$ \text{priority}>\text{threshold} $，因此阈值为 0 时，所有优先级非零且已使能、处于待处理状态的中断都有资格触发通知。

### QEMU 创建 PLIC

#### 分配 PLIC 的内存分布

<img src="./assets/PLIC的MMIO.png" alt="PLIC的MMIO" style="zoom:80%;" />

在`quard-star/qemu-11.1.1/include/hw/riscv/quard_star.h`中进行地址配置：

``` c
#define QUARD_STAR_PLIC_NUM_SOURCES    127      // PLIC 编号槽位数，含保留的 0，实际有效 ID 为 1..126
#define QUARD_STAR_PLIC_NUM_PRIORITIES 7        // 允许最高优先级为7；0表示不产生通知

#define QUARD_STAR_PLIC_PRIORITY_BASE  0x00     // ID 0 保留，ID n 的优先级位于基址 + 4*n
#define QUARD_STAR_PLIC_PENDING_BASE   0x1000   // PLIC 中断挂起寄存器的基址偏移值，用于访问中断挂起状态
#define QUARD_STAR_PLIC_ENABLE_BASE    0x2000   // PLIC 中断使能寄存器的基址偏移值，用于控制中断使能状态
#define QUARD_STAR_PLIC_CONTEXT_BASE   0x200000 // PLIC 目标 context 的 threshold/claim-complete 寄存器基址；不保存 CPU 现场

#define QUARD_STAR_PLIC_ENABLE_STRIDE  0x80     // PLIC 中断使能寄存器之间的地址间隔
#define QUARD_STAR_PLIC_CONTEXT_STRIDE 0x1000   // PLIC 目标 context 寄存器组间隔
#define QUARD_STAR_PLIC_SIZE(__num_context) \
    (QUARD_STAR_PLIC_CONTEXT_BASE + (__num_context) * QUARD_STAR_PLIC_CONTEXT_STRIDE)


static const MemMapEntry quard_star_memmap[] = {
    [QUARD_STAR_MROM]  = {        0x0,        0x8000 },   
    [QUARD_STAR_SRAM]  = {     0x8000,        0x8000 },
    [QUARD_STAR_CLINT] = { 0x02000000,       0x10000 },
    
    /* 物理地址确定在这里 */
    [QUARD_STAR_PLIC]  = { 0x0c000000,      0x210000 },
    
    [QUARD_STAR_UART0] = { 0x10000000,        0x1000 },
    [QUARD_STAR_UART1] = { 0x10001000,        0x1000 },
    [QUARD_STAR_UART2] = { 0x10002000,        0x1000 },
    [QUARD_STAR_RTC]   = { 0x10003000,        0x1000 },
    [QUARD_STAR_VIRTIO0] = { 0x10100000,      0x1000 },
    [QUARD_STAR_FLASH] = { 0x20000000,     0x2000000 },   
    [QUARD_STAR_DRAM]  = { 0x80000000,    0x40000000 },   
};

```

#### 创建 PLIC

在`struct QuardStarState`中添加 PLIC 对象：

``` c
struct QuardStarState {
    /*< private >*/
    MachineState parent;

    /*< public >*/
    RISCVHartArrayState soc[QUARD_STAR_SOCKETS_MAX];
    PFlashCFI01 *flash;
    DeviceState *plic[QUARD_STAR_SOCKETS_MAX];
};
```

在 QEMU 中，**一台 PLIC 是一台模拟设备**。`DeviceState` 是 QEMU 设备模型的通用类型；PLIC 的具体类型是 `SiFivePLICState`，其结构以 `SysBusDevice parent_obj` 开头，包含优先级、pending、enable 和 MMIO 等状态，创建函数用 `qdev_new(TYPE_SIFIVE_PLIC)` 实例化它，再映射 MMIO，并以 `DeviceState *` 返回。因此板级代码用 `DeviceState *plic[]` 保存各个 PLIC 实例，随后通过这个指针取得第 10 路等中断输入，把 UART 接上去。

在`quard-star/qemu-11.1.1/hw/riscv/quard_star.c`中传递给`static void quard_star_plic_create(MachineState machine)`创建 PLIC：

``` c
/* 创建plic */
static void quard_star_plic_create(MachineState *machine)
{
    int socket_count = riscv_socket_count(machine);
    QuardStarState *s = RISCV_VIRT_MACHINE(machine);
    int i,hart_count,base_hartid;
    
    // 这里是为每个 hart 创建一个 PLIC
    for ( i = 0; i < socket_count; i++) {
    
        hart_count = riscv_socket_hart_count(machine, i);
        base_hartid = riscv_socket_first_hartid(machine, i);
        char *plic_hart_config;
        /* Per-socket PLIC hart topology configuration string */
        plic_hart_config = riscv_plic_hart_config_string(hart_count);
        
        s->plic[i] = sifive_plic_create(
            quard_star_memmap[QUARD_STAR_PLIC].base + i *quard_star_memmap[QUARD_STAR_PLIC].size ,
            plic_hart_config, hart_count , base_hartid,
            QUARD_STAR_PLIC_NUM_SOURCES,
            QUARD_STAR_PLIC_NUM_PRIORITIES,
            QUARD_STAR_PLIC_PRIORITY_BASE,
            QUARD_STAR_PLIC_PENDING_BASE,
            QUARD_STAR_PLIC_ENABLE_BASE,
            QUARD_STAR_PLIC_ENABLE_STRIDE,
            QUARD_STAR_PLIC_CONTEXT_BASE,
            QUARD_STAR_PLIC_CONTEXT_STRIDE,
            quard_star_memmap[QUARD_STAR_PLIC].size);
        g_free(plic_hart_config);
    }
}
```

### 内核地址空间映射 PLIC

`kvmmake()` 使用预先生成的 `board_plic` 资源快照进行 RW 恒等映射，基址、长度和 context 来自 DT 或静态模式。不是在 irq.h 内硬编码宏后再独立映射一份。映射和 probe 必须消费同一份资源。

源码：`quard-star/os/src/address.c`，以下为 `kvmmake()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
PageTable kvmmake(void)
{
    PageTable pt;
    PhysPageNum root_ppn =  kalloc();
    pt.root_ppn = root_ppn;

    // map kernel text executable and read-only.
    PageTable_map(&pt,virt_addr_from_size_t(KERNBASE),phys_addr_from_size_t(KERNBASE), \
                    (u64)etext-KERNBASE , PTE_R | PTE_X ) ;
    // map kernel data and the physical RAM we'll make use of. 
    PageTable_map(&pt,virt_addr_from_size_t((u64)etext),phys_addr_from_size_t((u64)etext ), \
                    PHYSTOP - (u64)etext , PTE_R | PTE_W ) ;
    // Mapping and probing share the prepared board resource snapshot.
    PageTable_map(&pt, virt_addr_from_size_t(board_plic.base), phys_addr_from_size_t(board_plic.base),
                    board_plic.size, PTE_R | PTE_W);
    for (unsigned i = 0; i < board_device_count; ++i) {
        const BoardResource *r = &board_resources[i];
        PageTable_map(&pt, virt_addr_from_size_t(r->base), phys_addr_from_size_t(r->base),
                      r->size, PTE_R | PTE_W);
    }
    // map the trampoline for trap entry/exit to the highest virtual address in the kernel.
    PageTable_map(&pt, virt_addr_from_size_t(TRAMPOLINE), phys_addr_from_size_t((u64)trampoline), \
                    PAGE_SIZE, PTE_R | PTE_X );

    return pt;
}
```

### 初始化 PLIC

`irq_init()` 先清当前 context 的 enable words 并设阈值 0；`irq_register()` 只绑定 handler/context，`irq_enable()` 才将优先级设 1 并打开相应源。IRQ 编号大于 31 时要按 `irq/32` 选寄存器字，按 `irq%32` 选位。

源码：`quard-star/os/src/irq.c`，以下为 `irq_init()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
void irq_init(void)
{
    assert(!intr_get() && !scheduler_is_started() && !initialized);
    memset(handlers, 0, sizeof(handlers));
    for (unsigned word = 0; word < (board_plic.sources + 31) / 32; ++word)
        *plic_reg(enable_offset(word * 32)) = 0;
    *plic_reg(claim_offset() - 4) = 0;
    initialized = true;
}
```

源码：`quard-star/os/src/irq.c`，以下为 `irq_register()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int irq_register(unsigned irq, irq_handler_t handler, void *context)
{
    assert(!intr_get() && !scheduler_is_started());
    if (!initialized || !irq || irq >= board_plic.sources || !handler) return DEV_EINVAL;
    if (handlers[irq].handler) return DEV_EEXIST;
    handlers[irq].handler = handler;
    handlers[irq].context = context;
    return 0;
}
```

源码：`quard-star/os/src/irq.c`，以下为 `irq_enable()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int irq_enable(unsigned irq)
{
    assert(!intr_get() && !scheduler_is_started());
    if (!initialized || !irq || irq >= board_plic.sources) return DEV_EINVAL;
    if (!handlers[irq].handler) return DEV_ENODEV;
    *plic_reg(irq * 4UL) = 1;
    *plic_reg(enable_offset(irq)) |= 1U << (irq % 32U);
    return 0;
}
```

当前 S context=1：enable 基址为 `0x0c002080`，threshold 为 `0x0c201000`，claim/complete 为 `0x0c201004`。sources=127 是含保留 ID 0 的槽位数；DTS riscv,ndev=126 是有效源数。

## 串口驱动程序

### QEMU 创建串口

#### 分配中断号与地址

这些枚举值是板级代码给设备分配的 PLIC 中断源 ID。它们不是从 PLIC 寄存器地址推算出来的；板级代码先决定“设备接到 PLIC 的几号输入”，PLIC 再用这个 ID 索引寄存器和状态位。**通过`qdev_get_gpio_in(DEVICE(s->plic[0]), IRQ号)` 完成接线**。首先约定了每个中断源使用哪个编号：

``` c
enum {
    QUARD_STAR_VIRTIO0_IRQ = 1,
    QUARD_STAR_UART0_IRQ   = 10,  //定义了串口中断号为 10
    QUARD_STAR_UART1_IRQ   = 11,
    QUARD_STAR_UART2_IRQ   = 12,
    QUARD_STAR_RTC_IRQ     = 13,
};
```

然后确定通过 MMIO 映射在地址总线上的地址：

``` c
static const MemMapEntry quard_star_memmap[] = {
    [QUARD_STAR_MROM]  = {        0x0,        0x8000 },   
    [QUARD_STAR_SRAM]  = {     0x8000,        0x8000 },
    [QUARD_STAR_CLINT] = { 0x02000000,       0x10000 },
    [QUARD_STAR_PLIC]  = { 0x0c000000,      0x210000 },
    
    [QUARD_STAR_UART0] = { 0x10000000,        0x1000 },
    [QUARD_STAR_UART1] = { 0x10001000,        0x1000 },
    [QUARD_STAR_UART2] = { 0x10002000,        0x1000 },
    
    [QUARD_STAR_RTC]   = { 0x10003000,        0x1000 },
    [QUARD_STAR_VIRTIO0] = { 0x10100000,      0x1000 },
    [QUARD_STAR_FLASH] = { 0x20000000,     0x2000000 },   
    [QUARD_STAR_DRAM]  = { 0x80000000,    0x40000000 },   
};
```

DTS 中的 reg/interrupts 必须与 QEMU 建模一致。更改 DTS 不会改动物理模型，反过来修改 QEMU 地址也必须同步描述；dtc 只转换数据格式，不验证地址确实存在。

#### 初始化并连接 PLIC

随后，UART 初始化代码将这些编号用于**连接 PLIC**，并创建 UART：

```c
static void quard_star_serial_create(MachineState *machine)
{
    MemoryRegion *system_memory = get_system_memory();
    QuardStarState *s = RISCV_VIRT_MACHINE(machine);
    
    serial_mm_init(system_memory, quard_star_memmap[QUARD_STAR_UART0].base,
        0, qdev_get_gpio_in(DEVICE(s->plic[0]), QUARD_STAR_UART0_IRQ), 399193,
        serial_hd(0), DEVICE_LITTLE_ENDIAN);
    serial_mm_init(system_memory, quard_star_memmap[QUARD_STAR_UART1].base,
        0, qdev_get_gpio_in(DEVICE(s->plic[0]), QUARD_STAR_UART1_IRQ), 399193,
        serial_hd(1), DEVICE_LITTLE_ENDIAN);
    serial_mm_init(system_memory, quard_star_memmap[QUARD_STAR_UART2].base,
        0, qdev_get_gpio_in(DEVICE(s->plic[0]), QUARD_STAR_UART2_IRQ), 399193,
        serial_hd(2), DEVICE_LITTLE_ENDIAN);
 }
```

### 内核地址空间映射寄存器

`kvmmake()` 遍历 `board_resources[]`，把每个设备 reg 范围做 RW 恒等映射。该方法同时覆盖 UART 与 VirtIO；完整函数见上面的 PLIC 映射节。

### 初始化串口

NS16550 是 National Semiconductor 开发的 UART 芯片系列。这里所说的规范主要是指寄存器布局、各个寄存器的功能以及相应的控制位，而不是 UART 在线路上传输数据的帧格式规范。在 NS16550 兼容 UART 中，寄存器通过基地址加偏移量访问。假设 UART 基地址为 `UART_BASE`，常见寄存器如下：

| 偏移量 | 寄存器          | 主要功能                             |
| ------ | --------------- | ------------------------------------ |
| `0x00` | RBR / THR / DLL | 接收数据、发送数据、波特率除数低字节 |
| `0x01` | IER / DLM       | 中断使能、波特率除数高字节           |
| `0x03` | LCR             | 线路控制寄存器                       |
| `0x04` | MCR             | 调制解调器控制寄存器                 |
| `0x05` | LSR             | 线路状态寄存器                       |

这里有一个非常重要的特点：同一个寄存器偏移量，在不同配置下可能对应不同的功能。例如，偏移量 `0x01` 既可以对应 IER，也可以对应 DLM，究竟访问哪个寄存器，由 LCR 的第 7 位决定。当前由 `device_init → board_probe → device_initialize → uart_init` 初始化各 UART 实例：

```c
static int uart_init(Device *dev)
{
    unsigned instance = dev->resource->instance;
    if (instance >= 2 || dev->resource->size < 8) return DEV_EINVAL;
    struct uart *u = &uarts[instance];
    memset(u, 0, sizeof(*u));
    u->base = dev->resource->base;
    dev->private = u;
    wait_queue_init(&u->wait);
    *uart_reg(u, UART_LCR) &= ~0x80U;
    *uart_reg(u, UART_IER) = 0;
    /* Scratch register probe restores firmware state, including on failure. */
    u8 scratch = *uart_reg(u, UART_SCR);
    *uart_reg(u, UART_SCR) = 0x5a;
    bool present = *uart_reg(u, UART_SCR) == 0x5a;
    *uart_reg(u, UART_SCR) = scratch;
    if (!present) return DEV_ENODEV;
    if (!dev->preserve_config) {
        /* Confirmed DTS convention: 3686400 / (16 * 115200) = 2.
         * Keep the existing QEMU/DTS clock discrepancy out of this change. */
        if (!dev->clock || !dev->baud || dev->clock % ((u64)16*dev->baud)) return DEV_EINVAL;
        u32 divisor = dev->clock / ((u64)16*dev->baud);
        if (!divisor || divisor > 65535) return DEV_EINVAL;
        *uart_reg(u, UART_LCR) = 0x80;
        *uart_reg(u, 0) = divisor & 0xff;
        *uart_reg(u, 1) = divisor >> 8;
        *uart_reg(u, UART_LCR) = 3; /* 8N1 */
    }
    /* Preserve pending firmware output on the console, regardless of which
     * instance enumeration assigned to it. Both paths reset the RX FIFO. */
    *uart_reg(u, UART_FCR) = dev->preserve_config ? 3 : 7;
    while (*uart_reg(u, UART_LSR) & 1) (void)*uart_reg(u, UART_RBR);
    *uart_reg(u, UART_MCR) = 0x0b;
    return 0;
}
```

### PLIC 开启串口中断

`device_initialize()` 的顺序是 init 成功 → 注册 IRQ handler/context → READY → driver.start → irq_enable。`uart_start()` 才开启 IER.RX，中途失败保持 FAILED，PLIC IRQ 不会打开。

源码：`quard-star/os/src/device.c`，以下为 `device_initialize()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int device_initialize(Device *dev)
{
    assert(!intr_get() && !scheduler_is_started());
    bool found = false;
    for (unsigned i = 0; i < device_count; ++i) found |= devices[i] == dev;
    if (!found) return DEV_ENODEV;
    if (dev->state != DEVICE_REGISTERED) return DEV_EEXIST;
    dev->state = DEVICE_INITIALIZING;
    int error = dev->driver->init(dev);
#ifdef TIMEROS_SCHED_SELFTEST
    /* Failure injection before binding/enabling; no production hook. */
    if (!error && test_device_fail_name && !strcmp(test_device_fail_name, dev->resource->name))
        error = DEV_EIO;
#endif
    if (!error) error = irq_register(dev->resource->irq, dev->driver->irq, dev);
    if (error) {
        dev->init_error = error;
        dev->state = DEVICE_FAILED;
        return error;
    }
    dev->state = DEVICE_READY;
    dev->driver->start(dev);
    assert(irq_enable(dev->resource->irq) == 0);
    return 0;
}
```

### 读取串口信息

#### UART 控制台给发送串口信息

##### QEMU 内部接收控制台信息

首先在内存中定义接收串口信息的`buffer`：

```c
#define UART_RX_CAPACITY 256
struct uart {
    reg_t base;
    unsigned char buffer[UART_RX_CAPACITY];
    unsigned read, write, count;
    u64 dropped;
    WaitQueue wait;
};
static struct uart uarts[2];
```

以在 UART0 控制台输入字母 `a` 为例，数据和通知分别经过下面两条路径：

<img src="./assets/串口数据路径.png" alt="串口数据路径" style="zoom:67%;" />

在 QEMU 的 `hw/char/serial.c` 中，字符接收回调 `serial_receive1()` 负责处理收到的输入数据。概念上，这个过程可以理解为：

```c
/* 示意逻辑，不是 QEMU 源码的逐字复现 */
void serial_receive1(SerialState *s, unsigned char ch)
{
    /* 将字符放入模拟 UART 的接收寄存器或 FIFO */
    /* 更新接收数据就绪状态 */
    s->lsr |= UART_LSR_DR;

    /* 根据 UART 的中断配置更新中断输出 */
    serial_update_irq(s);
}
```

假设收到的字符为 `a`，`ASCII：0x61`，QEMU 会把这个字节放入模拟 UART 的接收寄存器，或者在 FIFO 模式下放入接收 FIFO。接着设置：

```c
s->lsr |= UART_LSR_DR;
```

其中，`LSR` 是线路状态寄存器（Line Status Register），`DR` 是 Data Ready，即接收数据就绪位。当 `LSR.DR = 1` 时，表示 UART 中有可供读取的接收数据。接收寄存器和 FIFO 是 UART 内部的设备状态。所以现在的数据关系是：

| 所在位置                           | 当前状态         |
| ---------------------------------- | ---------------- |
| QEMU 模拟 UART 的接收寄存器或 FIFO | 保存字符 `0x61`  |
| 内核 `rx_buffer`                   | 尚未写入这个字符 |

##### 串口产生中断

如果没有中断，CPU 也可以反复读取 LSR，检查 UART 是否收到数据。这种方法称为轮询（Polling）。但轮询意味着 CPU 必须主动检查设备状态。中断机制则不同：当接收数据满足中断条件时，UART 主动发出中断请求，让 CPU 在适当的时候处理。内核初始化代码：

```c
/* 节选 uart_start()；u 来自 dev->private */
*uart_reg(dev->private, UART_IER) = 1;
```

开启了接收数据可用中断。在 QEMU 的 UART 模型中，`serial_update_irq()` 会结合接收状态、中断使能和 FIFO 等配置判断是否需要更新中断输出。如果条件满足，就会通过类似下面的操作发出中断请求：

```
qemu_irq_raise(s->irq);
```

**这条信号接下来进入 PLIC**。如果启用了 FIFO，中断触发可能取决于 FIFO 阈值或接收超时，而不是每收到一个字符就必然立即触发一次中断。因此，不能把“收到一个字符”和“产生一次中断”简单地视为一一对应。

##### PLIC 通知 CPU

UART 发出中断请求后，PLIC 负责仲裁和转发中断。它不关心字符究竟是 `a` 还是 `b`，只负责告诉 CPU 哪个中断源需要处理。之前的 QEMU 初始化代码已经**把 UART0 的中断输出连接到 PLIC 输入 10**。当 UART 的中断请求有效时，PLIC 会将相应中断源标记为 pending（待处理），并根据配置判断是否向目标 CPU 上下文发送中断通知。PLIC 检查中断是否能够转发，通常需要满足以下条件：

- 确保 RISC-V CPU 已正确开启相应的外部中断。

- 对应中断源的优先级高于目标上下文的阈值。
- 该中断源在目标上下文中已经使能。
- 中断源处于待处理状态。

当这些条件满足时，PLIC 就可以向 hart 0 的 Supervisor 上下文发出外部中断通知。

#####  CPU 进入中断处理流程

CPU 原来在 U 模式时从跳板入口进入 `trap_handler()`；原来在 S 模式时走 `kernel_trap_entry → trap_from_kernel()`。两者共享 `dispatch_interrupt()`，原因码 9 调用 `irq_handler()`。外部 IRQ 处理完成只唤醒等待线程，不在硬中断中直接切换任务。

源码：`quard-star/os/src/trap.c`，以下为 `dispatch_interrupt()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static void dispatch_interrupt(reg_t cause)
{
    assert(!intr_get());
    ++hard_interrupt_depth;
    switch (cause) {
    case 5:
        set_next_trigger();
#ifdef TIMEROS_SCHED_SELFTEST
        selftest_timer_irq();
#endif
        break;
    case 9:
        irq_handler();
        break;
    default:
        panic("unexpected interrupt");
    }
    irq_assert_hardirq_clean();
    --hard_interrupt_depth;
}
```

##### 在`irq_handler`中依据中断号处理

源码：`quard-star/os/src/irq.c`，以下为 `irq_handler()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
void irq_handler(void)
{
    unsigned id;
    while ((id = *plic_reg(claim_offset())) != 0) handle_claim(id);
}
```

源码：`quard-star/os/src/irq.c`，以下为 `handle_claim()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static void handle_claim(unsigned id)
{
    if (id < board_plic.sources && handlers[id].handler) {
        handlers[id].handler(id, handlers[id].context);
        *plic_reg(claim_offset()) = id;
    } else {
        *plic_reg(claim_offset()) = id;
#ifdef TIMEROS_SCHED_SELFTEST
        if (test_irq_complete_action) test_irq_complete_action(id);
#endif
        printk("unexpected PLIC IRQ %d\n", id);
        panic("unexpected PLIC IRQ");
    }
}
```

源码：`quard-star/os/src/uart.c`，以下为 `uart_irq()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static void uart_irq(unsigned irq, void *context)
{
    Device *dev = context;
    assert(in_hard_interrupt() && !intr_get());
    assert(dev->resource->irq == irq && dev->state == DEVICE_READY);
    struct uart *u = dev->private;
    while (*uart_reg(u, UART_LSR) & 1) receive_byte(u, *uart_reg(u, UART_RBR));
}
```

公共 IRQ 层统一 claim/complete，驱动不可重复 complete。未知 IRQ 也先 complete 再 panic。UART handler 把硬件接收数据搬入对应实例环形缓冲区，满时增加 dropped 并丢弃新字节，否则 wake_one。

#### `getchar()`读取串口信息

用户 `getchar()` → sys_read → syscall_read → board_console → char_device_read → uart_read。它不是 SBI getchar 轮询：

源码：`quard-star/os/src/uart.c`，以下为 `uart_read()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static long uart_read(Device *dev, void *buf, size_t len)
{
    assert(!in_hard_interrupt());
    TaskControlBlock *self = current_thread();
    assert(self && self->task_state == Running);
    if (!len) return 0;
    struct uart *u = dev->private;
    reg_t saved_sie = irq_save();
    assert(!self->held_count); /* Never park on input with FS/resources held. */
    for (;;) {
        if (self->exit_requested) {
            if (u->count) wake_one(&u->wait);
            irq_restore(saved_sie);
            return DEV_ECANCELLED;
        }
        if (u->count) break;
        (void)sleep_on_interruptible(&u->wait);
    }
    *(u8 *)buf = u->buffer[u->read];
    u->read = (u->read + 1) % UART_RX_CAPACITY;
    --u->count;
    irq_restore(saved_sie);
    return 1;
}
```

每次非零读取最多一个字节；无字节则在 WaitQueue 阻塞，唤醒后重查条件。两实例各有 256 字节 buffer、读写位置、计数、丢弃计数和等待队列。读取必须在运行线程、无持有资源时调用，支持退出取消并恢复进入时的 SIE。TX 使用 THRE 轮询，公共设备写原样发送 NUL/0xff/LF，不主动让出 CPU。

## `virt_blk`磁盘驱动

> VirtIO 不是一块磁盘，而是一套虚拟设备通信规范。 内核通过这套规范向 QEMU 提交磁盘读写请求，QEMU 再把请求转换为对宿主机磁盘镜像 `fs.img` 的读写操作。

<img src="./assets/virtIO模型.png" alt="virtIO模型" style="zoom:67%;" />

这四者的关系是：**VirtIO 规定通信规则，VirtIO-MMIO 提供控制接口，VirtIO-blk 规定磁盘操作，`fs.img` 则存放实际数据。**

### QEMU 创建 `virt_IO`设备

#### 分配中断号与地址

分配连接在 PLIC 中的中断号，以及通过 MMIO 映射在地址总线上的地址：

``` c
enum {
    QUARD_STAR_VIRTIO0_IRQ = 1,
    
    QUARD_STAR_UART0_IRQ = 10,  //定义了串口中断号为10
    QUARD_STAR_UART1_IRQ = 11,
    QUARD_STAR_UART2_IRQ = 12,
    QUARD_STAR_RTC_IRQ   = 13,
};

static const MemMapEntry quard_star_memmap[] = {
    [QUARD_STAR_MROM]  = {        0x0,        0x8000 },   
    [QUARD_STAR_SRAM]  = {     0x8000,        0x8000 },
    [QUARD_STAR_CLINT] = { 0x02000000,       0x10000 },
    [QUARD_STAR_PLIC]  = { 0x0c000000,      0x210000 },
    [QUARD_STAR_UART0] = { 0x10000000,        0x1000 },
    [QUARD_STAR_UART1] = { 0x10001000,        0x1000 },
    [QUARD_STAR_UART2] = { 0x10002000,        0x1000 },
    [QUARD_STAR_RTC]   = { 0x10003000,        0x1000 },
    
    // 在 0x10100000 创建一块 4kb 的 virtIO MMIO 寄存器
    [QUARD_STAR_VIRTIO0] = { 0x10100000,      0x1000 },
    
    [QUARD_STAR_FLASH] = { 0x20000000,     0x2000000 },   
    [QUARD_STAR_DRAM]  = { 0x80000000,    0x40000000 },   
};
```

#### 初始化并连接 PLIC

``` c
/* 创建 virtio-mmio: 挂到 PLIC 的 QUARD_STAR_VIRTIO0_IRQ, 供 -device virtio-blk-device 使用 */
static void quard_star_virtio_mmio_create(MachineState *machine)
{
    QuardStarState *s = RISCV_VIRT_MACHINE(machine);
    sysbus_create_simple("virtio-mmio",
        quard_star_memmap[QUARD_STAR_VIRTIO0].base,
        qdev_get_gpio_in(DEVICE(s->plic[0]), QUARD_STAR_VIRTIO0_IRQ));
}

```

### 把`fs.img`挂载到虚拟块设备

在启动脚本中把`fs.img`挂载到虚拟块设备：

``` shell
-drive file=$SHELL_FOLDER/output/disk/fs.img,if=none,format=raw,id=x0 \
-device virtio-blk-device,drive=x0,bus=virtio-mmio-bus.0 \
```

`x0`是磁盘后端标识，`virtio-blk-device`把这个后端接到刚才的 MMIO 总线上，最终内核读写的扇区对应宿主机`fs.img`中的数据。这段配置可以分成两部分理解：

- `virtio-mmio`：为设备提供 MMIO 寄存器和中断接口。
- `virtio-blk-device`：把一个块设备连接到该接口，并将 `x0` 对应的磁盘后端关联到 `fs.img`。

因此，`0x10100000` 并不是磁盘数据存放的地址，而是驱动控制虚拟磁盘的入口。 你的内核通过这里配置设备、提交请求；磁盘数据则主要通过内存中的缓冲区传输。

### 内核地址空间映射寄存器

`os_main`中的顺序是：

```c
void os_main(reg_t hart, reg_t dtb)
{
   intr_off();
   printk("hello timer os!\n");

   reg_t boot_start = r_mtime();
   int board_error = board_prepare(hart, dtb);
   if (board_error) { printk("board prepare failed: %d\n", board_error); panic("board preparation failed"); }

   // 内存分配器初始化
   frame_alloctor_init();
   
   //初始化内存
   kvminit();

   // 软件同步状态不依赖设备；设备在页表和 trap 就绪后初始化。
   fs_sync_init();
   binit();

   //初始化进程控制块
   procinit();

   //映射内核
   kvminithart();

   //trap初始化
   set_kernel_trap_entry();
   timer_init();
   device_init();
   printk("BOOT_READY dt=%d ticks=%ld timebase=10000000\n", TIMEROS_DEVICE_TREE, (long)(r_mtime()-boot_start));

#ifdef TIMEROS_SCHED_SELFTEST
   selftest_boot(); /* Separate firmware; each suite chooses its disk fixtures. */
#endif

   // 设备中断就绪后再执行磁盘 I/O。
   fs_init();
   load_initproc();
   app_init();

   run_first_task();

}
```

各步骤的依赖关系是：

1. `fs_init()` 挂载文件系统，此时才真正读取磁盘。

2. 从磁盘读取 `initproc`进程，建立第一个用户线程。 `fs_init()` 放在 `device_init()` 之后，是因为它读取超级块时会同步等待磁盘中断。

开启分页后，kvmmake 按 board_resources 的统一快照映射全部设备（以下为 address.c 的循环节选）：

```c
for (unsigned i = 0; i < board_device_count; ++i) {
    const BoardResource *r = &board_resources[i];
    PageTable_map(&pt, virt_addr_from_size_t(r->base), phys_addr_from_size_t(r->base),
                  r->size, PTE_R | PTE_W);
}
```

PLIC 单独使用 board_plic 的范围映射。RAM 的恒等映射使当前驱动缓冲区指针与物理地址数值相同；移植到非恒等映射时必须转换，不能照搬这个假设。

<img src="./assets/磁盘控制通道.png" alt="磁盘控制通道" style="zoom:80%;" />

### MMIO 控制，内存传数据

MMIO 寄存器用于初始化队列、通知和确认中断；描述符、avail/used 和真正的请求数据位于 RAM。驱动交给设备的是物理地址：这里依赖 RAM 恒等映射。当前驱动要求 MMIO version=1（legacy）、device id=2、vendor=QEMU；头文件某些旧注释写 should be 2，与实际检查不同。该实现不支持直接替换成仅 modern version=2 的设备。

本项目 QEMU 的 hw/virtio/virtio-mmio.c 将 force-legacy 默认设为 true，测试辅助脚本还显式传入 -global virtio-mmio.force-legacy=true。

规范参考：[VirtIO 1.2，含 legacy MMIO 与块设备协议](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)。

### 虚拟队列

Virtqueue（虚拟队列）是 VirtIO 驱动和设备之间交换请求与完成信息的核心机制。它主要由三个部分构成：

<img src="./assets/虚拟队列组成.png" alt="虚拟队列组成" style="zoom:67%;" />

通过描述符链组织一个完整的磁盘请求。

> **描述符表存放任务说明书，可用环是待办列表，已用环是完成列表**。

#### 描述符：告诉设备去哪里读写内存

##### `virtq_desc`

``` c
// a single descriptor, from the spec.
struct virtq_desc {
	u64 addr;	// 设备访问的内存地址
	u32 len;	// 这段内存的字节数
	u16 flags;	// 是否连接下一段、是读取还是写入
	u16 next;	// 下一条描述符在描述符表中的索引
};
```

其中，`next` 让多个描述符组成一条链。比如一次磁盘读请求涉及请求头、512 字节数据区和状态字节，就可以使用三条描述符串起来。两个`flag`为：

``` c
#define VRING_DESC_F_NEXT 1  // chained with another descriptor
#define VRING_DESC_F_WRITE 2 // device writes (vs read)
```

这里`VRING_DESC_F_WRITE`**以设备为主体**，置位表示磁盘设备向内存写数据（读取磁盘数据）；不置位标识磁盘向内存读数据（内存向磁盘设备写数据）；因此，读取磁盘时，数据描述符反而需要设置 `VRING_DESC_F_WRITE`。

##### 一次磁盘请求为什么需要三个描述符？

当前的驱动将一次块设备请求组织为三个部分：

<img src="./assets/三次描述符.png" alt="三次描述符" style="zoom: 80%;" />

对应的请求头是：

``` c
struct virtio_blk_req {
    u32 type; // VIRTIO_BLK_T_IN=0：读磁盘；VIRTIO_BLK_T_OUT=1：写磁盘
    u32 reserved;
    u64 sector;		// 起始扇区号。当前文件系统块大小、块缓存大小和 VirtIO 扇区大小均为 512 字节，因此磁盘块号可以直接作为扇区号使用。
};
```

#### 可用环：只传递描述符索引

可用环：

``` c
// the (entire) avail ring, from the spec.
struct virtq_avail {
	u16 flags; 		// always zero
	u16 idx; 		// idx 是持续递增的计数器
	u16 ring[NUM];  // 存放的是描述符索引，不是描述符本身。
	u16 unused;
};
```

假设描述符表中有一条请求链，链头的索引为 `3`。驱动会把 `3` 放入可用环：

``` c
disk.avail->ring[disk.avail->idx % NUM] = 3;
disk.avail->idx++;
```

这里有两个容易混淆的概念：

- `ring[]` 中存放的是描述符索引，不是磁盘数据，也不是描述符本身。
- `idx` 是持续递增的计数器，而不是简单地在 `0` 到 `NUM-1` 之间循环。例如，队列大小 `NUM = 8` 时，第 9 次发布请求对应的环形数组位置是 `8 % 8 = 0`，但计数器仍然继续递增。

设备处理完请求后，也会在已用环中写入对应的描述符链头索引，并更新 `used.idx`。驱动据此知道有哪些请求已经完成。

#### 已用环：只传递描述符索引

已用环：

``` c
struct virtq_used {
	u16 flags; 	// always zero
	u16 idx; 	// device increments when it adds a ring[] entry
	struct virtq_used_elem ring[NUM];
};
```

### `struct disk`：磁盘对象

#### 静态磁盘对象

以下为 `os/src/virtio_disk.c` 的静态状态定义节选，保留源码注释。当前只有一个设备实例、queue 0 和一个在途请求；不是所有 8 个描述符都可并发提交。

```c
static struct disk
{
    // 这两页内存用于存放 (descriptors, avail,used） 这三个队列
    // 没有像xv6使用kalloc来分配两页连续内存
    // 这两页内存被分成了三个部分即：(descriptors, avail,used）

    char pages[2 * PAGE_SIZE];

    // 总共有 NUM 个descriptor，
    struct virtq_desc *desc;


    struct virtq_avail *avail;

    struct virtq_used *used;

    char free[NUM];
    reg_t base;
    bool pending;
    void *data;

    SleepMutex submit_lock;
    WaitQueue complete_wait;
    int active_head; /* -1 until a request is prepared, cleared after reclaim. */
#ifdef TIMEROS_SCHED_SELFTEST
    unsigned submissions, completions;
#endif
    u16 used_idx; 

    struct {
		void *data;
		char status;
	} info[NUM]; 

    struct virtio_blk_req ops[NUM];
}__attribute__((aligned(PAGE_SIZE))) disk;
```

#### `virtio_disk_init()`：初始化磁盘对象

源码：`quard-star/os/src/virtio_disk.c`，以下为 `virtio_disk_init()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static int virtio_disk_init(Device *dev)
{

    assert(!intr_get() && !scheduler_is_started());
    memset(&disk, 0, sizeof(disk));
    mutex_init(&disk.submit_lock);
    wait_queue_init(&disk.complete_wait);
    disk.active_head = -1;
    disk.base = dev->resource->base;
    dev->private = &disk;
    if (dev->resource->instance || dev->resource->size < 0x108) return DEV_EINVAL;
    u32 status = 0;

    // 做一些检查操作，判断MMIO相关寄存器没有问题
    if(*VTMO_REG(VIRTIO_MMIO_MAGIC_VALUE) != 0x74726976 || 
       *VTMO_REG(VIRTIO_MMIO_VERSION) != 1 ||
       *VTMO_REG(VIRTIO_MMIO_DEVICE_ID) != 2 ||
       *VTMO_REG(VIRTIO_MMIO_VENDOR_ID) != 0x554d4551){
        return DEV_ENODEV;
    }

    // 第1步 重置设备
    *VTMO_REG(VIRTIO_MMIO_STATUS) = status;

    // 第2步 设置 Satus 寄存器第0位 os识别到设备
    status |= VIRTIO_CONFIG_S_ACKNOWLEDGE;
	*VTMO_REG(VIRTIO_MMIO_STATUS) = status;

    // 第3步 设置 Satus 寄存器第1位 os知道如何驱动设备
	status |= VIRTIO_CONFIG_S_DRIVER;
	*VTMO_REG(VIRTIO_MMIO_STATUS) = status;

    // 第4步 协商 feature
    u64 features = *VTMO_REG(VIRTIO_MMIO_DEVICE_FEATURES);
    features &= ~(1 << VIRTIO_BLK_F_RO);         
	features &= ~(1 << VIRTIO_BLK_F_SCSI);      
	features &= ~(1 << VIRTIO_BLK_F_CONFIG_WCE);
	features &= ~(1 << VIRTIO_BLK_F_MQ);
	features &= ~(1 << VIRTIO_F_ANY_LAYOUT);
	features &= ~(1 << VIRTIO_RING_F_EVENT_IDX);
	features &= ~(1 << VIRTIO_RING_F_INDIRECT_DESC);
    *VTMO_REG(VIRTIO_MMIO_DRIVER_FEATURES) = features;

    // 第5步 协商完成
    status |= VIRTIO_CONFIG_S_FEATURES_OK;
    *VTMO_REG(VIRTIO_MMIO_STATUS) = status;

    *VTMO_REG(VIRTIO_MMIO_GUEST_PAGE_SIZE) = PAGE_SIZE;

    // 第6步 确保FEATURES_OK
    status = *VTMO_REG(VIRTIO_MMIO_STATUS);
    if(!(status & VIRTIO_CONFIG_S_FEATURES_OK))
        return DEV_EIO;
    
    // 第7步 initialize queue 0.
	*VTMO_REG(VIRTIO_MMIO_QUEUE_SEL) = 0;

    // check maximum queue size.
    u32 max = *VTMO_REG(VIRTIO_MMIO_QUEUE_NUM_MAX);
    if (max == 0)
        return DEV_ENODEV;
    if (max < NUM)
        return DEV_ENOTSUP;
    *VTMO_REG(VIRTIO_MMIO_QUEUE_NUM) = NUM;
    *VTMO_REG(VIRTIO_MMIO_QUEUE_ALIGN) = PAGE_SIZE;

    // desc = pages -- num * virtq_desc
	// avail = pages + 0x40 -- 2 * uint16, then num * uint16
	// used = pages + 4096 -- 2 * uint16, then num * vRingUsedElem

	disk.desc = (struct virtq_desc *)disk.pages;
	disk.avail = (struct virtq_avail *)(disk.pages +
					    NUM * sizeof(struct virtq_desc));
	disk.used = (struct virtq_used *)(disk.pages + PAGE_SIZE);
	*VTMO_REG(VIRTIO_MMIO_QUEUE_PFN) = (u32)((u64)disk.pages / PAGE_SIZE);

	// all NUM descriptors start out unused.
	for (int i = 0; i < NUM; i++)
		disk.free[i] = 1;
    

    /* Capacity is stable during boot (no runtime resize support). */
    dev->sectors = (u64)*VTMO_REG(VIRTIO_MMIO_CONFIG) |
                   ((u64)*VTMO_REG(VIRTIO_MMIO_CONFIG + 4) << 32);
    if (!dev->sectors) return DEV_ENODEV;
    *VTMO_REG(VIRTIO_MMIO_INTERRUPT_ACK) = *VTMO_REG(VIRTIO_MMIO_INTERRUPT_STATUS) & 3;
    return 0;
}
```

`disk.avail = pages + NUM*sizeof(virtq_desc)`；NUM=8、描述符16字节，所以偏移是 **0x80**，不是源码旧注释的0x40。used 从第二页开始。FEATURES_OK、队列 PFN 和页大小使用当前 legacy 实现；driver.start 在 IRQ 绑定后再置 DRIVER_OK。

### 一次读取磁盘如何发生？

读操作从 `block_device_read(dev, sector, buf)` 到 `virtio_read()`，最终调用 `virtio_disk_rw(..., false)`。下面给出共享读写函数，后续小节说明三个描述符的区别。

源码：`quard-star/os/src/virtio_disk.c`，以下为 `virtio_disk_rw()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static int virtio_disk_rw(Device *dev, u64 sector, void *data, bool write)
{
    assert(!in_hard_interrupt());
    TaskControlBlock *self = current_thread();
    assert(self || !scheduler_is_started()); /* NULL in idle is not boot. */
    assert(!self || self->task_state == Running);
    assert(dev->private == &disk && data);
    if (self) mutex_lock(&disk.submit_lock);
    reg_t saved_sie = irq_save();
    assert(disk.active_head == -1 && !disk.pending);

    int idx[3];
    if (alloc3_desc(idx) < 0) panic("virtio disk: no descriptors");
    struct virtio_blk_req *req = &disk.ops[idx[0]];
    req->type = write ? VIRTIO_BLK_T_OUT : VIRTIO_BLK_T_IN;
    req->reserved = 0;
    req->sector = sector;

    disk.desc[idx[0]].addr = (u64)req;
    disk.desc[idx[0]].len = sizeof(*req);
    disk.desc[idx[0]].flags = VRING_DESC_F_NEXT;
    disk.desc[idx[0]].next = idx[1];
    disk.desc[idx[1]].addr = (u64)data;
    disk.desc[idx[1]].len = DEVICE_SECTOR_SIZE;
    disk.desc[idx[1]].flags = VRING_DESC_F_NEXT |
        (write ? 0 : VRING_DESC_F_WRITE);
    disk.desc[idx[1]].next = idx[2];
    disk.info[idx[0]].status = 0xff;
    disk.desc[idx[2]].addr = (u64)&disk.info[idx[0]].status;
    disk.desc[idx[2]].len = 1;
    disk.desc[idx[2]].flags = VRING_DESC_F_WRITE;
    disk.desc[idx[2]].next = 0;

    disk.active_head = idx[0];
    disk.info[idx[0]].data = data;
    disk.data = data;
    disk.pending = true;
    disk.avail->ring[disk.avail->idx % NUM] = idx[0];
    __sync_synchronize();
    disk.avail->idx += 1;
    __sync_synchronize();
    *VTMO_REG(VIRTIO_MMIO_QUEUE_NOTIFY) = 0;
#ifdef TIMEROS_SCHED_SELFTEST
    ++disk.submissions;
    if (test_disk_submit_action) test_disk_submit_action();
#endif

    while (disk.pending) {
        if (self) {
            sleep_on(&disk.complete_wait);
        } else {
            /* No handler can run between this condition check and WFI.
             * Pending individually enabled IRQs wake WFI even with SIE=0.
             * Briefly enable SIE afterwards to dispatch the pending IRQ. */
#ifdef TIMEROS_SCHED_SELFTEST
            if (test_disk_boot_wait_action) test_disk_boot_wait_action();
#endif
            asm volatile("wfi" ::: "memory");
            intr_on();
            asm volatile("nop" ::: "memory");
            intr_off();
        }
    }
    __sync_synchronize();
    int error = disk.info[idx[0]].status ? DEV_EIO : 0;
    disk.info[idx[0]].data = 0;
    disk.data = 0;
    free_chain(idx[0]);
    disk.active_head = -1;
    irq_restore(saved_sie);
    if (self) mutex_unlock(&disk.submit_lock);
    return error;
}
```

#### 构造请求头

先分配三个空闲描述符；请求头 `type=VIRTIO_BLK_T_IN`（0）、reserved=0、sector 是 512 字节扇区号。请求头描述符只供设备读取，NEXT 指向数据描述符。

#### 构造数据区描述符

读磁盘时，第二项描述符指向调用者的 512 字节缓冲区，flags=NEXT|WRITE；WRITE 表示**设备写内存**。

#### 构造状态区描述符

第三项始终为设备写入的一字节 status，flags=WRITE、不含 NEXT；提交前设为 0xff，完成后 0 表示成功，非零在回收资源后转成 DEV_EIO。

#### 更新`disk`中的信息

先记录 active_head/data/pending，发布 avail ring 的链首索引，经内存屏障后增加 idx，再写 QUEUE_NOTIFY=0。线程路径持提交互斥锁并在完成队列睡眠；启动期无线程则使用 WFI/短暂开中断派发完成。下面是完整 IRQ 完成函数：

源码：`quard-star/os/src/virtio_disk.c`，以下为 `virtio_disk_intr()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static void virtio_disk_intr(unsigned irq, void *context)
{
    Device *dev = context;
    assert(dev->private == &disk && dev->resource->irq == irq && dev->state == DEVICE_READY);
    assert(in_hard_interrupt() && !intr_get());
    *VTMO_REG(VIRTIO_MMIO_INTERRUPT_ACK) =
        *VTMO_REG(VIRTIO_MMIO_INTERRUPT_STATUS) & 0x3;
    __sync_synchronize();
    while (disk.used_idx != disk.used->idx) {
        __sync_synchronize();
        /* Do not convert an untrusted 32-bit ID to a signed array index. */
        u32 id = disk.used->ring[disk.used_idx % NUM].id;
#ifdef TIMEROS_SCHED_SELFTEST
        if (test_disk_invalid_id) id = (u32)-1;
#endif
        if (id >= NUM || disk.active_head != (int)id || !disk.info[id].data ||
            disk.info[id].data != disk.data || !disk.pending)
            panic("virtio_disk_intr status");
#ifdef TIMEROS_SCHED_SELFTEST
        if (test_disk_status_error) {
            disk.info[id].status = 1;
            test_disk_status_error = false;
        }
#endif
        disk.pending = false;
        disk.used_idx += 1;
#ifdef TIMEROS_SCHED_SELFTEST
        ++disk.completions;
#endif
        wake_one(&disk.complete_wait);
    }
}
```

它先 ACK 设备中断，再检查 used 链首 ID、当前请求及数据关联，清 pending 并 wake_one。PLIC complete 仍由公共 IRQ 层执行；最终描述符由被唤醒的提交者释放。非法关联属于内部损坏而 panic。

### 一次写入磁盘如何发生？

写操作经 `block_device_write → virtio_write → virtio_disk_rw(..., true)`，共享同一套提交、等待、完成和回收逻辑，避免另抄一份已过时的函数。

#### 构造请求头

写请求头 type=VIRTIO_BLK_T_OUT（1）；请求头本身仍只读，不设置描述符 WRITE。

#### 构造数据区描述符

写磁盘时，数据描述符 flags=NEXT，**不带 WRITE**，因为设备从内存读取数据。缓冲区必须一直有效到请求返回。

#### 构造状态区描述符

状态描述符仍带 WRITE，由设备报告本次写入结果；status 不等于持久化屏障，当前没有额外 flush/掉电恢复保证。

#### 更新`disk`中的信息

当前 submit_lock 串行化线程请求，完成等待不可取消，先回收三个描述符并解锁，再向上返回错误。缺少超时/重试机制；上层 bio.c 遇普通 I/O 失败会打印设备/扇区/错误码并 panic。FS 锁在外、磁盘锁在内，不能反向加锁。


> **本章校对记录（本轮）**：补齐 DT 全链路，统一资源映射、驱动 probe、PLIC/UART/VirtIO 及错误边界。依据：`os/src/dt.c、platform.c、board.c、initcall.c、device.c、irq.c、uart.c、virtio_disk.c`。验证：37个宿主场景和 IRQ_DEBUG=1 的13个 QEMU DT 场景通过，包含真实双串口和磁盘 I/O。

# 封装 printk 函数

## x86架构实现可变参数

历史的 `typedef char *va_list`、取最后命名参数地址再手工递增的写法，至多用于说明某些 32 位 x86 栈调用布局，不能充当可移植 C 实现；x86-64 等 ABI 使用寄存器传参与不同的 va_list。当前代码直接使用编译器提供的 `<stdarg.h>`，不依赖这一假设。字符串参数传递的是指针，不是把字符串内容压入调用栈。

## Risc-V 架构中的可变参数

本项目是 RV64，参数传递依据所选 LP64/LP64D ABI 和参数类型，不能直接套用 ILP32。整数参数使用 a0–a7，超出寄存器容量的参数按 ABI 放入调用者栈区域；双字宽、结构体与可变参数还有单独规则。float 在可变实参中先提升为 double，char/short 通常提升为 int。

可变参数函数使用 `va_list`、`va_start`、`va_arg`、`va_end`；编译器负责建立寄存器参数的可遍历布局。某次反汇编出现的栈偏移 48 只是该编译器和函数的结果，不能硬编码到打印函数。

<img src="quard-star/寄存器指南.png" alt="寄存器指南" style="zoom: 80%;" />

![奇怪的位置](quard-star/奇怪的位置.png)

以上旧图作为观察示例；当前实现不据图猜 va_list 的内存布局。规则见 [RISC-V psABI 的整数与可变参数调用约定](https://riscv-non-isa.github.io/riscv-elf-psabi-doc/)。

## 6.3 实现printf函数

- 字符串字面量：如果是以`"str"`双引号创建的字符串编译器会自动在末尾添加`'\0'`。
- 字符数组：如果显式初始化字符数组但未预留`'\0'`的空间则不会添加，但不是合法的C字符串。

``` c
char no_null[3] = {'a', 'b', 'c'};  // 不是合法C字符串！
// strlen(no_null) 会导致 未定义行为（可能越界访问内存）
```

- C语言针对字符串的库函数例如`strlen()`等只会返回`'\0'`之前的字符个数。

### 6.3.1 新增os.h:

当前 `os/include/timeros/os.h` 引入 `<stdarg.h>`、公共类型与各模块接口；打印声明位于 `include/timeros/stdio.h`。不再手写 va_list 或猜命名参数栈位置。

### 6.3.2 新增printk.c:

源码：`quard-star/os/src/printk.c`，以下为该文件内容。

```c
#include <timeros/os.h>
void uart_puts(char *s)
{
	while (*s) {
		sbi_console_putchar(*s++);
	}
}


static char out_buf[1000]; // buffer for _vprintf()
static int _vprintf(const char* s, va_list vl)
{
	int res = _vsnprintf(NULL, -1, s, vl);
	if (res+1 >= sizeof(out_buf)) {
		uart_puts("error: output string size overflow\n");
		while(1) {}
	}
	_vsnprintf(out_buf, res + 1, s, vl);
	uart_puts(out_buf);
	return res;
}

int printk(const char* s, ...)
{
	int res = 0;
	va_list vl;
	va_start(vl, s);
	res = _vprintf(s, vl);
	va_end(vl);
	return res;
}

void panic(char *s)
{
	printk("panic: ");
	printk(s);
	printk("\n");
	while(1){};
}
```

格式化核心为 `os/lib/vsprintf.c` 的 `_vsnprintf()`。printk 先计算所需长度，再填充静态缓冲并经 SBI 输出；它不是硬中断中可任意重入的日志系统，也未提供通用的 SMP/线程串行化。源码 res+1>=1000 时会输出错误并原地循环，不能声称按任意长度动态扩容。

### 6.3.3 修改main.c

当前完整启动函数见创建 OS 和调度章节，最先以 SBI 打印 `hello timer os!`，随后准备板级资源；这些早期日志不依赖 DT UART 驱动 probe 已完成。

### 6.3.4 makefile:

`os/Makefile` 的 SRCS_C 包含 `printk.c`、`sbi.c`、`vsprintf.c` 等。内核 printk 与用户 printf 各有封装，用户 printf 最后通过系统调用输出，见“实现系统调用”。


> **本章校对记录（本轮）**：去掉手工猜 va_list 栈偏移的实现，改按 stdarg 与当前 printk/printf 解释。依据：`os/src/printk.c、os/lib/printf.c、vsprintf.c、include/timeros/os.h 及 RISC-V psABI`。验证：四组合编译并运行日志/用户输出；未把静态输出缓冲区描述成可重入实现。

# 文件系统

文件最早来自于计算机用户需要把数据持久保存在 **持久存储设备** 上的需求。由于放在内存中的数据在计算机关机或掉电后就会消失，所以应用程序要把内存中需要保存的数据放到 持久存储设备的数据块（比如磁盘的扇区等）中存起来。随着操作系统功能的增强，在操作系统的管理下，应用程序不用理解持久存储设备的硬件细节，而只需对 **文件** 这种持久存储数据的抽象进行读写就可以了，由操作系统中的文件系统和存储设备驱动程序一起来完成繁琐的持久存储设备的管理与读写。所以本章要完成的操作系统的第一个核心目标是： **让应用能够方便地把数据持久保存起来** 。

大家不要被 **持久存储设备** 这个词给吓住了，这就是指计算机远古时代的卡片、纸带、磁鼓、磁带、磁盘、光盘、闪存和固态硬盘等存储介质；不同介质的易失性不同，汞延迟线等不能一概当作掉电持久存储。我们可以把这些设备叫做 **外存** 。在本章之前，我们仅使用一种存储，就是内存（或称 RAM），内存是一种易失性存储。相比内存，外存的读写速度较慢，容量较大。但内存掉电后信息会丢失，而外存在掉电之后并不会丢失数据。因此，将需要持久保存的数据从内存写入到外存，或是从外存读入到内存是应用的一种重要需求。

## 有什么用

磁盘只提供“读取第 100 个块”“写入第 101 个块”这样的操作。它不知道什么是 `filea`，也不知道文件有多长。文件系统在磁盘块之上建立三种关系：

1. **文件名 → 文件编号`inode`**：在目录里找到 `filea` 对应哪个 `inode`。
2. **文件编号`inode` → 磁盘数据块**：`inode` 记录文件长度，以及内容放在哪些磁盘块。
3. **磁盘数据块 → 内容**：通过块设备驱动读取实际字节。

``` mermaid
flowchart LR
    A["用户程序<br/>open / read / write"] --> B["系统调用<br/>检查用户地址"]
    B --> C["进程文件描述符表<br/>fd → inode、偏移、权限"]
    C --> D["easy-fs<br/>目录、inode、位图"]
    D --> E["块缓存<br/>512 字节块"]
    E --> F["virtio 磁盘驱动"]
    F --> G["fs.img"]
```
![文件系统](./assets/文件系统.png)

## `sys_open()`系统调用

假设程序执行：

``` c
int fd = sys_open("filea", FS_RDONLY);
char buf[14];
sys_read(fd, buf, 14);
```

这里涉及五种不同的编号或对象：

| 名称         | 例子        | 它表示什么                           |
| ------------ | ----------- | ------------------------------------ |
| 文件名       | `filea`     | 人使用的名字                         |
| `inode` 编号 | 假设为 12   | 文件系统内部标识一个文件             |
| 文件内块序号 | 0、1、2…    | 内容在这个文件中的第几个 512 字节块  |
| 磁盘块号     | 假设为 1080 | 内容实际位于磁盘的哪个块             |
| `fd`         | 假设为 3    | **当前进程**用来访问已打开文件的编号 |

它们不能互换。尤其是 **`fd` 不是 `inode` 编号**：两个进程都可能有 `fd 3`，却指向不同文件；同一个文件也可以被打开多次，得到不同 fd。

## `EasyFs`：文件系统对象

``` c
typedef struct {
    void *ctx;		// read / write 的上下文
    
    // 系统调用的函数指针
    int (*read)(void *ctx, efs_u32 block, unsigned char *dst);
    int (*write)(void *ctx, efs_u32 block, const unsigned char *src);
    
    EfsSuper super;	// 超级块
    efs_u32 inode_start, data_bitmap_start, data_start;
} EasyFs;
```

为什么要使用函数指针？为了让同一份 easy-fs 核心代码运行在两个环境：

- 在宿主机制作镜像时，回调通过 `fseeko`、`fread`、`fwrite` 操作 `fs.img`。
- 在 quard-star 内核中，回调通过 `bread`、`bwrite` 操作 virtio 磁盘。

这样，镜像工具和内核不会各自维护一套可能不一致的磁盘格式算法。在`os_main`中调用：

```c
/* 节选 os/src/fs.c：root_fs 为静态对象，fs_init 在设备就绪后调用。 */
static EasyFs root_fs;

void fs_init(void)
{
    fs_lock();
    root_fs.ctx = 0;
    root_fs.read = disk_read;
    root_fs.write = disk_write;
    if (efs_mount(&root_fs) < 0) panic("invalid easy-fs image");
    printk("easy-fs mounted: %d blocks\n", root_fs.super.total_blocks);
    fs_unlock();
}
```

## `disk_read`

```c
static int disk_read(void *ctx, efs_u32 block, unsigned char *dst)
{
    (void)ctx;
    struct buf *b = bread(ROOT_BLOCK_DEVICE, (int)block);
    memcpy(dst, b->data, EFS_BLOCK_SIZE);
    brelse(b);
    return 0;
}
```



## 创建磁盘镜像

```c
int main(int argc, char **argv)
{
    if (argc != 3 && argc != 4) {
        fprintf(stderr, "usage: %s IMAGE PROGRAM_DIR [--reset]\n", argv[0]);
        return 2;
    }
    int reset = argc == 4 && strcmp(argv[3], "--reset") == 0;
    if (argc == 4 && !reset) return 2;
    FILE *file = reset ? fopen(argv[1], "w+b") : fopen(argv[1], "r+b");
    int fresh = reset;
    if (!file && !reset && errno == ENOENT) {
        file = fopen(argv[1], "w+b");
        fresh = 1;
    }
    if (!file) { perror(argv[1]); return 1; }
    EasyFs fs = {.ctx = file, .read = image_read, .write = image_write};
    if (fresh) {
        if (ftruncate(fileno(file), (off_t)IMAGE_BLOCKS * EFS_BLOCK_SIZE) < 0 ||
            efs_format(&fs, IMAGE_BLOCKS) < 0) {
            fprintf(stderr, "failed to format %s\n", argv[1]);
            fclose(file);
            return 1;
        }
    } else if (efs_mount(&fs) < 0) {
        fprintf(stderr, "%s is not an easy-fs image; use --reset explicitly\n", argv[1]);
        fclose(file);
        return 1;
    }
    DIR *dir = opendir(argv[2]);
    if (!dir) { perror(argv[2]); fclose(file); return 1; }
    struct dirent *entry;
    int failed = 0;
    while ((entry = readdir(dir))) {
        if (entry->d_name[0] == '.') continue;
        if (copy_program(&fs, argv[2], entry->d_name) < 0) {
            fprintf(stderr, "failed to import %s\n", entry->d_name);
            failed = 1;
            break;
        }
    }
    closedir(dir);
    if (fflush(file) < 0) failed = 1;
    fclose(file);
    return failed;
}
```

### 格式化磁盘

```c
int efs_format(EasyFs *fs, efs_u32 blocks)
{
    if (!fs || !fs->read || !fs->write || blocks < 2048) return -1;
    efs_u32 inode_bitmap = 1, inode_area = 1024;
    efs_u32 data_total = blocks - 1 - inode_bitmap - inode_area;
    efs_u32 data_bitmap = (data_total + 4096) / 4097;
    fs->super = (EfsSuper){EFS_MAGIC, blocks, inode_bitmap, inode_area,
                           data_bitmap, data_total - data_bitmap};
    layout(fs);
    unsigned char zero[EFS_BLOCK_SIZE];
    bytes_zero(zero, sizeof(zero));
    for (efs_u32 b = 0; b < fs->data_start; ++b)
        if (fs->write(fs->ctx, b, zero) < 0) return -1;
    bytes_copy(zero, &fs->super, sizeof(fs->super));
    if (fs->write(fs->ctx, 0, zero) < 0 ||
        bitmap_set(fs, 1, 0, 1) < 0) return -1;
    EfsDiskInode root;
    bytes_zero(&root, sizeof(root));
    root.type = EFS_DIRECTORY;
    return write_inode(fs, 0, &root);
}
```



## 如何读取磁盘

`fs.img` 是宿主机上的一个文件；QEMU 把它模拟成 quard-star 的磁盘。这次镜像大小为 **32 MiB，共 65,536 个 512 字节块**。布局：

<img src="./assets/磁盘布局.png" alt="磁盘布局" style="zoom:80%;" />

### 超级块

#### `EfsSuper`：整块磁盘的“地图”

``` c
// os/include/timeros/easyfs.h 
typedef struct {
    efs_u32 magic;					// 格式标识
    efs_u32 total_blocks;			// 文件系统总块数
    efs_u32 inode_bitmap_blocks;	// inode 位图 占据的块数
    inode_area_blocks;				// inode 区	 占据的块数
    efs_u32 data_bitmap_blocks;		// 数据位图	   占据的块数
    data_area_blocks;				// 数据区		占据的块数
} EfsSuper;
```

它占 **24 字节**，放在磁盘的第 0 块开头。

- `magic` 是格式标识。挂载时看到预期值 `0x3b800001`，才认为它可能是 easy-fs。
- `total_blocks` 是文件系统总块数。
- 其余四项说明 inode 位图、inode 区、数据位图、数据区各占多少块。

内核启动时看到的只是一长串磁盘块。没有超级块，内核不知道“inode 从哪一块开始”“数据区从哪一块开始”。先读取超级块，再做基本的格式和范围检查。

#### 读取超级块中的信息，保存进`EasyFS`

``` c
#define EFS_BLOCK_SIZE 512

static void bytes_copy(void *d, const void *s, efs_size n)
{
    unsigned char *dst = d;
    const unsigned char *src = s;
    for (efs_size i = 0; i < n; ++i) dst[i] = src[i];
}

static void layout(EasyFs *fs)
{
    fs->inode_start		  = 1 + fs->super.inode_bitmap_blocks;
    fs->data_bitmap_start = fs->inode_start + fs->super.inode_area_blocks;
    fs->data_start 		  = fs->data_bitmap_start + fs->super.data_bitmap_blocks;
}


// 传入文件系统结构体，读取超级块相关信息
int efs_mount(EasyFs *fs)
{
    // 在栈上创建一个大小为 EFS_BLOCK_SIZE 的字节数组 buf，用来暂存从磁盘读取的一个块。
    unsigned char buf[EFS_BLOCK_SIZE];
    // 调用 read 函数 读取超级块到内存中
    if (!fs || !fs->read || !fs->write || fs->read(fs->ctx, 0, buf) < 0)
        return -1;
    // 把超级块的信息复制到文件系统对象中
    bytes_copy(&fs->super, buf, sizeof(fs->super));
    
    // 通过文件系统内存对象的超级块信息
    EfsSuper *s = &fs->super;
    // 计算数据区的起始块号：超级块+inode位图块+inode块+数据位图块
    unsigned long long data_start = 1ULL + s->inode_bitmap_blocks +
        							s->inode_area_blocks + s->data_bitmap_blocks;
    if (data_start > 0xffffffffU)
        return -1;
    // 计算 inode块、数据位图块、数据块的起始块号（inode位图块号固定为 1）
    layout(fs);
    
    if (s->magic != EFS_MAGIC || s->total_blocks < 8 || !s->inode_bitmap_blocks ||
        !s->inode_area_blocks || !s->data_bitmap_blocks || !s->data_area_blocks ||
        fs->data_start >= s->total_blocks ||
        s->data_area_blocks != s->total_blocks - fs->data_start ||
        s->inode_area_blocks < (unsigned long long)s->inode_bitmap_blocks * 1024U ||
        s->data_area_blocks > (unsigned long long)s->data_bitmap_blocks * 4096U)
        return -1;
    
    EfsDiskInode root;
    if (read_inode(fs, 0, &root) < 0 || root.type != EFS_DIRECTORY) return -1;
    return 0;
}
```

### `EfsDiskInode`：单个文件的“档案卡”

``` c
// typedef unsigned int efs_u32;

typedef struct {
    efs_u32 size;
    efs_u32 direct[28];
    efs_u32 indirect1, indirect2, type;
} EfsDiskInode;
```

它恰好占 **128 字节**，因此一个 512 字节磁盘块可以容纳 4 个 inode。

- `size`：文件当前有多少字节。读取是否到达文件末尾，要看它。
- `type`：值为 `EFS_FILE` 或 `EFS_DIRECTORY`。
- `direct[28]`：直接存前 28 个数据块的磁盘块号。
- `indirect1`：指向一个“装有更多块号”的块。
- `indirect2`：指向两层块号索引的第一层。

为什么 inode 不存文件名？因为**名字属于目录中的查找关系，内容和长度属于文件本身**。目录负责从名字找到 inode；找到后，读取文件无需再处理名字。

代码还用编译期检查保证它确实是 128 字节。`os/src/easyfs.c` 文件开头的尺寸检查 很重要：磁盘格式按字节固定，若 C 编译器把结构体排成另一个大小，就会读错后续 inode。

### `inode`位图

**位图**可以理解为一排开关：某一位是 0，表示对应位置空闲；变成 1，表示已分配。创建文件要从 inode 位图找空位；文件变大时，要从数据位图找空块。负责查找和修改这些位。

```c
static int bitmap_set(EasyFs *fs, efs_u32 start, efs_u32 bit, int value)
{
    unsigned char buf[EFS_BLOCK_SIZE];
    efs_u32 block = start + bit / 4096;
    if (fs->read(fs->ctx, block, buf) < 0) return -1;
    unsigned char mask = (unsigned char)(1U << (bit % 8));
    if (value) buf[(bit % 4096) / 8] |= mask;
    else buf[(bit % 4096) / 8] &= (unsigned char)~mask;
    return fs->write(fs->ctx, block, buf);
}
```

### `inode`

**inode** 是文件的“档案卡”。它**记录文件大小、类型，以及内容块的位置，但不存文件名**。一个 inode 占 128 字节，因此一个 512 字节块可以放 4 个 inode。根目录固定使用 inode 0。

``` c
```



目录负责把名字连到 inode：每个目录项占 32 字节，其中 28 字节放名字（最多 27 字节，留一个结尾字节），另 4 字节放 inode 编号。例如 `filea → inode 12`。当前实现只有一个**扁平的根目录**；路径中不能包含 `/`。

代码定义：

``` c
/* The layout is the on-disk layout of rCore Tutorial v3 easy-fs. */
#define EFS_BLOCK_SIZE 512
#define EFS_MAGIC 0x3b800001U
#define EFS_DIRECT 28
#define EFS_INDIRECT (EFS_BLOCK_SIZE / 4)
#define EFS_MAX_DATA_BLOCKS (EFS_DIRECT + EFS_INDIRECT + EFS_INDIRECT * EFS_INDIRECT)
#define EFS_NAME_MAX 27
#define EFS_FILE 0
#define EFS_DIRECTORY 1
```

### 数据位图

## 文件长度增加时，怎样找到更多磁盘块?

inode 放不下一个大文件的所有块号，所以使用三层寻址方式：

| 文件中的块序号 | 查找方式                         | 可覆盖的内容  |
| -------------- | -------------------------------- | ------------- |
| 0～27          | inode 内直接存块号               | 14 KiB        |
| 28～155        | 通过一个一级间接块查块号         | 再增加 64 KiB |
| 156 以后       | 通过二级间接块，再找到一级间接块 | 再增加 8 MiB  |

一个间接块有 512 字节，每个块号占 4 字节，所以能存 **128 个块号**。`block_for()` 根据“文件中的第几个块”走相应路径；写入时若对应块尚不存在，就从位图分配。

```c
static int block_for(EasyFs *fs, EfsDiskInode *inode, efs_u32 index,
                     int create, efs_u32 *block)
{
    if (index >= EFS_MAX_DATA_BLOCKS) return -1;
    if (index < EFS_DIRECT) {
        efs_u32 *slot = &inode->direct[index];
        if (create && !*slot && alloc_data(fs, slot) < 0) return -1;
        *block = *slot;
        return *block ? 0 : -1;
    }
    index -= EFS_DIRECT;
    efs_u32 *top = index < EFS_INDIRECT ? &inode->indirect1 : &inode->indirect2;
    if (index >= EFS_INDIRECT) index -= EFS_INDIRECT;
    if (create && !*top && alloc_data(fs, top) < 0) return -1;
    if (!*top) return -1;
    efs_u32 leaf = *top;
    if (top == &inode->indirect2) {
        efs_u32 pos = index / EFS_INDIRECT, child;
        if (indirect_get(fs, leaf, pos, &child) < 0) return -1;
        if (create && !child) {
            if (alloc_data(fs, &child) < 0 || indirect_set(fs, leaf, pos, child) < 0) return -1;
        }
        leaf = child;
        index %= EFS_INDIRECT;
    }
    if (!leaf || indirect_get(fs, leaf, index, block) < 0) return -1;
    if (create && !*block) {
        if (alloc_data(fs, block) < 0 || indirect_set(fs, leaf, index, *block) < 0) return -1;
    }
    return *block ? 0 : -1;
}
```

例如一个 14 字节的 `filea` 只需要一个数据块，inode 的 `direct[0]` 指向它。读取时，文件系统根据偏移找到这个块，再只取其中需要的字节。读取到文件末尾返回 0；截断文件时释放其数据块和间接索引块。

```c
efs_ssize efs_read_at(EasyFs *fs, efs_u32 id, efs_u32 offset, void *dst, efs_size len)
{
    EfsDiskInode inode;
    if (read_inode(fs, id, &inode) < 0) return -1;
    if (offset >= inode.size) return 0;
    if (len > inode.size - offset) len = inode.size - offset;
    unsigned char buf[EFS_BLOCK_SIZE];
    efs_size done = 0;
    while (done < len) {
        efs_u32 pos = offset + done, block;
        efs_size n = EFS_BLOCK_SIZE - pos % EFS_BLOCK_SIZE;
        if (n > len - done) n = len - done;
        if (block_for(fs, &inode, pos / EFS_BLOCK_SIZE, 0, &block) < 0 ||
            fs->read(fs->ctx, block, buf) < 0) return -1;
        bytes_copy((unsigned char *)dst + done, buf + pos % EFS_BLOCK_SIZE, n);
        done += n;
    }
    return (efs_ssize)done;
}
```

## `open` 返回的 fd 是什么

fd（文件描述符）只是**某个进程手里的编号**，例如 3；它不是磁盘块号，也不是 inode 编号。每个进程有一张 fd 表。0、1、2 预先分别用于标准输入、标准输出、标准错误；打开磁盘文件后，内核找一个空位，并保存一个 `OpenFile` 对象。该对象记录 inode 编号、当前读写偏移、打开权限和引用次数。

``` c
struct OpenFile {
    int refs;
    int kind;
    efs_u32 inode;
    efs_u32 offset;
    unsigned flags;
};
```

例如：

``` c
int main(void)
{
    const char message[] = "Hello, world!";
    char buffer[sizeof(message)] = {0};
    int fd = sys_open("filea", FS_CREATE | FS_WRONLY);
    if (fd < 3 || sys_write(fd, message, sizeof(message)) != sizeof(message) ||
        sys_close(fd) < 0) sys_exit(1);
    fd = sys_open("filea", FS_RDONLY);
    if (fd < 3 || sys_read(fd, buffer, sizeof(buffer)) != sizeof(buffer) ||
        sys_read(fd, buffer, 1) != 0 || sys_close(fd) < 0) sys_exit(2);
    if (strcmp(buffer, message) != 0) sys_exit(3);
    printf("file_test passed!\n");
    sys_exit(0);
    return 0;
}
```

流程是：

1. `sys_open("filea", FS_CREATE | FS_WRONLY)` 进入内核。内核在根目录查找 `filea`；若不存在，就分配 inode 并添加目录项，然后返回 fd。
2. `sys_write(fd, ...)` 根据 fd 找到 `OpenFile`，再根据 inode 和当前偏移写入数据块。写了多少字节，偏移就前进多少。
3. `sys_close(fd)` 释放这个进程持有的描述符。**关闭不删除磁盘上的文件。**
4. 再次以只读方式打开，从偏移 0 读回内容；读到末尾返回 0。

用户程序有自己的地址空间，内核不能把用户传来的指针直接当成内核指针使用。因此系统调用先检查用户地址和读写权限，再**逐页复制**数据；即使缓冲区跨越两个内存页也能处理。

`fork` 后，父子进程的 fd 指向同一个 `OpenFile`，因此共享读写偏移；引用次数保证一方关闭时，另一方仍可使用。进程退出时会关闭剩余描述符。

## 为什么可以保存文件？

以前用户程序被打包进内核，`exec` 按内核里的名字表找程序。这样程序并不是磁盘文件，文件系统也无法承担“保存程序”的工作。现在构建过程先编译用户程序，再由宿主机上的 C 工具把它们写入 `fs.img`。镜像工具 与内核共用 easy-fs 核心代码，只是前者通过宿主机文件读写块，后者通过 virtio 读写块。

启动时内核先初始化磁盘、块缓存和文件系统，再从根目录找到 `initproc`。`exec` 也按名字找文件，检查它是否为有效的 RISC-V ELF，读取程序头，把需要的代码和数据逐页放入进程地址空间，最后切换到新程序入口。

构建时只更新与用户程序同名的文件，其余文件保留，所以运行时写入的 `filea` 在重启后仍可读。`make fs-reset` 才会显式重建并清空镜像；`mkfs.out` 的普通更新模式保留其他文件；`--reset` 才显式重建镜像。


## 访问串行化与失败边界

`fs_sync_init()` 在设备 probe 之前初始化同步对象；`fs_init()` 在设备/IRQ 就绪后挂载文件系统。当前一个 SleepMutex 覆盖 easy-fs、块缓存、fd 引用和共享文件偏移。磁盘系统调用持有这把 FS 锁跨越全部 512 字节 bounce-buffer 分段，避免同一次大写入在各段之间与其他调用交错。stdin 等字符等待须先释放 FS 锁。

运行期锁顺序为 FS → 磁盘提交锁。`bread/bwrite/brelse` 要求调用者持 FS 锁，缓存键是 `(dev, blockno)`；`bio.c` 经块设备注册表路由，不直接绑死某个 virtio 函数。进程退出的最终 fd 关闭不可取消；设备层普通扇区错误可返回 DEV_EIO，缓存层仍会打印并 panic。

持久性范围是同一 fs.img 中完成写入后重启可读取；实现没有日志事务、掉电一致性或 flush 协议，不应把正常重启验收等同于断电恢复保证。文件系统格式以 `include/timeros/easyfs.h` 和 `src/easyfs.c` 为准，可用宿主工具测试，历史验收结果见 `test/README.md`，不能当作本次执行结果。


> **本章校对记录（本轮）**：核对 easy-fs 格式、镜像更新、fd 共享、FS锁及缓存层失败行为。依据：`os/src/easyfs.c、fs.c、bio.c、os/tools/mkfs.c、test_easyfs.c`。验证：宿主 easy-fs 测试通过；四组合 filetest_simple 输出 file_test passed!。未据此声称掉电恢复。

# 物理内存管理

本章先对比 xv6/rCore 的分配思路，再说明当前 TimerOS。前两者的示例不代表本项目直接使用其锁、所有权或地址常量；项目函数/类型以 `quard-star/os/src/address.c`、`task.c`、`loader.c` 和对应头文件为准。

## XV6 的物理内存管理

以下是 xv6 对比示例，按原函数做了节选和注释，并非 TimerOS 的 kalloc/kfree 实现。参考 [xv6-riscv 的 kalloc.c](https://github.com/mit-pdos/xv6-riscv/blob/riscv/kernel/kalloc.c)。

### 管理(`kmem`)

![xv6内存管理](./assets/xv6内存管理.png)

`xv6`内核的起始地址为`KERNBASE = 0X8000 0000`开始，结束的地方为`PHYSTOP = 0X8800 0000`.这之间的`128MB`的地方内核的**代码段**是**可读可执行**的，内核的**数据段**是**可读可写**的。所以实际我们可以分配和管理的地址是**从整个内核映像末尾 end 向上页对齐的位置开始**（不包含仍在使用的数据/BSS）。下面阐述如何对空闲地址页进行管理：

首先拿到可管理的内存空间的起始地址。

``` c
extern char end[];  // 整个内核映像末尾，包含 data/BSS 之后的位置
```
然后定义一个数据结构`kmem`，包含一个锁和一个链表。

``` c
struct run{
    struct run *next;
};  // 链表节点

struct {
    struct spinlock lock;
    struct run *freelist;  // freelist 始终指向当前链表的第一个空闲页
} kmem;  // 未命名结构体，直接声明了一个变量 kmem
```

定义`kinit()`函数，**按页大小扫描**`end-PHYSTOP`之间可用的物理内存页，将可用的物理内存页通过`kmem`维护起来，同时将可用的空闲物理页中的每个字节的数据填充，用于初始化。

``` c
void kinit(){
    initlock(&kmem.lock, "kmem");
    freerange(end, (void*)PHYSTOP);
}

void freerange(void *pa_start, void *pa_end){
    char *p;
    p = (char*) PGROUNDUP((uint64_t) pa_start);
    for(; p + PGSIZE <= (char*)pa_end; p += PGSIZE)  // 从起始页开始按页遍历，释放每一页
        kfree(p);
}
```
### 释放(`kfree`)

``` c
/*释放需要手动传入页的地址(并非页号)，rcore项目中是传入页号*/
void kfree(void *pa){
    /* 检测地址是否按页对齐或者是否超出范围 */
    if((uint64_t)pa % PGSIZE != 0 || (char*)pa < end || (uint64_t)pa >= PHYSTOP)
        panic("kfree");
    
    memset(pa, 1, PGSIZE);  // 内容填充为 1
    
    /* 每个空闲页的指针被强制转换为 struct run*，利用页的起始空间存储 next 指针 */
    struct run *r = (struct run*)pa;
    
    acquire(&kmem.lock);
    /* 将当前页作为节点插入到链表头部 */
    r->next = kmem.freelist;  
    kmem.freelist = r;
    release(&kmem.lock);
}
```

### 分配(`kalloc`) 

与之相对的是`kalloc()`函数，返回的是分配的**一块**物理内存页的指针。逻辑为从`kmem`的链表的头部取出一个空闲页块的指针，然后将链表头部指针后移。

``` c
void *kalloc(void){
    struct run *r;
    
    acquire(&kmem.lock);
    r = kmem.freelist;
    if(r)
        kmem.freelist = r->next;  // 指向下一个待分配的物理内存指针
    release(&kmem.lock);
    
    if(r)
        memset((char*)r, 5, PGSIZE);
    return (void*)r;
}
```

## RCore 的物理内存管理

Rust 算法参照仓库 `examples/rCore-Tutorial-v3/os/src/mm/frame_allocator.rs`，后续 C 代码对应当前 TimerOS 的 address.c/stack.c。Rust FrameTracker 的 Drop 自动归还页，C 移植中需要调用方显式 kfree，不能沿用 Rust 所有权保证。

**rcore**采用的是**栈式**物理页帧管理策略，**以页为单位**。核心的数据结构如下：

``` c
typedef struct 
{
    uint64_t  current;   //空闲内存的起始物理页号
    uint64_t  end;       //空闲内存的结束物理页号
    Stack recycled;      //防止current走回头路，可以让current递增
}StackFrameAllocator;
```

其中各字段的含义为：物理页号`[current, end)`此前均**从未被分配出去过**的物理内存，而当前 C 版的固定栈 recycled（Rust 版使用 Vec）以**后进先出**的方式保存了被回收的物理页号。

因此为了实现这种栈式的管理，我们首先得实现一个栈的数据结构，C++中有`stack`可使用，但C语言中得自己实现。因此当前栈实现在 `os/src/stack.c`，在`timeros` 目录下新建了一个`stack.h`的头文件。

#### 定义栈及操作函数

编写**stack.h**：

```c
#ifndef TOS_STACK_H__
#define TOS_STACK_H__

#include <timeros/os.h>

#define MAX_SIZE 10000

typedef struct {
    u64 data[MAX_SIZE];
    int top;    // 不能定义成无符号类型，不然会导致 -1 > 0
} Stack;

void initStack(Stack *stack);
bool isEmpty(Stack *stack);
bool isFull(Stack *stack);
void push(Stack *stack, u64 value);
u64 pop(Stack *stack);
u64 top(Stack *stack);

#endif
```

编写**stack.c**：

```c
#include <timeros/stack.h>

// 初始化栈
void initStack(Stack *stack) {
    stack->top = -1;
}

// 判断栈是否为空
bool isEmpty(Stack *stack) {
    return stack->top == -1;
}

// 判断栈是否已满
bool isFull(Stack *stack) {
    return stack->top == MAX_SIZE - 1;
}

// 入栈操作
void push(Stack *stack, u64 value) {
    if (isFull(stack)) {
        printk("Stack overflow\n");
        return;
    }
    stack->data[++stack->top] = value;
}

// 出栈操作
u64 pop(Stack *stack) {
    if (isEmpty(stack)) {
        printk("Stack underflow\n");
        return -1; // 表示栈为空或操作失败
    }
    return stack->data[stack->top--];
}

// 获取栈顶元素
u64 top(Stack *stack) {
    if (isEmpty(stack)) {
        printk("Stack is empty\n");
        return -1; // 表示栈为空
    }
    return stack->data[stack->top];
}
```

#### 定义地址/页及函数

将`PhysAddr、VirtAddr、PhysPageNum、VirtPageNum`全部定义为结构体类型，在`Rcore`中可以为这些结构体实现操作函数，但C语言中没有面向对象的特性，因此在`address.c`中手动实现。

```c
#ifndef TOS_ADDRESS_H
#define TOS_ADDRESS_H

#include <timeros/types.h>

#define PAGE_SIZE 0x1000      // 4kb  一页的大小
#define PAGE_SIZE_BITS   0xc  // 12   页内偏移地址长度(页号左移 PAGE_SIZE_BITS 后加页内偏移才是地址)

#define PA_WIDTH_SV39 56      //物理地址长度
#define VA_WIDTH_SV39 39      //虚拟地址长度
#define PPN_WIDTH_SV39 (PA_WIDTH_SV39 - PAGE_SIZE_BITS)  // 物理页号 44位 [55:12]
#define VPN_WIDTH_SV39 (VA_WIDTH_SV39 - PAGE_SIZE_BITS)  // 虚拟页号 27位 [38:12]

//内核开始地址
#define KERNBASE 0x80200000L  
//物理地址结束地址
#define PHYSTOP (KERNBASE + 128*1024*1024)


// Sv39的最大地址空间 512G
#define MAXVA (1L << (9 + 9 + 9 + 12 - 1))

//跳板页开始位置
#define TRAMPOLINE (MAXVA - PAGE_SIZE)

//计算应用内核栈的地址，每个应用的内核栈下都有一个无效的守卫页
#define KSTACK(p) (TRAMPOLINE - ((p)+1)* 2*PAGE_SIZE)

// Sv39 分页机制
#define SATP_SV39 (8ULL << 60)
#define MAKE_SATP(pagetable) (SATP_SV39 | (((u64)pagetable)))
#define MAKE_PAGETABLE(satp) ( satp & (SATP_SV39 - 1) )
// 每个线程的 TrapContext 虚拟地址
#define THREAD_TRAPFRAME(tid) (TRAMPOLINE - ((u64)(tid) + 1) * PAGE_SIZE)


#define PGROUNDUP(sz)  (((sz)+PAGE_SIZE-1) & ~(PAGE_SIZE-1))
#define PGROUNDDOWN(a) (((a)) & ~(PAGE_SIZE-1))

/* 由页表项取出物理地址与标志位 */
#define PTE2PA(pte) (((pte) >> 10) << 12)
#define PTE_FLAGS(pte) ((pte) & 0x3FF)
/* 物理地址 */
typedef struct {
    uint64_t value; 
} PhysAddr;

/* 虚拟地址 */
typedef struct {
    uint64_t value;
} VirtAddr;

/* 物理页号 */
typedef struct  {
    uint64_t value;
} PhysPageNum;

/* 虚拟页号 */
typedef struct {
    uint64_t value;
} VirtPageNum;


/* 定义页表项 */
typedef struct  
{
    uint64_t bits;
}PageTableEntry;

// 定义位掩码常量
#define PTE_V (1 << 0)   //有效位
#define PTE_R (1 << 1)   //可读属性
#define PTE_W (1 << 2)   //可写属性
#define PTE_X (1 << 3)   //可执行属性
#define PTE_U (1 << 4)   //用户访问模式
#define PTE_G (1 << 5)   //全局映射
#define PTE_A (1 << 6)   //访问标志位
#define PTE_D (1 << 7)   //脏位

/* 定义页表 */
typedef struct {
    PhysPageNum root_ppn; //根节点
}PageTable;




void frame_alloctor_init();
void kvminit();
void kvminithart();
PhysPageNum kalloc(void);
void kfree(PhysPageNum ppn);
void PageTable_map(PageTable* pt,VirtAddr va, PhysAddr pa, u64 size ,uint8_t pteflgs);
int PageTable_try_map(PageTable* pt, u64 va, u64 pa, uint8_t flags);

VirtAddr virt_addr_from_size_t(uint64_t v);
PhysAddr phys_addr_from_size_t(uint64_t v);
PhysAddr phys_addr_from_phys_page_num(PhysPageNum ppn);
PhysPageNum floor_phys(PhysAddr addr);
VirtPageNum virt_page_num_from_virt_addr(VirtAddr virt_addr);
VirtPageNum virt_page_num_from_size_t(uint64_t v);
VirtPageNum floor_virts(VirtAddr virt_addr);
/* 根据虚拟页号查找页表项, 不存在时返回 NULL (定义见 address.c) */
PageTableEntry* find_pte(PageTable* pt, VirtPageNum vpn);

/* 用户地址空间管理 (进程 fork/exec/exit 使用) */
int uvmcopy(PageTable* old, PageTable* new, u64 sz);
void uvmunmap(PageTable* pt, VirtPageNum vpn, u64 npages, int do_free);
void uvmfree(PageTable* pt, u64 sz);
void proc_freepagetable(PageTable* pagetable, u64 sz);
#endif
```

在Rcore中可以为这些结构体实现操作函数，但是C语言没有面向对象的特性，因此在`address.c`中手动实现：

```c
#include <timeros/os.h>
#ifdef TIMEROS_SCHED_SELFTEST
#include <selftest.h>
#endif

PhysAddr phys_addr_from_size_t(uint64_t v) {
    PhysAddr addr;
    addr.value = v & ((1ULL << PA_WIDTH_SV39) - 1);
    return addr;
}

PhysPageNum phys_page_num_from_size_t(uint64_t v) {
    PhysPageNum pageNum;
    pageNum.value = v & ((1ULL << PPN_WIDTH_SV39) - 1);
    return pageNum;
}

uint64_t size_t_from_phys_addr(PhysAddr v) {
    return v.value;
}

uint64_t size_t_from_phys_page_num(PhysPageNum v) {
    return v.value;
}
/* 从物理页号转换为实际物理地址 */
PhysAddr phys_addr_from_phys_page_num(PhysPageNum ppn)
{
    PhysAddr addr;
    addr.value = ppn.value << PAGE_SIZE_BITS ;
    return addr;
}

VirtAddr virt_addr_from_size_t(uint64_t v) {
    VirtAddr addr;
    addr.value = v & ((1ULL << VA_WIDTH_SV39) - 1);
    return addr;
}

VirtPageNum virt_page_num_from_size_t(uint64_t v) {
    VirtPageNum pageNum;
    pageNum.value = v & ((1ULL << VPN_WIDTH_SV39) - 1);
    return pageNum;
}

uint64_t size_t_from_virt_addr(VirtAddr v) {
    if (v.value >= (1ULL << (VA_WIDTH_SV39 - 1))) {
        return v.value | ~((1ULL << VA_WIDTH_SV39) - 1);
    } else {
        return v.value;
    }
}

uint64_t size_t_from_virt_page_num(VirtPageNum v) {
    return v.value;
}

/* 物理地址向下取整 */
PhysPageNum floor_phys(PhysAddr phys_addr) {
    PhysPageNum phys_page_num;
    phys_page_num.value = phys_addr.value / PAGE_SIZE;
    return phys_page_num;
}

/* 物理地址向上取整 */
PhysPageNum ceil_phys(PhysAddr phys_addr) {
    PhysPageNum phys_page_num;
    phys_page_num.value = (phys_addr.value + PAGE_SIZE - 1) / PAGE_SIZE;
    return phys_page_num;
}

/* 虚拟地址向下取整 */
VirtPageNum floor_virts(VirtAddr virt_addr) {
    VirtPageNum virt_page_num;
    virt_page_num.value = virt_addr.value / PAGE_SIZE;
    return virt_page_num;
}

/* 把虚拟地址转换为虚拟页号 */
VirtPageNum virt_page_num_from_virt_addr(VirtAddr virt_addr)
{
    VirtPageNum vpn;
    vpn.value =  virt_addr.value / PAGE_SIZE;
    return vpn;
}
```
#### 管理（`allocator`）

首先定义一个`new`函数，用于创建`FrameAllocator`的实例，只需将区间两端设为 0， 然后创建一个初始化栈。

``` c
/* 内存分配器 */
typedef struct 
{
    uint64_t current;   //空闲内存的起始物理页号
    uint64_t  end;      //空闲内存的结束物理页号
    Stack recycled;     // 
}StackFrameAllocator;


void StackFrameAllocator_new(StackFrameAllocator *allocator) {
    allocator->current = 0;  // 页号
    allocator->end = 0;      // 页号
    initStack(&allocator->recycled);
}
```

然后是`init`函数，用于将`[current, end)`初始化为可用物理页号区间：

```c
void StackFrameAllocator_init(StackFrameAllocator *allocator, PhysPageNum l, PhysPageNum r) {
    allocator->current = l.value;
    allocator->end = r.value;
}
```
#### 页的分配（`alloc`）

接下来是对物理页帧的分配实现：**首先**检查有无之前回收的页，如果有则直接弹出栈顶并返回；**否则**就分配新的页号。

```c
PhysPageNum StackFrameAllocator_alloc(StackFrameAllocator *allocator) {
    PhysPageNum ppn;
    if (allocator->recycled.top >= 0) {
        ppn.value = pop(&(allocator->recycled));
    } else {
        if (allocator->current == allocator->end) {
            ppn.value = 0; // Return 0 as None
        } else {
            ppn.value = allocator->current++;
        }
    }
    /* 清空此页内存 ： 注意不能覆盖内核代码区，分配的内存只能是未使用部分*/
    PhysAddr addr = phys_addr_from_phys_page_num(ppn);
    if (ppn.value != 0)
        memset((void*)addr.value,0,PAGE_SIZE);
    return ppn;
}
```

#### 页的回收（`dealloc`）

当前 C 实现的检查仅覆盖“不小于 current”和重复回收，未保存初始下界，也没有验证传入 ppn 确实来自本分配器；recycled 固定容量为10000，push 满时只打印并返回。因此不能把下面两条检查称为完整合法性证明。

在进行`dealloc`的时候，需要检查回收页面的合法性，然后将其压入`recycled`栈中。回收页面合法有两个条件：

- 该页面一定之前被分配出去过，因此**物理页号一定小于`current`**。
- 该页面没有处于正在回收状态，因此**它的物理页号也不能在栈`recycled`中找到**。

```c
void StackFrameAllocator_dealloc(StackFrameAllocator *allocator, PhysPageNum ppn) {
    uint64_t ppnValue = ppn.value;
    // 检查回收的页面之前一定被分配出去过
    if (ppnValue >= allocator->current) {
        printk("Frame ppn=%lx has not been allocated!\n", ppnValue);
        return;
    }
    // 检查未在回收列表中
    if(allocator->recycled.top>=0)
    {
        for (size_t i = 0; i <= allocator->recycled.top; i++)
        {
            if(ppnValue ==allocator->recycled.data[i] )
            return;
        }
    }
    // 回收物理内存页号
    push(&(allocator->recycled), ppnValue);
}
```

编写测试代码：

```c
/* 使用实际接口的调用示意；省略错误分支，不是内核自动运行的测试。 */
PhysPageNum first = kalloc();
if (first.value) kfree(first);
PhysPageNum reused = kalloc();
if (reused.value) kfree(reused);
```
## SV39 分页

为了方便实现虚拟页面到物理页帧的地址转换，我们给每个**虚拟页面**和**物理页帧**一个编号，分别称为 **虚拟页号** (VPN, Virtual Page Number) 和 **物理页号** (PPN, Physical Page Number)**（ 页号 * pagesize(4KB) + 页内偏移就是地址 ）** 。

每个应用都有一个表示地址映射关系的页表 (Page Table) ，记录了该应用每个虚拟页面映射到物理内存中的哪个物理页帧。每个物理页号（PPN）在 整个物理地址空间内是唯一的。

如果将页表看成一个键值对，其键的类型为虚拟页号，值的类型则为物理页号。当 MMU 进行地址转换的时候，虚拟地址会分为两部分（虚拟页号 + 页内偏移），**MMU首先找到虚拟地址所在虚拟页面的页号，然后查当前应用的页表，根据虚拟页号找到下级页表（或物理地址）的物理页号（*4kb 也就得到了物理地址）**；最后按照虚拟地址的页内偏移，给物理页号对应的物理页帧的起始地址加上一个偏移量，这就得到了实际访问的物理地址。

### `satp` 寄存器

<img src="./assets/satp寄存器.png" alt="satp寄存器" style="zoom:80%;" />

当 `MODE` 设置为 `0 `的时候，代表S/U 地址翻译关闭；访问仍受 PMP/PMA 等物理保护规则约束；而设置为 `8` 的时候，**SV39 分页机制被启用**，通常的 S/U 取指和访存使用 Sv39 虚拟地址，有效虚拟地址还要求 bit63..39 全等于 bit38；转换后支持的物理地址宽度上限为56位，实际硬件还可更窄；否则则会触发异常，这体现了分页机制的内存保护能力。

Sv39 有512 GiB的规范地址空间，分布在符号扩展后的低/高半区。本内核的 MAXVA 刻意只取低半区上限 `1UL<<38`（256 GiB），不是 `1UL<<39`，而 `56` 位的物理地址在理论上甚至可以访问一块大小比这个地址空间的还高出几个数量级的物理内存。但是实际上无论是虚拟地址还是物理地址，真正有意义、能够通过 MMU 的地址转换或是 CPU 内存控制单元的检查的地址仅占其中的很小一部分，因此它们的理论容量上限在目前都没有实际意义。

### 地址格式与组成

<img src="./assets/地址格式与组成.png" alt="地址格式与组成" style="zoom:80%;" />

![为什么39](./assets/为什么39.png)

### 地址转换流程

多级页表可以节约内存空间，按需分配。

**每一页大小为 4KB，每一个页表项大小为 8 字节（64位），因此每一页可以容纳 512 个页表项（索引为 0..511，最大值0x1ff），刚好 9 位，因此虚拟地址的每 9 位在每一级页表（占据一页）中一定有对应的页表项。**

**物理地址由：物理页号（44位，左移12位就相当于 × 4KB） + 页内偏移（12位）组成。**

![地址转换](./assets/地址转换.png)

- 首先**从`satp`寄存器**的低 44 位取出此进程的 3 级页表的**物理页号**，`× PAGESIZE(4KB)`后得到自己的 3 级页表的物理地址，通过虚拟地址的`vpn[2]` 键对值配对找到 2 级页表的物理页号。
- 将 2 级物理页表号`× PAGESIZE(4KB)`后得到自己的 2 级页表的物理地址，通过虚拟地址的`vpn[1]`进行键对值匹配找到 1 级页表的物理页号。
- 将 1 级物理页表号`× PAGESIZE(4KB)`后得到自己的 1 级页表的物理地址，通过虚拟地址的`vpn[0]`进行键对值匹配得到物理地址的页号。
- 将实际物理页号`× PAGESIZE(4KB) + 12位的offset`就得到了最终的物理地址。

### 页表项

页表项（PTE, Page Table Entry）是一个`64bit`的数据，其低10位存储的是下级物理页的属性和标志位，`[53:10]` 共 44 位存储的是下级页表或叶子映射的**物理页号**。

![页表项](./assets/页表项.png)

## 代码实现

**将`kernelend--PHYSTOP`之间的`freememory`给`FrameAllocator`进行分配。**

### 页表操作

![页表项2](./assets/页表项2.png)

页表项（PTE, Page Table Entry）是一个`64bit`的数据，其低10位存储的是**下级物理页**的属性和标志位，`[53:10]` 共 44 位存储的是下级页表或叶子物理页的页号。

在`address.h`中定义：

``` c
/* 定义页表项 */
typedef struct  
{
    uint64_t bits;
}PageTableEntry;

// 定义位掩码常量
#define PTE_V (1 << 0)   //有效位
#define PTE_R (1 << 1)   //可读属性
#define PTE_W (1 << 2)   //可写属性
#define PTE_X (1 << 3)   //可执行属性
#define PTE_U (1 << 4)   //用户访问模式
#define PTE_G (1 << 5)   //全局映射
#define PTE_A (1 << 6)   //访问标志位
#define PTE_D (1 << 7)   //脏位
```
在`address.c`中定义PTE的操作函数：

```c
PageTableEntry PageTableEntry_new(PhysPageNum ppn, uint8_t PTEFlags) {
    PageTableEntry entry;
    entry.bits = (ppn.value << 10) | PTEFlags;
    return entry;
}

PageTableEntry PageTableEntry_empty() {
    PageTableEntry entry;
    entry.bits = 0;
    return entry;
}

PhysPageNum PageTableEntry_ppn(PageTableEntry *entry) {
    PhysPageNum ppn;
    ppn.value = (entry->bits >> 10) & ((1ul << 44) - 1);
    return ppn;
}

uint8_t PageTableEntry_flags(PageTableEntry *entry) {
    return entry->bits & 0xFF;
}

bool PageTableEntry_is_valid(PageTableEntry *entry) {
    uint8_t entryFlags = PageTableEntry_flags(entry);
    return (entryFlags & PTE_V) != 0;
}
```
### 物理页的访问方法

假设我拿到了物理页号，我要去访问此物理页号对应的物理帧的内存数据。需要定义两个辅助函数：

- 首先是**以一个字节作为单位访问这一页的数据**：因此拿到物理页号后转换为对应的物理地址，再将其转换为一个`uint8_t*`的指针，这样就可以根据此指针操作这一页全部的的 4096 个字节了。

``` c
uint8_t* get_bytes_array(PhysPageNum ppn)
{
    // 先从物理页号转换为物理地址
    PhysAddr addr = phys_addr_from_phys_page_num(ppn);
    return (uint8_t*) addr.value;
}
```
- 然后**假设物理页帧中存储的是 PTE**，我现在要去访问这一个个PTE。同样先拿到物理页号后转换为对应的物理地址，然后将其转换为`PageTableEntry*`指针就可以了。
``` c
PageTableEntry* get_pte_array(PhysPageNum ppn)
{
    // 先从物理页号转换为物理地址
    PhysAddr addr = phys_addr_from_phys_page_num(ppn);
    return (PageTableEntry*) addr.value;  // 指针与数组
}
```
`PageTableEntry *` 是指针，和数组类型不同；当它指向足够大的连续存储区时，可以用 ptr[index] 访问元素。这里依赖该物理页已在当前内核可访问的 RAM 恒等映射中，不能在任意虚拟地址布局下把物理地址强转后直接解引用。

### 通过虚拟地址得到页号索引

一个物理页（4 KB）可以存放 512 个页表项（64bit），所以虚拟地址的每 9 位（512）作为一次寻址映射。

![虚实地址映射](./assets/虚实地址映射.png)

MMU在寻址的流程如上图所示，要先拿到`Virtual_address`的三级页号索引，定义如下辅助函数：
``` c
/* 按照 9 位划分，拿到虚拟页号的三级索引，按照从高到低的顺序返回 */
void indexes(VirtPageNum vpn, size_t *result) 
{
    size_t idx[3];
    for (int i = 2; i >= 0; i--) {  // idx[0]是高地址位
        idx[i] = vpn.value & 0x1ff;   // 00000001_11111111 = 0x1ff
        vpn.value >>= 9;
    }

    for (int i = 0; i < 3; i++) {
        result[i] = idx[i];
    }
}
```
然后依据拿到的虚拟地址的三级页号索引来查找页表项。

在这之前需要定义一个**管理页表的结构体**：**每个应用的地址空间都对应不同的多级页表**，这也就意味着不同程序的根页表是不一样的。因此`PageTable`要保存根页表的物理页号`root_ppn`作为页表唯一的区分标志。

``` c
typedef struct {
    PhysPageNum root_ppn; // 根页表的物理页号
}PageTable;
```
### 地址映射

本实现使用4 KiB叶子页，不实现大页遍历。find_pte 在任一层含叶子层发现 PTE_V=0 都返回 NULL；返回的叶项不是简单“已分配了页表内存”。PageTable_map 用于启动时必需映射，find_pte_create 没有完整处理物理页耗尽；运行期用户映射使用 PageTable_try_map，它返回错误并回滚本次新建的页表层级。不能把两者的失败保证混写。

然后再来看查找/填充页表项的操作：软件函数先接收 `PageTable *` 并遍历；真正启用地址空间时才把 MODE/ASID/root_ppn 编成 token 写入 satp，在根页表中根据虚拟地址的首 9 个索引来找到对应的页表项，如果此页表项为空，则分配一页内存，然后新建一个页表项进行填充。直到三级页表索引完毕，会返回虚拟地址最终对应的三级页表的页表项，此时三级页表的页表项是空的，在进行`map`时只需要对此页表项赋值就行。**核心思想：确保虚拟地址（`vpn`）最终映射到一个有效的物理页**，并且在映射过程中按需分配物理内存（如果尚未分配）。

```c
PageTableEntry* find_pte_create(PageTable* pt,VirtPageNum vpn)
{
    
    // 拿到虚拟页号的三级索引，保存到idx数组中
    size_t idx[3];
    indexes(vpn, idx); 
    //根节点
    PhysPageNum ppn = pt->root_ppn;
    //从根节点开始遍历，如果没有pte，就分配一页内存，然后创建一个
    for (int i = 0; i < 3; i++) 
    {
        //拿到具体的页表项
        PageTableEntry* pte =  &get_pte_array(ppn)[idx[i]];
            if (i == 2) {
                return pte;
            }
        //如果此项页表为空
            if (!PageTableEntry_is_valid(pte)) {
                //分配一页物理内存
                PhysPageNum frame =  StackFrameAllocator_alloc(&FrameAllocatorImpl);
               //新建一个页表项
               *pte =  PageTableEntry_new(frame,PTE_V);
            }
        //取出进入下级页表的物理页号
        ppn = PageTableEntry_ppn(pte);
    }
}

PageTableEntry* find_pte(PageTable* pt, VirtPageNum vpn)
{
    // 拿到虚拟页号的三级索引，保存到idx数组中
    size_t idx[3];
    indexes(vpn, idx); 
    //根节点
    PhysPageNum ppn = pt->root_ppn;
    //从根节点开始遍历，如果没有pte，就返回空
    for (int i = 0; i < 3; i++) 
    {
        //拿到具体的页表项
        PageTableEntry* pte =  &get_pte_array(ppn)[idx[i]];
        //如果此项页表为空, 返回 NULL (含叶子层; uvmcopy/uvmunmap 依赖此语义跳过未映射页)
        if (!PageTableEntry_is_valid(pte)) {
            return NULL;
        }
        if (i == 2) {
            return pte;
        }
        //取出进入下级页表的物理页号
        ppn = PageTableEntry_ppn(pte);
    }
    
}

void PageTable_map(PageTable* pt,VirtAddr va, PhysAddr pa, u64 size ,uint8_t pteflgs)
{
    if(size == 0)
        panic("mappages: size");
    
    PhysPageNum ppn = floor_phys(pa);
    VirtPageNum vpn = floor_virts(va);
    u64 last = (va.value + size - 1) / PAGE_SIZE;
    for(;;)
    {
        PageTableEntry* pte = find_pte_create(pt,vpn);
        assert(!PageTableEntry_is_valid(pte));
        *pte = PageTableEntry_new(ppn,PTE_V | pteflgs);
         
        if( vpn.value == last )
            break;
        
        // 一页一页映射
        vpn.value+=1;
        ppn.value+=1;
    }
}

int PageTable_try_map(PageTable* pt, u64 va, u64 pa, uint8_t flags)
{
#ifdef TIMEROS_SCHED_SELFTEST
    if (test_map_fail_after == 0) { ++test_map_failure_count; return -1; }
    if (test_map_fail_after > 0) --test_map_fail_after;
#endif
    if (!pt->root_ppn.value || !pa || va >= MAXVA || (va & (PAGE_SIZE - 1)) ||
        (pa & (PAGE_SIZE - 1)))
        return -1;
    size_t idx[3];
    indexes(floor_virts(virt_addr_from_size_t(va)), idx);
    PhysPageNum ppn = pt->root_ppn;
    PageTableEntry *created[2] = {0, 0};
    PhysPageNum pages[2];
    for (int level = 0; level < 2; level++) {
        PageTableEntry *pte = &get_pte_array(ppn)[idx[level]];
        if (!PageTableEntry_is_valid(pte)) {
            PhysPageNum child = kalloc();
            if (!child.value) {
                for (int j = level - 1; j >= 0; j--) {
                    if (created[j]) {
                        *created[j] = PageTableEntry_empty();
                        kfree(pages[j]);
                    }
                }
                return -1;
            }
            *pte = PageTableEntry_new(child, PTE_V);
            created[level] = pte;
            pages[level] = child;
        }
        ppn = PageTableEntry_ppn(pte);
    }
    PageTableEntry *leaf = &get_pte_array(ppn)[idx[2]];
    if (PageTableEntry_is_valid(leaf)) {
        for (int j = 1; j >= 0; j--) {
            if (created[j]) {
                *created[j] = PageTableEntry_empty();
                kfree(pages[j]);
            }
        }
        return -1;
    }
    *leaf = PageTableEntry_new(floor_phys(phys_addr_from_size_t(pa)), PTE_V | flags);
    return 0;
}

void PageTable_unmap(PageTable* pt, VirtPageNum vpn)
{
    PageTableEntry* pte = find_pte(pt,vpn);
    assert(!PageTableEntry_is_valid(pte));
    *pte = PageTableEntry_empty();
}
```

## 跳板页

用户虚拟地址空间中的`trampoline`与内核虚拟地址空间中的`trampoline`映射到物理地址空间中相同的页。

> __alltraps 切换 satp 后，PC 仍按同一虚拟地址继续取指，执行 sfence.vma、jr t1。两套页表必须把这段跳板代码所在虚拟页映射到相同物理页，从而跨页表切换连续执行；此时一直是 S 模式，不是先回到 U 模式再跳转。
>
> 位于跳板页的内容为：
>
> ``` assembly
> .section .text.trampoline
> .globl __alltraps
> .align 3
> __alltraps:
> ...
> .globl __restore
> .align 3
> __restore:
> ...
> ```

## 应用地址空间映射管理

### 应用程序的装载

#### 编译应用程序

当前内核与用户程序分别链接，用户 ELF 由文件系统装载到各自进程页表。下面的目录图片是早期布局示意，当前路径为 os/user 源码与 output/user/bin 产物：

![分离](quard-star/分离.png)

当前 time.c 等源文件由 os/user/Makefile 编译，`user.ld`是链接脚本，**开启虚拟地址后，用户程序就可以使用同一个链接脚本了，因为即使被链接到同一个虚拟地址，也会映射到不同的物理地址**。

##### 应用程序

当前 `os/user/time.c` 内容如下，用户调用封装共用 `os/lib/app.c`；程序不再自行重复定义 syscall/sys_write。旧 write.c 不在当前源码中，Makefile 虽保留其非默认规则，不能把它写成当前已构建应用：

```c
#include <timeros/types.h>
#include <timeros/syscall.h>
#include <timeros/string.h>
int main()
{
    uint64_t current_timer = 0;

    while (1)
    {
        current_timer = sys_gettime();
       // printf("current_timer:%x\n",current_timer);
    }
    
    
    return 0;
}
```

`sys_gettime()` 的实际单位见定时器章节，当前此程序只循环读取计数，printf 行已注释。

##### 编译应用的 Makefile

当前 `os/user/Makefile` 将用户程序链接为 ELF，输出到 `output/user/bin/`；文件没有 .elf 后缀也仍是 ELF。以下为实际规则节选：

```make
CROSS_COMPILE = riscv64-unknown-elf-
CFLAGS = -nostdlib -fno-builtin -mcmodel=medany
BIN_DIR = ../../output/user/bin

user_shell:user_shell.c $(LIB)/*.c
	${CC} ${CFLAGS} $(INCLUDE) -T user.ld  $^ -o $(BIN_DIR)/user_shell
```

LIB/INCLUDE/CC 和目录创建规则省略；完整文件见源码。

##### 链接脚本

源码：`quard-star/os/user/user.ld`，完整内容：

```ld
OUTPUT_ARCH(riscv)
ENTRY(main)
BASE_ADDRESS = 0x10000;

SECTIONS
{
    . = BASE_ADDRESS;
    .text : {
        *(.text.entry)
        *(.text .text.*)
    }
    . = ALIGN(4K);
    .rodata : {
        *(.rodata .rodata.*)
        *(.srodata .srodata.*)
    }
    . = ALIGN(4K);
    .data : {
        *(.data .data.*)
        *(.sdata .sdata.*)
    }
    .bss : {
        *(.bss .bss.*)
        *(.sbss .sbss.*)
    }
    /DISCARD/ : {
        *(.eh_frame)
        *(.debug*)
    }
}
```

#### 装载应用程序

##### `build.c`：遍历应用程序的`.bin`文件

![build文件的功能](./assets/build文件的功能.png)

上图保留为旧方案背景，当前构建流程如下。

当前已移除 os/build.c 内嵌应用方式，不再遍历 user/bin 生成汇编；对应构建步骤是 `os/Makefile` 的 build_app 和 fs-image：

```make
build_app:
	$(MAKE) -B -C ./user

fs-image: build_app mkfs.out
	mkdir -p ../output/disk
	./mkfs.out ../output/disk/fs.img ../output/user/bin
```

`tools/mkfs.c` 使用目录遍历读取 `output/user/bin` 中的程序，写入 easy-fs 同名文件。宿主的 opendir/readdir 返回目录项，文件名如需跨多次 readdir 保存就应复制；这些 C 库知识仍适用，但当前内核不依赖按字典序排列的 app_id。

##### **生成汇编代码**

当前构建不生成应用汇编地址表。`.quad`、`.align 3` 和 `.incbin` 分别表示八字节数据、按2^3字节对齐和汇编时插入文件内容，这些是 GNU 汇编知识；它们不能据此证明现有用户 ELF 已嵌入内核。现在文件内容通过 easy-fs 与块设备读取。

##### 生成的`link_app.S`

此文件属于旧嵌入方案，当前源码和构建目标均不生成它。`initproc` 与 `user_shell` 是磁盘根目录中的 ELF 文件；删去旧地址表示例，避免与当前文件系统装载矛盾。

#### 加载应用程序（`load_app()`）

当前启动接口为 `load_initproc()`，而不是按 app_id 调用 load_app。它在 FS 锁下查找文件、分配 PCB/用户根页表并加载镜像，之后 app_init 创建主线程：

源码：`quard-star/os/src/loader.c`，以下为 `load_initproc()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
void load_initproc(void)
{
    fs_lock();
    efs_u32 id;
    if (efs_lookup(fs_instance(), "initproc", &id) < 0) panic("initproc missing from easy-fs");
    ProcessControlBlock *proc = allocproc();
    if (!proc) panic("cannot allocate initproc");
    LoadedImage image = {.pagetable = proc->pagetable};
    if (load_elf(id, &image) < 0) panic("cannot load initproc ELF");
    proc->base_size = image.base_size;
    proc->ustack_base = image.ustack_base;
    proc->entry = image.entry;
    fs_unlock();
}
```

##### `AppMetadata`：存储程序文件

当前使用 `LoadedImage` 临时保存镜像拥有的页表、页范围、栈基址和入口，不复制整个 PCB（其中含队列、fd 和生命周期状态）：

```c
typedef struct loaded_image {
    PageTable pagetable;
    u64 base_size, ustack_base, entry;
} LoadedImage;
```

定义在 `include/timeros/loader.h`。

##### `get_app_data()`：找到 `.elf` 文件

当前 `efs_lookup(fs_instance(), name, &inode)` 返回 inode 编号，`efs_inode()` 获得文件长度与类型，read_exact/efs_read_at 按文件偏移读取 ELF。数据经 FS → bio → Device → VirtIO，不是读取 Flash，也不是解引用 `_num_app`。内核缓冲区中的 ELF 数据和 ELF 指定的用户虚拟地址是两类地址。

##### 解析文件头 (`elf64_ehdr`)

加载器检查 ELF magic、ELF64、小端、EM_RISCV、程序头条目大小、数量和文件边界。它没有实现动态链接/解释器，不应声称是完整 Linux ELF 校验器。结构布局必须保持字段顺序，尤其 Program Header 的 p_offset 位于 p_vaddr 之前：

```c
#ifndef TOS_LOADER_H__
#define TOS_LOADER_H__

typedef struct ProcessControlBlock ProcessControlBlock;

#include <timeros/types.h>
#include <timeros/address.h>
#include <timeros/assert.h>
#include <timeros/stdio.h>


#define EI_NIDENT 16
//所有的ASCII码都可以用“\”加数字（一般是8进制数字）来表示。
#define ELFMAG 0x464C457FU   // 0x464C457FU  "\177ELF"

#define EM_RISCV 0xF3  //risc-v 对应的 e_machine 的value值

#define EI_CLASS     4 //EI_NIDENT 的 第四位
#define ELFCLASSNONE 0
#define ELFCLASS32   1
#define ELFCLASS64   2
#define ELFCLASSNUM  3

#define PT_LOAD 1

#define PF_X 0x1
#define PF_W 0x2
#define PF_R 0x4


/**
 * @brief  elf header 结构体定义
 */
typedef struct {
    u8 e_ident[EI_NIDENT];
    u16 e_type;
    u16 e_machine;
    u32 e_version;
    u64 e_entry;
    u64 e_phoff;
    u64 e_shoff;
    u32 e_flags;
    u16 e_ehsize;
    u16 e_phentsize;
    u16 e_phnum;
    u16 e_shentsize;
    u16 e_shnum;
    u16 e_shstrndx;
} elf64_ehdr_t;

/**
 * @brief  program header 结构体定义
 */
typedef struct {
    u32 p_type;
    u32 p_flags;
    u64 p_offset;
    u64 p_vaddr;
    u64 p_paddr;
    u64 p_filesz;
    u64 p_memsz;
    u64 p_align;
} elf64_phdr_t;
/* Own only image resources, never copy PCB queues, lifecycle or descriptors. */
typedef struct loaded_image {
    PageTable pagetable;
    u64 base_size, ustack_base, entry;
} LoadedImage;
/* Caller owns FS and supplies an empty initialized page table. */
int load_elf(unsigned inode, LoadedImage *image);
void load_initproc(void);

#endif
```

##### `allocproc()`：分配进程根页表、映射跳板页

源码：`quard-star/os/src/task.c`，以下为 `allocproc()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
ProcessControlBlock *allocproc(void)
{
    for (int i = 0; i < MAX_TASKS; i++) {
        ProcessControlBlock *p = &processes[i];
        if (p->used) continue;
        memset(p, 0, sizeof(*p));
        if (new_pagetable(&p->pagetable) < 0) return 0;
    p->pid = nextpid++;
    p->used = true;
    wait_queue_init(&p->child_exit_wait);
    fs_fd_init(p);
    return p;
    }
    return 0;
}
```

源码：`quard-star/os/src/task.c`，以下为 `new_pagetable()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static int new_pagetable(PageTable *pt)
{
    pt->root_ppn = kalloc();
    if (!pt->root_ppn.value) return -1;
    if (PageTable_try_map(pt, TRAMPOLINE, (u64)trampoline, PTE_R | PTE_X) < 0) {
        kfree(pt->root_ppn);
        pt->root_ppn.value = 0;
        return -1;
    }
    return 0;
}
```

##### `load_segment()`：加载程序段

当前函数名为 `load_elf()`，完整实现如下。ELF 装载依据 Program Header；Section Header 用于链接/调试，不是只有可重定位文件才有，不能混淆 e_phoff 与 p_offset。

源码：`quard-star/os/src/loader.c`，以下为 `load_elf()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
int load_elf(unsigned id, LoadedImage *proc)
{
    fs_assert_locked();
    EfsDiskInode file;
    elf64_ehdr_t ehdr;
    if (efs_inode(fs_instance(), id, &file) < 0 || file.type != EFS_FILE ||
        file.size < sizeof(ehdr) || read_exact(id, 0, &ehdr, sizeof(ehdr)) < 0) return -1;
    if (*(u32 *)ehdr.e_ident != ELFMAG || ehdr.e_ident[EI_CLASS] != ELFCLASS64 ||
        ehdr.e_ident[5] != 1 || ehdr.e_machine != EM_RISCV ||
        ehdr.e_phentsize != sizeof(elf64_phdr_t) || ehdr.e_phnum == 0 || ehdr.e_phnum > 64 ||
        ehdr.e_phoff > file.size ||
        (u64)ehdr.e_phnum * ehdr.e_phentsize > file.size - ehdr.e_phoff) return -1;

    u64 max_end = 0;
    for (u16 i = 0; i < ehdr.e_phnum; ++i) {
        elf64_phdr_t ph;
        if (program_header(id, &ehdr, i, &ph) < 0) return -1;
        if (ph.p_type != PT_LOAD) continue;
        if (ph.p_filesz > ph.p_memsz || ph.p_offset > file.size ||
            ph.p_filesz > file.size - ph.p_offset ||
            ph.p_vaddr + ph.p_memsz < ph.p_vaddr ||
            ph.p_vaddr + ph.p_memsz >= TRAMPOLINE ||
            (ph.p_flags & PF_W && !(ph.p_flags & PF_R))) return -1;
        if (ph.p_vaddr + ph.p_memsz > max_end) max_end = ph.p_vaddr + ph.p_memsz;
    }
    u64 stack_limit = THREAD_TRAPFRAME(MAX_THREADS - 1) -
                      (2 * MAX_THREADS + 2) * PAGE_SIZE;
    if (!max_end || max_end > stack_limit - PAGE_SIZE) return -1;
    proc->base_size = PGROUNDUP(max_end);
    proc->ustack_base = proc->base_size;

    for (u16 i = 0; i < ehdr.e_phnum; ++i) {
        elf64_phdr_t ph;
        if (program_header(id, &ehdr, i, &ph) < 0) return -1;
        if (ph.p_type != PT_LOAD || !ph.p_memsz) continue;
        u64 segment_end = ph.p_vaddr + ph.p_memsz;
        u64 file_end = ph.p_vaddr + ph.p_filesz;
        u8 perm = PTE_U | flags_to_mmap_prot(ph.p_flags);
        for (u64 va = PGROUNDDOWN(ph.p_vaddr); va < PGROUNDUP(segment_end); va += PAGE_SIZE) {
            PageTableEntry *pte = find_pte(&proc->pagetable,
                                            floor_virts(virt_addr_from_size_t(va)));
            u64 pa;
            if (!pte) {
                PhysPageNum page = kalloc();
                if (!page.value) return -1;
                pa = phys_addr_from_phys_page_num(page).value;
                if (PageTable_try_map(&proc->pagetable, va, pa, perm) < 0) {
                    kfree(page);
                    return -1;
                }
            } else {
                if (!(pte->bits & PTE_U)) return -1;
                pa = PTE2PA(pte->bits);
                pte->bits |= perm;
            }
            u64 from = va > ph.p_vaddr ? va : ph.p_vaddr;
            u64 to = va + PAGE_SIZE < file_end ? va + PAGE_SIZE : file_end;
            if (from < to && read_exact(id, ph.p_offset + from - ph.p_vaddr,
                                        (void *)(pa + from - va), to - from) < 0) return -1;
        }
    }
    PageTableEntry *start = find_pte(&proc->pagetable,
        floor_virts(virt_addr_from_size_t(ehdr.e_entry)));
    if (!start || (start->bits & (PTE_U | PTE_X)) != (PTE_U | PTE_X)) return -1;
    proc->entry = ehdr.e_entry;
    return 0;
}
```

第一轮检查 PT_LOAD 的文件/内存范围、溢出、W→R 和栈区边界；第二轮按页分配并复制文件部分，kalloc 已清零新页，未覆盖部分保持零。相邻段落在同页时合并权限；这不是强制 W^X 的加载器。最后检查 e_entry 所在页有 U/X，失败由 exec 的暂存镜像回滚；启动 initproc 失败则 panic。

例如 p_offset=0x1000、p_vaddr=0x1800、p_filesz=5000、p_memsz=9000 时，文件读取从0x1000开始，用户地址从0x1800开始；e_phoff 只表示程序头表自身的位置。页覆盖范围应向下/向上取整。

![elf段的文件大小和进程大小](./assets/elf段的文件大小和进程大小.png)

<img src="./assets/解析程序段表.png" alt="解析程序段表" style="zoom:80%;" />

### **进程的用户态虚拟地址空间分布**

`ustack_base` 在加载 ELF 时确定：`load_elf() `找出所有 `PT_LOAD `段的最高结束地址 `max_end_va`，将它向上按页对齐，然后赋给 `proc->ustack_base`。

![用户态地址空间分布](./assets/用户态地址空间分布.png)

### 进程

#### 进程管理

```c
typedef struct ProcessControlBlock
{
    int pid;
    struct ProcessControlBlock* parent;
    PageTable pagetable;
    u64 base_size;              // ELF 映射区结束地址（页对齐）
    u64 ustack_base;            // 各线程用户栈槽位的基址
    u64 entry;
    int exit_code;
    int live_threads;
    bool used;
    bool zombie;
    bool exiting;
    bool cleanup_done;
    WaitQueue child_exit_wait;
    bool tid_used[MAX_THREADS];
    OpenFile *fds[MAX_FD];
} ProcessControlBlock;
```

由于 CPU 中的**最小调度单位是线程**，因此通常都是**依据当前运行的线程来反向获取进程**：

```c
ProcessControlBlock *current_proc(void)
{
    TaskControlBlock *t = current_thread();
    return t ? t->process : 0;
}
```

由于**页表等资源数据进程**，存储在`PCB`中，因此通过`current_thread()`获取当前运行的线程的`TID`，然后获取这个`TID`所属的`PID`，然后获取这个线程的根页表：

``` c
u64 current_thread_user_token(void) {
    return MAKE_SATP(current_proc()->pagetable.root_ppn.value);
}
```

#### 删除进程

```c
void freeproc(ProcessControlBlock *p)
{
    if (!p || !p->used || p == current_proc()) panic("freeproc: active");
    reg_t sie = irq_save();
    for (int i = 0; i < MAX_THREADS; i++)
        if (tasks[i].process == p) mutex_assert_unheld(&tasks[i]);
    assert(p->zombie && p->cleanup_done && p->live_threads == 0);
    for (int i = 0; i < MAX_THREADS; i++)
        if (tasks[i].process == p) {
            irq_assert_thread_clean(&tasks[i]);
            assert(tasks[i].task_state == Zombie);
            assert(!tasks[i].wait_entry && !tasks[i].wait_queue && !tasks[i].wait_interruptible);
        }
    assert(list_empty(&p->child_exit_wait.head));
    for (int i = 0; i < MAX_FD; ++i) assert(!p->fds[i]);
    for (int i = 0; i < MAX_THREADS; i++)
        if (tasks[i].process == p) reap_thread(&tasks[i]);
    proc_freepagetable(&p->pagetable, p->base_size);
    memset(p, 0, sizeof(*p));
    irq_restore(sie);
}
```

### 线程

#### 线程管理

```c
typedef struct TaskControlBlock
{
    TaskState task_state;
    int tid;
    ProcessControlBlock* process;
    TaskContext task_context;
    u64 trap_cx_paddr;
    u64 trap_cx_va;
    u64 kstack;                 // 内核栈顶
    u64 kstack_paddr;
    u64 ustack;                 // 用户栈顶
    int exit_code;
    struct wait_queue *wait_queue;
    struct wait_entry *wait_entry;
    bool exit_requested;
    bool wait_interruptible;
    struct sleep_mutex *held_locks[MAX_HELD_LOCKS];
    unsigned held_count;
#if TIMEROS_IRQ_DEBUG
    IrqState irq_state;
#endif
} TaskControlBlock;
```

使用一个位于`.bss`区的`TaskControlBlock`数组来存储所有线程的信息：

``` c
#define MAX_THREADS 32
static TaskControlBlock tasks[MAX_THREADS];
```

使用一个全局静态变量来记录当前是在运行哪个线程：

``` c
static int current_slot = -1;
```

因此可以获取当前 CPU 正在运行的线程的 `TID`：

```c
TaskControlBlock *current_thread(void)
{
    return current_slot >= 0 ? &tasks[current_slot] : 0;
}
```

#### 创建线程

源码：`quard-star/os/src/task.c`，以下为 `app_init()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
void app_init(void)
{
    ProcessControlBlock *p = &processes[0];
    if (!p->used || !make_thread(p, p->entry, 0, 0)) panic("app_init: no thread");
}
```

应用创建额外线程经 thread_create 验证用户 entry/return_stub 为可执行页，再调用 make_thread；主线程的创建入口已不接收 app_id。

##### 分配 `TID` 和 `TCB`

源码：`quard-star/os/src/task.c`，以下为 `make_thread()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
static TaskControlBlock *make_thread(ProcessControlBlock *p, u64 entry, u64 arg, u64 return_stub)
{
    // 分配 TID 和 TCB
    int tid = alloc_tid(p);
    if (tid < 0) return 0;
    TaskControlBlock *t = 0;
    for (int i = 0; i < MAX_THREADS; i++)
        if (tasks[i].task_state == UnInit) { t = &tasks[i]; break; }
    if (!t) { p->tid_used[tid] = false; return 0; }
    assert(!t->wait_entry && !t->wait_queue);
    mutex_assert_unheld(t);
    irq_assert_thread_clean(t);
    memset(t, 0, sizeof(*t));
    t->tid = tid;
    t->process = p;

    t->trap_cx_va = THREAD_TRAPFRAME(tid);
    if (p->ustack_base > THREAD_TRAPFRAME(MAX_THREADS - 1) -
                          (2 * MAX_THREADS + 2) * PAGE_SIZE) {
        memset(t, 0, sizeof(*t));
        p->tid_used[tid] = false;
        return 0;
    }
    u64 stack_bottom = p->ustack_base + ((u64)tid * 2 + 1) * PAGE_SIZE;
    t->ustack = stack_bottom + PAGE_SIZE;
    if (t->ustack <= stack_bottom || t->ustack >= t->trap_cx_va - PAGE_SIZE ||
        find_pte(&p->pagetable, floor_virts(virt_addr_from_size_t(stack_bottom))) ||
        find_pte(&p->pagetable, floor_virts(virt_addr_from_size_t(t->trap_cx_va))))
        goto fail;
    PhysPageNum page = kalloc();
    if (!page.value) goto fail;
    t->trap_cx_paddr = phys_addr_from_phys_page_num(page).value;
    page = kalloc();
    if (!page.value) goto fail;
    u64 user_stack_pa = phys_addr_from_phys_page_num(page).value;
    page = kalloc();
    if (!page.value) { kfree(floor_phys(phys_addr_from_size_t(user_stack_pa))); goto fail; }
    t->kstack_paddr = phys_addr_from_phys_page_num(page).value;
    u64 kstack_bottom = KSTACK((int)(t - tasks));
    t->kstack = kstack_bottom + PAGE_SIZE;
    if (PageTable_try_map(&p->pagetable, t->trap_cx_va, t->trap_cx_paddr, PTE_R | PTE_W) < 0) {
        kfree(floor_phys(phys_addr_from_size_t(user_stack_pa)));
        goto fail;
    }
    if (PageTable_try_map(&p->pagetable, stack_bottom, user_stack_pa, PTE_R | PTE_W | PTE_U) < 0) {
        kfree(floor_phys(phys_addr_from_size_t(user_stack_pa)));
        goto fail;
    }
    if (PageTable_try_map(&kernel_pagetable, kstack_bottom, t->kstack_paddr, PTE_R | PTE_W) < 0)
        goto fail;
    sfence_vma();
    for (int i = 0; i < MAX_THREADS; i++) {
        TaskControlBlock *other = &tasks[i];
        if (other == t || other->process != p || other->task_state == UnInit) continue;
        assert(other->trap_cx_va != t->trap_cx_va);
        assert(other->trap_cx_paddr != t->trap_cx_paddr);
        assert(other->ustack != t->ustack);
        assert(other->kstack != t->kstack);
    }
    TrapContext *cx = (TrapContext *)t->trap_cx_paddr;
    memset(cx, 0, sizeof(*cx));
    cx->sstatus = (r_sstatus() & ~SSTATUS_SPP) | SSTATUS_SPIE;
    cx->sepc = entry;
    cx->sp = t->ustack;
    cx->ra = return_stub;
    cx->a0 = arg;
    cx->kernel_satp = kernel_satp;
    cx->kernel_sp = t->kstack;
    cx->trap_handler = (u64)trap_handler;
    t->task_context = tcx_init(t->kstack);
    t->task_state = Ready;
    p->live_threads++;
    return t;
fail:
    if (t->kstack_paddr) kfree(floor_phys(phys_addr_from_size_t(t->kstack_paddr)));
    if (t->trap_cx_paddr) {
        uvmunmap(&p->pagetable, floor_virts(virt_addr_from_size_t(t->trap_cx_va)), 1, 0);
        kfree(floor_phys(phys_addr_from_size_t(t->trap_cx_paddr)));
    }
    uvmunmap(&p->pagetable, floor_virts(virt_addr_from_size_t(stack_bottom)), 1, 1);
    memset(t, 0, sizeof(*t));
    p->tid_used[tid] = false;
    return 0;
}
```

TID 从当前进程 tid_used[] 分配，TCB 槽位从全局 tasks[MAX_THREADS] 分配；失败要同时归还两者。上方完整函数也包含下面几节描述的映射及回滚。

##### 依据`TID`分配线程的`TRAPFRAME`

定义 `THREAD_TRAPFRAME(tid)=TRAMPOLINE-(tid+1)*PAGE_SIZE`。同进程线程共享用户页表，各有一页 TrapFrame，映射权限 R/W **不带 U**，所以用户程序不能访问保存的内核信息。

![分配线程的trapframe](./assets/分配线程的trapframe.png)

##### 依据`TID`分配映射线程的用户栈

`B=p->ustack_base` 来自 ELF 最高结束地址向上取整。用户栈底为 B+(2*tid+1)*4096，栈顶再加4096，间隔页不映射：

| TID | 栈底 | 初始 SP |
| --- | --- | --- |
| 0 | B+4096 | B+8192 |
| 1 | B+12288 | B+16384 |
| 2 | B+20480 | B+24576 |

make_thread 检查整个栈槽位空间、加法溢出和已有有效映射，使用 PageTable_try_map 建立栈与 TrapFrame。find_pte 已包含叶子 PTE_V 检查，空项不会误判为有效映射。

![映射线程栈](./assets/映射线程栈.png)

<img src="./assets/线程用户栈映射.png" alt="线程用户栈映射" style="zoom:80%;" />

##### 初始化`TrapContext`

TrapContext 在 TrapFrame 物理页内，sepc=用户入口、sp=用户栈顶、ra=线程返回桩、a0=线程参数；kernel_satp、kernel_sp、trap_handler 供跳板切换到内核。初始 sstatus 清 SPP、置 SPIE，sret 返回 U 模式。

进入跳板时仍使用用户页表，所以 TrapFrame 必须映射在该页表中，但不带 U。sscratch 保存该页虚拟地址，交换后暂存用户 SP；恢复时重新填入 TrapFrame 地址。每个**进程**一套用户根页表，线程共享它，但各有 TrapFrame/栈。

<img src="./assets/trapcontext布局.png" alt="trapcontext布局" style="zoom: 80%;" />

##### 初始化`TaskContext`

假设 CPU 正在运行线程 A，此时操作系统决定切换到线程 B。线程 A 和线程 B 的内核任务都需要保存自己的执行状态，否则线程 A 的内核任务下次恢复执行时，CPU 就不知道应该从哪里继续、使用哪个栈，以及此前保存的寄存器值是什么。因此每个线程的内核态任务都有一个 `TaskContext` 结构体：

``` c
/* S模式的任务上下文 */
typedef struct TaskContext
{
	reg_t ra;	// 返回地址
	reg_t sp;	// 栈指针
    
	reg_t s0;	//	s0 - s11 是 callee-saved registers，需要被调用者保存（调用完毕后进行恢复）
	reg_t s1;
	reg_t s2;
	reg_t s3;
	reg_t s4;
	reg_t s5;
	reg_t s6;
	reg_t s7;
	reg_t s8;
	reg_t s9;
	reg_t s10;
	reg_t s11;
}TaskContext;
```

初始化存储在 TCB 成员中的 `TaskContext`：它决定调度器第一次切换到这个任务时，从哪个内核执行位置开始：注意 首个任务的`task_ctx.ra = (reg_t)trap_return`，因此从临时任务切换到首个任务执行`ret`后，是**接着从`trap_return`执行**。

```c
static TaskContext tcx_init(u64 kstack_top)
{
    TaskContext cx;
    memset(&cx, 0, sizeof(cx));
    cx.ra = (reg_t)trap_return;
    cx.sp = kstack_top;
    return cx;
}
```

#### 删除线程

主要是**解除用户栈、内核栈、Trap 上下文的映射**：

```c
static void reap_thread(TaskControlBlock *t)
{
    ProcessControlBlock *p = t->process;
    if (!p || t == current_thread()) panic("reap running thread");
    reg_t sie = irq_save();
    mutex_assert_unheld(t);
    irq_assert_thread_clean(t);
    assert(t->task_state == Zombie);
    assert(!t->wait_entry && !t->wait_queue && !t->wait_interruptible);
    wait_queue_remove(t);
    u64 stack_bottom = t->ustack - PAGE_SIZE;
    uvmunmap(&p->pagetable, floor_virts(virt_addr_from_size_t(stack_bottom)), 1, 1);
    uvmunmap(&p->pagetable, floor_virts(virt_addr_from_size_t(t->trap_cx_va)), 1, 1);
    uvmunmap(&kernel_pagetable, floor_virts(virt_addr_from_size_t(t->kstack - PAGE_SIZE)), 1, 1);
    sfence_vma();
    p->tid_used[t->tid] = false;
    memset(t, 0, sizeof(*t));
    irq_restore(sie);
}
```

解除映射：

```c
void uvmunmap(PageTable* pt, VirtPageNum vpn, u64 npages, int do_free)
{
    PageTableEntry* pte;
    u64 a;
    for (a = vpn.value; a < vpn.value + npages; a++)
    {
        pte = find_pte(pt,virt_page_num_from_size_t(a));
        if(pte !=0 )
        {
            if(do_free)
            {
                u64 phyaddr = PTE2PA(pte->bits);
                PhysPageNum ppn = floor_phys(phys_addr_from_size_t(phyaddr));
                kfree(ppn);
            }
            *pte = PageTableEntry_empty();
        }
    }
}
```

## 内核地址空间映射管理

### 内核虚拟地址空间结构

![内核虚拟地址空间](./assets/内核虚拟地址空间.png)



当前地址常量在 `address.h`：KERNBASE=`0x80200000`，PHYSTOP=KERNBASE+128 MiB=`0x88200000`。空闲区是整个内核结束向上对齐后到 PHYSTOP，不是“内核结束后固定127MB”，也不等于 QEMU 的全部1GiB RAM。内核 allocator 尚未从 DT memory/reserved-memory 节点动态推导可用 RAM；两份原始 DTB 落在此可分配区内，所以内核必须在 allocator 初始化前保存 owned_blob，后续查询只引用副本。

以下为当前 `os/os.ld` 完整脚本：

```ld
OUTPUT_ARCH(riscv)
ENTRY(_start)
BASE_ADDRESS = 0x80200000;
MEMORY
{ 
	ram (rxai!w) : ORIGIN = 0x80200000, LENGTH = 128M
}
SECTIONS
{
    skernel = ORIGIN(ram);    /* 定义内核起始内存地址 */
	.text : {
        *(.text.entry)
        . = ALIGN(4K);
        trampoline = .;
        *(.text.trampoline);
        . = ALIGN(4K);
		_strampoline = .;
		*(.text .text.*)
		. = ALIGN(4K);
		PROVIDE(etext = .);
	} >ram



	.rodata : {
        . = ALIGN(8);
        __driver_init_start = .;
        KEEP(*(.initcall.driver))
        __driver_init_end = .;
        __probe_init_start = .;
        KEEP(*(.initcall.probe))
        __probe_init_end = .;
		*(.rodata .rodata.*)
		. = ALIGN(4K);
	} >ram


	
	.data : {
		*(.sdata .sdata.*)
		*(.data .data.*)
		. = ALIGN(4K);
		PROVIDE(_data_end = .);
	} >ram

	.bss :{
		*(.sbss .sbss.*)
		*(.bss .bss.*)
		*(COMMON)
		. = ALIGN(4K);
	} >ram
	


	PROVIDE(kernelend = .);
}
```

### 初始化内存管理器

了解完内存分布之后，就可以初始化内存了。**可用内存是从`kernelend`开始到`PHYSTOP`结束之间的大小，内核占据的`.text`代码段和`.data`数据段是不可用的**。在`address.c`中初始化可用内存：

```c
void frame_alloctor_init()
{
    // 初始化时 kernelend 需向上取整
    StackFrameAllocator_new(&FrameAllocatorImpl);
    StackFrameAllocator_init(&FrameAllocatorImpl, \
            ceil_phys(phys_addr_from_size_t((u64)kernelend)), \
            ceil_phys(phys_addr_from_size_t(PHYSTOP)));
}
```

### 恒等映射内核段

内核 RAM 从 KERNBASE 到 PHYSTOP 恒等映射；text 为 R/X，etext 之后含 rodata/data/BSS 和可用 RAM 为 R/W，因此当前 rodata 没有独立只读保护。设备 MMIO 按 board 资源快照映射，trampoline 则是高虚拟地址映射到低处的同一物理代码页，**不是恒等映射**：

```c
PageTable kvmmake(void)
{
    PageTable pt;
    PhysPageNum root_ppn =  kalloc();
    pt.root_ppn = root_ppn;

    // map kernel text executable and read-only.
    PageTable_map(&pt,virt_addr_from_size_t(KERNBASE),phys_addr_from_size_t(KERNBASE), \
                    (u64)etext-KERNBASE , PTE_R | PTE_X ) ;
    // map kernel data and the physical RAM we'll make use of. 
    PageTable_map(&pt,virt_addr_from_size_t((u64)etext),phys_addr_from_size_t((u64)etext ), \
                    PHYSTOP - (u64)etext , PTE_R | PTE_W ) ;
    // Mapping and probing share the prepared board resource snapshot.
    PageTable_map(&pt, virt_addr_from_size_t(board_plic.base), phys_addr_from_size_t(board_plic.base),
                    board_plic.size, PTE_R | PTE_W);
    for (unsigned i = 0; i < board_device_count; ++i) {
        const BoardResource *r = &board_resources[i];
        PageTable_map(&pt, virt_addr_from_size_t(r->base), phys_addr_from_size_t(r->base),
                      r->size, PTE_R | PTE_W);
    }
    // map the trampoline for trap entry/exit to the highest virtual address in the kernel.
    PageTable_map(&pt, virt_addr_from_size_t(TRAMPOLINE), phys_addr_from_size_t((u64)trampoline), \
                    PAGE_SIZE, PTE_R | PTE_X );

    return pt;
}
```

### 依据`TID`分配映射线程的内核栈

<img src="./assets/线程内核栈映射.png" alt="线程内核栈映射" style="zoom:67%;" />

在 make_thread 中依据 **TCB 在全局 tasks[] 中的槽号** 分配线程内核栈（不能用进程内部 TID，否则不同进程会重叠），注意是**在内核的虚拟地址空间中的`TRAMPOLINE`页下分配，使用内核根页表**：

``` c
//跳板页开始位置
#define TRAMPOLINE (MAXVA - PAGE_SIZE)
//计算应用内核栈的地址，每个应用的内核栈下都有一个无效的守卫页
#define KSTACK(p) (TRAMPOLINE - ((p)+1)* 2*PAGE_SIZE)

u64 kstack_bottom = KSTACK((int)(t - tasks));
t->kstack = kstack_bottom + PAGE_SIZE;

page = kalloc();
if (!page.value) { kfree(floor_phys(phys_addr_from_size_t(user_stack_pa))); goto fail; }
t->kstack_paddr = phys_addr_from_phys_page_num(page).value;

if (PageTable_try_map(&kernel_pagetable, kstack_bottom, t->kstack_paddr, PTE_R | PTE_W) < 0)
    goto fail;

sfence_vma();
```

开启SV39的分页模式，只需要去写`satp`寄存器的值就好了，设置为`sv39`分页模式，然后将`root_ppn`写入。（这里有快表的使用）

```c
void kvminithart()
{
  // wait for any previous writes to the page table memory to finish.
  sfence_vma();
  w_satp(kernel_satp);
  // flush stale entries from the TLB.
  sfence_vma();
  reg_t satp = r_satp();
}
```


页表规范见 [RISC-V Supervisor ISA 的 Sv39](https://docs.riscv.org/reference/isa/v20240411/priv/supervisor.html)。写 satp 负责选择页表，sfence.vma 同步地址翻译；跳板和 TrapFrame 都是 S 代码使用的映射，即使位于用户页表也不带 U 权限。本实现没有缺页按需分配、swap 或通用大页支持。


> **本章校对记录（本轮）**：更新磁盘 ELF 装载与页表接口，修正 Sv39、内核范围、线程栈槽号和权限。依据：`os/src/address.c、loader.c、task.c、include/timeros/address.h、loader.h、task.h、os.ld`。验证：宿主/目标编译器验证 ELF64 header=64、program header=56及字段偏移；四组合 kernelend 均低于0x80800000。

# 实现线程/进程调度

RISC-V 特权编码 U=0、S=1、M=3；它描述硬件权限，不能与 FreeRTOS 的任务调度优先级大小规则类比。移植的 OpenSBI 运行在M模式下，U模式下的程序可以通过`ecall`指令调用S模式下（操作系统）提供的服务称之为**ABI**，运行在S模式下的操作系统程序也可以通过`ecall`指令调用 OpenSBI 提供的服务称之为**SBI**。

<img src="quard-star/USM切换.png" alt="USM切换" style="zoom: 67%;" />

我们编写的OS是运行在S态的，向用户态提供的接口标准称是**ABI**，系统调用约定只是 ABI 的一部分，ABI 还包括寄存器、栈和数据布局等规则。用户态触发同步 Trap 的常见原因可分为两种：

- 一是用户态软件为了获得内核态操作系统的服务功能而执行特殊指令（**主动切换**）。
- 二是在执行某条指令期间产生了错误（如执行了用户态不允许执行的指令或其他错误）并被CPU检测到。

特权切换的机制如下图所示：

<img src="quard-star/特权级切换机制.png" alt="特权级切换机制" style="zoom: 67%;" />

## Trap 相关的寄存器

### 相关寄存器

​	用户态的程序通过`ecall`指令陷入S态，操作系统需要对此次`ecall`进行处理，处理完毕后返回到用户态继续执行。应用程序被切换回来之后需要从发出系统调用请求的执行位置恢复应用程序上下文并继续执行，应用程序的上下文包括**通用寄存器**和**栈**两部分。

​	CPU在不同的特权级下共享一套通用寄存器，所以在运行操作系统中，操作系统也会用到这些寄存器，因此在执行操作系统的Trap处理过程之前，需要在某个地方（某内存块/内核的栈）保存这些寄存器并在Trap处理结束之后恢复这些寄存器。本项目用户现场保存在专属 TrapFrame；S 模式被打断的现场保存在当前内核栈。硬件本身不做通用寄存器压栈。

- **`sstatus` 寄存器**：

![sstatus寄存器](quard-star/sstatus寄存器.png)

​	该寄存器`bit[8]:SPP`位表示CPU进入S模式**之前**正在执行的特权级别。当接收到`trap`时，如果`trap`来自U模式，则`SPP`设置为0，否则设置为1。当执行一条`SRET`指令从`trap`处理程序返回时，如果`SPP`为0，则表示此次`trap`来自U模式需要返回`U`模式，如果为1，则特权级别设置为`S`模式；`SPP`设置为0。

​         `bit[1]`（SIE）控制 S 模式下的中断；为 0 时，CPU 在 S 模式运行期间不接收 S 模式中断。

- **`sepc` 寄存器：**

​	发生进入 S 模式的 Trap 时，硬件将被中断或触发异常的指令地址写入`sepc`；`sret`按当前`sepc`寄存器恢复执行。系统调用处理完通常需要让`sepc`越过`ecall`指令。

- **`stvec` 寄存器：**

​	`stvec`设置 S 模式 trap 的入口。Direct 模式下，异常和中断都跳到 BASE；Vectored 模式下，同步异常仍跳到 BASE，异步中断跳到 BASE + 4 × 中断原因编号。CPU 跳到对应地址执行指令，不会从那里再读取一个处理函数地址。

- **`scause`寄存器：**

​	`scause`寄存器记录了**S模式**下异常发生的原因，最高位为`interrupt`字段，**为 1 表示为中断类型异常，否则为同步类型异常**。

Trap 包括异步 Interrupt 和同步 Exception，不应把 Exception 当成二者的统称。它们的区别如下：

- **中断类型异常（Interrupt）**

  - 触发来源：由 **外部硬件信号** 或 **CPU 内部的异步事件** 触发，与当前执行的指令无关。
    - 例如：定时器中断、外部设备中断（UART、GPIO 等）、软件中断等。

  - 关键特性：
    - 异步性：中断的发生与 CPU 正在执行的指令无关，可能在任意指令执行期间被触发。
    - 可屏蔽：通过设置 CSR（如 `mstatus` 中的 `MIE` 位）**可以全局屏蔽或启用中断**。
    - 抢占性：中断会打断当前程序流，优先处理中断服务程序（ISR）。

  - 分类：
    - 外部中断：如 PLIC（平台级中断控制器）转发的外部设备中断。
    - 定时器中断：由 CLINT（核心本地中断器）或定时器触发。
    - 软件中断：通过写 `msip`（Machine Software Interrupt Pending）寄存器触发。


- **同步类型异常（Synchronous Exception）**

  - 触发来源：由 **当前执行的指令** 直接触发，是指令执行过程中的错误或特殊情况。

    - 例如：非法指令、缺页异常、地址对齐错误、系统调用（ECALL）等。

  - 关键特性：
    - 同步性：异常由特定指令的执行导致，触发时机确定（例如执行 `ecall` 时必然触发异常）。
    - 不受 SIE/MIE 中断开关屏蔽：同步异常仍会发生，接收路径由委托等配置决定。
    - 精确异常（Precise Exception）：RISC-V 要求同步异常的 `pc` 必须精确指向触发异常的指令。

  - 常见类型：

    - 指令相关：非法指令（`illegal instruction`）、特权级违规（如用户态执行 `mret`）。
    - 内存相关：加载/存储地址不对齐、缺页异常（Page Fault）。
    - 控制流相关：环境调用（`ecall`）、断点异常（`ebreak`）。

    ---


- **`stval`寄存器：**

​	`stval`寄存器用于保存与异常相关的附加信息。

- **`sscratch`寄存器：**

​	`sscratch`寄存器是一个可读可写的寄存器，在`hart`执行用户代码时，**用于切换上下文的栈**。（这是本内核的软件约定，硬件不自动切换栈）。



### 定义操作寄存器的代码

```c
#ifndef TOS_RISCV_H__
#define TOS_RISCV_H__

#include "os.h"

/* 读取 sepc 寄存器的值 */
static inline reg_t r_sepc()
{
  reg_t x;
  asm volatile("csrr %0, sepc" : "=r" (x) );
  return x;
}

/* scause 记录了异常原因 */
static inline reg_t r_scause()
{
  reg_t x;
  asm volatile("csrr %0, scause" : "=r" (x) );
  return x;
}

// stval 记录了trap发生时的地址
static inline reg_t r_stval()
{
  reg_t x;
  asm volatile("csrr %0, stval" : "=r" (x) );
  return x;
}

// sstatus 寄存器相关位定义
#define SSTATUS_SPP (1L << 8)  // Previous mode, 1=Supervisor, 0=User
#define SSTATUS_SPIE (1L << 5) // Supervisor Previous Interrupt Enable
#define SSTATUS_UPIE (1L << 4) // User Previous Interrupt Enable
#define SSTATUS_SIE (1L << 1)  // Supervisor Interrupt Enable
#define SSTATUS_UIE (1L << 0)  // User Interrupt Enable

/* sstatus记录S模式下处理器内核的运行状态*/
static inline reg_t r_sstatus()
{
  reg_t x;
  asm volatile("csrr %0, sstatus" : "=r" (x) );
  return x;
}


static inline void  w_sstatus(reg_t x)
{
  asm volatile("csrw sstatus, %0" : : "r" (x));
}

/* stvec寄存器 */
static inline void  w_stvec(reg_t x)
{
  asm volatile("csrw stvec, %0" : : "r" (x));
}

static inline reg_t r_stvec()
{
  reg_t x;
  asm volatile("csrr %0, stvec" : "=r" (x) );
  return x;
}

// Supervisor Interrupt Enable
#define SIE_SEIE (1L << 9) // external
#define SIE_STIE (1L << 5) // timer
#define SIE_SSIE (1L << 1) // software

static inline reg_t r_sie()
{
  reg_t x;
  asm volatile("csrr %0, sie" : "=r" (x) );
  return x;
}

static inline void w_sie(reg_t x)
{
  asm volatile("csrw sie, %0" : : "r" (x));
}

static inline reg_t r_mtime()
{
  reg_t x;
  asm volatile("rdtime %0" : "=r"(x));
  // asm volatime("csrr %0, 0x0C01" : "=r" (x) )
  return x;
}


// supervisor address translation and protection;
// holds the address of the page table.
static inline void w_satp(reg_t x)
{
  asm volatile("csrw satp, %0" : : "r" (x));
}

static inline reg_t r_satp()
{
  reg_t x;
  asm volatile("csrr %0, satp" : "=r" (x) );
  return x;
}

// 刷新 TLB.
static inline void sfence_vma()
{
  // the zero, zero means flush all TLB entries.
  asm volatile("sfence.vma zero, zero");
}

// 关闭中断
static inline void intr_off()
{
  asm volatile("csrc sstatus, %0" : : "r" (SSTATUS_SIE) : "memory");
}

// 打开中断
static inline void intr_on()
{
  asm volatile("csrs sstatus, %0" : : "r" (SSTATUS_SIE) : "memory");
}

/* Only SIE is saved/restored, never another context's SPP/SPIE/SUM. */
/* Internal raw operations: scheduler exclusion is not a caller-owned pair. */
static inline reg_t irq_save_raw(void)
{
  reg_t status;
  asm volatile("csrrc %0, sstatus, %1" : "=r" (status)
               : "r" (SSTATUS_SIE) : "memory");
  return status & SSTATUS_SIE;
}

static inline void irq_restore_raw(reg_t sie)
{
  if (sie & SSTATUS_SIE) intr_on();
  else intr_off();
}

// 返回设备中断是否已开启
static inline int intr_get()
{
  reg_t x = r_sstatus();
  return (x & SSTATUS_SIE) != 0;
}
#endif
```

## 实现 内核任务调度 和 Trap

当前内核以单 hart 为边界；S 模式中断只分派与唤醒，不在硬中断内部调度。用户定时器中断在退出硬中断记账后调用 schedule。S 模式有单独的 kernel_irq.S 入口，保存全部必要通用寄存器以及 sepc/sstatus 后调用 trap_from_kernel，返回时恢复；异常仍 panic。

### 触发`Trap`的完整链路

启动时 `os_main()` 先把 `stvec` 设为内核 Trap 入口：

```c
void os_main(reg_t hart, reg_t dtb)
{
   intr_off();
   printk("hello timer os!\n");

   reg_t boot_start = r_mtime();
   int board_error = board_prepare(hart, dtb);
   if (board_error) { printk("board prepare failed: %d\n", board_error); panic("board preparation failed"); }

   // 内存分配器初始化
   frame_alloctor_init();
   
   //初始化内存
   kvminit();

   // 软件同步状态不依赖设备；设备在页表和 trap 就绪后初始化。
   fs_sync_init();
   binit();

   //初始化进程控制块
   procinit();

   //映射内核
   kvminithart();

   //trap初始化
   set_kernel_trap_entry();
   timer_init();
   device_init();
   printk("BOOT_READY dt=%d ticks=%ld timebase=10000000\n", TIMEROS_DEVICE_TREE, (long)(r_mtime()-boot_start));

#ifdef TIMEROS_SCHED_SELFTEST
   selftest_boot(); /* Separate firmware; each suite chooses its disk fixtures. */
#endif

   // 设备中断就绪后再执行磁盘 I/O。
   fs_init();
   load_initproc();
   app_init();

   run_first_task();

}
```

### 协作式任务调度（`sys_yield()`系统调用）

用户 sys_yield 用 `__NR_sched_yield=124` 发起 ecall，分派器直接调用 schedule。当前线程在内核栈中暂停，之后被重新选中时从它上次 `__switch` 的调用点返回，逐层返回 syscall/trap，再经 trap_return 和 __restore 返回用户态。

首次创建线程的 task_context.ra 是 **trap_return**，不是 __restore；首次进入时直接准备用户 satp 和 TrapFrame。yield 不保证一定切到别的线程，只有自己 Ready 时会立即返回。

源码：`quard-star/os/src/task.c`，以下为 `schedule()` 的完整函数；依赖的类型、宏及其他函数见原文件。

```c
void schedule(void)
{
    reg_t sie = irq_save_raw(); /* Lives on THIS caller's stack across __switch. */
    assert(!in_hard_interrupt());
    TaskControlBlock *old = current_thread();
    if (!old) irq_assert_current_clean();
    TaskContext *oldcx = old ? &old->task_context :
        (scheduler_started ? &idle_context : &boot_context);
    if (old && old->task_state == Running) old->task_state = Ready;
    int next = ready_slot();
    scheduler_started = true;
    if (next >= 0) {
        tasks[next].task_state = Running;
        if (next == current_slot) {
            irq_restore_raw(sie);
            return;
        }
        current_slot = next;
        __switch(oldcx, &tasks[next].task_context);
    } else if (oldcx != &idle_context) {
        current_slot = -1;
        __switch(oldcx, &idle_context);
    }
    irq_restore_raw(sie);
}
```

没有 Ready 线程时切 idle；Blocked/Zombie 不进入 Ready 扫描。schedule 用当前调用栈上的 saved SIE 跨切换保存开关，不让不同线程共享同一份恢复状态。

### 通过`switch.S`切换线程的内核任务

`switch.S`接收两个参数,通过`a0`和`a1`寄存器进行传递：`a0`：`current_task_cx_ptr`（当前内核任务的 TaskContext 在内核虚拟地址空间中的虚拟地址）；`a1`：` next_task_cx_ptr`（下一个任务的 TaskContext在内核虚拟地址空间中的虚拟地址）。

`TaskContext task_context`变量属于`TaskControlBlock`的结构体成员，所有`TCB`都存放在全局数组 `tasks[MAX_THREADS]` 中；这个数组位于内核的 `.bss` 区。

所有线程的`TaskContext`都被初始化为：

```c
static TaskContext tcx_init(u64 kstack_top)
{
    TaskContext cx;
    memset(&cx, 0, sizeof(cx));
    cx.ra = (reg_t)trap_return;
    cx.sp = kstack_top;
    return cx;
}
```

**首先保存当前线程的内核任务上下文（`s0-s11、ra、sp(内核栈)`）：**

``` assembly
# save ra & s0~s11 of current execution
sd ra, 0(a0)	# ra 是当前任务 A 在本次 __switch 完成之后本应继续执行的位置。
# save kernel stack of current task
sd sp, 8(a0)

sd s0,  16(a0)
sd s1,  24(a0)
sd s2,  32(a0)
sd s3,  40(a0)
sd s4,  48(a0)
sd s5,  56(a0)
sd s6,  64(a0)
sd s7,  72(a0)
sd s8,  80(a0)
sd s9,  88(a0)
sd s10, 96(a0)
sd s11, 104(a0)
```

**然后是恢复下一个线程的内核任务上下文：**

``` assembly
ld ra, 0(a1)
ld s0, 16(a1)
ld s1, 24(a1)
...
ld s11, 104(a1)

ld sp, 8(a1)	# 内核栈切换为任务 B 的。
```

此时，CPU 的状态已经变为：

```c
ra      = 任务 B 的返回地址
sp      = 任务 B 的内核栈指针
s0~s11  = 任务 B 保存的寄存器值
```

最后执行`ret`指令，也就是`jalr x0, 0(ra)`，将`PC`跳转到`ra`中的地址去执行。

> 为什么上下文只保存 ra、sp 和 s0～s11，不保存其他寄存器？

RISC-V 的 ABI（Application Binary Interface，应用程序二进制接口）规定了不同寄存器的保存责任。

| 寄存器      | ABI 属性               | 此处是否保存 |
| ----------- | ---------------------- | ------------ |
| `ra`        | 返回地址寄存器         | 是           |
| `sp`        | 被调用者须保持         | 是           |
| `s0`～`s11` | Callee-saved           | 是           |
| `a0`～`a7`  | Caller-saved           | 否           |
| `t0`～`t6`  | Caller-saved           | 否           |
| `gp`、`tp`  | 特殊用途，通常保持不变 | 否           |

对符合 ABI 的正常函数调用而言，调用者本来就不能假设 `a0`～`a7`、`t0`～`t6` 在函数返回后保持原值。因此，`__switch` 只需要显式保存和恢复维持内核函数执行连续性所必需的寄存器。

其中 `ra` 虽然不属于普通意义上的 Callee-saved 寄存器，但它决定了当前任务未来恢复时的执行位置，因此必须保存。

### `trap_return()`：传递新线程的用户态页表 / `TRAPFRAME`虚拟地址

首次被调度时进入 trap_return；后续恢复已有内核调用链时，先从 __switch 调用点继续，最终再进入 trap_return。此处展示 trap_return 函数，这里还没有进入用户态。CPU 仍然在 S 模式，使用内核页表和内核栈，由于切换到了新的任务，因此**需要从新的 TCB 中获取新任务的用户态的根页表的物理地址和`TRAPFRAME`在新线程的虚拟地址空间中的虚拟地址**：

```c
void trap_return()  
{  
    assert(!intr_get());
    irq_assert_thread_clean(current_thread());
    task_exit_if_requested();
    /* 把 stvec 设置为内核和应用地址空间共享的跳板页面的起始地址 */  
    set_user_trap_entry();
    /* Trap 上下文在应用地址空间中的虚拟地址 */  
    u64 trap_cx_ptr = current_thread()->trap_cx_va;
    /* 要继续执行的应用地址空间的 token */  
    u64  user_satp = current_thread_user_token();
	/* 计算_restore函数的虚拟地址 */
    u64  restore_va = (u64)__restore - (u64)__alltraps + TRAMPOLINE;  
	asm volatile (    
			"fence.i\n\t"    
			"mv a0, %0\n\t"  // 将trap_cx_ptr传递给a0寄存器  
			"mv a1, %1\n\t"  // 将user_satp传递给a1寄存器  
			"jr %2\n\t"      // 跳转到restore_va的位置执行代码  
			:    
			: "r" (trap_cx_ptr),    
			"r" (user_satp),
			"r" (restore_va)
			: "a0", "a1"
		);
  
}
```

这段代码准备了三个关键量：

| 变量或寄存器             | 含义                                     |
| ------------------------ | ---------------------------------------- |
| `trap_cx_ptr`，传入 `a0` | TrapContext 的虚拟地址                   |
| `user_satp`，传入 `a1`   | 用户地址空间的页表 token                 |
| `restore_va`             | trampoline 映射下的 `__restore` 入口地址 |

`restore_va` 的计算是：$ \text{restore\_va} =\text{TRAMPOLINE} +(\_\_restore-\_\_alltraps) $，它利用两个符号之间的偏移量，找到跳板页面中的 `__restore`。例如，假设：

```c
TRAMPOLINE = 0x3ffffff000
__restore - __alltraps = 0x100
```

那么：

```
restore_va = 0x3ffffff100
```

为什么不能简单使用普通的 `__restore` 链接地址？因为切换页表之后，CPU 还需要继续执行跳板代码。通常内核页表与用户页表都会把同一个 trampoline 物理页面映射到相同的虚拟地址，因此这段代码可以跨越 `satp` 切换继续运行。

``` assembly
.section .text.trampoline
.globl __alltraps
.align 3
__alltrap


.globl __restore
.align 3
__restore:
...
```

### 通过`__restore`回到用户态

先看开头：

```assembly
.globl __restore
.align 3
__restore:
    # a0: *TrapContext in user space
    # a1: user space token

    csrw satp, a1
    sfence.vma

    csrw sscratch, a0
    mv sp, a0
```

**首先切换到`trap_return()`通过`a1`寄存器传递的新的用户态根页表：**

```assembly
csrw satp, a1	# trap_return 中进行了设置
sfence.vma
```

`csrw satp, a1` 将包含 Sv39 MODE 和根页表物理页号的 token 写入 satp，切换到用户进程的地址空间。

> 切换到用户页表不等于立刻进入 U 模式。 此时 CPU 仍在 S 模式，只是使用的页表已经变成用户进程的页表。

`sfence.vma` 用于同步地址转换相关状态，避免继续使用不适当的旧 TLB 翻译结果。

**然后把`trap_return()`中通过`a0`寄存器传递的 用户虚拟地址空间中保存`TrapContext`的虚拟地址保存进`sscratch`和`SP`寄存器：**

```assembly
csrw sscratch, a0
mv sp, a0
```

执行后：

```assembly
sscratch = TRAPFRAME
sp       = TRAPFRAME
```

**`__restore` 会以`SP`当作基地址，从`TrapContext`中恢复新任务的用户态的各个寄存器。**

> 为什么要把 `sscratch` 也设置成 `TRAPFRAME`？
>
> 因为用户程序恢复执行后，未来再次从 U 模式陷入内核时，`__alltraps` 将使用：
>
> ```
> csrrw sp, sscratch, sp
> ```
>
> 这条指令交换 `sp` 与 `sscratch`。只要 `sscratch` 事先保存了 `TRAPFRAME` 的地址，就能在用户栈和陷入上下文之间完成切换，这是 `sscratch` 的核心用途。

**恢复 `sstatus` 和 `sepc`**：

```assembly
ld t0, 32*8(sp)
ld t1, 33*8(sp)

csrw sstatus, t0
csrw sepc, t1
```

- `sepc` 决定返回后的 PC。
- `sstatus` 决定返回后的特权级及中断状态。

在首次启动时，app_init 调用 make_thread，后者已经设置：

```c
sstatus &= ~SSTATUS_SPP;
sstatus |= SSTATUS_SPIE;
cx_ptr->sepc = tasks[app_id].entry;
```

因此，恢复后 `SPP=0`，为 `sret` 返回到 U 模式做好准备。

**恢复通用寄存器**：

```assembly
ld x1, 1*8(sp)
ld x3, 3*8(sp)
ld x4, 4*8(sp)
...
ld x31, 31*8(sp)
```

每条 `ld` 都从 `TrapContext` 对应的槽位恢复一个通用寄存器。为什么不恢复 `x0`？因为 RISC-V 的 `x0` 永远为零，不能被普通指令修改，所以不需要保存和恢复。

> 为什么暂时不恢复 `x2`，也就是 `sp`？
>
> 因为当前的 `sp` 还要充当访问 `TrapContext` 的基地址。如果过早恢复用户栈指针，后面的 `ld` 就会访问错误的位置。因此，代码**把用户栈指针放到最后恢复**。

**最后恢复用户栈`SP`并执行 `sret`**：

```assembly
ld sp, 2*8(sp)

sret
```

第一条指令从 `TRAPFRAME+16` 读取用户栈指针，然后将其写入 `sp`。最后：`sret`进入 U 模式，这是整个首次启动链路中真正进入 U 模式的指令。其关键效果是：

1. PC 恢复为 `sepc`。
2. 特权级恢复为 `sstatus.SPP` 指定的模式。
3. `SPP=0` 时返回 U 模式。
4. `SIE` 从 `SPIE` 恢复，并按架构规则更新状态位。

所以第一次执行 `sret` 后：

```c
PC  = tasks[0].entry
sp  = tasks[0].ustack
Mode = U
```

至此，用户程序开始运行。

### 通过`__alltraps` 陷入

本章 TrapContext 和 switch.S 仅保存整数通用寄存器及所列 CSR，未保存浮点/向量上下文；不能把它视为已经支持任意 F/D/V 程序切换。

用户程序运行后，可能发生定时器中断、系统调用或异常。这时就需要另一段汇编：`__alltraps`。例如当 CPU 执行完一条`ecall`指令准备从 U 模式 Trap 到 S 模式时，硬件会自动完成如下事情：

- `sstatus`寄存器的`SPP`字段修改为**当前 CPU 的特权级**（Trap 回来后是什么优先级）;
- sepc 记录被中断/触发异常的指令地址；ecall 保存的是 ecall 自身，软件成功处理后再加4；
- `scause/stval`分别**记录 Trap 的原因**以及相关的附加信息（给 OS/OpenSBI 信息，如何处理这次 Trap）；

但是，硬件**不会自动保存`TrapContext`**，**不会自动切换页表**，也**不会自动切换栈指针**。这正是 `__alltraps` 存在的原因。

---

**首先读取`sscratch`寄存器中存储的 `TRAPFRAME`页虚拟地址：**

``` assembly
.section .text.trampoline
.globl __alltraps
.align 3

__alltraps:
    csrrw sp, sscratch, sp
```

执行前：

```c
sp       = 用户栈顶
sscratch = TRAPFRAME
```

执行后：

```c
sp       = TRAPFRAME
sscratch = 用户栈顶		// 保存了 原本用户栈的 SP 的值！
```

这一步特别重要。此时 `sp` 指向的是 `TrapContext`，而不是内核栈。因为 **CPU 还没有切换到内核页表**，`__alltraps` 仍然运行在 trampoline 的映射下。它先把用户寄存器保存在用户虚拟地址空间的`TRAPFRAME`页（用户页表已把`TRAPFRAME`页映射到物理地址），保存完`TrapContext`后，再切换到内核页表和内核栈。

**保存用户通用寄存器：**

``` assembly
sd x1, 1*8(sp)
sd x3, 3*8(sp)
sd x4, 4*8(sp)
...
sd x31, 31*8(sp)
```

代码最后通过：

```assembly
csrr t2, sscratch
sd t2, 2*8(sp)
```

把用户栈指针保存到 `TrapContext.x[2]` 所在的位置。

**然后保存 sstatus（特权/中断等状态，不是 SP）和 sepc：**

``` assembly
csrr t0, sstatus
csrr t1, sepc

sd t0, 32*8(sp)
sd t1, 33*8(sp)
```

---

**从`TrapContext`中读取内核根页表物理地址、内核栈的虚拟地址和`trap_handler`的虚拟地址：**

```assembly
ld t0, 34*8(sp)	# TrapContext.kernel_satp
ld t1, 36*8(sp)	# TrapContext.trap_handler
ld sp, 35*8(sp) # TrapContext.kernel_sp
```

这时，`sp` 从 `TRAPFRAME` 地址变成了内核栈指针。注意指令的顺序：`kernel_satp` 和 `trap_handler` 先被读入 `t0`、`t1`，然后才覆盖 `sp`。因此，后续不再需要通过原来的 `sp` 访问 TrapContext 中的这两个字段。接下来：

```assembly
csrw satp, t0
sfence.vma
jr t1
```

依次完成：

1. **切换到内核页表**。
2. 同步地址转换状态。（这里需要跳板页的存在）
3. **跳转到 `trap_handler`**。

---

> 跳板页的作用

> 第一步：执行 `csrw satp, t0`，此时 CPU：
>
> ```assembly
> PC   = 0x40001000
> satp = 用户页表
> ```
>
> 执行结束后：satp = 内核页表。但是！CPU 的 PC 并没有发生跳转，下一条取指的指令仍然位于：
>
> ```
> PC = 0x40001004
> ```
>
> 第二步：CPU 尝试执行 `sfence.vma`，CPU 必须先取出虚拟地址 `0x40001004` 对应的指令。但是此时：
>
> ```c
> satp = 内核页表
> ```
>
> 因此 CPU 会通过内核页表翻译：
>
> ```c
> VA = 0x40001004
> ```
>
> 问题来了：内核页表根本没有映射这个地址！于是 CPU 无法正常完成取指，可能触发指令页故障（Instruction Page Fault）。
>
> 此时甚至还没有执行到 `jr t1`。因此，`t1` 中保存了正确的 `trap_handler` 地址，也没有任何用处，因为 CPU 还没来得及执行跳转指令。
>

### `trap_handler()`进行异常处理

而当CPU完成 Trap 处理准备返回的时候，需要通过一条S特权级的特权指令**`sret`**完成，这一指令完成如下功能：

- CPU 返回到 SPP 指定的特权级，SIE 从 SPIE 恢复，SPIE 置1，SPP 清0。
- CPU跳转到`sepc`寄存器指向的那条指令。

```c
void trap_handler()
{
    set_kernel_trap_entry();
    TrapContext* cx = (TrapContext*)get_current_trap_cx();
    reg_t scause = r_scause();
    reg_t cause_code = scause & 0xfff;

    if (scause & 0x8000000000000000ULL) {
        switch (cause_code) {
        case 5:
            dispatch_interrupt(cause_code);
            /* The interrupt exclusion scope MUST end before switching. */
            schedule();
            break;
        case 9:
            dispatch_interrupt(cause_code);
            break;
        default:
            printk("undefined interrupt scause:%lx\n", scause);
            panic("unexpected user interrupt");
        }
    } else {
        switch (cause_code) {
        case 8: {
            /* exec 会覆写 sepc，必须先跳过 4 字节的 ecall 指令。 */
            cx->sepc += 4;
            uint64_t result = __SYSCALL(cx->a7, cx->a0, cx->a1, cx->a2);
            /* 调度可能切换当前进程，返回值写入当前 trap 上下文。 */
            cx = (TrapContext*)get_current_trap_cx();
            cx->a0 = result;
            break;
        }
        default:
            printk("undefined exception scause:%lx sepc:%lx stval:%lx\n",
                   scause, cx->sepc, r_stval());
            panic("unexpected user exception");
        }
    }
    trap_return();
}
```



### 等待、唤醒与 idle

`waitqueue.c` 在 SIE 关闭的同一临界区内完成条件检查、入队和 Running→Blocked，再 schedule；wake_one/wake_all 先摘链再改 Ready。睡眠返回后必须循环重查条件，以处理伪唤醒和多个等待者竞争，不能把“被唤醒”直接当作已经拿到字节或锁。等待项可位于阻塞调用者栈上，因为该栈在等待期间不被回收，退出/回收前必须解除队列引用。

idle 使用独立内核栈。没有 Ready 时在 SIE=0 下执行 WFI，已单项使能的 pending 中断可以唤醒 WFI；随后短暂开 SIE 让 handler 运行，再关中断重新检查 Ready。WFI 可以提前返回，必须循环检查，不能把它当作等待某个事件的锁。

SleepMutex 可使线程阻塞，IRQ 保存只保存/恢复 SIE 位；不能拿整个旧 sstatus 恢复而覆盖当前 trap 的 SPP/SPIE/SUM。IRQ_DEBUG=0 关闭配对追踪，并不关闭调用语境、资源所有权和退出检查。参考实际实现 `waitqueue.c`、`irqstate.c`、`mutex.c` 和 `task.c::idle_main()`。


> **本章校对记录（本轮）**：修正整数现场、首次调度入口、Trap两条路径、阻塞/唤醒与 idle。依据：`os/src/task.c、trap.c、kerneltrap.S、kernel_irq.S、switch.S、waitqueue.c、irqstate.c、mutex.c`。验证：四组合 shell/文件路径及 DT矩阵通过；没有新增 SMP、浮点/向量现场或完全内核抢占能力。

# 实现分时抢占式任务调度

分时多任务系统中任务的切换不是应用程序主动调用函数放弃CPU的使用权，而是**内核决定**何时切换任务。因此内核要有一个定时器，这个**定时器是通过硬件**提供的时钟中断来实现的。

## RISC-V 的中断类型

- **软件中断**：由软件控制发出的中断；
- **时钟中断**：由时钟电路发出的中断；
- **外部中断**：由外设发出的中断。

`scause`寄存器最高位为 1 时代表此次触发的异常的类型（为 1 是中断类异常，否则为同步类异常）：

![scause中断类型](quard-star/scause中断类型.png)

三种中断类型都有一个 S/M 特权级两个版本。中断的特权级可以决定该中断是否会被屏蔽以及需要 Trap 到CPU哪个特权级进行处理。我们当前是要在 S 态使用时钟中断，这涉及到两个在S态控制中断的寄存器`sstatus`和`sie `。

首先来看`sstatus`寄存器：`bit[1]：SIE`用来**使能 S 态下的三种所有中断**，如果为 0 则屏蔽 S 态下的所有中断。设置为 1 后还需看`sie`这个特权级寄存器中的位。

![sstatus寄存器](quard-star/sstatus寄存器.png)

`sie`的`bit[5]`用来专门使能 S 态的时钟中断。设置为 1 代表使能 S 态的时钟中断；`SSIE`字段控制 S 态的软件中断；`SEIE`字段控制 S 态的外部中断。比如对于S态的时钟中断来说，在 S 模式需 SIE=1 且 STIE=1；在 U 模式时不受 SIE 总开关限制，但仍须 STIE 和 pending/委托条件；在 M 模式时不能被 S 定时器中断抢占。

![sie寄存器](quard-star/sie寄存器.png)

## 定时器

本板 ACLINT MTIMER 的 mtime/mtimecmp 是 **内存映射寄存器，不是 CSR**。mtime 以10 MHz频率递增，达到或超过 mtimecmp 时产生 MTIP；OpenSBI 接收并向 S 模式提供定时器服务。S 模式用 `rdtime` 读取 time CSR shadow，源码包装名虽叫 r_mtime，实际指令是 rdtime。Goldfish RTC 是另一个设备，不应把两个计时设备混为一谈。

当前 timer.c 的 CLOCK_FREQ=10000000、TICKS_PER_SEC=100，每次将下次绝对截止值设为当前 time+100000，即名义10 ms。SBI set_timer 接收绝对 tick，不是微秒时长；每次处理中断后再次设置，不能保证长期无漂移。

## 时钟中断代码实现

### 初始化时钟 寄存器

以下为当前 timer.c 完整内容。特别注意旧名称 get_time_us：实际除以100000，返回的是 **10 ms 单位计数**，没有实现微秒换算。sys_gettime 直接返回该值，所以用户 time 示例中的差值也必须按此单位理解；本轮仅修正文档，不修改接口。

```c
#include <timeros/os.h>
#define CLOCK_FREQ 10000000 
#define TICKS_PER_SEC 100


/* 设置下次时钟中断的cnt值 */
void set_next_trigger()
{
    sbi_set_timer(r_mtime() + CLOCK_FREQ / TICKS_PER_SEC);
}

/* 开启S模式下的时钟中断 */
void timer_init()
{
   /* 先设置下次触发时刻, 清除启动时可能已 pending 的时钟中断
      (QEMU 上电后 mtimecmp=0 而 mtime>0, 使能 STIE 的瞬间会立即触发),
      避免在 stvec 仍指向 trap_from_kernel 时进入内核 trap 而 panic */
   set_next_trigger();
   reg_t sie = r_sie();
   sie |= SIE_STIE;
   w_sie(sie);
   /* SIE 在 sret 时由线程 TrapContext 的 SPIE 恢复；启动阶段保持关闭。 */
}


/* 以us为单位返回时间 */
uint64_t get_time_us()
{
    reg_t time =  r_mtime() / (CLOCK_FREQ / TICKS_PER_SEC);
    return time;
}
```

在操作特权级寄存器的`riscv.h`中添加：

``` c
// Supervisor Interrupt Enable
#define SIE_SEIE (1L << 9) // external
#define SIE_STIE (1L << 5) // timer
#define SIE_SSIE (1L << 1) // software

static inline reg_t r_sie()
{
  reg_t x;
  asm volatile("csrr %0, sie" : "=r" (x) );
  return x;
}

static inline void w_sie(reg_t x)
{
  asm volatile("csrw sie, %0" : : "r" (x));
}

static inline reg_t r_mtime()
{
  reg_t x;
  asm volatile("rdtime %0" : "=r"(x));
  // asm volatime("csrr %0, 0x0C01" : "=r" (x) )
  return x;
}
#endif
```

### 在`trap_handler`中添加对时钟中断的处理

```c
void trap_handler()
{
    set_kernel_trap_entry();
    TrapContext* cx = (TrapContext*)get_current_trap_cx();
    reg_t scause = r_scause();
    reg_t cause_code = scause & 0xfff;

    if (scause & 0x8000000000000000ULL) {
        switch (cause_code) {
        case 5:
            dispatch_interrupt(cause_code);
            /* The interrupt exclusion scope MUST end before switching. */
            schedule();
            break;
        case 9:
            dispatch_interrupt(cause_code);
            break;
        default:
            printk("undefined interrupt scause:%lx\n", scause);
            panic("unexpected user interrupt");
        }
    } else {
        switch (cause_code) {
        case 8: {
            /* exec 会覆写 sepc，必须先跳过 4 字节的 ecall 指令。 */
            cx->sepc += 4;
            uint64_t result = __SYSCALL(cx->a7, cx->a0, cx->a1, cx->a2);
            /* 调度可能切换当前进程，返回值写入当前 trap 上下文。 */
            cx = (TrapContext*)get_current_trap_cx();
            cx->a0 = result;
            break;
        }
        default:
            printk("undefined exception scause:%lx sepc:%lx stval:%lx\n",
                   scause, cx->sepc, r_stval());
            panic("unexpected user exception");
        }
    }
    trap_return();
}
```


用户定时器路径：dispatch_interrupt(5) 只重设截止值和完成 IRQ 记账，返回后 trap_handler 再 schedule；S 模式定时器中断返回原内核执行点，不抢占内核线程。当前支持用户态分时和内核显式阻塞/让出，不是完全可抢占内核。


> **本章校对记录（本轮）**：修正 MMIO/CSR 区别、SIE条件、100 Hz截止值以及 get_time_us 实际单位。依据：`os/src/timer.c、trap.c、include/timeros/riscv.h，QEMU ACLINT 与 OpenSBI timer 实现`。验证：常量与指令对照，四组合运行验证；没有执行真实硬件计时精度/漂移测试。

# 实现`user_shell`

## 启动 shell

内核启动时装载`initproc`并运行它：

```c
/* 节选 os_main：设备就绪、FS 挂载后 */
fs_init();
load_initproc();
app_init();
run_first_task();
```

`initproc`调用`sys_exec("user_shell")`，因此 0 号进程中的主线程程序替换为 shell 程序。

```c
#include <timeros/types.h>
#include <timeros/syscall.h>
#include <timeros/string.h>
int main()
{
    /* 0 号进程(initproc)直接 exec 成用户 shell */
    sys_exec("user_shell");
    return 0;
}
```

## shell 程序

辅助函数：`getchar()`每次通过`sys_read()`系统调用**读取一个字符**，内核从 board_console 对应的 UART 环形缓冲区读取，暂时没有字符时在可取消等待队列阻塞。

```c
char getchar()
{
    char data[1];
    sys_read(stdin,data,1);
    return data[0];
}
```

普通字符会追加到`line`；退格键`0x08`会删掉末尾字符；回车`0x0d`且命令非空时，开始执行。



```c
#include <timeros/types.h>
#include <timeros/syscall.h>
#include <timeros/string.h>

#define LF 0x0a
#define CR 0x0d   //enter
#define DL 0x7f
#define BS 0x08   // backspace
#define BUFFER_SIZE 1024
int main()
{
    printf("Timer os user shell\n");
    printf(">> ");
    char line[BUFFER_SIZE];
    line[0] = '\0';
    while (1)
    {
        char c = getchar();
        switch (c)
        {
        case CR:
            printf("\n");
            if(strlen(line) > 0)
            {
                line[strlen(line)] = '\0';
                int pid = sys_fork();
                printf("pid:%d\n",pid);
                if(pid==0)
                {
                    if (sys_exec(line) < 0) {
                        printf("unknown program: %s\n", line);
                        sys_exit(127);
                    }
                } else if(pid > 0){
                    /* sys_waitpid 声明为无参(内核 wait() 忽略 pid),
                       GCC16 默认 C23 下 `()` 即 (void), 不能传参 */
                    int status = sys_waitpid();
                    printf("child proc exit:%d\n", status);
                }
                line[0] = '\0';
                printf(">> ");
            }
            break;
        case BS:
            if (strlen(line) > 0)
            {
                printf("\b \b");
                line[strlen(line) - 1] = '\0';
            }
            break;
        default:
            printf("%c",c);
            strncat(line,(char*)&c,1);
            break;
        }
    }

    return 0;
}
```

## fork、exec 与等待的实际行为

shell 位于 PID 0，回车且命令非空时 fork；子进程按整行名字 exec，失败打印 unknown program 并以127整体退出，父进程等待任意子进程结束后再显示提示。源码变量 status 和文字 child proc exit 实际接收的是 **子 PID**，不是退出码；sys_waitpid 无参数，没有指定 PID 或返回 status 的接口。

当前 shell 的边界也需与示例区分：没有解析命令参数/管道；只处理 CR(0x0d) 和 BS(0x08)，虽然定义了 LF/DL 宏，却未在 switch 中处理它们；默认分支追加字符没有检查1024字节缓冲区容量。getchar 未检查 sys_read 的返回值，错误路径可能返回未初始化数据。这些是现有代码限制，本次不替实现补写行为。

用户 ELF 由 mkfs 写入独立 fs.img，普通更新保留其他用户文件，正常启动的 initproc 通过磁盘查找加载，不再依赖 app_0 或编译时内嵌程序顺序。


> **本章校对记录（本轮）**：更新磁盘 initproc 启动、shell 调用链、PID返回与输入处理边界。依据：`os/user/initproc.c、user_shell.c、os/lib/app.c、os/src/loader.c、task.c`。验证：四组合启动提示符、fork/exec、filetest_simple 和返回提示符通过。


## 本轮验证记录与待确认项

本轮只修改本笔记。测试构建、固件/磁盘副本及日志置于 `/tmp/quard-star-remaining-4o2x2ve2/`，未修改项目源码、接口或构建配置。原有18章与61处图片引用均保留，检查了图片路径、代码围栏和 CRLF；前四章保留此前已校对版本。

| 本轮实际执行 | 结果与范围 |
| --- | --- |
| DT 宿主解析/匹配 | 37个场景通过；生产 dt.c/platform.c + 实际 dtc，输出隔离到临时目录 |
| DEVICE_TREE × IRQ_DEBUG 四组合 | 4次真实编译/链接、启动 shell、运行 filetest_simple 并返回提示符，均通过 |
| DT QEMU 矩阵，IRQ_DEBUG=1 | 5个可运行变体、8个预期停止启动变体，共13个通过；同内核替换 DTB，含原地址覆盖后查询、双 UART 原始字节与磁盘 I/O |
| 独立 UART 固件 | 真实构建、Flash启动、连续数字和 done 输出通过 |
| easy-fs 宿主测试 | easy-fs tests passed |
| ELF 布局及加载窗口 | 宿主/交叉编译静态断言通过；本轮4个 kernelend 为0x80279000、0x80278000、0x80244000、0x80243000，均在6 MiB窗口内 |

QEMU 验证使用项目现有二进制与现有 OpenSBI，重编译当前 Loader/内核/用户程序和 DTS。双串口脚本原用 Unix socket，当前环境禁止该通道，本轮仅在临时测试适配层改成命名 FIFO，来宾用例不变；没有修改仓库测试脚本。没有将历史完整 sched-test、IRQ_DEBUG=0 的 DT矩阵、多 hart Domain 或物理串口校准写成本轮已执行结果。

待确认：QEMU UART baudbase=399193 的来源/校准意图，当前无法仅由 DTS 的3686400推导，已向笔记作者询问。记录实际差异与当前 divisor 行为，保留为未确认设计依据；本轮验证不补写它的设计意图。
