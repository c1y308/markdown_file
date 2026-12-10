# 常用技巧
## `.json`文件

``` json
{
    "configurations": [
        {
            "name": "Linux-Kernel-5.15",
            "includePath": [
                // 核心内核头文件路径（保留）
                "/usr/src/linux-headers-5.15.0-139-generic/include",
                // 补充：架构头文件的自动生成目录（关键缺失项）
                "/usr/src/linux-headers-5.15.0-139-generic/arch/x86/include/generated",
                // 保留架构基础头文件
                "/usr/src/linux-headers-5.15.0-139-generic/arch/x86/include",
                // 保留用户态API头文件
                "/usr/src/linux-headers-5.15.0-139-generic/include/uapi",
                // 强制覆盖所有子目录（确保linux/下的文件都能被找到）
                "/usr/src/linux-headers-5.15.0-139-generic/**",
                // 项目本地文件
                "${workspaceFolder}/**"
            ],
            "defines": [
                "__KERNEL__",
                "MODULE",
                "CONFIG_X86_64"
            ],
            "compilerPath": "/usr/bin/gcc",
            "cStandard": "c17",
            "cppStandard": "c++14",
            "intelliSenseMode": "linux-gcc-x64",
            "compilerArgs": ["-std=gnu99"]
        }
    ],
    "version": 4
}
```
## ADB

连接USB OTG线，将IMX 6ULL连接到虚拟机。

``` bash
adb devices          # 查看已经连接的设备
adb shell            # 登录开发板，可以在这个命令窗口执行开发板的命令，和在串口中执行一样
adb push 1.txt /root # 把文件传输到开发板的 /root 目录 
adb pull /root/2.txt # 把开发板的文件拉到当前的文件夹
```

## clangd

编译数据库文件：

``` shell
# 在项目根目录创建build目录
mkdir build && cd build

# 生成编译数据库（关键参数）
cmake -DCMAKE_EXPORT_COMPILE_COMMANDS=ON ..  # 核心参数{insert\_element\_0\_}

# 将compile_commands.json链接到项目根目录
ln -s build/compile_commands.json ../
```

``` shell
# 安装bear
sudo apt install bear

# 构建项目并生成编译数据库
bear make  # 会在当前目录生成compile_commands.json
```

# Shell

​								$\boxed{\text{Shell = 你和 Linux 内核/程序之间的命令解释器}}$   

**Shell 本身是一个进程，每一个独立的终端窗口 ，都会启动一个独立的 bash（或者 zsh/fish）shell 进程。**例如输入：

``` shell
ip link set eth0 up
```

Shell 负责把这一行解析成：

```
程序：ip
参数1：link
参数2：set
参数3：eth0
参数4：up
```

然后启动 `ip` 这个程序。以后写 `.sh` 脚本，本质上就是把很多这样的 Shell 命令和一些控制逻辑放在一起执行。结合现在 Debian / RK3588 的环境，优先学 Bash 就够了。

## 命令结构

最常见形式是：$\boxed{command \ option \ argument}$，例如：

```shell
ls -l /home

ls       命令
-l       option / 选项
/home    argument / 参数
```

再比如：

```shell
ip addr show eth0

ip
 └── addr
      └── show
           └── eth0
```

Shell 本身并不知道 `addr show eth0` 是什么意思。它只是把参数传给`ip`，真正解释这些参数的是 `ip` 程序自己。

## 空格非常重要

Shell 默认使用空格分隔不同参数。例如：

```shell
mkdir test
```

相当于：

```shell
程序：mkdir
参数：test
```

而：

```shell
mkdir my test
```

会被理解为：

```shell
mkdir
参数1：my
参数2：test
```

也就是创建两个目录。如果目录叫：

```shell
my test
```

必须写：

```shell
mkdir "my test"
```

或者：

```shell
mkdir my\ test
```

所以要建立一个非常重要的概念：$\boxed{\text{Shell 首先做字符串解析，然后才执行命令}}$。

## 单引号、双引号、不加引号

这个是 Shell 最重要的基础之一。假设：

```shell
name=world
```

那么：

```shell
echo hello $name

# 输出
hello world
```

---

双引号：

```shell
echo "hello $name"
```

也输出：

```
hello world
```

因为**双引号里面 `$name` 仍然会进行变量展开**。

---

单引号：

```shell
echo 'hello $name'

# 输出
hello $name
```

所以可以记成：

| 写法      | 变量 `$name` 是否展开 | 空格是否保持 |
| --------- | --------------------- | ------------ |
| `$name`   | 是                    | 不一定安全   |
| `"$name"` | 是                    | 是           |
| `'$name'` | 否                    | 是           |

实际写 Shell 时非常推荐：

```shell
echo "$name"
cd "$dir"
rm "$file"
```

而不是裸写：

```shell
echo $name
cd $dir
rm $file
```

因为变量里面一旦有空格，裸变量很容易出问题。

## Shell 变量

### 定义变量

#### 直接定义

Shell 中可以直接定义变量，例如：

```shell
name="Xiang"
cpu=7
iface="eth0"
```

读取变量时，在变量名前面加 `$`：

```shell
echo "$name"
echo "$cpu"
echo "$iface"
```

输出：

```
Xiang
7
eth0
```

需要特别注意，Shell 中变量赋值时：

```shell
#正确
name="Xiang"

#错误！！！这是会尝试执行一个名叫 name 的程序
name = "Xiang"
```

因为 Shell 会把空格当成参数分隔符。所以：$\boxed{\text{变量赋值时 } = \text{ 两边不能有空格}}$

#### 命令输出定义

Shell 可以先执行一个命令，然后把这个命令的输出放到某个地方。例如：

```shell
kernel=$(uname -r)

#相当于 kernel="6.1.99-rt"

echo "$kernel"
#输出
6.1.99-rt
```

再例如：

```shell
current_time=$(date)

echo "$current_time"
```

也可以直接：

```shell
echo "Current kernel: $(uname -r)"
```

因此：$\boxed{ \$(command) = \text{执行 command，并使用它的标准输出} }$。这个语法称为：**Command Substitution / 命令替换**。

**注意：`read`命令是输出到后面的`argument`，使用`IFS= read -r value < "${path}" || true`**；而`cat`命令则为命令输出定义。

### 读取变量

读取变量有两种常见写法：

```shell
$name
```

以及：

```shell
${name}
```

例如：

```shell
name="Xiang"

echo "$name"
echo "${name}"
```

二者都输出：

```
Xiang
```

**但是 `${}` 可以明确告诉 Shell：变量名到这里结束**。例如：

```shell
name="eth"

echo "${name}0"
# 输出
eth0

echo "$name0"
# Shell 会认为你访问的是变量：name0
```

所以**变量和其他字符串连接时**，推荐：

```shell
"${name}0"
"${iface}_backup"
"/sys/class/net/${iface}/operstate"
```

因此可以记住：$\boxed{ $\{var\} = 更明确、更安全的变量展开 }$。

## 环境变量 `export`

**普通 Shell 变量默认只属于当前 Shell 进程**。例如：

```shell
name="hello"
```

当前 Shell 进程可以：

```shell
echo "$name"

#输出
hello
```

但是当前 Shell 启动的其他进程程序，不一定能够看到这个变量。**如果希望子进程也能够访问它，需要**：

```shell
export name="hello"

#或者先定义，再导出：
name="hello"
export name
```

这类变量称为：$\boxed{\text{环境变量（Environment Variable）}}$。意思不是：把变量存到系统里。而是：**把这个变量标记成环境变量，以后我启动子进程时，把它一起传给子进程**。而且**变量只能向下传递**。

最常见的环境变量之一就是：

```shell
PATH

echo "$PATH"
#输出
/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
```

这里**表示 Shell 查找程序时，会依次到这些目录寻找**。例如输入：

```shell
ls

#Shell 不需要你写：
/usr/bin/ls
```

可以使用：

```
which ls
```

查看实际执行哪个程序。所以：$\boxed{ PATH = Shell 查找可执行程序的目录列表 }$。

## `source`

假设有脚本`config.sh`，里面：

```shell
export CPU=7
```

如果`./config.sh`，Shell 通常会启动一个新的进程运行它。脚本结束后，里面设置的环境可能不会传递给当前父 Shell 中，因为**当前 Shell 进程是父进程，环境变量无法向上传递**。因此：

```
source config.sh
```

或者：

```
. config.sh
```

则表示：$\boxed{\text{在当前的 Shell 中执行这个文件，不创建新的 Shell 子进程}}$​；而`~/.bashrc`本质上也只是一个 Shell 脚本文件，里面经常有：

``` shell
export PATH="$PATH:/opt/my_program/bin"

export EDITOR=vim

alias ll='ls -alF'
```

当 Bash 启动时，它会读取`~/.bashrc`；重新执行：

```shell
source ~/.bashrc
```

目的就是：

> 不重新登录，直接让当前 Shell 重新读取配置。
>
> **图形界面新开终端窗口（GNOME Terminal、Konsole 等）是交互式非登录 shell，bash 会自动读取并执行 `~/.bashrc`，等价于自动 source**GNU。

## 输入/输出源

### 标准输入、标准输出和标准错误

Linux 程序通常有三个非常重要的标准数据流：

```shell
0    stdin     Standard Input      标准输入
1    stdout    Standard Output     标准输出
2    stderr    Standard Error      标准错误
```

例如执行：

```shell
echo hello
```

程序把：

```shell
hello
```

写入：

```shell
stdout
```

默认情况下，stdout 连接到当前终端，所以你能看到：

```
hello
```

可以简单理解成：

```
程序
 │
 ├── stdin   ← 输入
 │
 ├── stdout  → 正常输出
 │
 └── stderr  → 错误输出
```

### 输出重定向 `>`

正常情况下：

```shell
echo hello
```

输出到终端：

```
hello
```

如果写：

```shell
echo hello > test.txt
```

意思就是：

> 不要把 stdout 输出到终端，而是写入 `test.txt`。

于是：

```
stdout
   ↓
test.txt
```

需要注意：

```
>
```

会**覆盖原文件**。

例如：

```
echo AAA > test.txt
echo BBB > test.txt
```

最后文件中只有：

```
BBB
```

所以：$\boxed{ > = 覆盖写入 }$.

### 输入重定向`<`

``` shell
IFS= read -r value < "${path}" || true
```

正常`read -r value`会等从键盘输入。

但是这里`<` 是**输入重定向**：$\boxed{\text{把文件作为命令的标准输入}}$；

假设：

```shell
path="/sys/class/net/eth0/address"
```

那么：

```shell
read -r value < "${path}"
```

实际上就是：

```
/sys/class/net/eth0/address
            │
            │ 文件内容
            ↓
          stdin
            ↓
           read
            ↓
          value
```

### 追加重定向 `>>`

如果不想覆盖，而是追加到文件末尾：

```
echo AAA >> test.txt
echo BBB >> test.txt
```

文件内容就是：

```
AAA
BBB
```

这是 Shell 脚本记录日志时非常常见的写法。

### 错误输出重定向 `2>`

前面提到：

```
1 = stdout
2 = stderr
```

所以：

```shell
command 2> error.log
```

表示：

> 把标准错误 stderr 写入 `error.log`。

例如：

```shell
ls /not_exist 2> error.log
```

终端可能不会显示错误，但是：

```
cat error.log
```

会看到：

```
ls: cannot access '/not_exist': No such file or directory
```

### `2>&1`

这是 Shell 中非常常见但初看很奇怪的一段：

```
command > output.log 2>&1
```

可以拆成两部分。首先：

```
> output.log
```

实际上相当于：

```
1> output.log
```

也就是：

```
stdout → output.log
```

然后：

```
2>&1
```

意思是：

> 让文件描述符 2，也就是 stderr，指向文件描述符 1 当前指向的位置。

因为 stdout 已经指向：

```
output.log
```

所以最终：

```
stdout ──┐
         ├──→ output.log
stderr ──┘
```

因此：

```
command > output.log 2>&1
```

表示：$\boxed{\text{正常输出和错误输出全部写入 output.log}}$

### `/dev/null`

你还经常会看到：

```
command > /dev/null
```

`/dev/null` 可以理解成：$\boxed{\text{Linux 的“黑洞”}}$，写进去的数据会直接被丢弃。

例如：

```shell
echo hello > /dev/null
```

什么都不会显示。如果：

```shell
command > /dev/null 2>&1
```

表示：

```
stdout → 丢弃
stderr → 丢弃
```

也就是：

> 什么输出都不要。

## 管道 `|`

`|` 是 Linux Shell 最重要的语法之一。

例如：

```shell
ps aux | grep policy
```

这里不是单纯“执行两个命令”。而是：

```
ps aux
   │
   │ stdout
   ↓
grep policy
   │
   ↓
最终输出
```

也就是说：$\boxed{ A | B = A 的 stdout 作为 B 的 stdin }$。

例如：

```shell
dmesg | grep EtherCAT
```

意思是：

```shell
dmesg
 │
 │ 输出所有内核日志
 ↓
grep EtherCAT
 │
 │ 只保留包含 EtherCAT 的行
 ↓
终端
```

再例如：

```shell
ip addr | grep eth0
```

所以 Linux Shell 的一个核心思想就是：$\boxed{ \text{让多个简单程序通过管道组合起来完成复杂任务} }$.

## `||`

**注意这是 A 执行失败再执行 B**。

## `grep`命令

`grep` 是 Linux 中最常用的文本搜索工具之一。例如：

```
dmesg | grep EtherCAT
```

表示：

> 从 `dmesg` 输出中寻找包含 `EtherCAT` 的行。

```shell
# 忽略大小写 -i = ignore case
dmesg | grep -i ethercat


# 显示行号
grep -n "error" log.txt


# 递归搜索目录 . 表示当前目录
grep -R "policy_cmd" .
# 从当前目录开始，递归寻找所有包含 `policy_cmd` 的文件内容。
```

## `awk`命令

### 命令参数

把它理解成一个专门处理文本表格的小程序就行：$\boxed{\texttt{awk}=\text{逐行读取文本}\rightarrow\text{按字段拆分}\rightarrow\text{按列判断}\rightarrow\text{处理/输出}}$.

最常见的输入就是这种：

```
Alice 20 Beijing
Bob   25 Shanghai
Tom   30 Shenzhen
```

`awk` **默认按空格或 Tab 分列**，所以第一行里：

```shell
$1 = Alice
$2 = 20
$3 = Beijing
$0 = Alice 20 Beijing
```

其中最重要的规律是：

```shell
$0   整行
$1   第1列
$2   第2列
$3   第3列
...
```

### 命令结构

最常见结构：

```shell
awk '条件 { 动作 }' 文件

# 条件(没有则对每一行都处理)
# → 哪些行要处理


# 动作
# → 对这些行做什么


# 每一行都打印第 1 列。
awk '{ print $1 }' file.txt

# 每一行都打印第 1, 3 列。
# 加入逗号会在输出的 1, 3 列中间插入空格。
awk '{ print $1, $3 }' file.txt
```

### `NF`/`NR`

`NF` 是：$\boxed{\text{Number of Fields}}$，也就是**这一行有多少列**。例如：

```shell
awk '{ print NF }' file.txt
```

可以打印最后一列：

```shell
awk '{ print $NF }' file.txt
```

---

`NR`是：$\boxed{\text{Number of Records}}$；也就是**当前处理到第几行**。例如：

```shell
awk '{ print NR, $0 }' file.txt
```

输出：

```
1 Alice 20 Beijing
2 Bob 25 Shanghai
3 Tom 30 Shenzhen
```

### 正则表达式



## 命令的退出状态 `$?`

那么 Shell 怎么知道一个命令：

> 成功还是失败？

Linux 程序结束时通常都会返回一个：**Exit Status / Exit Code / 退出状态**一般约定：

```
0       成功
非 0    失败
```

执行：

```shell
ls /tmp
```

然后：

```shell
echo 
```

所以：

```shell
$?
```

表示：$\boxed{\text{上一条命令的退出状态}}$，因此：

```
A && B
```

本质上就是：

```
执行 A
  ↓
检查 A 的 exit status
  ↓
如果 exit status == 0
  ↓
执行 B
```

而：

```
A || B
```

就是：

```
如果 exit status != 0
  ↓
执行 B
```

## 后台执行 `&`

正常执行：

```
./program
```

Shell 会等待`program`结束以后，才重新给你命令提示符。

如果：

```
./program &
```

表示：

> 把程序放到后台运行。Shell 会立即返回。

可以查看当前 Shell 的后台任务：

```shell
jobs
```

## 通配符

### 通配符 `*`

Shell 可以**自动匹配文件名**。例如当前目录：

```shell
a.txt
b.txt
main.cpp
test.cpp
```

执行：

```shell
ls *.txt
```

Shell 会先把`*.txt`展开成：`a.txt b.txt`，于是相当于：

```shell
ls a.txt b.txt
```

例如：

```
rm *.log
```

表示删除所有`.log`结尾的文件。因此涉及 `rm` 时，要对 `*` 特别谨慎。

### 通配符 `?`

`?` 表示：$\boxed{\text{任意一个字符}}$，例如：

```shell
file1.txt
file2.txt
fileA.txt
file10.txt
```

执行：

```shell
ls file?.txt
```

会匹配：

```
file1.txt
file2.txt
fileA.txt
```

但是不会匹配：

```
file10.txt
```

因为`?`只能匹配一个字符。

## Shell 脚本

Shell 命令不一定只能一条一条在终端输入。可以把它们保存到一个文件中，例如：

```shell
#!/bin/bash
# 上面选取bash执行器

echo "Hello Linux"

date

uname -r
```

这就是一个简单的 Shell Script。

### 修改执行权限

可以：

```shell
chmod +x test.sh
```

> 增加 executable / 可执行权限。

然后执行：

```
./test.sh
```

### 脚本目录

`.`表示：$\boxed{\text{当前目录}}$，所以：

```
./test.sh
```

就是：

> 当前目录中的 `test.sh`。

而如果直接：

```
test.sh
```

Shell 会去：`$PATH`中的目录寻找，当前目录通常并不在 `$PATH` 中。

因此：

```
./test.sh
```

是在明确告诉 Shell：

> 不用去 PATH 找，就执行当前目录下的这个文件。

### `if` 条件判断

Shell 中最基本的条件结构：

```shell
if command; then
    commands
fi
```

例如：

```shell
if ping -c 1 192.168.1.1; then
    echo "Network OK"
else
	 echo "Network BAD"
fi
```

这里最重要的地方是：$\boxed{\text{Shell 的 if 本质上判断的是命令退出状态}}$，也就是：

```shell
ping 成功
exit status = 0
       ↓
执行 then
```

如果失败：

```shell
exit status != 0
       ↓
不执行 then
```

### `[ ... ]`

Shell 中经常看到：

```shell
if [ "$cpu" -eq 7 ]; then
    echo "CPU7"
fi
```

这里：

```
[ ... ]
```

不要把它简单理解为 C++ 的括号。实际上：

```
[
```

本质上可以看成一个 `test` 命令。例如：

```shell
[ "$cpu" -eq 7 ]
```

和：

```shell
test "$cpu" -eq 7
```

作用基本相同。所以必须注意空格：

```shell
#正确
[ "$cpu" -eq 7 ]

#错误
["$cpu" -eq 7]
```

因为 Shell 依然要按照`命令 参数 参数 参数`来解析。

### `[[ ... ]]`

在 Bash 脚本中，还经常看到：

```shell
[[ ... ]]
```

例如：

```shell
if [[ "$iface" == "eth0" ]]; then
    echo "This is eth0"
fi
```

因为它比传统：

```
[ ... ]
```

在字符串判断、模式匹配等场景中更方便。可以先简单记：

```
[ ... ]      传统 test 语法
[[ ... ]]    Bash 提供的增强条件语法
```

### 数字比较

Shell 中整数比较不能直接照搬 C/C++。

例如：

```shell
if [[ "$a" -eq "$b" ]]; then
    echo "equal"
fi
```

常见数字比较：

| 写法  | 含义                       |
| ----- | -------------------------- |
| `-eq` | equal，等于                |
| `-ne` | not equal，不等于          |
| `-gt` | greater than，大于         |
| `-lt` | less than，小于            |
| `-ge` | greater or equal，大于等于 |
| `-le` | less or equal，小于等于    |

例如：

```shell
if [[ "$cpu" -gt 4 ]]; then
    echo "Big core"
fi
```

### 字符串比较

例如：

```shell
iface="eth0"
```

判断：

```shell
if [[ "$iface" == "eth0" ]]; then
    echo "Matched"
fi
```

判断不相等：

```shell
if [[ "$iface" != "eth0" ]]; then
    echo "Not eth0"
fi
```

判断字符串为空：

```shell
if [[ -z "$iface" ]]; then
    echo "Empty"
fi
```

判断字符串非空：

```shell
if [[ -n "$iface" ]]; then
    echo "Not empty"
fi
```

其中：

```shell
-z    zero length
-n    non-zero length
```

### 判断文件和目录

Shell 特别适合判断文件是否存在。例如：

```shell
if [[ -f "/etc/ethercat.conf" ]]; then
    echo "File exists"
fi
```

常用判断：

| 写法 | 含义         |
| ---- | ------------ |
| `-e` | 路径存在     |
| `-f` | 普通文件存在 |
| `-d` | 目录存在     |
| `-r` | 可读         |
| `-w` | 可写         |
| `-x` | 可执行       |

例如：

```shell
if [[ -d "/sys/class/net/eth0" ]]; then
    echo "eth0 exists"
fi
```

### `for` 循环

基本结构：

```shell
for variable in values; do
    commands
done
```

例如：

```shell
for cpu in 0 1 2 3; do
    echo "$cpu"
done
```

执行过程相当于：

```
cpu=0 → echo 0
cpu=1 → echo 1
cpu=2 → echo 2
cpu=3 → echo 3
```

例如处理文件：

```shell
for file in *.log; do
    echo "$file"
done
```

### `while` 循环

基本结构：

```shell
while condition; do
    commands
done
```

例如：

```shell
count=0

while [[ "$count" -lt 5 ]]; do
    echo "$count"
    ((count++))
done
```

### 算术运算 `$((...))`

Shell 中：

```
$((...))
```

用于整数算术运算。例如：

```shell
a=10
b=2

c=$((a + b))
```

还可以：

```shell
x=$((x + 1))
```

或者：

```shell
((x++))
```

特别注意：

```shell
$(...)
```

和：

```shell
$((...))
```

完全不是一个东西。前者：$\boxed{ \$(...) = 命令替换 }$；后者：$\boxed{ \$((...)) = 算术运算 }$

例如：

```shell
a=$(date)
```

表示执行命令。而：

```shell
a=$((1 + 2))
```

表示计算。

### 脚本参数

执行：

```shell
./deploy.sh eth0 7
```

那么：

```shell
$0 = ./deploy.sh
$1 = eth0
$2 = 7
```

所以脚本：

```shell
#!/bin/bash

echo "Script: $0"
echo "Interface: $1"
echo "CPU: $2"
```

---

`$#` 表示：$\boxed{\text{脚本收到多少个参数}}$，

例如：

```shell
./deploy.sh eth0 7
```

那么：

```shell
echo "$#"
```

因此可以**检查参数数量**：

```shell
if [[ "$#" -ne 2 ]]; then
    echo "Usage: $0 <iface> <cpu>"
    exit 1
fi
```

---

`$@` 表示：$\boxed{\text{所有传入的参数}}$，例如：

```shell
./test.sh A B C
```

那么：

```shell
echo "$@"
```

输出：

```shell
A B C
```

在脚本或函数中，通常推荐**来安全地保留每个参数**。

### 默认参数 `${1:-default}`

经常看到：

```shell
iface="${1:-eth0}"
```

意思是：

> 如果用户提供了 `$1`，就使用 `$1`；否则使用 `eth0`。

所以：$\boxed{ \$\{var:-default\} = \text{变量没有值时使用默认值} }$.

### `exit`

Shell 脚本可以主动结束：

```shell
exit
```

更常见：

```shell
exit 0
```

表示成功退出，而：

```shell
exit 1
```

表示失败退出。例如：

```shell
if [[ ! -f "$config" ]]; then
    echo "Config missing"
    exit 1
fi
```

### 函数

可以把一组命令封装成函数。例如：

```shell
check_cpu() {
    echo "Checking CPU..."
    lscpu
}
```

调用：

``` shell
check_cpu
```

---

函数也可以接收参数：

```shell
check_iface() {

	local path value # 使用 local 关键词创建函数的局部变量
	
    echo "Checking interface: $1"
    ip link show "$1"
}
```

调用：

```
check_iface eth0
```

此时函数内部：

```
$1 = eth0
```

因此 Shell 函数和 Shell 脚本的位置参数使用方式非常类似。

---

函数中可以使用`return 0`或`return 1`.例如：

```shell
check_iface() {
    if ip link show "$1" > /dev/null 2>&1; then
        return 0
    else
        return 1
    fi
}
```

然后：

```shell
if check_iface eth0; then
    echo "eth0 exists"
fi
```

注意`exit`是退出整个脚本或 Shell。而`return`主要是从函数返回。

### `case`

当一个变量有多个可能值时，`case` 比大量 `if` 更清楚。例如：

```shell
case "$1" in
    start)
        echo "Starting..."
        ;;
    stop)
        echo "Stopping..."
        ;;
    check)
        echo "Checking..."
        ;;
    *)
        echo "Usage: $0 {start|stop|check}"
        exit 1
        ;;
esac
```

这里：

```
*)
```

表示：

> 其他所有情况。

`case` 特别适合写这种命令：

```
start
stop
restart
check
apply
install
```

## 最常用语法总结

目前最值得优先掌握的 Shell 语法可以按下面这个顺序：

```shell
command option argument
        ↓
空格与参数划分
        ↓
单引号 / 双引号
        ↓
变量
$var
${var}
        ↓
环境变量
export
        ↓
命令替换
$(...)
        ↓
标准输入输出
stdin stdout stderr
        ↓
重定向
>
>>
2>
2>&1
        ↓
管道
|
        ↓
退出状态
$?
        ↓
命令连接
;
&&
||
        ↓
后台执行
&
        ↓
通配符
*
?
        ↓
Shell 脚本
#!/bin/bash
        ↓
if
[[ ]]
        ↓
for / while
        ↓
$0 $1 $2 $# $@
        ↓
函数
        ↓
case
        ↓
set -euo pipefail
```

学习 Shell 最重要的不是死记符号，而是看到一行命令以后，能够把它**按照 Shell 的解析顺序拆开**。例如：

```shell
pid=$(pgrep policy_test) && taskset -cp 7 "$pid" > /tmp/result.log 2>&1
```

不要整行看。

先拆：

```shell
pid=$(pgrep policy_test)
│
├── pgrep policy_test
│       ↓
│   查找 policy_test 的 PID
│
└── $(...)
        ↓
    把输出赋值给 pid
```

然后：

```
&&
 ↓
前面的命令成功才继续
```

再：

```
taskset -cp 7 "$pid"
│
├── taskset       命令
├── -cp           选项
├── 7             CPU
└── "$pid"        目标 PID
```

最后：

```shell
> /tmp/result.log
        ↓
stdout 写入文件

2>&1
        ↓
stderr 也写到 stdout 当前指向的位置
```

最终整句话就是：

$\boxed{ \text{找到 policy\_test 的 PID} \rightarrow \text{如果成功} \rightarrow \text{把它绑定到 CPU7} \rightarrow \text{把正常输出和错误输出都写入日志} }$

这就是读 Shell 最核心的方法。

# 常见问题及排查

## 模块无法加载

首先检查模块是否已经加载：

``` shell
# 1. 检查模块是否已加载
lsmod | grep second_drv
# 若输出如下，说明已加载：
# second_drv            16384  0

# 2. 卸载已加载的模块（关键步骤）
sudo rmmod second_drv  # 若提示“Resource busy”，先执行步骤3

# 3. 卸载后重新加载
sudo insmod second_drv.ko
```

如果设备号是静态指定的，如果系统中已有其他字符设备 / 模块占用了 248 号主设备号，内核会拒绝分配该设备号，导致模块加载失败：

``` shell
# 1. 检查 248 号主设备号是否被占用
cat /proc/devices | grep -w 248
# 若有输出（比如“248 xxx”），说明已被占用

# 2. 解决设备号冲突（二选一）
# 方案A：临时指定未被占用的主设备号加载模块（推荐）
sudo insmod second_drv.ko second_major=0  # 0表示让内核动态分配设备号
# 方案B：修改代码，默认使用动态设备号（永久解决）
# 打开 second_drv.c，将 #define SECOND_MAJOR 248 改为：
# #define SECOND_MAJOR 0 （0表示默认动态分配）

# 3. 查看动态分配的主设备号（加载后执行）
cat /proc/devices | grep second
```

## CAN编号不对应

为什么硬件手册里面写的rk3588的can0的引脚被复用了，能使用的是can1和can2，但是通过ifconfig -a查看到的是can0和can1呢？

<img src="./assets/CAN_1.png" alt="CAN_1" style="zoom:67%;" />



<img src="./assets/CAN_2.png" alt="CAN_2" style="zoom:67%;" />

<img src="./assets/CAN_3.png" alt="CAN_3" style="zoom:67%;" />

**硬件手册上写的是芯片内部的物理控制器编号，而** **ifconfig** **看到的是 Linux 系统分配的软件逻辑接口编号。两者不需要、通常也不会完全一一对应。**

在 Linux 系统（SocketCAN 子系统）中，网络接口的命名规则是从 0 开始依次递增的（如 eth0, eth1 或者 can0, can1）。

当 Linux 系统启动时，它会去读取**设备树（Device Tree, DTS）**。

- 系统发现硬件 **CAN0** 被禁用了（状态设为 disabled）。
- 系统发现硬件 **CAN1** 是启用的（okay），它是系统找到的**第一个**可用的 CAN 设备，于是 Linux 给它分配了逻辑名称 **can0**。
- 系统发现硬件 **CAN2** 是启用的（okay），它是系统找到的**第二个**可用的 CAN 设备，于是 Linux 给它分配了逻辑名称 **can1**。

**设备树的别名（Aliases 机制）**

为了让应用层编程更规范，驱动工程师通常会在 Linux 的设备树文件（dts）中写一段 aliases（别名）代码，强制进行映射。代码通常长这样：

```dts
aliases {
    can0 = &can1;  // 将硬件的 can1 映射为软件的 can0
    can1 = &can2;  // 将硬件的 can2 映射为软件的 can1
};
```

这样做的目的是保证无论底层哪个硬件控制器被启用，应用层用 ifconfig 看到的接口始终是从 can0 开始，符合软件开发习惯。

**查看 dmesg 日志：**
输入 `dmesg | grep can`：
您通常能看到类似 *“rk358x-can fed40000.can can0: registered...”* 的日志。那个 fed40000（或者类似的十六进制地址）就是物理 CAN1 在芯片内部的真实寄存器地址。

**查看 sysfs 文件系统：**
输入`ls -l /sys/class/net/can0/device`：
这个命令会显示 can0 这个软接口链接到了设备树中的哪个硬件节点，通常会指向类似 .../platform/fed40000.can （对应硬件 CAN1）。

CAN 总线遵循 **SocketCAN** 标准，归类为 **网络设备（net_device）**，网络设备的统一管理路径是：`/sys/class/net/`，**不挂载在 /dev 目录下**，管理工具用 `ip link`/`ifconfig`，而不是读写 `/dev` 文件。

## i2c节点数量不对

每一个`iic`控制器都在`/dev`中被封装为`i2c-*`**文件**节点，可以使用如下命令把系统里所有的 I2C 节点的“真实身份”打印出来：

``` shell
cat /sys/class/i2c-adapter/i2c-*/name
```

**ddc (Display Data Channel)：**

**身份：** 这是 **HDMI 接口专属**的通信总线。

**作用：** 当你用 HDMI 线连上显示器时，主板需要读取显示器的“身份证”（EDID：包含支持什么分辨率、多少Hz刷新率等信息）。这个读取过程走的就是标准的 I2C 协议。Linux 内核为了方便管理，把 HDMI 内部的这个小模块单独抽出来，注册成了一个独立的 /dev/i2c-X 设备。

**fde50000.dp：**

**身份：** dp 代表 **DisplayPort**。fde50000 是这个 DP 控制器在 RK3588 芯片内部的物理内存地址。

**作用：** 你的鲁班猫板子支持通过 Type-C 接口输出 DP 视频信号。和 HDMI 一样，DP 接口也需要一条通道去和显示器沟通。Linux 同样把这个 DP 的辅助通道包装成了一个虚拟的 I2C 总线。

# 系统启动流程



# 编译内核

## 配置内核

可以使用以下命令来配置内核：

``` shell
make config
make menuconfig
make xconfig
make gconfig
```

## 编译内核/模块

在`arch/arm/configs/xxx_defconfig`文件中包含了许多开发板的默认配置，只需要运行`make ARCH=arm xxx_defconfig`就可以配置xxx开发板的内核。

编译内核和模块的方法为：

``` shell
make ARCH=arm zImage  # 如果ARCH已经作为环境变量导出则不需要书写该选项
make ARCH=arm modules
```

## 添加新的驱动


1. 首先修改 `/drivers/video/fbdev`目录中的Makefile，并替换驱动文件：

``` makefile
#obj-$(CONFIG_FB_MXS)		  += mxsfb.o
obj-$(CONFIG_FB_MXS)		  += lcd_drv.o
```

2. 修改`/arch/arm/boot/dts/`目录中设备树，后续编译得到`.dtb`文件：

``` c
framebuffer-mylcd {
        compatible = "100ask,lcd_drv";
        reg = <0x021c8000 0x4000>;
        pinctrl-names = "default";
        pinctrl-0 = <&mylcd_pinctrl>;
        backlight-gpios = <&gpio1 8 GPIO_ACTIVE_HIGH>;

        clocks = <&clks IMX6UL_CLK_LCDIF_PIX>,
                 <&clks IMX6UL_CLK_LCDIF_APB>;
        clock-names = "pix", "axi";

        display = <&displayA>;

        displayA: display {
            bits-per-pixel = <24>;
            bus-width = <24>;

            display-timings {
                native-mode = <&timingA>;

                 timingA: timing0_1024x600 {
                 clock-frequency = <50000000>;
                 hactive = <1024>;
                 vactive = <600>;
                 hfront-porch = <160>;
                 hback-porch = <140>;
                 hsync-len = <20>;
                 vback-porch = <20>;
                 vfront-porch = <12>;
                 vsync-len = <3>;

                 hsync-active = <0>;
                 vsync-active = <0>;
                 de-active = <1>;
                 pixelclk-active = <0>;
                 };

            };
        };            
};
```

3. 在`/Linux-4.9.88`目录下执行`make 100ask_imx6ull_defconfig`加载预定义的内核配置，生成编译所需的`.config`文件。

4. `make zImage -j4`：编译生成 ARM 架构的压缩内核镜像：
   - **核心作用**：根据`.config`配置，编译内核源码并生成适用于 ARM 架构（IMX6ULL 是 ARM Cortex-A7）的压缩内核镜像`zImage`。
   - 细节解释：
     - `zImage`：是 ARM 嵌入式 Linux 特有的内核镜像格式，经过压缩处理，体积小、启动快，适配嵌入式设备的有限内存 / 存储资源（x86 架构 Linux 通常生成`vmlinuz`镜像，和 zImage 原理类似但格式不同）。
     - `-j4`：指定用 4 个线程并行编译，和通用 Linux 的`-j$(nproc)`原理一致，目的是利用多核 CPU 加速编译（IMX6ULL 开发板的编译环境通常是 4 核虚拟机 / 主机，所以用 - j4）。
     - 编译完成后，生成的`zImage`文件会存放在`arch/arm/boot/zImage`路径下，这是后续要烧写到开发板的核心内核文件。
   
5.  `make dtbs`：编译生成设备树二进制文件（DTB）
   - **核心作用**：编译设备树源文件（`.dts`），生成适用于 IMX6ULL 开发板的设备树二进制文件（`.dtb`）。
   - 细节解释：
     - 设备树（Device Tree）是嵌入式 Linux 的核心：它是一个文本文件（`.dts`），用来描述开发板的硬件布局（比如 CPU、内存地址、串口 / 网卡 / LED 等外设的中断号、寄存器地址），替代了传统 ARM Linux 中硬编码的 “板级代码”。
     - `dtbs`是`device trees`的缩写，执行这个命令会编译内核源码中`arch/arm/boot/dts/`目录下对应 IMX6ULL 的`.dts`文件（比如`100ask_imx6ull-14x14.dts`），生成二进制的`.dtb`文件（机器可识别的硬件描述文件）。
     - 嵌入式系统启动时，U-Boot（引导程序）需要同时加载`zImage`和对应的`.dtb`文件，内核才能正确识别开发板的硬件，否则会出现外设无法使用的问题。

# GDB

## 常用命令

使用 GDB 只需要在 GCC 的编译命令前加入`-g`即可。如：

``` bash
gcc -g -o main main.c
```

- 开始调试：

``` c
gdb main
gdb start
```

GDB 显示的行是**即将执行**的行。

- 使用`n(next)`执行下一行

- 使用`s(step)`钻进调用函数

- 使用`finish`指令让当前函数 “运行到结束”，但这个过程中如果遇到**函数内部的其他断点**，程序会优先在断点处暂停，而不会继续执行到函数返回。

---

- 用`break`命令（简写为`b`）在第`n`行设一个断点。通常配合`l`命令来使用。或者使用`b 函数名`在函数处设置断点。

- 用`continue`命令（简写为`c`）连续运行而非单步运行，**程序到达断点会自动停下来**。

- 断点是 “**执行前触发**”，如果设置断点时已经 “即将执行”（即将执行第9行代码但是给第9行打上断点），`continue`会直接执行第 9 行，因为断点还没来得及触发 ——GDB 的断点是 “设置后，下一次执行到该行前才触发”，因此最好**提前打好断点**。

- 使用`i breakpoints`可以查看所有`breakpoints`的`info。

- 可以依据断点的编号来删除断点：

  ``` shell
  delete breakpoints 2
  ```

  同样也可以禁用一些断点：

  ``` bash
  disable breakpoints 3
  ```

  断点功能非常灵活，还可以设置断点在满足某个条件时才激活，尤其是**在循环中查看某次循环的变量值**：

  ``` bash
  b 9 if sum != 0
  
  b 12 if i == 4
  ```

---

- 断点是当程序执行到某一代码行时中断，而**观察点**是当程序访问某个存储单元时中断，如果我们**不知道某个存储单元是在哪里被改动**的，这时候观察点尤其有用。

  ``` c
  watch input[5]
  ```
- 同样也可以使用`i watchpoints `来查看当前设置的观察点，`delete、disable`同样适用。

- `x`命令打印指定存储单元的内容。`7b`是打印格式，`b`表示每个字节一组，7表示打印7组，从`input`数组的第一个字节开始连续打印7个字节。

---


- 使用`bt(backtrace)`查看**栈帧**。
  **#0**: 当前正在执行的栈帧（最顶层）
  `add_range`: 当前执行的函数名
  `(low=1, high=10)`: 函数的参数值
  `at main.c:6`: 当前执行位置在 `main.c` 文件的第6行。

​	 **#1**: 调用当前函数的上一层栈帧
​	`0x00005555555551c3`: `main` 函数中调用的 `add_range` 的**返回地址的值**。**返回地址存储在当前栈帧中**（并且是是当前栈帧的开始标    	志，只是显示在上一层栈帧的位置方便查看）
​	`in main ()`: 调用者是 `main` 函数；`at main.c:12`: 调用发生在 `main.c` 文件的第12行

- 使用`i(info) locals`来查看显示**当前栈帧中函数的局部变量值**。

- 如果只想查看单个变量则：`p(print)` 指令用于**打印变量、表达式或内存地址的值**，是调试时查看程序运行时数据的核心命令之一。
- 用`display`命令使得每次停下来的时候都显示当前需要观察的值。

![bt](../../markdown_file/开发工具/gdb-pic/bt.png)

---

- 如果想查看`main`函数当前局部变量的值:

	- 先用`frame`命令（简写为`f`）选择1号栈帧然后再`i(info) locals`查看当前栈帧中局部变量的值：

![frame](../../markdown_file/开发工具/gdb-pic/frame.png)

- 如果不想浪费这次调试机会，可以在`gdb`中马上把`sum`的初值改为0继续运行。

```bash
set var sum=0
```
-  `info threads` 查看所有线程状态，`*` 表示当前正在调试的线程。

## 调试经验

`g_count++`的断点本质是：GDB 在这一行对应的机器码地址上，插了一条「陷阱指令（trap）」——CPU 执行到这个指令时，会给 GDB 发一个`SIGTRAP`信号，GDB 收到信号后，才会停住程序，提示你 “断点触发了”。

调试模式下`g_count`并不是等于1000，正常运行`g_count=1000`是因为一个线程占据了时间片完成了1000次相加，会出现调试与正常运行时候结果不一致的情况。GDB 的断点会改变线程的执行节奏 —— 断点触发时程序会暂停，**CPU 会切换到 GDB 进程处理调试指令，这个 “暂停” 会打断子线程的 “连续时间片”**。

# 内核文件夹

## `/dev`目录

存放系统中所有的**设备文件**，全称是 Device Nodes，/dev 是用来传递**真实业务数据流**和发送**复杂控制指令（ioctl）**的地方。

**驱动视角**：在 Linux 驱动中，硬件通常被抽象为三种：字符设备（按字节流访问，如串口、鼠标）、块设备（按数据块访问，如硬盘、U盘）和网络设备（不通过 /dev，走 Socket）。
**当驱动程序向内核注册一个字符或块设备时，系统会在 /dev 下创建一个对应的文件**（例如 /dev/ttyS0 代表串口，/dev/sda 代表硬盘），应用程序通过标准的 C 语言文件 I/O 函数（open、read、write、ioctl）来操作这些文件。

---

查看i2c设备：

``` shell
ls /dev/i2c-*
```



## `/proc`目录

procfs（虚拟文件系统），它**完全在内存中**，不占用硬盘空间；/proc 主要用于**查看系统和驱动的统计信息、调试运行状态**。

**历史与驱动视角**：最初，/proc 只是用来**查看系统中运行的进程（Process）信息**的（你可以看到一堆以数字命名的文件夹，就是进程的 PID）。
后来，内核开发者觉得这个虚拟文件系统太好用了，就开始往里面塞各种内核和驱动的运行状态。例如：

---

- `/proc/interrupts`：查看各个驱动的中断触发次数。
- `/proc/meminfo`：查看内存使用情况。
- `/proc/devices`：查看当前注册的字符设备和块设备的主设备号。
- `/proc/device-tree/compatible`：查看当前采用的设备树。

---

由于缺乏规范，/proc 逐渐变成了一个“垃圾桶”，各种杂乱无章的内核信息都被扔在里面，非常混乱。这就导致了后来 /sys 的诞生。

## `/sys`目录

sysfs（虚拟文件系统），在 Linux 2.6 内核引入。它是为了解决 /proc 的混乱而诞生的。

**驱动视角**：现代 Linux 驱动引入了**“设备模型”（Device Model）**。它将系统中的硬件抽象为总线（Bus）、设备（Device）、驱动（Driver），/sys 目录就是这个内核设备模型在用户空间的真实映射，用于**展示硬件**的拓扑结构，并通过读写属性文件来**配置硬件参数或获取硬件状态**。

---

- 在驱动代码中，**每一个底层的数据结构（kobject）都会在 /sys 下自动生成一个对应的文件夹**。
- 驱动开发者可以利用 sysfs 提供的 API（如 DEVICE_ATTR 宏），在这些文件夹下生成具体的文本文件，用来暴露硬件的**属性（Attributes）**。

## `/boot`目录

设备树文件和配置文件在这里。

配置文件`UbuntuEnv.txt`：配置设备树插件的开启与关闭，内核的启动参数，选择启动的内核。

# 常用命令

## 文件夹

有一个最大的文件夹称为根目录`/`，其下有`home`(内包含所有普通用户的目录); `root`(超级用户的home目录); bin(常用命令); boot(启动目录); dev(设备文件，任何设备都是以文件形式存在此目录中); etc(配置文件); lib(系统的函数库); var(存可变文件)等文件夹。
- `pwd(Print Work Directory)`:打印当前工作目录。

``` bash
pwd
```

- `ls`：列出当前工作目录下的内容 + `[-a(列出全部文件[包括隐藏文件]) -l(竖着列出来) -h(容易阅读形式)]` + `目录` 

``` bash
ls -ah /home
```
- `mkdir + -p(同时创建父类文件夹) + 路径` 创建的文件夹需要在`/home`目录内。

  文件和目录的权限通过数字表示。分别代表了**文件所有者（owner）、所属组（group）和其他用户（others）**对文件或目录的读（    4 ）、写（ 2 ）和执行（ 1 ）权限。

``` bash
mkdir -p(parent) /home/my_project

rm -Rf(删除文件夹) /home/my_project

sudo chmod -R(Recursive) 777 /home 

// 777 所有用户都能读取·执行·更改文件
// 755 所有用户都能读取·执行·文件
// 744 所有用户都能读取文件
```
## 文件

``` bash
touch /home/my_project/main.c  # 创建一个空文件
cat   /main.c  # 查看文件
grep -n(打印出关键字所在行) "关键字" 文件路径  # 查找关键词
wc [-l(行数) -w(单词数) -c(字节数) -m] 文件路径  # 统计文件的行/词/字节数
cp [-R] 源文件的路径 目标路径  # 复制文件
mv 源文件的路径 目标路径(或者当前文件新名)  # 移动/更名文件
rm [-R -f] 删除文件
````

**`|`管道符，将左侧命令的结果作为右侧命令的输入。**

## 资源

### `top`

**使用`top`查看线程的 CPU 的使用率**：

| 命令                  | 作用                                  |
| --------------------- | ------------------------------------- |
| `top -H(显示TID)`     | 查看系统**所有线程**的 CPU / 资源占用 |
| `top -H -p <进程PID>` | 查看**指定进程**下所有线程的 CPU 占用 |

---

### `ps`
| `ps`    | 仅显示**当前终端**的进程（极简）           |
| ------- | ------------------------------------------ |
| `ps -l` | 长格式显示当前终端进程（含优先级、状态码） |
| `ps -e` | 显示**系统所有进程**（e=every）            |
| `ps -f` | 全格式显示（f=full）                       |

``` bash
# 查看系统所有进程，过滤出和thread相关的进程（最常用）
ps -ef | grep thread

# 只查看指定PID的进程
ps -p 12345
# 查看进程的线程
ps -T  -p 12345 # -p指定PID

ps -Lf 12345    #-L显示线程的ID f=全格式
```

---

### `kill`

**`kill`的本质不是直接 “杀死” 进程**，而是向进程发送**信号（Signal）**，进程根据信号做出响应（终止、暂停、重新加载配置等）。
僵尸进程：kill -9也无法终止（进程已死，只是未被父进程回收），需终止父进程（PPID）；
优雅退出 vs 强制终止：优先用kill PID（信号 15），让进程释放资源；只有进程无响应时，再用kill -9（可能导致数据丢失）。

``` bash
# 1. 发送默认信号（15，优雅终止）：kill PID
kill 12345  # 终止PID=12345的thread进程（推荐）

# 2. 指定信号：kill -信号数字 PID
kill -9 12345  # 强制终止（进程无响应时用）
kill -1 12345  # 让进程重新加载配置

# 4. 终止当前shell的后台任务（对应jobs看到的任务号）
kill %1  # 终止任务号为1的后台进程

# 终止所有名为thread的进程（慎用！同名进程都会被杀死）
killall thread

# 强制终止所有thread进程
killall -9 thread
```
``` bash
# 暂停PID=12345的进程
kill -19 12345

# 恢复暂停的进程
kill -18 12345
```

---

**查看占用的设备号：**

``` shell
cat /proc/devices
```

## 性能排查

### 诊断直觉

排查链路：**系统异常 -> 判断资源类型 -> 定位进程/线程 -> 定位函数 -> 定位内核/驱动**。

``` text
                    系统卡了
                       │
                      top
                       │
        ┌──────────────┼──────────────┐
        ↓              ↓              ↓
      us 高           sy 高          wa 高
        │              │              │
  用户代码计算      内核/syscall       I/O
        │              │              │
      perf        strace/perf       iostat
```

再加：

``` text
hi / si 高
    │
    ↓
IRQ / softirq
    │
    ↓
/proc/interrupts
```

以及：

``` text
CPU不高，但 latency 高
    │
    ├── scheduling
    ├── lock
    ├── sleep
    ├── IRQ
    └── blocking
```

### `uptime`：系统负载

#### 问题现象

假设现在机器人突然出现：

- 控制周期从 1 ms变成偶尔 3~10 ms；
- CPU 使用率突然升高；
- 整个板子偶尔卡顿。

第一反应不要看代码。先跑：

``` shell
# 最后三位分别是 1min，5min，15min 的平均系统负载
cat@lubancat:~/robot_deploy$ uptime
 14:55:28 up 17 min,  1 user,  load average: 3.41, 3.88, 2.94
```

> **Load Average 不是 CPU utilization。**

Linux load 大致统计：**正在 CPU 上运行 + 等待 CPU 的 runnable task + 部分不可中断睡眠任务**。

所以可能出现：`CPU idle = 80%` 但是 `load average = 8`，这并不矛盾。可能有很多进程处于D态：也就是不可中断睡眠任务。例如卡在：

- eMMC；
- NFS；
- 驱动；
- 块设备；
- 某些内核等待。

#### 怎么判断负载高不高？

假如 RK3588 有 `8 CPU cores`，粗略可以这样理解：

- load ≈ 1：意味着平均大约有 1 个执行流需要 CPU。

- load ≈ 8：说明 8 核基本都可能有活干。

- load ≈ 16：说明平均：8 个在执行 + 8 个在等待。

当然这只是建立直觉，不是严格等号。所以以后看到：load average = 12。**第一反应应该是：我的机器有几个 CPU？看：**

```shell
nproc
# 或者
cat /proc/cpuinfo
```

#### 

```

top
free -h
vmstat 1
```

再看：

```
dmesg | tail -n 50
```

这五个命令是第一层。

### `top`：第一核心命令

<img src="./assets/top命令分析.png" alt="top命令分析" style="zoom:80%;" />

#### `%Cpu(s)`解读

`top`命令包含`uptime`命令的功能；此外首先关注：

``` c++
%Cpu(s): 0.6 us, 2.6 sy,  0.0 ni, 96.7 id, 0.0 wa, 0.0 hi,  0.0 si,  0.0 st
```

- `us`：CPU 在执行用户态程序，例如神经网络推理、矩阵运算、C++算法代码通常主要贡献。**如果`us = 90%，sy = 3%`一般说明 CPU 主要在算用户代码**。这时候**下一步应该找哪个 process/thread 的哪个 function**最终可能用：

  ```
  perf top
  ```

- `sy`：CPU 在执行kernel mode，例如执行系统调用进入内核：

  ```c
  read()
  write()
  ioctl()
  send()
  recv()
  ```
  如果**此项占比较高则排查方向不是优化 C++ 数学计算，而应该是为什么这么频繁进入 kernel？**后面会用：
  
  ```shell
  strace
  perf
  ```
  
- `id`：CPU 没活干的时间，如果此项占比较高则说明CPU算力整体非常富裕。所以如果**程序 latency 很高但`id = 90%`就不能简单说CPU性能不够**。可能是：**sleep、锁竞争、I/O调度、中断、阻塞等问题**。

- `wa`：经常被简单理解为：CPU 在等磁盘。嵌入式里很常见：

  - SD 卡慢；
  - eMMC 抖动；
  - logging 写太多；
  - 文件系统 sync；
  - 数据记录线程持续落盘。

- `hi(hardware interrupt)/si(software interrupt)`：如果`hi / si`异常高，就要开始怀疑：

  ```text
  NIC
  EtherCAT
  USB
  CAN
  UART
  timer
  driver
  ```

  例如：

  ```
  EtherCAT NIC
       ↓
  大量 IRQ
       ↓
  某 CPU
       ↓
  实时线程也绑在这个 CPU
  ```

  **就可能发生IRQ→抢占实时控制代码→jitter**。后面会重点学：

  ```
  cat /proc/interrupts
  ```

### `vmstat 1`：第二核心命令

``` shell
cat@lubancat:~/robot_deploy$ vmstat 1
procs -----------memory---------- ---swap-- -----io---- -system-- ------cpu-----
 r  b     交换 空闲      缓冲   缓存       si   so   bi    bo   in   cs    us   sy  id  wa st
 2  0      0 13056208  64832 1377332    0    0    44    11  1206  1354   1    3   96  0  0
 3  0      0 13056208  64832 1377332    0    0     0     0  9578  10909  1    3   97  0  0
 1  0      0 13056208  64832 1377332    0    0     0     0  9646  11054  1    3   96  0  0
 1  0      0 13056208  64832 1377332    0    0     0    52  10105 12861  2    4   94  0  0
 1  0      0 13056208  64832 1377332    0    0     0     0  9427  10571  1    3   97  0  0
```

#### 字段解读

- `r`：Runnable tasks：大致为**正在运行+等待 CPU的任务**。如果 8 核 CPU 且 r = 1~4，CPU 通常不算拥挤。如果长期 r = 20 说明 CPU run queue 很拥挤。

  ---

- `b`：Blocked processes：可能很多 task 正在不可中断等待。如果出现：

  ```text
  load 很高
  CPU idle 很高
  b 很高
  ```

  这是非常典型的信号：**不是CPU算不动，而是大量任务阻塞了**。

  ---

- `cs`：context switch：对实时程序特别重要。假设写了大量线程：

  ```
  Thread A
  Thread B
  Thread C
  Thread D
  ...
  ```

  互相：

  ```
  mutex
  condition_variable
  sleep
  wake
  ```

  那么：context switch 可能很多。以后遇到典型表现为：**CPU利用率并不高，但实时性很差。**

  其中一个排查方向就是大量上下文切换。后面我们会专门讲：

  ```
  pidstat -w
  ```

  找出谁在切。

### `free`：查看内存

```shell
free -h
               total   used   free   shared  buff/cache  available
Mem:            8Gi    3Gi   500Mi    100Mi       4.5Gi       4.7Gi
```

新手最容易看到：

```
free = 500 MiB
```

然后说内存马上没了。不对。**Linux 会主动拿闲置 RAM 做page cache、buffer**。所以更值得关注`available`。例如：

```
free      = 500 MB
available = 4.7 GB
```

系统其实完全不缺内存。

### `cat /proc/xxx`：内核暴露的信息

服务器上你可能有：

```
htop
pidstat
iostat
perf
```

但嵌入式板子经常只有：

```
BusyBox
```

所以你必须会：

```
/proc
```

因为这是内核直接暴露的信息。例如：

```shell
cat /proc/loadavg
cat /proc/meminfo
cat /proc/stat
cat /proc/interrupts
cat /proc/softirqs
```

即使系统里没有：

```
pidstat
iostat
htop
```

这些东西通常仍然存在。

# makefile

## 实例

为什么要`makefile`：避免大型项目中局部文件修改导致整体都需要重新进行编译。`makefile`通过比较目标文件和依赖文件的时间来判断哪些文件需要重新编译，因此编译规则为：

**最终可执行文件由多个`.o`文件链接生成。**

```makefile
test : a.o b.o
	gcc -o test a.o b.o
a.o : a.c a.h
	gcc -c -o a.o a.c
b.o : b.c b.h
	gcc -c -o b.o b.c 
-----------------------------------------------------------------------------------------
# 定义变量
$(变量名:原后缀=新后缀)  # makefile中的替换语法
SRC = main.c utils.c helper.c
OBJ = $(SRC:.c=.o)  # 要为这个编写规则
DEP = $(SRC:.c=.d)
TARGET = myapp

# 最终目标 . makefile从这里开始执行
$(TARGET) : $(OBJ)
	gcc -o $(TARGET) $(OBJ)

# 包含依赖文件
-include $(DEP)

# 编译规则
%.o : %.c
	gcc -c -o $@ $< -MD -MF $(@:.o=.d)

# 清理规则
clean:
	rm -f $(TARGET) $(OBJ) $(DEP)

.PHONY: clean
```

## 语法规则

Linux 系统执行`gcc`命令时，会按以下优先级找编译器：

1. 若设置了**`CC`环境变量** → 优先用`$CC`指定的编译器（比如`CC=arm-buildroot-linux-gnueabihf-gcc`）；
2. 若未设置`CC` → **按`PATH`环境变量的目录顺序**，找第一个名为`gcc`的可执行文件；
3. 若`PATH`中无`gcc` → 检查系统`/usr/bin/gcc`软链接（默认指向原生 gcc，若被篡改则指向 ARM 编译器）。

``` makefile
$@  # 表示当前规则的目标名

$<  # 第一个依赖文件
$^  # 所有的依赖

%   # 通配符表示
$() # 引用变量

test : a.o b.o
	gcc -o test $^
%.o : %.c
	gcc -c -o $@ $< $(@ : .o = .d)
	
.PHONY : clean  # .PHONY假象目标，避免存在同名文件认为时间戳已经最新（makefile最终是要生成文件）
clean:
	rm *.o test
	
:=  # 创建及时变量
 =  # 创建延时变量。给延时变量赋值时，如果值是变量（$(a)）会分析整个makefile之后变量a的值，再赋值
?=	# 创建延时变量。第一次定义才起效


ARCH := x86_64  	# 目标编译架构
CC := /usr/bin/gcc  # 使用CC指定编译器
CROSS_COMPILE :=    # 指定交叉编译器的前缀，内核编译系统会拼接出完整的编译器路径（如CROSS_COMPILE=arm-linux-gnueabihf- 					  → 编译器 =arm-linux-gnueabihf-gcc）；
```

## 函数

``` makefile
$(变量名:旧后缀=.新后缀)        # 文本替换函数
$(@:.o =.d)

$(foreach var, list, text)   # 对变量中的每个值执行操作
A = a b c
B = $(foreach f, $(A), f.o)

C = $(filter %.o, $(B))      # 从变量中的值取出符合要求格式的值
D = $(filter-out %.o, $(B))  # 从变量中的值取出不符合要求格式的值
```

# 虚拟文件系统

![系统IO](Linux开发/系统IO.png)


## `file`结构体

​	`struct file`是进程与打开的文件 / 设备之间的会话描述符，每个用户态的文件描述符（`fd`）内核层都对应一个`struct file`实例。它存储的是**与 “进程操作” 相关的动态属性**，只在进程打开设备期间存在。

**`fd` 是 `filp` 的"代言人"，`fd` 是用户视角的简化句柄，`filp` 是内核视角的完整对象**。

``` c
struct file {
    union {
        struct llist_node   fu_llist;
        struct rcu_head     fu_rcuhead;
    } f_u;
    
    struct path             f_path;
    struct inode            *f_inode;       /* 关联的inode */
    const struct file_operations *f_op;    /* 文件操作函数集 */
    
    atomic_long_t           f_count;        /* 引用计数 */
    unsigned int            f_flags;        /* 打开标志: O_RDONLY等(进程想要对该文件干什么) */
    fmode_t                 f_mode;         /* 文件模式: 内核根据f_flags + inode->i_mode（文件静态权限校验后生成 */
    
    loff_t                  f_pos;          /* 文件位置指针 */
    struct fown_struct      f_owner;        /* 异步I/O的所有者信息 */
    const struct cred       *f_cred;        /* 打开文件的凭据 */
    
    struct file_ra_state    f_ra;           /* 预读状态 */
    
    u64                     f_version;      /* 版本号，用于检测更改 */
    
    void                    *private_data;  /* 驱动程序中指向设备结构体，再用read()等函数通过这个访问设备结构体 */
    										/* open()函数中将filp->private_data = globalmem_devp */
#ifdef CONFIG_EPOLL
    struct list_head        f_ep_links;     /* epoll链接 */
#endif
    
    struct address_space    *f_mapping;     /* 页面缓存映射 */
} __randomize_layout;


struct path {
    struct vfsmount *mnt;    /* 挂载点信息 */
    struct dentry *dentry;   /* 目录项 */
};
```

判断文件以阻塞还是非阻塞方式打开：

``` c
if(file->f_flags & O_NONBLOCK)
    pr_debug("open: nonblocking\n");
else
    pr_debug("open: blocking\n");
```

## `inode`结构体

**每个文件或目录**都有一个**唯一**的`inode`，包含了除文件名之外的所有元数据。是管理文件系统中最基本的单位。

关键设计原则：**文件名与文件元数据的分离。**

- 文件名：存储在目录项（`dentry`）中.
- 文件元数据：存储在`inode`中.
- 通过硬链接机制，多个文件名可以指向同一个`inode`。

​	记录文件 / 设备的**静态、永久属性**（比如设备号、类型、权限），不管有没有人打开它，这个档案都存在；`inode`（索引节点）是内核对**文件系统中文件 / 设备文件**的底层抽象，存储的是与 “文件本身” 相关的静态属性，不依赖于任何进程的打开操作 —— 只要设备文件存在，它对应的`inode`就存在（内核会缓存）。

**传入参数中的文件目录字符串，其实是为了找到对应的`inode`。**

``` c
struct inode {
    // 1. 唯一标识与文件类型
    unsigned long           i_ino;          // inode 号（文件系统内唯一）
    umode_t                 i_mode;         // 文件的固有属性：权限（rwx）+ 文件类型（普通文件/目录/设备等）
    unsigned int            i_nlink;        // 硬链接数（删除文件的核心判断条件）

    // 2. 所有者与组
    kuid_t                  i_uid;          // 所有者 UID
    kgid_t                  i_gid;          // 所属组 GID
    
	// 【设备号核心字段】重点！设备文件专属
    dev_t i_rdev;           // 设备号
    struct cdev *i_cdev;    // 字符设备指针
    
    // 3. 大小与存储信息
    loff_t                  i_size;         // 文件逻辑大小（字节）
    blkcnt_t                i_blocks;       // 占用的磁盘块数（每个块默认 4KB）
    unsigned int            i_blkbits;      // 磁盘块大小的位数（如 12 → 2^12=4096 字节）

    // 4. 时间戳（文件的三个核心时间）
    struct timespec64       i_atime;        // 最后访问时间（access time，如 cat 文件）
    struct timespec64       i_mtime;        // 最后修改时间（modify time，如编辑文件内容）
    struct timespec64       i_ctime;        // 最后元数据修改时间（change time，如 chmod/chown）
    
    
    // 5. 数据块指针（核心！文件数据存储的关键）
    union {
        struct ext4_inode_info  ext4_i;     // ext4 文件系统的私有数据（含数据块指针）
        // 其他文件系统（如 xfs、btrfs）的私有数据...
    } i_private;  // 不同文件系统的inode私有数据（通用层通过VFS抽象）

    
    // 6. 内核层核心关联
    struct super_block      *i_sb;          // 指向文件所在文件系统的超级块（super block）
    struct address_space    *i_mapping;     // 关联页缓存（与 file->f_mapping 指向同一对象）
    const struct inode_operations *i_op;    // inode 操作方法集（如创建、删除、重命名）
    const struct file_operations *i_fop;    // 默认文件操作方法集（open 时会赋值给 file->f_op）

    // 7. 引用计数与并发控制
    atomic_t                i_count;        // inode 的引用计数（硬链接数 + 被打开的进程数）
    spinlock_t              i_lock;         // 保护 inode 字段的并发访问
};
```

查看`/proc/devices`可以获知系统中注册的设备，第一列为主设备号，第二列为设备名。

# 进程/文件

## 进程状态

总共有七种进程状态：

``` c
// include/linux/sched.h
#define TASK_RUNNING            0   // 运行态（正在运行或在就绪队列）
#define TASK_INTERRUPTIBLE      1   // 可中断睡眠（等IO、等信号）
#define TASK_UNINTERRUPTIBLE    2   // 不可中断睡眠（等磁盘IO，忽略信号）
#define __TASK_STOPPED          4   // 停止（Ctrl+Z，收到SIGSTOP）
#define __TASK_TRACED           8   // 被调试器追踪（gdb ptrace）
#define EXIT_ZOMBIE             16  // 僵尸（已退出，等待父进程收尸）
#define EXIT_DEAD               32  // 死亡（最终状态，即将销毁）
```

| 状态                   | 值   | 可运行 | 可接收信号       | 典型场景                                            |
| ---------------------- | ---- | ------ | ---------------- | --------------------------------------------------- |
| `TASK_RUNNING`         | 0    | ✅      | ✅                | 正在CPU上运行，或在就绪队列等待调度                 |
| `TASK_INTERRUPTIBLE`   | 1    | ❌      | ✅                | `sleep()`、`wait_event_interruptible()`，等网络数据 |
| `TASK_UNINTERRUPTIBLE` | 2    | ❌      | ❌                | 磁盘IO、某些锁操作（`D`状态），无法被`kill -9`      |
| `TASK_STOPPED`         | 4    | ❌      | ✅（SIGCONT恢复） | `Ctrl+Z`，作业控制暂停                              |
| `TASK_TRACED`          | 8    | ❌      | ✅                | `gdb`单步调试，`strace`跟踪                         |
| `EXIT_ZOMBIE`          | 16   | ❌      | ❌                | 进程退出，`wait()`未被调用，残留`task_struct`       |
| `EXIT_DEAD`            | 32   | ❌      | ❌                | 最终状态，资源已释放                                |

实际观察：ps命令看状态：

``` bash
$ ps aux
USER       PID %CPU %MEM    VSZ   RSS TTY      STAT START   TIME COMMAND
root         1  0.0  0.1 185436  5744 ?        Ss   Feb02   0:01 /sbin/init
root       512  0.0  0.0      0     0 ?        S    Feb02   0:00 [kworker/0:1]
root      1234  0.0  0.5 125000 20000 pts/0    Sl+  10:00   0:05 ./my_server
root      5678  0.0  0.1  15400  4500 pts/1    T    11:00   0:00 vim test.c
root      9999  0.0  0.0      0     0 ?        D    12:00   0:00 [jbd2/sda1-8]
# 状态码含义：
# R (Running) - TASK_RUNNING
# S (Sleeping) - TASK_INTERRUPTIBLE  
# D (Disk sleep) - TASK_UNINTERRUPTIBLE ⚠️ 危险状态
# T (stopped) - TASK_STOPPED
# t (tracing stop) - TASK_TRACED
# Z (Zombie) - EXIT_ZOMBIE
# s (session leader) - 会话首领
# l (multi-threaded) - 多线程
# + (foreground) - 前台进程组
```

## 文件描述符

Linux 中的文件描述符（File Descriptor，FD）是一个非负整数，用于**引用当前进程所打开的资源**。Linux 中的许多资源都可以通过文件描述符进行操作，例如普通文件、串口、Socket 等。

## 文件控制相关库

### `<fcntl.h>` 

**打开文件**：

``` c++
// 函数：
open()      // 打开文件 - 如打开串口设备
fcntl()     // 文件描述符控制
```

**并且以什么模式和属性打开文件：**

``` c
// 文件打开标志（open()函数使用）：
O_RDONLY    // 只读模式
O_WRONLY    // 只写模式
O_RDWR      // 读写模式 - 本程序中串口需要读写

O_CREAT     // 如果不存在则创建
O_TRUNC     // 如果存在则清空
O_APPEND    // 追加模式
  
// 文件状态标志：
O_NONBLOCK  // 非阻塞模式 - 避免串口阻塞
```

**文件描述符默认是阻塞模式：**执行 `read() / write()` 等 I/O 系统调用时，如果操作条件不满足（如无数据可读、发送缓冲区已满），**进程会被内核挂起阻塞**，直到条件满足才返回。设置 `O_NONBLOCK` 后，I/O 调用永远不会阻塞等待：

- 条件满足时，正常完成读写并返回实际操作的字节数；
- 条件不满足时，立即返回 `-1`，并将 `errno` 设置为 `EAGAIN`（Linux 中等价于 EWOULDBLOCK），表示 “资源暂时不可用，请稍后重试”。

---

```c
O_SYNC      // 同步写入
```

默认情况下，Linux 的 `write()` 采用**延迟写**机制：调用仅把数据写入内核页缓存（Page Cache）就立即返回，真正的磁盘写入由内核后台线程异步完成。这种方式性能很高，但掉电或系统崩溃时，可能丢失缓存中尚未刷盘的数据。

`O_SYNC` 是 Linux `open()` 系统调用的**同步写文件状态标志**，属于 POSIX 标准定义，核心作用是**强制写操作必须持久化到物理磁盘后才返回**，保证数据的落盘一致性。可以理解为：每次 write 之后自动执行一次 `fsync(fd)`，会造成严重性能瓶颈。工程上更推荐批量写入后手动调用 `fsync()`，而非全程开启该标志。

---

```c
O_NOCTTY    // 不分配控制终端 - 防止串口成为控制终端
```
专门针对终端设备场景，核心作用是**阻止`open()`的终端设备成为当前进程的控制终端**。

在 Unix/Linux 的会话 - 进程组模型中，每个会话可以关联一个**控制终端（Controlling Terminal）**：

- 控制终端负责向前台进程组发送终端信号（如 Ctrl+C 触发 `SIGINT`、终端断开触发 `SIGHUP`），是交互进程信号输入的核心来源。
- 默认规则：**没有控制终端的进程**打开一个终端设备文件时，该终端会自动成为该进程（及其所在会话）的控制终端。

设置 `O_NOCTTY` 后，即使当前进程没有控制终端，打开该终端设备时也**不会将其设置为进程的控制终端**，仅作为普通设备文件用于数据读写。

---

```
O_CLOEXEC
```
### `<unistd.h>`

提供Unix标准函数。

``` c
// 文件I/O操作：
read()      // 从文件描述符读取 - 本程序核心：读取串口数据
write()     // 向文件描述符写入 - 本程序核心：写入串口数据
close()     // 关闭文件描述符 - 关闭串口
lseek()     // 移动文件指针
fsync()     // 同步文件到磁盘

// 进程控制：
fork()      // 创建进程
exec()      // 执行程序
sleep()     // 睡眠指定秒数
usleep()    // 睡眠微秒数
getpid()    // 获取进程ID

// 系统信息：
gethostname()   // 获取主机名
getcwd()        // 获取当前工作目录
```
### ` <sys/types.h>`

基本系统数据类型，比如进程ID等类型。

``` c
// 关键类型定义：
pid_t       // 进程ID类型
uid_t       // 用户ID类型
gid_t       // 组ID类型
off_t       // 文件偏移类型
size_t      // 内存大小类型（无符号）
ssize_t     // 有符号的size_t（read/write返回值）
time_t      // 时间类型
```

### `<sys/stat.h>`

提供获取文件状态，检查文件类型，管理文件权限的功能；它定义了`struct stat`结构体和相关函数，是Linux文件系统操作的核心：

``` c
struct stat {
    dev_t     st_dev;         // 文件所在设备的ID
    ino_t     st_ino;         // inode节点号（文件唯一标识）
    mode_t    st_mode;        // 文件类型和权限模式（最重要！）
    nlink_t   st_nlink;       // 硬链接数量
    uid_t     st_uid;         // 文件所有者的用户ID
    gid_t     st_gid;         // 文件所有者的组ID
    dev_t     st_rdev;        // 设备文件的设备ID
    off_t     st_size;        // 文件大小（字节数）
    blksize_t st_blksize;     // 文件系统I/O块大小
    blkcnt_t  st_blocks;      // 分配的512字节块数量
    
    // 时间戳（旧版本）：
    time_t    st_atime;       // 最后访问时间
    time_t    st_mtime;       // 最后修改时间（内容）
    time_t    st_ctime;       // 最后状态变更时间（元数据） 
    // 时间戳（新版本，纳秒精度）：
    struct timespec st_atim;  // 最后访问时间
    struct timespec st_mtim;  // 最后修改时间
    struct timespec st_ctim;  // 最后状态变更时间
};


// 三种获取文件状态的方法：
int stat(const char *pathname, struct stat *statbuf);      // 通过路径
int fstat(int fd, struct stat *statbuf);                   // 通过文件描述符
int lstat(const char *pathname, struct stat *statbuf);     // 不跟随符号链接
// 返回值：成功返回0，失败返回-1并设置errno

// 示例：
struct stat file_stat;
if (stat("/dev/ttyUSB0", &file_stat) == 0) {
    printf("文件大小: %ld 字节\n", file_stat.st_size);
}
```

###  `<sys/ioctl.h>`

这个头文件首先定义了`ioctl()`函数的标准原型，让用户态程序能合法调用这个系统调用：

``` c
// <sys/ioctl.h>中声明的核心原型
int ioctl(int fd, unsigned long request, ...);

// fd：打开的设备文件描述符
// request：用户态和内核约定的 “命令码”（比如 I2C_SLAVE），告诉内核要执行什么操作；
// ...：可变参数，根据命令码传递参数（比如 I2C_SLAVE 命令需要传从设备地址）。
```

## `socket`库

Linux 里 socket 是一种**文件描述符**，可以理解成 “网络文件”。一切网络收发，最终都可以看成对这个 fd 的 `read / write`。它支持两类最常用：

- **SOCK_STREAM**：TCP，面向连接、可靠、有序，有流量控制。
- **SOCK_DGRAM**：UDP，无连接、数据报、不保证送达、不保证顺序。

协议族最常用：`AF_INET`（IPv4），`AF_INET6`（IPv6）。

### `<sys/socket.h>`

#### `socket()`：创建套接字

``` c++
#include <sys/socket.h>
int socket(int domain, int type, int protocol);
// 成功：一个非负整数，socket fd
// 失败：-1，`errno` 记录错误
```

- `domain`：通信协议族，`AF_INET` / `AF_INET6` / `PF_CAN(Protocol Family CAN)`。
- `type`：通信方式，`SOCK_STREAM` / `SOCK_DGRAM` / `SOCK_RAW` / `SOCK_RDM`。
- `protocol`：具体协议，一般填 `0`，让内核自动选合适的（TCP、UDP）/ `CAN_RAW`。

#### `bind()`：绑定地址 + 端口

把这个 socket 固定到本机某个 IP + 端口。

```c++
int bind(int sockfd, const struct sockaddr *addr, socklen_t addrlen);
```

- 服务器一般要 `bind`，客户端大多不需要（内核自动分配随机端口）。
- 如果端口是 0：内核自动选一个空闲端口。

`struct sockaddr` 是通用头，IPv4 实际用 `struct sockaddr_in` 填充，再强制转成 `sockaddr*` 传给 bind。

#### `connect()`：客户端发起连接（TCP）

```c
int connect(int sockfd, const struct sockaddr *addr, socklen_t addrlen);
```

客户端用，向服务器地址发起三次握手。 UDP 也可以调用 connect，效果不是建立连接，而是给这个 UDP socket “记住” 默认对端，之后可以直接 send/recv，不用每次传地址。

#### `listen()`：服务器进行监听（TCP 专属）

```c++
int listen(int sockfd, int backlog);
```

只用于 TCP 服务器。 `backlog`：内核未完成 + 已完成握手的连接队列上限（具体含义内核版本略有差异，不是最大并发连接数）。

调用之后，这个 fd 不再用来收发数据，专门用来等客户端连接。

#### `accept()`：取出一个已完成连接

```c++
int accept(int sockfd, struct sockaddr *addr, socklen_t *addrlen);
```

阻塞式默认行为：队列里没有连接就卡住。

- 成功：返回一个**新的 fd**，这个新 fd 才是和客户端通信的套接字；原来的 listen fd 继续监听。
- `addr` 输出对端的地址端口，不想获取可以传 `NULL`。

这就是 TCP 一服务器多客户端的基础：每连进来一个，拿到一个新 fd。

#### `send() / recv()`：发送 / 接受

```c++
ssize_t send(int sockfd, const void *buf, size_t len, int flags);
ssize_t recv(int sockfd, void *buf, size_t len, int flags);
```

`flags` 常用 0，就是普通读写。 返回值重点：

- 大于 0：成功发送 / 收到多少字节，**不一定等于你要求的长度**，TCP 流式，要自己循环拼包。
- 0：TCP 对端正常关闭。
- -1：出错，看 `errno`。

也可以用 `read /write`，socket 是 fd，所以：

```c
read(fd, buf, size);
write(fd, buf, size);
```

等价于 `recv / send`，flags 为 0 的版本。

#### `sendto() / recvfrom()`（UDP 常用）

```c
ssize_t sendto(int sockfd, const void *buf, size_t len, int flags, const struct sockaddr *dest_addr, socklen_t addrlen);
ssize_t recvfrom(int sockfd, void *buf, size_t len, int flags, struct sockaddr *src_addr, socklen_t *addrlen);
```

UDP 无连接，每次收发都带上对方地址。

#### `close()`：关闭套接字

```c
close(fd);
```

递减文件引用计数，计数到 0 内核才真正释放资源。 TCP 会触发四次挥手。

### CAN socket

Socket（套接字）本质是操作系统提供的一种通信端点（Communication Endpoint）。普通 C++ 应用程序运行在用户空间，**不能直接操作 CAN 控制器**。因此 Linux 内核需要提供一种机制，让应用程序能够使用其通信功能。Socket 就是这种机制之一。

#### 创建 CAN socket

``` c++
fd_ = ::socket(PF_CAN, SOCK_RAW, CAN_RAW);
```

#### 查询接口索引

创建查询结构体`ifreq`，Linux 提供的**网络接口请求结构体**（Interface Request），它可以用于查询接口索引、接口名称、接口状态等网络设备信息。

``` c++
#include <if,h>
ifreq ifr = {};

// 把需要查询的接口名称的字符串拷贝进结构体
std::strncpy(ifr.ifr_name, interface_name.c_str(), IFNAMSIZ - 1);
```

假设：

``` c++
interface_name = "can0";
```

那么执行后，`ifr.ifr_name` 中就保存了字符串 `"can0"`。

这里的 `IFNAMSIZ` 是**接口名称缓冲区的大小**，在 Linux 中为 16 字节。代码最多复制 15 个字符，结合之前的零初始化，为字符串结尾的 `\0` 留出空间。对于超过长度限制的接口名，健壮的工程代码还应进行显式检查，避免静默截断。

最后通过`ioctl()`发起系统调用向内核查询对应的索引：

``` c++
if (ioctl(fd_, SIOCGIFINDEX, &ifr) < 0) {
    std::cerr << "[HARDWARE ERROR] Cannot find CAN interface "
              << interface_name << ": " << std::strerror(errno)
              << std::endl;
    ::close(fd_);
    fd_ = -1;
    return false;
}
```

`SIOCGIFINDEX` 会将网络接口索引写入 `ifr.ifindex`。

#### `bind()`：socket 绑定接口

获得接口索引后，程序执行`bind()` 将 Socket 与指定的 CAN 网络接口关联起来。

``` c++
sockaddr_can addr = {};
addr.can_family   = AF_CAN;				// 	Address Family CAN
addr.can_ifindex  = ifr.ifr_ifindex;

bind(fd_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr));
```

其中，`sockaddr_can` 是 CAN 专用的 Socket 地址结构：

| 字段          | 含义     | 当前示例 |
| ------------- | -------- | -------- |
| `can_family`  | 地址族   | `AF_CAN` |
| `can_ifindex` | 接口索引 | `3`      |

#### `setsockopt()`：设置内核属性

``` c++
int setsockopt(
    int sockfd,				// 修改哪个 Socket
    int level,				// 修改的选项位于哪个协议层
    int optname,			// 修改什么选项
    const void* optval,		// 配置数据的地址
    socklen_t optlen		// 配置数据的总字节数
);
```

由于不同的 Socket 选项需要不同类型的配置数据，所以使用 `const void*` 接收数据地址，再通过 `optlen` 告诉内核配置数据有多大。

##### `CAN_RAW_ERR_FILTER`：开启内核报文过滤

> 本轮需要特别掌握两个容易混淆的概念：**掩码决定比较哪些位，目标值决定这些位应该是什么；内核过滤与应用程序过滤承担不同的职责。**

在之前的学习中，我们已经知道 Linux 会将接收到的报文放入 Socket 接收队列，然后由 Reader 调用 `recvmsg()` 取出。假设机器人总线上同时存在 IMU、电机控制器和电池管理系统。

<img src="Linux开发/CAN过滤.png" alt="CAN过滤" style="zoom:50%;" />

内核过滤主要具有以下优势：

- 减少无关报文占用 Socket 接收队列，在高负载总线上，降低无关报文造成接收队列积压的风险。
- 减少 Reader 处理无关报文的开销，减少用户态 `recvmsg()` 调用次数。

但需要注意，**SocketCAN 内核过滤不会降低物理 CAN 总线上的通信负载**。其他设备仍然会正常发送报文。

``` c++
struct can_filter {
    canid_t can_id;		// 匹配什么值？
    canid_t can_mask;	// 哪些二进制位需要参与比较？
};
```

Linux 的过滤匹配公式为：

``` c++
(received_can_id & can_mask) == (can_id & can_mask)
```

---

**如何精确匹配 Xsens 的标准数据帧？**

``` c++
can_filter filter{};

filter.can_id = 0x032;
filter.can_mask = CAN_EFF_FLAG | CAN_SFF_MASK | CAN_RTR_FLAG;

int result = setsockopt(
    fd_,
    SOL_CAN_RAW,
    CAN_RAW_FILTER,
    filter,
    sizeof(filter)
);


// 只接收 ID 为 0x032 的扩展数据帧，不允许标准帧和远程请求帧
filter.can_id = 0x032 | CAN_EFF_FLAG;
filter.can_mask =  CAN_EFF_FLAG | CAN_EFF_MASK | CAN_RTR_FLAG;
```

---

**如果需要接收多个 Xsens ID 呢？**如果希望内核只接收这三种标准数据帧，可以这样编写：

``` c++
const canid_t mask = CAN_SFF_MASK | CAN_EFF_FLAG | CAN_RTR_FLAG;

struct can_filter filters[] = {
    {0x005, mask},
    {0x021, mask},
    {0x032, mask}
};

int result = setsockopt(
    fd_,
    SOL_CAN_RAW,
    CAN_RAW_FILTER,
    filters,
    sizeof(filters)
);
```

默认情况下，**多个 CAN 过滤器之间采用逻辑或（OR）的关系**。只要满足其中任意一个过滤条件，报文就可以通过。

---

默认情况下，CAN RAW Socket 的普通报文过滤规则允许接收所有匹配接口上的普通经典 CAN 帧，而**错误通知默认不接收，需单独订阅**。假设采用以下配置：

``` c++
can_err_mask_t err_mask = CAN_ERR_BUSOFF | CAN_ERR_TX_TIMEOUT;

setsockopt(
    fd_,
    SOL_CAN_RAW,
    CAN_RAW_ERR_FILTER,
    &err_mask,
    sizeof(err_mask)
);
```

它表示订阅两种错误通知：

- `CAN_ERR_BUSOFF`：CAN 控制器进入 Bus-off 状态。
- `CAN_ERR_TX_TIMEOUT`：发送超时错误。

##### `SO_TIMESTAMPNS_NEW`：开启接受时间戳

接收时间戳属于 Linux Socket 通用功能，并非 CAN 独有的功能，因此位于`SOL_SOCKET`通用选项层。

``` c++
const int enable_timestamp = 1;

setsockopt(
    fd_,
    SOL_SOCKET,				// Socket 通用选项层
    SO_TIMESTAMPNS_NEW,		// 启用纳秒形式的接收时间戳
    &enable_timestamp,		// 配置值的地址
    sizeof(enable_timestamp)
);
```



#### 接受报文

##### `struct can_frame`：存储帧

``` c++
#include <can.h>
/**
 * struct can_frame - Classical CAN frame structure (aka CAN 2.0B)
 * @can_id:   CAN ID of the frame and CAN_*_FLAG flags, see canid_t definition
 * @len:      CAN frame payload length in byte (0 .. 8)
 * @can_dlc:  deprecated name for CAN frame payload length in byte (0 .. 8)
 * @__pad:    padding
 * @__res0:   reserved / padding
 * @len8_dlc: optional DLC value (9 .. 15) at 8 byte payload length
 *            len8_dlc contains values from 9 .. 15 when the payload length is
 *            8 bytes but the DLC value (see ISO 11898-1) is greater then 8.
 *            CAN_CTRLMODE_CC_LEN8_DLC flag has to be enabled in CAN driver.
 * @data:     CAN frame payload (up to 8 byte)
 */
     
struct can_frame {
	canid_t can_id;  /* 32 bit CAN_ID + EFF/RTR/ERR flags */
	union {
		/* CAN frame payload length in byte (0 .. CAN_MAX_DLEN)
		 * was previously named can_dlc so we need to carry that
		 * name for legacy support
		 */
		__u8 len;
		__u8 can_dlc; /* deprecated */
	} __attribute__((packed)); /* disable padding added in some ABIs */
	__u8 __pad; /* padding */
	__u8 __res0; /* reserved / padding */
	__u8 len8_dlc; /* optional DLC for 8 byte payload length (9 .. 15) */
	__u8 data[CAN_MAX_DLEN] __attribute__((aligned(8)));
};
```

<img src="assets/canid数据结构位图.png" alt="canid数据结构位图" style="zoom:50%;" />

##### `canid_t`：存储 CAN ID

- 标准帧（Standard Frame，SFF）：11 位 ID。
- 扩展帧（Extended Frame，EFF）：29 位 ID。
- Linux 的 `frame.can_id`：32 位无符号整数。

| 标志 | 全称                        | 作用                                 |
| :--- | :-------------------------- | :----------------------------------- |
| EFF  | Extended Frame Format       | 区分标准帧与扩展帧                   |
| RTR  | Remote Transmission Request | 远程请求帧（请求其他节点发送数据帧） |
| ERR  | Error Message Frame Flag    | 标记 Linux CAN 错误通知              |

``` c++
/* special address description flags for the CAN_ID */
#define CAN_EFF_FLAG 0x80000000U /* EFF/SFF is set in the MSB */
#define CAN_RTR_FLAG 0x40000000U /* remote transmission request */
#define CAN_ERR_FLAG 0x20000000U /* error message frame */

/* valid bits in CAN ID for frame formats */
#define CAN_SFF_MASK 0x000007FFU /* standard frame format (SFF) */
#define CAN_EFF_MASK 0x1FFFFFFFU /* extended frame format (EFF) */
#define CAN_ERR_MASK 0x1FFFFFFFU /* omit EFF, RTR, ERR flags */
```

##### `recvmsg()` 与 接收缓冲区

接受函数有三种，最大的区别是，`read()` 和 `recv()` 直接接收一个**数据缓冲区地址**，而 `recvmsg()` 接收一个**描述整个接收操作的结构体地址**。

- `read()`：

  ``` c++
  ssize_t read(
      int 	fd,
      void*	buf,
      size_t 	count
  );
  ```

- `recv()`：

  ``` c++
  ssize_t recv(
      int 	sockfd,
      void* 	buf,
      size_t 	len,
      int 	flags
  );
  ```

- `recvmsg()`：`recvmsg()` 返回的是普通数据（`canid、len等 + data[8]`）部分的接收字节数，**不包含辅助数据的字节数**。

  ``` c++
  /* Structure describing messages sent by `sendmsg' and received by `recvmsg'.  */
  struct msghdr
    {
      void *msg_name;		/* Address to send to/receive from.  */
      socklen_t msg_namelen;	/* Length of address data.  */
  
      struct iovec *msg_iov;	/* Vector of data to send/receive into.  */
      size_t msg_iovlen;		/* iovec 结构体的数量  */
  
      void  *msg_control;		/* Ancillary data (eg BSD filedesc passing). */
      size_t msg_controllen;	/* Ancillary data buffer length.
  				   !! The type should be socklen_t but the
  				   definition of the kernel is incompatible
  				   with this.  */
  
      int msg_flags;		/* Flags on received message.  */
    };
  
  
  ssize_t recvmsg(
      int 			sockfd,
      struct msghdr* 	msg,
      int 			flags
  );
  ```

  对于`robo_depoly`项目来说，使用 `recvmsg()` 并不是为了提高 CAN 报文的接收速度，而是为了获得更完整的接收信息，除了`can_frame`之外还包含时间戳、丢帧计数等信息。

  另外，`msg_controllen` 是一个既用于输入又用于输出的字段：

  - 调用前：告诉内核缓冲区的容量。
  - 调用后：告诉应用程序实际返回的辅助数据序列长度。

  因此，如果重复使用同一个 `msghdr`，通常需要在每次调用前重新设置 `msg_controllen`，否则下一次接收可能没有足够的辅助数据缓冲空间。如果辅助数据缓冲区过小，可能出现 `MSG_CTRUNC`，表示辅助数据被截断。

  ---

  `recvmsg()` 并不是把所有数据写入同一块内存，而是根据 `msghdr` 提供的信息，分别将`frame`和`control`写入两个独立的缓冲区。

> **什么是`iovec`？**其实就是数据存储空间的描述。

``` c++
/* Structure for scatter/gather I/O.  */
struct iovec
  {
    void * iov_base;	/* 数据缓冲区从哪里开始  */
    size_t iov_len;		/* 数据缓冲区有多大  */
  };

```

这里有一个重要的 Linux 编程思想：**将数据的存储空间与存储空间的描述分开。**`iovec` 告诉内核应该向哪里写入数据，但真正存放 CAN 帧的是 `frame`。

为什么 Linux 要采用这种设计？因为 `iovec` 还支持多个不连续的缓冲区。例如：

```c++
iovec buffers[2] = {
    {buffer1, sizeof(buffer1)},
    {buffer2, sizeof(buffer2)}
};
```

这种机制称为分散/聚集 I/O（Scatter/Gather I/O）。它属于常见的 Linux 编程知识，但当前项目只使用一个缓冲区，所以知道其用途即可，不需要深入。

##### `poll()` 与 非阻塞接收

> **事件等待 + 非阻塞读取（Event-driven I/O + Non-blocking I/O）**
>
> 对于初学者而言，最容易产生疑问的是：既然 `poll()` 可以等待数据，为什么还需要设置非阻塞模式？为什么不直接使用 `recvmsg()` 一直等待？

上一轮我们学习了如何创建 Socket 并绑定 `can0`。但 IMU 的发送过程与应用程序的读取过程并**不是同步进行**的。Xsens 不会等到你的程序调用 `recvmsg()` 才发送数据。因此，Linux 内核需要为 Socket 提供**接收队列（Receive Queue）**，临时保存已经到达、尚未被应用程序读取的报文。接收队列的容量并不是无限的。如果应用程序长期处理不过来，队列可能溢出，造成报文丢失。

> **为什么既使用 poll()，又使用非阻塞 `recvmsg()`？**

**只使用阻塞接收：**

``` c++
while (running) {
    recvmsg(fd_, &message, 0);
    // 处理数据
}
```

优点是简单，而且没有数据时**不会忙轮询**。

缺点是如果 IMU 突然停止发送，**线程可能长期阻塞在 `recvmsg()` 中**，无法及时重新检查 `running` 状态，影响线程的正常退出。

**只使用非阻塞接收：**

``` c++
while (running) {
    recvmsg(fd_, &message, 0);
    // 处理接收结果
}
```

如果不增加其他等待机制，当接收队列为空时，程序仍然不断调用 `recvmsg()`，形成**忙轮询（Busy Polling）**，可能浪费大量 CPU 资源。

**`poll()` + 非阻塞接收：**

``` c++
while (running) {

    // 等待数据就绪
    poll(...);

    // 连续读取已有的数据
    while (running) {
        recvmsg(...);

        if (没有数据) {
            break;
        }

        // 调用 parser 处理数据
    }
}
```

Linux 很多系统调用失败时都会返回 `-1`，但仅凭这个返回值并不能知道具体原因。因此，Linux 提供了 `errno`，用于获得错误原因。对于 `recvmsg()`，常见情况包括：

| 返回结果或错误码 | 含义                            | 常见处理方式     |
| ---------------- | ------------------------------- | ---------------- |
| 返回 16          | 读取到一个完整的经典 CAN 帧结构 | 进一步检查并解析 |
| `EAGAIN`         | 非阻塞接收暂时没有数据          | 回到等待状态     |
| `EWOULDBLOCK`    | 当前操作如果继续将会阻塞        | 回到等待状态     |
| `EINTR`          | 系统调用被信号中断              | 根据情况重新尝试 |
| `EBADF`          | 文件描述符无效                  | 检查资源状态     |

> **内核过滤、Reader 过滤与 Parser 检查是否重复？**

- **内核过滤**：`CAN_RAW_FILTER` 根据 ID 和相关标志筛选报文，**减少无关数据进入接收队列**。
- **Reader 检查**：处理错误通知，排除不符合 Xsens 接收要求的帧类型，提取标准 ID。
- **Parser 检查**：按照 传感器 具体协议验证消息 ID、载荷长度并执行解析。

内核过滤主要服务于**接收效率**，Reader 检查负责**帧类型的正确性**，Parser 检查负责**设备协议的正确性**。例如，ID 为 `0x032`、长度为 4 字节的标准数据帧，可以通过上述精确内核过滤和 Reader 的类型检查，但无法通过 Parser 的长度检查。即使配置了内核过滤，Parser 的检查仍然不能删除。

## 阻塞查询

阻塞查询会在线程/进程执行设备操作时如果**不能获取到资源则挂起线程/进程**，直到满足可操作的条件后再进行操作。被挂起的线程/进程进入睡眠状态，从调度器的运行队列移走，直到条件被满足，在驱动程序中使用**等待队列**来实现阻塞线程/进程的唤醒。

``` c
// 定义等待队列头部
wait_queue_head_t r_queue;
wait_queue_head_t w_queue;

// 初始化等待队列头部
init_waitqueue_head(&globalfifo_devp[i].r_queue);
init_waitqueue_head(&globalfifo_devp[i].w_queue);


// 定义等待队列元素
DECLARE_WAITQUEUE(name, tsk);
DECLARE_WAITQUEUE(wait, current);

// 添加/移除等待队列，与设置进程状态配合使用
add_wait_queue(wait_queue_head_t *q, wait_queue_t *wait);
add_wait_queue(&dev->w_queue, &wait);
// 设置进程状态
	__set_current_state(TASK_INTERRUPTIBLE);
// 等同于 
	interruptible_sleep_on(wait_queue_head *q)
// 将进程状态设置为TASK_UNINTERRUPTIBLE
    sleep_on(wait_queue_head *q)


remove_wait_queue(wait_queue_head_t *q, wait_queue_t *wait);
remove_wait_queue(&dev->w_queue, &wait);


// 等待事件
wait_event(queue, condition)
wait_event_interruptible(queue, condition)  // 可以被信号唤醒
wait_event_timeout(queue, condition, timeout)
wait_event_interruptible_timeout(queue, condition, timeout)

//唤醒queue头下的所有状态的进程
void wake_up(wait_queue_head_t *queue);
// 只能唤醒queue头下的所有TASK_UNINTERRUPTIBLE状态的进程
void wake_up_interruptible(wait_queue_head_t *queue);
```

## 非阻塞查询

在字符设备驱动中，用户空间的程序可能需要**非阻塞地**检查设备是否可读或可写，而不是傻傻地阻塞在 `read()` 或 `write()` 上。`poll`/`select`/`epoll` 系统调用就是为此设计的：

- **场景**：用户程序想同时监控多个文件描述符，看哪个准备好了。
- **目标**：配合非阻塞接收避免单纯非阻塞接受忙等待（busy-waiting），让内核在设备就绪时通知用户。

### `select`

`select` 本质是IO 多路复用核心接口，用来**单线程同时监控多个文件描述符（fd）**，解决「单个阻塞 IO 卡住，没法处理其他 IO」的问题。

**单线程监控多个 IO**：不用开多线程，一个线程就能同时等：键盘、串口、网络 socket、设备文件（驱动节点）等多个 fd。

**避免单个 IO 无限阻塞**：普通 `read` 会阻塞在**单个 fd**上，有数据才返回；`select` 阻塞在**多个 fd**上，**任意一个就绪就立刻返回**，不会死等某一个。

**实现带超时的 IO 操作**：可以给阻塞加超时时间，超时就返回，不会永久卡住。

适用场景：嵌入式串口 / 设备监控、轻量级网络服务、多 IO 事件轮询（Linux 早期经典方案）。

``` c
#include <sys/select.h>
#include <sys/time.h>

/* 返回值：就绪的fd数量, =0(超时) */
int select(int nfds, 					// 待监控的 最大文件描述符 + 1
           fd_set *readfds, 			// 读事件集合：监控这些 fd 是否有数据可读（最常用）
           fd_set *writefds, 			// 写事件集合：监控这些 fd 是否可写
           fd_set *exceptfds, 			// 异常事件集合：监控这些 fd 是否发生异常
           struct timeval *timeout);	// 超时时间：-NULL：永久阻塞- {0,0}：非阻塞，立即返回- 赋值：定时阻塞，超时返回
```

`fd_set` 是文件描述符集合，必须用以下宏操作，不能直接赋值：

``` c
// 清空整个fd集合
void FD_ZERO(fd_set *set);

// 将fd添加到集合中
void FD_SET(int fd, fd_set *set);

// 将fd从集合中移除
void FD_CLR(int fd, fd_set *set);

// 判断fd是否在集合中（是否就绪）
int FD_ISSET(int fd, fd_set *set);
```

### `poll`

``` c
// /usr/include/aarch64-linux-gnu/sys/poll.h
struct pollfd {
    int   fd;		// 需要监听的文件描述符
    short events;	// 希望监听的事件
    short revents;	// 实际发生的事件
}; 


struct pollfd fds[1];

//  设置 pollfd 结构体,检视哪些 fd 是否 可写还是可读
fds[0].fd      = fd;
fds[0].events  = POLLIN | POLLOUT;  // 同时监视可读和可写
fds[0].revents = 0;

//  poll(pollfd 数组, 数组的长度, 超时毫秒)
num = poll(fds, 1, -1);
if (num < 0) {
    perror("poll failed");
    break;
}

//  检查 revents，fd 是否可读
if (fds[0].revents & POLLIN) {
    memset(buffer, 0, BUFFER_LEN);
    num = read(fd, buffer, BUFFER_LEN);
    if (num < 0) {
        perror("read failed");
        break;
    }
    printf("read %d bytes: %s\n", num, buffer);
}

//  检查 revents，fd 是否可写
if (fds[0].revents & POLLOUT) {
    num = write(fd, buffer, BUFFER_LEN);
    if (num < 0) {
        perror("write failed");
        break;
    }
    printf("write %d bytes\n", num);
}
```

### `epoll`


# 线程

**线程模型**：现代 Linux 使用 **NPTL**（Native POSIX Thread Library），**线程是轻量级进程**，内核中每个线程用一个 `task_struct` 表示，共享同一进程的地址空间、文件描述符表等。

## pthread 库

### 编译链接

编译多线程代码时，无论 C/C++，都必须用`-pthread`覆盖编译 + 链接 pthread 库，包含`-lpthread`的所有功能，还启用线程相关宏和特性；然后`#include <pthread.h>`。

``` bash
gcc xxx.c -pthread
```

### 创建线程

``` c
#include <pthread.h>
int pthread_create(pthread_t *thread, const pthread_attr_t *attr, void *(*start_routine) (void*), void *arg);
//argc[0]：线程号变量的指针
//argc[1]：线程的属性，一般传入NULL表示默认

//argc[2]：函数指针，线程的执行函数
//garc[3]：传入参数，不传入为NULL 传入多个参数则使用结构体 (注意void *可以直接传入变量，使用时将其数据类型强制转化回来就行)
//如果为地址传入，则两个直接相关，变量传入则相互独立

//注意线程运行顺序随机，因此需在主线程中加入sleep()函数，释放CPU，使其去执行子线程。当主线程伴随进程结束，所创建出来的子线程也会结束。
```
### 退出线程

``` c
#include <pthread.h>
//线程自身主动退出
void pthread_exit(void *retval); //退出可以给主线程传递一个void *数据(主线程通过join函数获取)，
                                 //不传为NULL 传出的数据需要用static修饰

//其他线程让其退出
int pthread_cancel(pthread_t thread); //argc[0]:tid号 成功：返回0


//线程资源回收，等待子线程执行完毕再退出主线程
int pthread_join(pthread_t thread, void **retval);       //阻塞方式,直到成功返回才返回
int pthread_tryjoin_np(pthread_t thread, void **retval); //非阻塞,成功返回 0
//argv[0]:tid
//argv[1]:接受传入数据(类型为地址)的变量的地址(万能指针)
```
### 获取线程号

Linux采用POSIX线程。进程有唯一对应的**PID**,线程有**TID**.本质是一个`pthread_t`变量,但对于线程号而言，在其所属的进程上下文中才有意义。

``` c
#include <pthread.h>
int main()
{
	pthread_t pthread_self(void);//获取主线程的tid号
}

typedef unsigned long int pthread_t;
pthread_t tid_1 = 0;
```
### 线程名称

线程名称不能为空或者`\0`，也不能超过 15 字节限制。**设置线程名称：**

``` c
// 设置成功返回 0
int pthread_setname_np (pthread_t __target_thread, const char *__name)  // 设置线程名称
   
    
// 获取当前线程的 pthread_t 对象
const pthread_t self = pthread_self();
// 设置线程名称
int result = pthread_setname_np(self, name);
```

---

**获取线程名称：**

``` c++
extern int pthread_getname_np (pthread_t __target_thread, char *__buf, size_t __buflen)


char actual_name[16]{};

result = pthread_getname_np(self, actual_name, sizeof(actual_name));

if (result != 0) {
    return thread_setup_error("pthread_getname_np", result);
}
```

### 绑核（affinity）

``` c
#include<pthread.h>
int pthread_setaffinity_np (pthread_t __th, size_t __cpusetsize, const cpu_set_t *__cpuset)

int pthread_getaffinity_np (pthread_t __th, size_t __cpusetsize, cpu_set_t *__cpuset)
    
#include<sched.h>

// 进行绑核
cpu_set_t expected;
CPU_ZERO(&expected);

for (const int cpu : options.cpu_ids) {  // options.cpu_ids 是一个 vector 容器
    CPU_SET(cpu, &expected);
}

result = pthread_setaffinity_np(self, sizeof(expected), &expected);

// 验证绑核
cpu_set_t actual;
CPU_ZERO(&actual);

result = pthread_getaffinity_np(self, sizeof(actual), &actual);

if (result != 0) {
    return thread_setup_error("pthread_getaffinity_np", result);
}
if (!CPU_EQUAL(&expected, &actual)) {
    return thread_setup_error("thread affinity verification", 0);
}
```

### 调度策略与优先级

​					$$\boxed{ \text{选择调度策略} \rightarrow \text{检查优先级} \rightarrow \text{设置 policy/priority} \rightarrow \text{读取} \rightarrow \text{验证} }$$

#### `pthread_setschedparam()`

**pthread 并不是单独发明了一套线程优先级系统。** 在 Linux 上，pthread 线程最终对应内核可调度的 task，因此 `pthread_setschedparam()` 本质上是在给某个线程配置 Linux scheduler 使用的：$(\text{scheduling policy},\ \text{scheduling priority})$，也就是代码里的：

```c
#include<pthread.h>
int pthread_setschedparam (pthread_t __target_thread, int __policy, const struct sched_param *__param)
    
#include<sched.h>
/* Data structure to describe a process' schedulability.  */
struct sched_param
{
  int sched_priority;
};  
  

sched_param requested{};
requested.sched_priority = options.priority;

pthread_setschedparam(self, policy, &requested);
```

其中 `policy` 决定“用什么调度规则”，`requested.sched_priority` 决定“在这个规则下是什么优先级”。

#### `pthread_getschedparam()`

**获取目标线程的调度策略和优先级设置**：

``` c
#include<pthread.h>
int pthread_getschedparam (pthread_t __target_thread, int *__restrict policy, struct sched_param *__restrict param)
    
    
int actual_policy = 0;
sched_param actual{};
result = pthread_getschedparam(self, &actual_policy, &actual);

if (result != 0) {
    return thread_setup_error("pthread_getschedparam", result);
}

if (actual_policy != policy || actual.sched_priority != options.priority) {
    return thread_setup_error("thread scheduling verification", 0);
}
```



#### 调度策略

``` c++
/* Scheduling algorithms.  */
#define SCHED_OTHER		0  // 普通 Linux 调度
#define SCHED_FIFO		1  // 实时 FIFO 
#define SCHED_RR		2  // 实时 Round-Robin(带时间片)


#ifdef __USE_GNU
# define SCHED_BATCH		3  // batch workload
# define SCHED_ISO		    4
# define SCHED_IDLE		    5  // 极低优先级普通任务
# define SCHED_DEADLINE		6  // deadline-based RT scheduling

# define SCHED_RESET_ON_FORK	0x40000000
#endif
```

##### `SCHED_FIFO`：实时程序

###### `RT priority`

Linux 对 `SCHED_FIFO` / `SCHED_RR` 使用 **real-time static priority**，Linux 上范围通常是：$\boxed{1\sim99}$，而且$\boxed{\text{数值越大，优先级越高}}$，例如：

```c
priority 90    很高
priority 80
priority 70
priority 50
priority 10
priority 1     最低 RT priority
```

Linux scheduler 会优先选择最高 RT priority 的 runnable thread。`SCHED_FIFO` 和 `SCHED_RR` 的 Linux RT priority 范围为 1–99，而普通调度策略的 `sched_priority` 必须为 0。

**查询系统支持的优先级：**

``` c
if (policy == SCHED_FIFO) {
    
    const int minimum = sched_get_priority_min(SCHED_FIFO);
    const int maximum = sched_get_priority_max(SCHED_FIFO);
    
    if (minimum < 0 || maximum < 0 || options.priority < minimum ||
        options.priority > maximum) {
        return thread_setup_error("SCHED_FIFO priority is out of range", EINVAL);
    }
}
```



###### `FIFO`是对于相同优先级

`SCHED_FIFO`：$\boxed{\text{First In First Out}}$但这里最容易误解。它不是说：

> 所有 realtime thread 按照到达时间排队。

真正逻辑首先是：$\boxed{\text{优先级高的先运行}}$，只有**相同 RT priority**的多个 runnable `SCHED_FIFO` thread 之间，才涉及 FIFO queue。可以理解成 scheduler 为不同 priority 维护不同 runnable queue：

```
priority 90:
    T1 → T2

priority 80:
    T3 → T4 → T5

priority 70:
    T6
```

scheduler 首先找：

```
最高的非空 priority queue
```

因此这里：

```
priority 90:
    T1 → T2
```

先运行。Linux 的调度规则本质上就是：$\boxed{ \text{highest runnable RT priority} \rightarrow \text{head of that priority queue} }$。

###### 高优先级可以抢占低优先级

例如：

```
RT_A     SCHED_FIFO  priority 80
RT_B     SCHED_FIFO  priority 60
```

开始：

```
RT_B running
████████████████████
```

突然 RT_A 被 timer 唤醒：

```
                RT_A wake up
                     ↓
RT_B ███████████|
RT_A            ███████████
```

因为：80>60，于是：$\boxed{\text{RT\_A立即抢占 RT\_B}}$，Linux 文档明确规定：当一个更高 static priority 的实时线程变为 runnable 时，当前低优先级线程会被 preempt。

###### 没有普通意义上的 time slice

这是它非常重要的特性。假设：

```
Thread A
SCHED_FIFO
priority = 80
```

一旦它成为最高优先级 runnable thread，它可能一直运行：

```
CPU
 │
 └── AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA...
```

它不会因为：

> “你已经运行 5 ms 了，该轮到别人了”

而自动让出 CPU。

`SCHED_FIFO` thread 通常一直运行到以下情况之一：

```
1. 主动 block / sleep
2. 等待 mutex / event / I/O
3. 被更高 priority thread 抢占
4. 调用 sched_yield()
```

Linux `sched(7)` 明确说明 `SCHED_FIFO` 没有 time slicing。

这也是为什么：

```
while (true) {
}
```

如果放在一个很高优先级的thread 里面是非常危险的。

##### `SCHED_RR`：有时间片

可以把它理解成：

> **`SCHED_FIFO` + 同优先级线程之间具有时间片。**

例如：

```
A    SCHED_RR priority 70
B    SCHED_RR priority 70
C    SCHED_RR priority 70
```

可能：

```
CPU:

AAAAA
     BBBBB
          CCCCC
               AAAAA
                    ...
```

当 A 使用完自己的 quantum：

```
A
 ↓
被放到 priority 70 queue 尾部
```

于是 B 运行。Linux 文档说明，`SCHED_RR` 基本继承 `SCHED_FIFO` 的规则，只是增加了 maximum time quantum；同优先级 thread 用完 quantum 后会移动到该优先级队列尾部。

##### `SCHED_OTHER`：普通程序

普通程序默认通常使用$\boxed{SCHED\_OTHER}$，这种情况下$\boxed{sched\_priority = 0}$；Linux 手册明确规定，`SCHED_OTHER`、`SCHED_BATCH` 和 `SCHED_IDLE` 的 `sched_priority` 必须为 0。

###### `nice`值

普通线程之间的权重更多通过$\boxed{nice}$来调整。例如：

```
nice -n 10 ./program
```

nice 范围通常是：$\boxed{-20\sim19}$，**数值和 RT priority 的方向相反**：

```
nice:
-20    高
  0    默认
+19    低
```

而 RT priority：

```
RT priority:

99    高
80
50
1     低
```

**一个 runnable 的 `SCHED_FIFO` / `SCHED_RR` 实时线程，会优先于普通 `SCHED_OTHER` runnable thread。**

所以如果：

```
Thread A:
SCHED_FIFO
priority = 1

Thread B:
SCHED_OTHER
nice = -20
```

只要 A 是 runnable：$\boxed{A\text{ 仍然属于 RT scheduling class}}$，不是说：

```
nice -20 > FIFO 1
```

这两个数字没有直接可比性。

## C++线程库

**面向对象封装，类型安全，支持 RAII**，底层通常基于 pthread 实现。C++11 起引入了线程支持库，包括线程管理、互斥量、条件变量、原子操作和 future 异步模型等。

### 编译链接

编译多线程代码时，无论 C/C++，都必须用`-pthread`覆盖编译 + 链接 pthread 库，包含`-lpthread`的所有功能，还启用线程相关宏和特性；然后`#include <thread>`。

### 创建线程

C++11标准线程库中采用` std::thread`类型表示一个线程变量：

``` c++
#include <thread>
#include <iostream>

void func(int x) {
    std::cout << "Thread running, arg = " << x << std::endl;
}

int main() {
    std::thread t1(func, 42);          // 传递函数和参数
    std::thread t2([] { func(100); });  // lambda 方式

    t1.join();
    t2.join();
}
```

### 核心操作函数

| 操作               | 说明                                                         |
| :----------------- | :----------------------------------------------------------- |
| `.joinable()`      | 判断当前 `std::thread` 对象是否关联了一个活跃的执行线程，且尚未调用 `join()` 或 `detach()`。 |
| `.join()`          | 阻塞当前线程，等待调用这个函数的目标子线程执行完毕，随后回收该子线程的系统资源。（只能在 `joinable() == true` 时调用，否则会抛出 `std::system_error` 异常。`detach()`同理） |
| `.detach()`        | 将执行线程与 `std::thread` 对象分离，线程将在后台独立运行，**生命周期不再受线程对象管控**。绝对不能让分离线程访问已经销毁的局部变量 / 对象，否则会出现悬空引用、内存崩溃。 |
| `.get_id()`        | 获取线程 ID。                                                |
| `.native_handle()` | 获取底层 `pthread_t`（便于混合编程）。                       |

**注意事项**：

- 线程对象析构前必须处于不可汇合状态（`!joinable()`），否则 `std::terminate` 被调用。
- 使用 RAII 包装（如 `std::jthread`）来保证异常安全。

## 锁

### 谁提供用户态的锁

在 C++ 开发中，锁的概念确实非常容易混淆，因为我们实际上跨越了**操作系统层**、**语言标准层**和**硬件指令层**三个维度。

为了理清这层关系，我们可以把它们想象成一家公司的三个层级：Linux 库是“保安部门”（直接管理资源），C++ 标准库是“行政部门”（提供统一的跨平台接口，底层还是求助保安），而自己实现则是“员工自己制定规则”（绕过保安，追求极致效率）。

| **锁的类型 / 概念**    | **Linux/POSIX (<pthread.h>)** | **C++ 标准库 (std::)**      | **需要自己实现 (或第三方库)**    |
| ---------------------- | ----------------------------- | --------------------------- | -------------------------------- |
| **基础互斥锁 (Mutex)** | `pthread_mutex_t`             | `std::mutex`                | ❌ (通常不需要，系统自带足够好)   |
| **读写锁 (R/W Lock)**  | `pthread_rwlock_t`            | `std::shared_mutex` (C++17) | ❌ (基础休眠版不需要，系统自带)   |
| **自旋锁 (Spinlock)**  | `pthread_spinlock_t`          | ❌ **(C++标准无此现成类)**   | ✅ (使用 `std::atomic_flag` 手搓) |
| **原子读写自旋锁**     | ❌ (POSIX无此纯自旋版本)       | ❌                           | ✅                                |
| **顺序锁 (SeqLock)**   | ❌ (Linux内核有，应用层无)     | ❌                           | ✅                                |
| **条件变量**           | `pthread_cond_t`              | `std::condition_variable`   | ❌                                |

### 自旋锁

#### 与内核自旋锁的区别

**1.无法阻止被抢占：**

在用户态（比如 C++ 应用程序），线程就像是租用 CPU 的打工人。不管当前有没有拿到自旋锁，只要操作系统分配给你的时间片用完了，调度器就会无情地把你踢下 CPU，换别的线程上。

**灾难场景：** 线程 A 拿到了用户态自旋锁，正在修改数据，突然时间片到了，被操作系统挂起。此时线程 B 被调度上 CPU，也想拿这个锁。因为 A 拿着锁却不在运行，B 就会在 CPU 上疯狂执行 `while` 循环（死等），白白烧毁整个时间片的 CPU 资源。这在实时系统中是灾难性的延迟来源。

内核态自旋锁：直接**禁用抢占 (`preempt_disable`)。**

当代码运行在内核态并调用 `spin_lock()` 时，它不仅仅是去修改一个原子变量。它的底层实现会自动通知操作系统调度器：“从现在起，**不管我的时间片有没有用完，你都不准把我踢下 CPU！”**这就保证了，**只要内核线程拿到了自旋锁，它就一定能一口气把临界区的代码跑完并释放锁**。绝对不会出现“拿着锁去睡觉”或“拿着锁被强行换下班”的荒唐事。

---

**2.无法对抗硬件中断**

**用户态：对硬件一无所知。**用户态程序根本没有权限去管网卡的硬件中断。

**内核态：可以屏蔽硬件中断 (`spin_lock_irqsave`)。**在内核中，网卡接收到数据时会触发一个硬件中断。中断的优先级是极高的，它会瞬间打断当前 CPU 正在执行的任何普通代码。

**灾难场景：** 假设主线程拿到了一个自旋锁，正在处理网卡缓存。突然，网卡来了一个新数据，触发了中断。CPU 立刻暂停主线程，跳去执行“网卡中断处理函数”。但是中断处理函数也需要访问同一个网卡缓存，于是它也去请求那个自旋锁。

**结果：** 死锁！主线程拿着锁被中断打断了，中断函数在死等主线程释放锁。CPU 直接彻底卡死。

为了解决这个问题，内核自旋锁提供了特权版本 `spin_lock_irqsave`。当内核线程获取这个锁时，**它会直接向 CPU 寄存器发送指令，把当前 CPU 的硬件中断接收功能给关掉！** 这样就保证了在修改核心数据时，连网卡、定时器这种底层硬件都无法打断它。用户态根本不可能有这种权限。

---

**3.爆炸半径不同**

- **用户态自旋锁**写崩： 顶多就是你的**当前进程** CPU 占用率飙升到 100%（俗称死循环），或者你的电机控制进程卡死。你按一下 `Ctrl+C` 或者 `kill -9` 就能把进程杀掉，Linux 系统本身依然运行良好。
- **内核态自旋锁**写崩： 如果你在编写内核驱动时，自旋锁忘记释放，或者引发了上面说的中断死锁，由于它禁用了抢占甚至中断，这个 **CPU 核心**就彻底变成了僵尸。如果你锁死了所有核心，整个 Linux 系统会瞬间失去响应（鼠标不动、键盘没反应、网络断开），直接触发 **Kernel Panic（内核恐慌）**，只能拔电源硬重启。

#### pthread 库

**核心API：**自旋锁（`pthread_spinlock_t`）。**核心特性**：完全排他性锁，等待线程不睡眠，而是在循环中不断检查锁状态（"自旋"）。

``` c++
#include <pthread.h>

// 初始化自旋锁（pshared: 0=线程间共享，非0=进程间共享）
int pthread_spin_init(pthread_spinlock_t *lock, int pshared);
// 销毁自旋锁
int pthread_spin_destroy(pthread_spinlock_t *lock);


// 加锁（自旋直到锁可用）
int pthread_spin_lock(pthread_spinlock_t *lock);
// 尝试加锁（非阻塞）
int pthread_spin_trylock(pthread_spinlock_t *lock);


// 解锁
int pthread_spin_unlock(pthread_spinlock_t *lock);

```

完整示例：

``` c++
pthread_spinlock_t spinlock;

// 初始化
pthread_spin_init(&spinlock, 0);

// 加锁/解锁
pthread_spin_lock(&spinlock);
counter++;
pthread_spin_unlock(&spinlock);

// 销毁
pthread_spin_destroy(&spinlock);
```

#### CPP手动实现

C++ 标准库**没有直接提供自旋锁**，但可以使用`std::atomic_flag`（C++11 引入的**原子布尔类型**）轻松实现：

``` c++
#include <atomic>

class Spinlock {
private:
    std::atomic_flag flag = ATOMIC_FLAG_INIT;  // 初始化为清除状态

public:
    void lock() {
        // test_and_set：设置标志为true，并返回之前的值。（和atomic<>的 exchange 操作类似）
        // 如果之前是true则保持自旋
        while (flag.test_and_set(std::memory_order_acquire)) {
            // 可选：在自旋时让出CPU，降低CPU占用
            // std::this_thread::yield();
        }
    }

    void unlock() {
        // 清除标志，允许其他线程获取锁
        flag.clear(std::memory_order_release);
    }

    bool try_lock() {
        return !flag.test_and_set(std::memory_order_acquire);
    }
};
```

使用示例：

``` c++
Spinlock spinlock;
int counter = 0;

void thread_func() {
    for (int i = 0; i < LOOP_COUNT; i++) {
        std::lock_guard<Spinlock> lock(spinlock);  // 可以和标准库的lock_guard配合使用
        counter++;
    }
}
```

#### 注意事项

- **仅适用于多核 CPU 系统**：单 CPU 系统上自旋锁会导致死锁（持有锁的线程无法被抢占）

- **临界区必须极短**：通常只保护几个变量的操作（如计数器增减、链表节点插入）

- 临界区内**绝对不能调用可能导致睡眠的函数**（如`malloc`、`printf`、`copy_from_user`等）

- 高竞争场景下性能会急剧下降（大量 CPU 时间浪费在自旋上）

### 互斥锁

**核心特性**：完全排他性锁，任何时刻仅一个线程可持有，等待线程**进入睡眠状态**。

#### pthread 库

`pthread_mutex_t`：

``` c++
#include <pthread.h>

// 初始化互斥锁（attr为NULL使用默认属性）
int pthread_mutex_init(pthread_mutex_t *restrict mutex, const pthread_mutexattr_t *restrict attr);
// 销毁互斥锁
int pthread_mutex_destroy(pthread_mutex_t *mutex);

// 加锁（阻塞，直到锁可用）
int pthread_mutex_lock(pthread_mutex_t *mutex);
// 尝试加锁（非阻塞，立即返回）
int pthread_mutex_trylock(pthread_mutex_t *mutex);

// 解锁
int pthread_mutex_unlock(pthread_mutex_t *mutex);
```

#### CPP线程库

C++ 提供多种互斥锁（`mutex`）和自动锁管理。

``` c++
#include <mutex>

std::mutex mtx;
int counter = 0;

void increment() {
    std::lock_guard<std::mutex> lock(mtx);  // RAII 自动加解锁
    ++counter;
}

// 或使用更灵活的 unique_lock
void flexible_increment() {
    std::unique_lock<std::mutex> lock(mtx, std::defer_lock);
    // ... 一些不需要锁的操作
    lock.lock();
    ++counter;
    lock.unlock();  // 可提前解锁
}
```



#### 注意事项

- 加锁和解锁必须**严格成对出现**，否则会导致死锁或其他线程永久阻塞；

- 不能对未初始化或已销毁的互斥锁进行操作；

- 默认互斥锁不支持递归加锁（同一线程重复加锁会导致死锁），如需递归锁需设置`PTHREAD_MUTEX_RECURSIVE`属性

### 读写锁

核心特性：**读共享、写独占**。多个线程可同时持有读锁，写锁持有期间所有其他线程都被阻塞。**读写锁仅用于读多写少场景**：读操作频率至少是写操作的 10 倍以上时，读写锁才能体现出性能优势

#### 与原子读写锁的区别

如果把这两种锁拆开来看，它们都具备“读写分离”（允许多个读者同时访问，但写者排他）的特性。它们之间真正的、也是唯一的根本区别在于：**当锁已经被别人占用时，当前申请锁的线程接下来该干什么？**

| **特性**               | 标准读写锁                               | 原子读写锁                                   |
| ---------------------- | ---------------------------------------- | -------------------------------------------- |
| **抢锁失败时的行为**   | 线程休眠，让出 CPU                       | 线程死循环 (while)，霸占 CPU                 |
| **唤醒延迟 (Latency)** | 较高（微秒级，受 OS 调度影响）           | **极低（纳秒级，几乎无缝衔接）**             |
| **CPU 占用率**         | 锁竞争激烈时较低（都在睡觉）             | 锁竞争激烈时极高（甚至跑满 100%）            |
| **适用临界区大小**     | 长临界区（涉及 I/O、复杂计算、系统调用） | **极短临界区（仅仅是复制几个字节的内存等）** |
| **实时性保证**         | 差（存在调度不确定性）                   | **强（只要临界区极短，延迟是确定的）**       |

**1.等待机制不同：**

- **标准读写锁**（如 `std::shared_mutex` 或 `pthread_rwlock_t`）：
  - **机制：阻塞挂起（睡觉）。** 如果线程 A 发现有写者占用着锁，它会立刻向操作系统报告：“我拿不到锁，我先睡一会儿，等锁空出来了你叫醒我。”
  - **结果：** 操作系统会将线程 A 从 CPU 的运行队列中移出，放入睡眠队列。此时 CPU 会去执行其他线程的代码。
- **原子读写锁**（手搓的基于 `std::atomic` 的自旋锁）：
  - **机制：自旋死等（罚站）。** 如果线程 A 发现有写者占用，它绝不主动睡觉（在它拥有的时间片内），而是在一个 `while` 循环里不断地使用 CPU 检查锁的状态：“好了没？好了没？好了没？”
  - **结果：** 线程 A 一直霸占着 CPU 核心不放，直到锁被释放它立刻冲进去。

---

**2.底层依赖不同：**

- **标准读写锁：** 深度依赖**操作系统内核的调度机制**。在 Linux 中，它底层通常调用 `futex`（快速用户态互斥锁）。加锁解锁操作可能涉及用户态到内核态的切换。
- **原子读写锁：** 完全剥离操作系统，纯粹依赖 **CPU 硬件级别的原子指令**（如 x86 的 `LOCK CMPXCHG`，即 CAS 操作）。它在纯用户态运行，系统调度器甚至不知道这个锁的存在。

---

**3.性能代价不同：**

- **标准读写锁：**
  - **优点：** 节省 CPU 资源。拿不到锁就让出 CPU 给别人干活。
  - **致命缺点（对实时系统而言）：上下文切换带来的“毛刺”延迟。** 线程从休眠到被操作系统再次唤醒调度上 CPU，这个过程需要保存寄存器、切换内存页表等，通常会消耗 **几微秒到几十微秒**。
- **原子读写锁：**
  - **优点：零唤醒延迟。** 因为线程一直在 CPU 上盯着，锁一释放，它只需要几个纳秒（几条 CPU 指令的时间）就能立刻拿到锁进入临界区。
  - **致命缺点：** 如果临界区代码执行时间很长，等锁的线程会把当前 CPU 核心跑满 100%，白白烧电而不产出任何价值。

#### pthread 库

`pthread_rwlock_t`；核心特性：**读共享、写独占**。多个线程可同时持有读锁，写锁持有期间所有其他线程都被阻塞。

``` c++
#include <pthread.h>

// 初始化读写锁
int pthread_rwlock_init(pthread_rwlock_t *restrict rwlock, const pthread_rwlockattr_t *restrict attr);
// 销毁读写锁
int pthread_rwlock_destroy(pthread_rwlock_t *rwlock);

// 获取读锁（阻塞）
int pthread_rwlock_rdlock(pthread_rwlock_t *rwlock);
// 获取写锁（阻塞）
int pthread_rwlock_wrlock(pthread_rwlock_t *rwlock);

// 释放锁（读锁和写锁通用）
int pthread_rwlock_unlock(pthread_rwlock_t *rwlock);
```

#### CPP 库

``` c++
#include <shared_mutex>

class shared_mutex {
public:
    // 写锁操作
    void lock();        // 获取写锁（阻塞）
    bool try_lock();    // 尝试获取写锁（非阻塞）
    void unlock();      // 释放写锁

    // 读锁操作
    void lock_shared();        // 获取读锁（阻塞）
    bool try_lock_shared();    // 尝试获取读锁（非阻塞）
    void unlock_shared();      // 释放读锁
};
```

#### 注意事项

- 读锁和写锁使用**同一个`pthread_rwlock_unlock`函数**释放

- 默认实现通常是**读者优先**，可能导致**写者饥饿**（大量读者持续持有锁时，写者永远无法获取锁）

- 如需写者优先，可通过设置`pthread_rwlockattr_t`属性实现（不同系统支持程度不同）

- 仅在**读多写少**场景下性能优于互斥锁，写操作频繁时性能可能更差

### 实际工程中的选型场景

在常规的业务逻辑或网络请求中，无脑使用 C++ 标准库的 `std::mutex` + `std::lock_guard` 是最安全、最正确的选择。

但如果在开发对实时性要求极高的系统，比如需要以 1kHz 甚至 4kHz 频率运行的控制循环，情况就完全不同了。假设你的实时主线程负责接收底层网络传来的 PDO (Process Data Object) 数据，并计算各个节点的运动指令。如果在这个关键的纳秒级循环中使用 `std::mutex`，一旦发生竞争，实时线程就会被 Linux 内核挂起。这种挂起带来的上下文切换延迟（几十微秒到几毫秒不等）会导致控制周期的严重抖动 (Jitter)，进而可能引起系统的不稳定或报错。

在这种“核心控制循环与外部通信线程共享数据”的场景下，开发者通常会抛弃 Linux/C++ 自带的休眠锁，转而投入“阵营三”：

1. 使用**原子读写自旋锁**，确保读写极快完成且绝不休眠。
2. 或者更进一步，彻底放弃锁，采用**双缓冲 (Double Buffering)** 结合 `std::atomic<指针>` 的原子替换。
3. 使用基于环形缓冲的**无锁队列 (Lock-free Queue)** 进行数据传递。

 线程是**操作系统所能调度的最小单位**。通过多线程编程使得**一个进程执行多个不同的任务**。**线程享有共享资源，即进程中的全局变量每个线程都可以访问**。

## 信号量

管理**资源数量**：代表 “有 N 个资源可用”，线程拿一个少一个，还回去多一个。

**条件可以简化为具有二值性**：通过**二值信号量**来进行同步（线程的执行顺序）。

C++ 标准库提供的信号量（C++20）和 POSIX / pthread 库提供的信号量，在设计上都是**线程安全，因此设计上信号量无需锁**。

**信号量是“非所有权的”**，线程A执行了`sem_wait`，可以由线程B执行`sem_post`，这在生产者-消费者模型中非常自然：生产者释放资源，消费者获取资源，双方互不干涉。

> **工程铁律(APUE《Unix环境高级编程》第11/12章，POSIX.1-2008 标准文档)**：
>
> - 条件能简化为 `count > 0` → 用 `sem_t`进行同步（二值信号量的计数值本身就是条件，且本身具有线程安全性）

### 核心API

#### 创建/删除

``` c
#include <semaphore.h>

static sem_t g_sem;

int sem_init(sem_t *sem, int pshared, unsigned int value);  // 信号量初始化
//argv[0]:sem_t指针
//argv[1]:0为线程控制，否则为进程控制
//grav[2]:初始值，0表示阻塞(无)，1为运行(有)

int sem_destory(sem_t *sem);  // 删除信号量
```
#### P/V操作

``` c
#include <semaphore.h>

int sem_wait(sem_t *sem);     // 尝试获取，检测此信号量是否有资源可用，没有则阻塞
int sem_trywait(sem_t *sem);  // 非阻塞式申请信号量资源

int sem_post(sem_t *sem); 	  // 释放此信号量的资源
```

### 适用场景

#### 二值信号量（记忆性）

> **工程铁律(APUE《Unix环境高级编程》第11/12章，POSIX.1-2008 标准文档)**：
>
> - 条件自然表现为 `count > 0` → 用 `sem_t`进行同步（**二值信号量的计数值本身就是条件（不依赖 `if` 语句中的条件）**，且本身具有线程安全性）

**信号量特性**：信号量拥有“记忆性”。如果线程A执行了`sem_post`（V操作），此时没有线程在等待，信号量会保持值为1。当线程B随后调用`sem_wait`时，它能立即获取信号量并继续运行，不会阻塞。
**条件变量问题**：条件变量本身不维护状态，仅作为通知机制。如果线程A发送通知时线程B未在`pthread_cond_wait`上阻塞，该通知将丢失。线程B后续进入等待时将永远阻塞。必须额外定义一个共享变量（如`int count`）来记录状态，并在互斥锁的保护下严格检查该变量。

---

使用信号量（线程A等待线程B完成初始化，可以简化条件为具有二值性）：

``` c++
#include <semaphore.h>

sem_t sem;
sem_init(&sem, 0, 0); 

// 线程A (等待者)
void* thread_a(void* arg) {
    sem_wait(&sem); // 若信号量为0则阻塞，否则减1继续
    // 执行后续任务
    return NULL;
}

// 线程B (通知者)
void* thread_b(void* arg) {
    // 执行初始化...
    sem_post(&sem); // 信号量加1，唤醒A（或保持状态供A后续获取）
    return NULL;
}
```

#### 环形缓冲区的生产消费模型（管理资源）

**场景描述**：生产者与消费者共用一个大小为 N 的环形缓冲区。生产者关心的是“剩余空位数”，消费者关心的是“已有数据数”。

若使用条件变量，必须定义两个条件变量（`not_full`和`not_empty`），并配合一个互斥锁和一个或两个整型计数器。每次加锁后需手动检查计数器状态并等待，逻辑极其繁琐。而**信号量天生就是“资源计数器”**，其PV操作原语完美映射了“申请资源”与“释放资源”的语义，且在未满/未空时可以不加锁直接通过，具有更高的并发度。

``` c++
#include <semaphore.h>
#include <stdlib.h>
#define CAPACITY 8

typedef struct {
    int buffer[CAPACITY];
    int pos; // 简化位置索引
    sem_t empty_slots; // 计数器：记录剩余空位，初值为 CAPACITY
    sem_t data_items;  // 计数器：记录已有数据，初值为 0
} RingQueue;


void producer(RingQueue *rq, int item) {
    // P操作：申请一个空位资源。若empty_slots为0，自动阻塞等待
    sem_wait(&rq->empty_slots);

    rq->buffer[rq->pos++] = item;
    rq->pos %= CAPACITY;
    // V操作：释放一个数据资源，唤醒可能在等待的消费者
    sem_post(&rq->data_items);
}


int consumer(RingQueue *rq) {
    // P操作：申请一个数据资源。若无数据则阻塞
    sem_wait(&rq->data_items);
    int item = rq->buffer[rq->pos--]; // 简化索引
    rq->pos %= CAPACITY;
    // V操作：释放一个空位资源，唤醒可能在等待的生产者
    sem_post(&rq->empty_slots);
    return item;
}
```

## 条件变量

管**状态** → **线程需要等待某个复杂条件满足才能继续执行**的场景。**必须配合互斥锁一起用（条件检查 + 等待必须原子操作，防止竞态）**，自己本身不存任何 “计数”。

### 核心API

#### 创建/删除

``` c
// 动态初始化
int pthread_cond_init(pthread_cond_t *cond, const pthread_condattr_t *attr);
// 静态初始化
pthread_cond_t cond = PTHREAD_COND_INITIALIZER;


int pthread_cond_destroy(pthread_cond_t *cond);
```

#### 等待/唤醒

这个函数**原子执行 3 步**：**释放互斥锁**；线程进入**休眠**（不占 CPU）；被唤醒后 → **自动重新竞争锁。**

> 原子性：解锁 + 休眠 是原子完成的，不会出现中间状态，绝对安全。

``` c
int pthread_cond_wait(pthread_cond_t *cond, pthread_mutex_t *mutex);
```

**定时等待**：

``` c
int pthread_cond_timedwait(
    pthread_cond_t *cond,
    pthread_mutex_t *mutex,
    const struct timespec *abstime
);
```

---

**释放条件变量，唤醒一个等待线程：**

``` c
int pthread_cond_signal(pthread_cond_t *cond);
```

**释放条件变量，唤醒所有等待线程：**

``` c
int pthread_cond_broadcast(pthread_cond_t *cond);
```

### 消费者固定模板

``` c
void *worker(void *arg) {
    while (1) {
        
        pthread_mutex_lock(&mutex);
        // 内层必须循环：防虚假唤醒，确保条件满足才跳出
        while ( 条件不满足 ) {
            // 持有锁时调用，内部原子完成解锁+等待+唤醒后重加锁
            pthread_cond_wait(&cond, &mutex);
        }
		
        // 支持优雅退出
        if (shutdown_requested) {
            pthread_mutex_unlock(&mutex);
            break;
        }
        
        // 处理任务
        pthread_mutex_unlock(&mutex);
        执行任务(); 
    }
    return NULL;
}
```


### 适用场景

> **工程铁律(APUE《Unix环境高级编程》第11/12章，POSIX.1-2008 标准文档)**：
>
> - 能把复杂条件等价重构成一个条件（等待对象能自然表达成可消费的 permit ）→ 用 `sem_t`进行同步。（二值信号量的计数值本身就是条件，且本身具有线程安全性）；
>
> - 复杂条件中的不同变量可能由不同的情况设置，比如`queue_empty(&task_queue)`和`consumer_is_work`分别由不同的地方来设置；单一条件满足时无法确保其他条件也满足，产生什么时候应该 `sem_post()`的问题；如果这么干会导致所有producer必须检查整个条件，虽然有一些条件并非它负责；
>
> - `sem_wait` 无法将“任意外部共享 predicate 的检查”+“进入 semaphore wait”原子绑定；中间存在不可消除的竞态窗口（如果需要消除则要使用互斥锁，完全违背“信号量无需锁”的直觉）：
>
>   ``` c++
>   pthread_mutex_t mutex;
>   
>   void *consumer(void *arg) {
>       while (1) {
>           pthread_mutex_lock(&mutex);
>           if ((!queue_empty(&task_queue) && consumer_is_work) || shutdown_requested) {
>               // 条件满足，处理...
>               pthread_mutex_unlock(&mutex);
>           } else {
>               pthread_mutex_unlock(&mutex);  // 解锁
>               
>             /*******存在可被调度打断的时间窗口**********/
>             /**不过信号量有记忆性，其实没有太大问题***/
>   
>             sem_wait(&sem);           // 等待信号
>         }
>     }
>   }
>
> - 信号量**无法进行广播**；如果需要则需要while循环并还需要记录有多少个线程在等待这个信号量；
> - 信号量为了实现**优雅退出**需要额外在`atomic_store(&shutdown, true)`之后添加`for (int i = 0; i < 8; ++i) { sem_post(&sem); }`
> - 信号量由于有记忆性消费的可能为历史信号，而条件变量的原子性保证了**线程阻塞的瞬间，一定已经错过了之前的所有 `signal`，只会响应未来的 `signal`（因此不能存在时间窗口）**。
> - 理论上信号量可以替代条件变量，但实践中代价高昂且容易出错；条件变量之所以依然存在，是因为它在语义匹配、安全性、可维护性和性能上针对“多条件等待”场景做了专门优化。

#### 条件依赖多变量、逻辑组合

复杂条件中的不同变量可能由不同的情况设置，比如`queue_empty(&task_queue)`和`consumer_is_work`分别由不同的地方来设置；单一条件满足时无法确保其他条件也满足，产生什么时候应该 `sem_post()`的问题；如果这么干会导致所有 producer 必须检查整个条件，虽然有一些条件并非它负责；

``` c
// 线程A
pthread_mutex_lock(&mutex);
/*...*/
else(组合条件不满足) {
    
    pthread_mutex_unlock(&mutex); // 先释放锁
    
    /* 竞态窗口 */
    
    sem_wait(&sem);               // 再等待信号量
}
```

**POSIX 标准规定**：`sem_wait` 只操作内部计数器，不关联任何 mutex。使用信号量来替代则必须手动拆分“解锁→等待→加锁”，这必然留下时间窗口。而 `pthread_cond_wait` 在内核态用 `futex` 保证这三步是原子事务：`pthread_cond_wait` 与互斥锁的解锁**原子绑定**，它能保证：当我因条件不满足而睡眠时，**我先释放锁**（允许生产者进入），醒来时**我立刻重新持有锁**。

---

> 为什么必须先解锁再获取信号量？

如果不释放锁就直接等待信号量，就会立即死锁。原因很简单：

- **信号量（`sem_t`）本身与互斥锁没有任何关联。**
  调用 `sem_wait` 时，它只会对信号量的内部计数器减一，如果计数器为 0 就阻塞当前线程。**它完全不知道、也不会去释放你持有的其他锁。**
- **互斥锁是“谁加锁，谁解锁”。**
  如果你在持有 `mutex` 的情况下因为 `sem_wait` 而阻塞，那么锁就永远攥在你手里，其他线程永远不可能获取到同一个 `mutex` 来修改共享条件并执行 `sem_post` 唤醒你。

这样就形成了一个死循环：

1. 线程 A 加锁，检查条件不成立。
2. 线程 A 调用 `sem_wait` 阻塞，但锁仍然被 A 持有。
3. 生产者线程 B 想要修改条件并 `sem_post`，但它首先需要获取同一把锁。
4. B 永远拿不到锁，A 永远等不到 `post`。死锁。

#### 线程池销毁(广播)

**`post(1)` 无法实现 `broadcast`**：线程池中有多个工作线程阻塞等待任务，当线程池需要关闭（`shutdown`）时，主线程必须一次性唤醒所有等待的工作线程，让它们检测到退出标志并安全终止。

如果使用信号量，主线程无法通过一次操作唤醒所有线程；信号量是**计数器消耗模型**，`post(1)` 只释放一个令牌，不知道当前有多少线程在等。若循环执行`sem_post`，则需要精确知道等待线程的数量，且在多线程动态入队出队的过程中极易出错，若想模拟广播，必须：

```c
// 需额外维护原子等待计数器 waiting_cnt
for (int i = 0; i < waiting_cnt; i++) sem_post(&sem);
```

但这引入了新的共享状态，仍需锁保护，完全违背“信号量无需锁”的直觉。

``` c
#include <pthread.h>
#include <stdbool.h>
typedef struct {
    pthread_mutex_t lock;
    pthread_cond_t  cond;
    bool shutdown;
    // ... 任务队列等其他成员
} ThreadPool;


void* worker_thread(void* arg) {
    ThreadPool* pool = (ThreadPool*)arg;
    pthread_mutex_lock(&pool->lock);
    // 必须使用while检查共享状态，防止唤醒丢失和虚假唤醒
    while (!pool->shutdown && 任务队列为空) {
        // 条件变量允许线程在此处释放锁并阻塞，等待唤醒后重新获取锁
        pthread_cond_wait(&pool->cond, &pool->lock);
    }
    if (pool->shutdown) {
        pthread_mutex_unlock(&pool->lock);
        pthread_exit(NULL);
    }
    // ... 执行任务
    pthread_mutex_unlock(&pool->lock);
    return NULL;
}


void threadpool_shutdown(ThreadPool* pool) {
    pthread_mutex_lock(&pool->lock);
    pool->shutdown = true;
    // 广播：一次性唤醒所有阻塞在cond上的线程，这是信号量无法做到的
    pthread_cond_broadcast(&pool->cond);
    pthread_mutex_unlock(&pool->lock);
}
```

**计数器污染（State Drift）**

假设硬编码 `sem_post(&sem)` 唤醒 5 次。5 个线程醒来，但其中 3 个发现 `is_running` 又被改为 `false`，必须继续等。此时信号量计数器已变为 `0`。 下次真正 `resume` 时，你只能 `post(1)`，但实际有 3 个线程在等！**内部计数器与外部业务状态彻底脱节**，必须引入额外的状态机同步，代码复杂度指数上升。

---

使用条件变量：

``` c
#include <pthread.h>
#include <stdbool.h>

pthread_mutex_t mtx = PTHREAD_MUTEX_INITIALIZER;
pthread_cond_t  cv  = PTHREAD_COND_INITIALIZER;

int task_count = 0;
bool is_running = false; // 初始为暂停状态

// 工作线程
void* worker_cv(void* arg) {
    pthread_mutex_lock(&mtx);
    // POSIX 规范：pthread_cond_wait 会原子地 [解锁mutex + 阻塞 + 唤醒后重新加锁]
    while (task_count == 0 || !is_running) {
        pthread_cond_wait(&cv, &mtx);
    }
    task_count--; // 安全消费
    pthread_mutex_unlock(&mtx);
    
    // 处理任务...
    return NULL;
}

// 主线程恢复所有工作线程
void resume_all_cv(void) {
    pthread_mutex_lock(&mtx);
    is_running = true;
    pthread_cond_broadcast(&cv); // 唤醒所有等待者
    pthread_mutex_unlock(&mtx);
}

```

## 线程通信

### 需要解决三个问题

1. **共享状态**：在生产者-消费者之间共享一块内存。
2. **同步通知**：生产者告知消费者“结果已就绪”，消费者等待这个通知。
3. **异常/错误传递**：需要额外的标志或预定义错误值来指示任务失败。

### C 语言

#### 三剑客

C 里最典型的是：$\boxed{ pthread\_mutex + pthread\_cond + 状态变量 }$。比如定义：

```c
struct setup_state {
    pthread_mutex_t mutex;
    pthread_cond_t cond;

    int ready;			// 线程有无完成 setup ？
    int success;

    char error[256];
};
```

子线程写法：

``` c++
void* worker(void* arg)
{
    struct setup_state* state = arg;

    int success = configure_current_thread();
	
    /* 用锁来防止数据竞态以及配合条件变量 */
    pthread_mutex_lock(&state->mutex);

    state->success = success;
    state->ready = 1;
	/********************************/
    
    pthread_cond_signal(&state->cond);

    pthread_mutex_unlock(&state->mutex);

    if (success) {
        run();
    }

    return NULL;
}
```

**父线程需要等待子线程传递信息（配置成功）才继续运行下去**，因此写法为：

``` c
pthread_mutex_lock(&state.mutex);

while (!state.ready) {
    pthread_cond_wait(&state.cond, &state.mutex);
}

int success = state.success;

pthread_mutex_unlock(&state.mutex);
```

#### FreeRTOS

FreeRTOS中最简单的方式：把结果直接放入**队列**，消费者从队列中阻塞读取。

**优点**：简单，队列自带同步和缓冲。
**缺点**：只能一对一传递，且结果类型固定；难以传递异常信息（需要额外协议，如负值表示错误）。

---

使用 **事件组** 传递状态：事件组允许设置/等待多个事件位，可用于表示结果就绪或错误。

### C++语言

#### 四剑客

`std::future`、`std::promise`、`std::async` 和 `std::packaged_task` 构成了一套**异步任务与结果传递**机制。它们**将“如何启动任务”与“如何获取结果”解耦**，让我们能用更高层次的方式编写并发程序，而不必手动管理线程和锁。

- `std::future`：一个**只读**的“期待值”句柄，从异步任务中获取结果（或异常）。
- `std::promise`：一个**只写**的“承诺”端，用于手动设置结果或异常，并**关联一个 `future`**。
- `std::packaged_task`：将**任意可调用对象包装成一个异步任务**，其结果通过关联的 `future` 获取。
- `std::async`：一个便捷函数，自动创建线程（或延迟执行）来运行任务，并返回一个 `future`。

它们的关系可以理解为一条**通道**：

``` c
任务提供方 (promise / packaged_task / async)
       |
       | 设置值或异常
       v
     共享状态
       |
       | 查询或获取
       v
  future / shared_future (消费方)
```
#### `future<T>`

`std::future<T>`：代表一个**唯一**的异步结果持有者，**只能移动，不可拷贝**。

- 通过 `get()` 获取结果，**只能调用一次**，调用后 `valid()` 变为 `false`。若结果尚未就绪，**阻塞**当前线程直到结果可用；若已就绪，立即返回。
- 也可用 `wait()` **等待但不取值**，`wait_for()` 和 `wait_until()` 实现限时等待。

```c++
std::future<int> fut = std::async([]{ return 42; });

std::cout << fut.get();  // 42，调用后 fut.valid() 为 false
```

#### `shared_future<T>`

`std::shared_future<T>`：允许多个消费者共享同一个结果，**可拷贝**。

- `get()` **可多次调用**，每次返回相同的结果（或反复抛出存储的异常）。
- 通常通过 `share()` 转移所有权，或用 `std::shared_future` 构造函数从 `future` 移动创建。

``` c++
std::future<int> fut = std::async([]{ return 100; });

std::shared_future<int> shared = fut.share();
// 现在可以拷贝给多个线程读取
auto copy = shared;
std::cout << shared.get() << " " << copy.get(); // 100 100
```

#### `promise<T>`

`std::promise<T>` 是**写端**。

通过 `set_value()` 或 `set_exception()` 设置异步操作的结果，然后与之关联的 `future` 就能读到该结果。这可以在任何地方（比如创建的 `std::thread` 内部）将结果“发送”出去。

``` c++
void compute(std::promise<int> prom) {
    try {
        // 复杂计算
        int result = 40 + 2;
        prom.set_value(result);  // 设置结果
    } catch (...) {
        prom.set_exception(std::current_exception()); // 传递异常
    }
}

int main() {
    std::promise<int> prom;
    std::future<int> fut = prom.get_future();  // 关联 future 对象
    std::thread t(compute, std::move(prom));   // promise 移动给线程
    std::cout << fut.get() << std::endl;       // 阻塞直到 compute 设置结果
    
    t.join();
}
```

**关键点**：

- `get_future()` 关联`future<T>`对象只能调用一次，之后 `promise` 和 `future` 通过**共享状态**关联。
- 如果 promise 在析构前没有设置值或异常，析构时将设置 `std::future_error` 异常（`broken_promise`），导致 `future.get()` 抛出异常。
- promise 本身**不可拷贝，只能移动**。

**适用场景**：

- 需要将结果从一个线程传递给另一个，且不使用更高级的 `packaged_task` 或 `async`。
- 例如线程池中，提交任务时返回 `future`，内部用 promise 实现结果回传。

#### `async`

`std::async` 是一个模板函数，它**接受一个可调用对象和参数**，返回一个 `std::future`；通过**启动策略**控制是立即新开线程还是延迟执行：

- `std::launch::async`：在**新线程**中异步执行。
- `std::launch::deferred`：**延迟执行**，直到返回的 `future` 调用了 `get()` 或 `wait()`，任务才会在**当前线程**中同步执行。
- 默认策略（两者组合）：由实现决定，通常等价于 `async`，但不保证一定新开线程。

``` c++
#include <future>
#include <iostream>

int work(int x) {
    return x * 2;
}

int main() {
    // 在新线程中异步执行
    auto fut = std::async(std::launch::async, work, 21);
    std::cout << fut.get(); // 42

    // 延迟执行：fut.get() 时在当前线程同步调用
    auto fut2 = std::async(std::launch::deferred, work, 100);
    // 此时 work 尚未调用
    std::cout << fut2.get(); // 200，此时在当前线程执行
}
```

**特点**：

- 返回的 `future` 在析构时，如果使用了 `std::launch::async` 策略，会**阻塞等待**任务完成（相当于隐式 `join`）；若为 `deferred`，则什么都不做。这个行为可以保证异步任务在 future 销毁前完成，避免“悬空”线程。
- 使用默认策略时，析构是否阻塞取决于实现，为了可移植性，通常建议明确指定策略或确保持有 future 足够久。
- 能自动传递异常：任务抛出异常时，`get()` 会重新抛出该异常。

#### `packaged_task`

`std::packaged_task` 将任意可调用对象（函数、lambda、函数对象）包装成一个**可移动的异步任务**。

通过 `get_future()` 关联 `future`对象。可以将 `packaged_task` 传递给线程、线程池或直接调用，其执行结果会自动通过 `future` 传递。

``` c++
#include <future>
#include <thread>
#include <iostream>

int main() {
    std::packaged_task<int(int,int)> task([](int a, int b){
        return a + b;
    });

    std::future<int> fut = task.get_future();

    // 将任务移入线程执行
    std::thread t(std::move(task), 3, 4);
    std::cout << "Result: " << fut.get() << std::endl; // 7
    t.join();
}
```

**关键点**：

- `packaged_task` 只能移动，不能拷贝。
- 调用 `get_future()` 后，必须确保在某个线程中通过 `operator()` 执行该任务，否则 `future` 将永远等不到结果。
- 如果 `packaged_task` 在未执行时就被析构，关联的 `future` 会收到 `std::future_error`（`broken_promise`）。
- 你可以在 `operator()` 调用时捕获异常，它会自动调用 `promise::set_exception`。

**适用场景**：

- **线程池**：将 `packaged_task` 作为任务队列的元素，提交后返回 `future`。
- 需要将任务与执行分离，但又要方便地获取结果。
- 实现自定义的任务调度器。

### 总结对比

| 场景                          | pthread 实际做法                                        | 相当于 C++ 的                                                |
| :---------------------------- | :------------------------------------------------------ | :----------------------------------------------------------- |
| **简单两线程握手**            | 互斥锁 + 条件变量 + 一个结果变量                        | `promise` + `future`，但无需封装                             |
| **生产者-消费者队列**         | 互斥锁 + 条件变量 + 环形缓冲区                          | `std::queue` + `std::condition_variable`                     |
| **线程池/投递任务并获取结果** | 自定义任务结构体（含函数指针 + future 字段）            | `std::packaged_task` + `std::future`                         |
| **一次性异步计算**            | 创建线程，`join` 后用全局或传出参数获取结果             | `std::async`                                                 |
| **多任务并行等待任意一个**    | 用 `poll`/`select` 模拟，或每个任务设标志位，主线程轮询 | `std::future::wait_for` + `std::future::wait_any` (需自己封装) |

可以看出，只有当需要 **将任务与结果解耦、跨线程传递未来值** 时，才会用到类似于 future 的封装。日常开发中大量使用的是“互斥锁 + 条件变量”直接解决问题，但是存在以下问题：

**异常 / 错误传递**

任务可能失败，你不仅需要传递结果，还要传递“是否成功”以及错误原因。手动方案需要在共享结构体中添加错误码、错误字符串等，消费端必须检查。一旦忘记检查，错误就会被忽略。`promise/future` 的 `set_exception` 和 `get()` 重抛机制把错误处理**强制统一**了。

**结果的唯一所有权与生命周期**

简单变量 `int result` 生命周期由作用域管理，但如果结果是一个动态分配的对象（如字符串、复杂结构），谁来释放？如果消费者 `get` 后忘记释放，就会内存泄漏。`future` 通过移动语义或 `shared_future` 明确所有权，并且析构时自动清理共享状态，减轻了心智负担。

**消费者的生命周期与安全性**

如果消费者还在等待，生产者所在线程却异常退出且没有设置结果，那么消费者将永远阻塞。C++ 中，`promise` 如果析构前未设置值，会自动设置 `broken_promise` 异常，消费者 `get()` 会抛出异常，从而**不会无限阻塞**。这种“约定式”的安全保证，手动模式极难做到不漏。

**多个消费者等待同一个结果**

你需要广播给多个线程，手写就要用 `pthread_cond_broadcast`，同时每个线程在获得结果后还不能破坏共享数据（比如别释放掉字符串）。如果每个消费者要独立拥有结果，就要复制。`std::shared_future` 直接提供了“多个消费者安全共享同一结果”的语义，还能拷贝。

**超时等待和“等待任意一个实现复杂**

你想同时等待多个任务，并在**第一个完成时**立即处理。手动方案通常需要为每个任务设置一个标志，主线程在一个循环里轮询所有标志（忙等）或使用多个条件变量，代码迅速膨胀。`std::future::wait_for` 和自定义的 `wait_any` 封装（标准未直接提供）将复杂性隐藏起来了。

**无法表示任意返回类型**

当你要做一个通用的线程池，任务可以是任何返回类型的函数。手动模式下，你需要定义一个通用结构体，里面包含函数指针和 `void*` 结果指针，还要手动管理类型转换。而 `std::packaged_task` 将任意可调用对象包装成统一接口，并通过关联的 `future` 提供强类型的结果，这正是线程池的理想构件。

# 信号

**Signal-Driven I/O 的核心思想：**

> 进程告诉内核："当这个文件描述符有数据时，发 `SIGIO` 信号通知我"，然后进程去做别的事（或休眠），不用轮询检查。

信号是 Linux 内核向进程发送的**异步通知**（可以理解为 “进程级别的中断”），用于告知进程发生了某个事件（比如用户按 Ctrl+C、进程访问非法内存、其他进程主动发送信号等）。

## `singal`函数

**异步信号安全函数**：信号是 “异步” 的（可能在进程执行任意代码时触发），因此处理函数中只能调用「无全局状态、无锁、可重入」的函数（如`write`/`_exit`/`memset`），绝对不能用`printf`/`exit`/`malloc`（这些函数内部有全局缓冲区 / 锁，会导致程序崩溃）。

``` c
#include <signal.h>  // 必须包含的头文件

// 定义信号处理函数的类型（参数是信号编号，无返回值）
typedef void (*sighandler_t)(int);

// 核心函数：设置信号处理方式 
// signum:要处理的信号编号（比如 SIGINT、SIGTERM，也可以直接写数字如 2、15）
// handler:信号的处理方式，有 3 种取值：
// 1. SIG_IGN：忽略该信号（SIGKILL/SIGSTOP 除外）
// 2. SIG_DFL：恢复信号的默认行为
// 3. 自定义函数指针：信号触发时执行该函数
sighandler_t signal(int signum, sighandler_t handler);
```

使用实例：

`STDIN_FILENO` ， 以只读方式打开`/dev/pts/1`。

`STDOUT_FILENO`，以只写方式打开`/dev/pts/1`。

`STDERR_FILENO`，以只写方式打开`/dev/pts/1`。

``` c
#include <stdio.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <signal.h>
#include <sys/types.h>
#include <errno.h>  // 新增：处理错误码
#include <string.h> // 新增：memset

#define MAX_LEN 100

// 信号处理函数：仅使用异步信号安全函数（write）
void input_handler(int num) {
    char data[MAX_LEN];
    ssize_t len; 
    
    memset(data, 0, sizeof(data));
    
    // 读取标准输入，处理read的返回值
    len = read(STDIN_FILENO, data, MAX_LEN - 1); // 预留1个字节给'\0'，避免越界
    
    // 分情况处理read返回值
    if (len == -1){
        const char *err_msg = "read error!\n";
        write(STDOUT_FILENO, err_msg, strlen(err_msg));
        return;
    } else if (len == 0) {
        // 处理EOF（Ctrl+D）
        const char *eof_msg = "EOF received, exit!\n";
        write(STDOUT_FILENO, eof_msg, strlen(eof_msg));
        _exit(0); // 信号处理中退出用_exit（异步安全），而非exit
    }
    
    // 手动添加字符串结束符（确保不越界）
    data[len] = '\0';
    
    // 用write替代printf（异步信号安全）
    const char *prefix = "input: ";
    write(STDOUT_FILENO, prefix, strlen(prefix));
    write(STDOUT_FILENO, data, len);
}


int main(void) {
    int oflags;
    int ret; // 用于接收fcntl返回值
    
    // // 第一步：注册SIGIO信号的处理函数
    if (signal(SIGIO, input_handler) == SIG_ERR) {
        perror("signal set SIGIO failed");
        return 1;
    }
    
    // 设置标准输入的属主为当前进程
    ret = fcntl(STDIN_FILENO, F_SETOWN, getpid());
    if (ret == -1) {
        perror("fcntl F_SETOWN failed");
        return 1;
    }
    
    // 获取文件状态标志
    oflags = fcntl(STDIN_FILENO, F_GETFL);
    if (oflags == -1) {
        perror("fcntl F_GETFL failed");
        return 1;
    }
    // 设置FASYNC标志
    ret = fcntl(STDIN_FILENO, F_SETFL, oflags | FASYNC);
    if (ret == -1) {
        perror("fcntl F_SETFL failed");
        return 1;
    }
    
    // 替换忙等循环：用pause()休眠，等待信号（CPU占用率0%）
    while (1) {
        pause(); // 进程休眠，直到收到任意信号
    }
    
    return 0;
}
```

# 时间

两种库核心都是解决两个问题：

- **现在几点？**例如：

  ```
  2026-08-18 14:30:25
  ```

  这是现实世界时间 / wall-clock time。

- **过了多久？**例如：一次 inference 花了 1.37 ms这里根本不关心：`14:30:25`而是在测：Δt=t1− t0。这是elapsed time / duration。典型用途：

  - inference latency；
  - 控制周期；
  - timeout；
  - jitter。
  
  这时候应该优先用：`std::chrono::steady_clock`而不是 `system_clock`。

## `<time.h>`

**只有需要和 Linux/POSIX 系统接口交互时**，才直接使用 `<time.h>`。

### `time_t` / `time()`：纪元开始经过的秒数

``` c
time_t now = time(nullptr);
```

它通常可以理解成：**Unix Epoch→现在之间经过的秒数**。Unix Epoch 是：1970-01-01 00:00:00 UTC.

> 但严格说，C/C++ 标准并没有要求 `time_t` 必须就是“Unix 秒数”，只是绝大多数 Linux 系统都是这么实现的。
>

### `struct tm` / `localtime()`：把秒数拆成年月日

`time_t` 本身不适合人类阅读，所以有：

``` c
struct tm {
    int tm_sec;
    int tm_min;
    int tm_hour;

    int tm_mday;
    int tm_mon;
    int tm_year;

    int tm_wday;
    int tm_yday;

    int tm_isdst;
};
```

比如：

``` c
std::time_t now = std::time(nullptr);
std::tm* local  = std::localtime(&now);
```

不过这里有两个很经典的坑：

- `tm_year`不是直接的年份，而是：`year−1900`，所以：`local->tm_year + 1900`才是真实年份。

- 而：`tm_mon`范围是：0 ~ 11所以：`local->tm_mon + 1`才是月份。

这就是老 C API 很典型的问题：

> 数据有语义，但是类型系统没有表达这种语义。

### `clock_t` / `clock()`：进程消耗的CPU时间

`clock()` 测量的通常是：进程消耗的 CPU 时间，而不是现实经过时间。比如程序：

```c
sleep(5);
```

现实中过了：5s，但这个进程可能几乎没有使用 CPU。所以：

```
clock()
```

测出来可能远远没有 5 秒。

### `struct timespec` / `clock_gettime()`：可选时钟源（纳秒级）

常用的时钟类型 (`clk_id`)，这是该函数最灵活的地方，可以根据需求选择不同的“时钟源”：

| **时钟类型**               | **描述**                                                     |
| -------------------------- | ------------------------------------------------------------ |
| `CLOCK_REALTIME`           | **系统实时时间**（墙上时钟）。反映从 1970 年开始算经过的秒数。如果你手动修改了系统时间，它会跟着变。 |
| `CLOCK_MONOTONIC`          | **单调时钟**。从系统启动开始计时经过的秒数，不受系统时间修改的影响（对应`std::chrono::steady_clock`）。最适合用来**测量程序运行耗时**。 |
| `CLOCK_PROCESS_CPUTIME_ID` | **进程 CPU 时间**。统计当前进程在 CPU 上运行的总时间（不包括休眠时间）。 |
| `CLOCK_THREAD_CPUTIME_ID`  | **线程 CPU 时间**。仅统计当前线程消耗的 CPU 时间。           |

`clock_gettime`比传统的 `time()`（秒级）或 `gettimeofday()`（微秒级）更强大，因为它能达到 **纳秒级（Nanoseconds）** 的精度。

``` c++
// clk_id: 指定要使用的“时钟类型”（见下文）。
// *tp: 指向 timespec 结构体的指针，函数会将获取到的时间写入其中。
// 返回值: 成功返回 0，失败返回 -1。
int clock_gettime(clockid_t clk_id, struct timespec *tp);


struct timespec {
    time_t   tv_sec;        /* 秒 (seconds) */
    long     tv_nsec;       /* 纳秒 (nanoseconds: 10^-9 秒) */
};


TIMESPEC2NS(time);//一个宏: struct timespec 结构体（包含秒和纳秒）转换成一个 64 位整数（uint64_t）的纳秒值。
```

## `<chrono>`

`chrono` 的设计比 `time.h` 高一个抽象层次。它的核心只有三个概念：$$Duration + Clock + TimePoint$$，把这三个搞懂，`chrono` 基本就懂了。

### `duration`：时间段

```c++
std::chrono::seconds()
std::chrono::milliseconds()
std::chrono::microseconds()
std::chrono::nanoseconds()
    
    
// 可以使用std::chrono::duration_cast<std::chrono::xxseconds>(xx) 进行安全类型转换
auto us = std::chrono::duration_cast<std::chrono::microseconds>(ns);
```

都是`duration`，也就是**一段时间有多长**。例如：

```c++
std::chrono::milliseconds timeout{10};
```

表示：10ms.不是：某个时间点是 10 ms。而是有一段 10 ms 的长度。

---

实际上：`std::chrono::milliseconds`大致等价于：

```c++
std::chrono::duration<long long, std::milli>
```

其中：`std::milli`代表：$10^{-3}s$；

类似：`std::chrono::microseconds`就是：$10^{-6}s$；

类似：`std::chrono::nanoseconds`就是：$10^{-9}s$。

所以 chrono 把**数值和单位放进了类型系统**；这就是它比传统 C API 好很多的核心原因。

---

可以使用`.count`来获取**这个 duration 以自身单位表示的数值**：

``` c++
std::chrono::nanoseconds d{1000};  // 返回 1000，而不是0.000001 second
```

### `time_point` / `xxx_clock::now()`：时间点

如果 `duration` 是过了多久，那么：`time_point`就是时间轴上的某个点。例如：

```c++
auto start = std::chrono::steady_clock::now();
```

这里`start`的类型本质上就是：

```c++
std::chrono::time_point<std::chrono::steady_clock>
```

---

chrono 里最常用的三个 Clock：

```c++
std::chrono::system_clock			// 现实世界当前时间;可以与 time_t 互转。适合：日志时间、年月日、timestamp
std::chrono::steady_clock			// 专门适合测latency。单调时钟，时间不会倒退
std::chrono::high_resolution_clock
```

其中真正需要重点掌握前两个。

### `sleep for()` 和 `sleep until()`

chrono 还能很好地描述休眠。例如：

```c++
std::this_thread::sleep_for(std::chrono::milliseconds(10));
```

意思是：休眠大约 10 ms。这里参数就是`duration`；语义是**睡多久**。

---

而：

```c++
std::this_thread::sleep_until(next);
```

参数则是：`time_point`，语义是**睡到什么时候**。比如要做一个：1kHz循环，即：T=1ms.很多初学者会写：

```c++
while (running) {
    do_work();


    std::this_thread::sleep_for(
        std::chrono::milliseconds(1));
}
```

这其实有问题。假设：

```c++
do_work = 0.2 ms
sleep   = 1.0 ms
```

实际周期就是：1.2ms 而不是：1ms.还会不断发生 drift。

------

更合理的思路是：

```c++
using clock = std::chrono::steady_clock;


auto next = clock::now();


while (running) {
    next += std::chrono::milliseconds(1);


    do_work();


    std::this_thread::sleep_until(next);
}
```

## 时钟采样与不确定度

``` c++
timespec begin{}, realtime{}, end{};
// 即使这三行代码紧挨在一起执行，也不能保证它们在时间上紧密相邻
if (::clock_gettime(CLOCK_MONOTONIC, &begin)   != 0 ||
    ::clock_gettime(CLOCK_REALTIME, &realtime) != 0 ||
    ::clock_gettime(CLOCK_MONOTONIC, &end)     != 0) {
    return ClockSampleStatus::Error;
}
```

首先需要理解，即使这三行代码紧挨在一起执行，也不能保证它们在时间上紧密相邻。因为 Linux 操作系统可能在执行过程中暂停当前线程，调度其他线程运行。

<img src="assets/时钟采样被线程调度.png" alt="时钟采样被线程调度" style="zoom: 33%;" />

因此进行：

- 三次读钟：确定 REALTIME 读数对应的 MONOTONIC 时间所在区间。
- 中点估计：使区间内的最大可能定位误差最小。
- 窗口检查：拒绝不确定度过大的采样结果。

三次读钟的设计并不能阻止线程被抢占（Thread Preemption），但是可以测量整个采样窗口的长度，从而判断时钟配对是否足够可靠。这是一个非常值得学习的工程思想：**无法消除的不确定性，可以尝试测量它，并拒绝不确定性过大的结果。**

我们并不知道 `REALTIME` 读数对应的单调时间究竟位于哪个位置，只知道它应当位于这个区间中。在只知道实际位置位于区间内的情况下，选择中点可以使最大可能误差最小。这在数学上称为**最小最大准则（Minimax Criterion）**。但中点并不一定是实际误差最小的位置，只是它在最坏情况下具有更好的误差上界。

## **时钟异常检测与恢复**

正常情况下，两种时钟一起向前推进，偏移量不会突然发生很大变化。但是，如果系统日历时间发生跳变，偏移量就会相应变化。

<img src="assets/时钟跳变.png" alt="时钟跳变" style="zoom:33%;" />

假设 REALTIME 和 MONOTONIC 正常运行，以下数值均以 ms 为单位。

| 时钟            | 第一次采样 | 第二次采样 |
| --------------- | ---------- | ---------- |
| REALTIME        | 100000     | 100010     |
| MONOTONIC       | 8000       | 8010       |
| Offset（R − M） | 92000      | 92000      |

两种时钟都前进了 10 ms，因此偏移量保持不变。现在假设系统日历时间突然向前调整了 1000 ms。此时偏移量变化为：$ \Delta O=93000-92000=1000\text{ ms} $。程序通过比较两次偏移量，就可以发现时钟发生了异常变化。如果时钟读取完全准确，事情到这里就结束了。**但实际上，两次采样都可能存在误差**，通过两次 MONOTONIC 的中点，估计 REALTIME 对应的单调时间。**因为中点只是估计值，所以计算出来的 offset 也是估计值。**假如：

- 第一次采样恰好低估了 0.2 ms。
- 第二次采样恰好高估了 0.3 ms。
- 两次误差方向相反，导致观察到的差距扩大。

所以，比较两次测量值时，必须同时考虑两次测量的不确定度。因此引入**两次不确定度的跳变检测。**首先计算当前时钟偏移与上次偏移的差值：

``` c++
// 计算当前时钟偏移与上次偏移的差值
const auto delta_ns = (current.realtime_ns - current.monotonic_ns) - previous_offset_ns;
```

再设置容差：tolerance = 1 ms + 上一次采样的不确定度+ 本次采样的不确定度。

``` c++
const auto tolerance_ns = kClockOffsetToleranceNs +previous_uncertainty_ns + current.uncertainty_ns;

return delta_ns < -tolerance_ns || delta_ns > tolerance_ns;
```

本次相较于上次的偏移量的差值需要在容差范围内。

# 输入设备

​	输入设备指键盘，鼠标，遥控杆，触摸屏等，用户通过输入设备与linux系统进行数据交换。linux提供**统一框架**，驱动开发人员基于此框架开发出程序，应用开发人员使用统一的API来使用设备。

具体流程为：

1.**设备产生中断** 。

2.硬件的驱动程序获得数据将其转化为标准的**输入事件**（`struct input_event`）驱动程序上报完此次一系列数据后，会上报一个**全为0的同步事件**3.核心层把输入事件转发给`handler`进行处理，最常用的为**evdev_handler**,其将`input_event`保存在**内核buffer**中，APP来读取就原原本本的返回，其支持多个APP同时访问输入设备，每个APP都可以获得同一份输入事件。当APP正在等待数据时，`evdev_handler`会将其唤醒，这样APP就能读取数据。

``` c
struct input_event{//include/uapi/linux/input.h
	struct timeval time;//自系统启动开始，输入事件发生的事件
	__u16 type;//哪类事件，按键？相对位移？绝对位置？
	__u16 code;//该类事件下哪个事件，哪个按键？X方向位移？Y方向位移？
	__s32 value;//事件的值
}
struct timeval{//include/uapi/linux/time.h
	__kernel_time_t tv_sec;//秒
	__kernel_suseconds_t tv_usec;//毫秒
}
```

## 查看节点

``` bash
#查看输入设备节点
ls -l /dev/input/event*
#或
ls -l /dev/event*

#查看输入设备节点对应的硬件
cat /proc/bus/input/devices

#打印出输入事件信息
hexdump /dev/input/event0
```

## APP访问硬件

  面向对象为**APP**。

**1.查询 2.休眠-唤醒(类rtos中的任务挂起)  3.poll 4.异步通知(类rtos种的CPU)**

  ``` c
#include <sys/types.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
int fd;
//APP为查询方式，若APP中调用read函数读取驱动程序中的数据，若无数据立即返回错误
fd = int open(const char *pathname, O_NONBLOCK,int mode)
    
//不传入O_NONBLOCK,默认为休眠-唤醒模式。若APP中调用read函数读取驱动程序中的数据，若无则APP在内核中休眠    
fd = int open(const char *pathname, int flag, int mode)

//poll方式进行数据读取
struct pollfd fds[1];
int timeout_ms = 5000;
int ret;
fds[0].fd = fd;
fds[0].events = POLLIN;//POLLIN:有数据可读 POLLOUT:可以写数据
ret = poll(fds, 1, timesout_ms);
if((ret == 1) && (fds[0].revents & POLLIN))
{
    read(fd, &val, 4);
}

//异步通知
//驱动程序通知APP时，会发出"SIGIO"信号，表示有"IO事件需要处理".
//1.编写信号处理函数
static void sig_func(int sig)
{
    int val;
    read(fd, &val, 4);
}
//2.注册信号处理函数
#include <signal.h>
singal(SIGIO, sig_func);
//3.打开驱动
fd = open(argv[1], O_RDWR);
//4.把进程ID告诉驱动,确定是哪个驱动给此APP发SIGIO信号
fcntl(fd, F_SETOWN, getpid());
//5.使能驱动的FASYNC功能：APP中的FASYNC位为1，“使能异步通知”，代表可以接受SIGIO.
flags = fcntl(fd, F_GETFL);
fcntl(fd, F_SETFL, flags|FASYNC);
  ```

# GPIO

在 Linux 中，最常见的读写 GPIO 方式就是用 `GPIO sysfs interface`，是通过操作 `/sys/class/gpio` 目录下的 `export 、unexport 、gpio{N}/direction, gpio{N} /value` （用实际引脚号替代` {N}`）等文件实现，经常出现 shell 脚本里面。在 kernel 4.8 开始，加入了 libgpiod 的支持；而原有基于 sysfs 的访问方式，将被逐渐放弃。

---

> Rockchip Pin 的 ID 按照 **控制器 (bank)+ 端口 (port)+ 索引序号 (pin)** 组成。
>
> - 控制器和 GPIO 控制器数量一致
> - 端口固定 A、B、C 和 D，每个端口仅有 8 个索引号，(a=0,b=1,c=2,d=3)
> - 索引序号固定 0、1、2、3、4、5、6、7

## GPIO sysfs

> 在 Linux 的设计哲学中，**“一切皆文件”**。GPIO sysfs 就是内核提供的一种**虚拟文件系统**机制，它将底层的硬件 GPIO（通用输入输出引脚）封装成了可以通过标准的读写文件操作（如 echo 和 cat）来控制的接口。这个接口默认挂载在 /sys/class/gpio/ 目录下。
>
> **优点**：Sysfs 方式极其简单，不需要交叉编译写 C 代码，不用专门的工具，**直接写 bash 脚本就能控制硬件**，非常适合做早期的硬件验证和简单的开关控制。
>
> **缺点**：性能较差。由于每次读写都需要打开文件、关闭文件、进行用户态到内核态的上下文切换，它的翻转速度最大通常在 KHz 级别，**不能用来做高频的软件模拟通信（如模拟 SPI/I2C）**。
>
> **⚠️ 现状注意**：从 Linux 内核 4.8 开始，基于 Sysfs 的 GPIO 接口已经被官方标记为 **“废弃 (Deprecated)”**。现代 Linux 推荐使用新的**基于字符设备的子系统（GPIO Character Device, /dev/gpiochip\*）**，并推荐使用 libgpiod 库及其命令行工具（如 gpioget, gpioset, gpioinfo）来操作硬件，以解决安全性和性能问题。不过，由于 Sysfs 太过经典，目前绝大多数现存的嵌入式系统和教程仍在大量使用它。

通过操作 `/sys/class/gpio` 目录下的 `export 、unexport 、gpio{N}/direction, gpio{N} /value` （用实际引脚号替代` {N}`）等文件实现，经常出现 shell 脚本里面。

``` shell
# 申请/使能引脚 GPIO1_C4
echo 52 > /sys/class/gpio/export
```
**原理**：默认情况下，Linux 系统为了防止冲突，不会把所有的 GPIO 开放给用户空间。如果你想在应用层（比如通过 shell 脚本）控制某个引脚，你需要先向内核“申请”这个引脚的使用权。

**操作**：将引脚的**全局编号**（这里是 52）写入 `export` 文件。

**现象**：执行成功后，内核会在 `/sys/class/gpio/` 目录下自动生成一个名为 `gpio52` 的文件夹。**后续对该引脚的所有配置都在这个新文件夹里进行**。

---

```shell
# 设置引脚为输入模式
echo in > /sys/class/gpio/gpio52/direction
```
```shell
# 读取引脚的值
cat /sys/class/gpio/gpio52/value
```
```shell
# 设置引脚为输出模式
echo out > /sys/class/gpio/gpio52/direction
# 设置引脚为低电平
echo 0 > /sys/class/gpio/gpio52/value
# 设置引脚为高电平
echo 1 > /sys/class/gpio/gpio52/value
```



# 串口

## TTY体系

### TTY字符设备文件

​	是 Linux 中串口通信、终端交互的基础，“TTY”是 Linux 内核中的**字符设备文件**（它代表一个 双向字节流通道，用户空间通过标准的 `open/read/write/ioctl` 系统调用与 TTY 设备交互）；**终端依靠 TTY 子系统工作**，但 TTY 还可以连接非终端设备（比如 GPS 模块、蓝牙串口）。

​	TTY的核心是：为用户的交互式输入/输出提供一个统一的、分层的抽象模型，是应用程序与交互式设备之间的桥梁。TTY在底层整合了不同的输入途径（如 input 子系统管理的键盘、直接操作 UART 硬件的串口）和输出途径（如显卡驱动、串口），然后向上一层，将其**抽象成一个统一的双向“TTY设备文件”**，供上层的Shell和应用进程读写。**它隐藏了底层硬件（如 UART）或虚拟接口的差异，向上提供标准化的操作方式（读 / 写文件、配置参数）**。

### 终端

> **shell 进程只能和 TTY 设备进行交互。**

<img src="Linux开发/终端.png" alt="终端" style="zoom:50%;" />

**物理终端：**最原始的终端形式，指的是 实际的硬件设备 ：早期：电传打字机 (Teletype, TTY)，后来：显示器 + 键盘组合的终端设备在现代个人电脑上，物理终端就是直接的显示器和键盘 ，没有经过软件虚拟化层。

**虚拟终端：**Linux 内核提供的软件模拟的终端 ，可以在一个物理显示器上运行多个独立的命令行会话，Ctrl + Alt + F1 ~ F6 切换到虚拟终端 1-6 (纯文本模式)；Ctrl + Alt + F7 切换回图形界面 (X11/Wayland)；

**伪终端**：图形界面下`Ctrl+Alt+T`打开的是**用户态的图形应用**，它本身不是内核管理的 TTY 设备 —— 但如果没有**伪终端**，`shell`就找不到 “可交互的终端载体”，因此伪终端是内核提供的 “主 - 从成对的软件设备”：

- **主端（用户态的图形应用）**：由终端模拟器（ “一个可以输入输出的交互窗口”）控制，负责接收你在图形窗口里的输入、并显示`shell`的输出，是**应用程序**。

- **从端（伪终端）**：关联`shell`，让`shell`以为自己在和真实的 TTY 设备交互，终端模拟器（图形应用）就能通过伪终端“伪装” 成`shell`能识别的 TTY 设备 。

### Shell

`shell`进程需要通过 TTY 设备接收输入（比如键盘按键）、输出结果（比如命令执行反馈）；`shell`的交互规则（比如回车换行、控制字符解析）都是基于 TTY 子系统的约定。

而图形界面下的应用进程（`Ctrl+Alt+T`打开的 ）是**用户态的图形应用**，它本身不是内核管理的 TTY 设备 —— 如果没有伪终端，`shell`就找不到 “可交互的终端载体”，因此伪终端是内核提供的 “主 - 从成对的软件设备”：

- **主端**：由终端模拟器（ “一个可以输入输出的交互窗口”）控制，负责接收你在图形窗口里的输入、并显示`shell`的输出，是**应用程序**。
- **从端**：关联`shell`，让`shell`以为自己在和真实的 TTY 设备交互，终端模拟器（图形应用）就能通过伪终端“伪装” 成`shell`能识别的 TTY 设备 。

``` shell
a@cj:~$ tty # 显示当前用户当前正在使用的终端的名称
/dev/pts/0  # pts：Pseudo Terminal Slave（伪终端从设备）
```
**同一个文件可以被同一个进程以不同权限打开多次**，对应不同 fd：

- fd 0：以**只读**方式打开 `/dev/pts/0`：标准输入`stdin`，  从终端模拟器输入的。

- fd 1：以**只写**方式打开 `/dev/pts/0`：标准输出`stdout`，在终端模拟器显示的。

- fd 2：以**只写**方式打开 `/dev/pts/0`：标准错误`stderr`，在终端模拟器显示的。

  这就是三个 fd 的本质！不是三个文件，是同一个文件的三个不同 “句柄”，权限不同。

进程启动时，**默认继承父进程已经打开的 0、1、2 文件描述符**，包括它们指向的**文件 / 设备**。因此在终端里，由 shell 启动的进程（你敲命令跑起来的）0/1/2 指向启动它的那个伪终端从端 /dev/pts/x。

## 应用开发
### `termios.h`
#### `struct termios`

**核心作用：** 提供串口(终端)的配置功能，主要是用来设置**行规程**。

``` c
#define NCCS 32
struct termios {
    // 1. 控制标志字段
    tcflag_t c_iflag;    // 输入模式标志 (接受数据时处理方式)
    tcflag_t c_oflag;    // 输出模式标志 (发送数据时处理方式)
    tcflag_t c_cflag;    // 控制模式标志 (硬件控制: 波特率、数据位、校验、流控 )
    tcflag_t c_lflag;    // 本地模式标志 (本地模式: 回显、信号、规范/原始模式 )
    
    // 2. 线路规程和控制字符
    cc_t c_line;         // 线路规程 (Line discipline)
    cc_t c_cc[NCCS];     // 控制字符数组 (Control characters)
    
    // 3. 波特率
    speed_t c_ispeed;    // 输入速度 (Input speed)
    speed_t c_ospeed;    // 输出速度 (Output speed)
    
    // 4. 特性检测宏
    #define _HAVE_STRUCT_TERMIOS_C_ISPEED 1
    #define _HAVE_STRUCT_TERMIOS_C_OSPEED 1
};

    
// 控制字符下标（c_cc数组索引）：
VINTR, VQUIT, VERASE, VKILL, VEOF, VTIME, VMIN, VSTART, VSTOP
// 其中最重要的：
VMIN      // 最小读取字符数（byte）
VTIME     // 读取超时时间（ms）
```
#### `c_cflag`

`c_cflag`各标志位详解：

``` c
// CSIZE   - 字符大小掩码，用这个将所有数据位全部清零

//   CS5   - 5位数据位
//   CS6   - 6位数据位
//   CS7   - 7位数据位
//   CS8   - 8位数据位（最常用）

// PARENB  - 是否启用奇偶校验
// PARODD  - 奇校验（否则为偶校验）
    
// CSTOPB  - 设置两个停止位（否则为1个）
    
    
// HUPCL   - 是否最后关闭时挂断（降低 DTR）
// CLOCAL  - 是否忽略调制解调器状态线
// CREAD   - 是否启用接收器
// CRTSCTS - 是否启用硬件流控制（RTS/CTS）
```

#### `c_iflag`

``` c
// c_iflag各标志位详解：
// IXON    - 启用输出软件流控制（XON/XOFF）
// IXOFF   - 启用输入软件流控制
// IXANY   - 允许任何字符重新启动输出（而不仅仅是 XON）

// ICRNL   - 将输入中的 CR 转换为 NL（回车转换为换行）
// INLCR   - 将输入中的 NL（换行）转换为 CR（回车）
// IGNCR   - 忽略输入中的 CR（回车）
// IUCLC   - 将输入中的大写字母转换为小写（非POSIX）

// IGNBRK  - 忽略 BREAK 条件（线路中断）
// BRKINT  - BREAK 产生中断信号
// ISTRIP  - 剥离第8位（将8位数据转换为7位）
// IMAXBEL - 当输入队列满时响铃
	
// IGNPAR  - 忽略有奇偶校验错误的字符
// PARMRK  - 标记奇偶校验错误
// INPCK   - 启用输入奇偶校验检查
```

#### `c_oflag`

``` c
// c_oflag各标志位详解：
// OPOST   - 启用输出处理
// OLCUC   - 将输出中的小写字母转换为大写（非POSIX）
// ONLCR   - 将输出中的 NL 映射为 CR-NL
// OCRNL   - 将输出中的 CR 映射为 NL
// ONOCR   - 在第0列不输出 CR
    
// ONLRET  - NL 执行 CR 功能
// OFILL   - 发送填充字符用于延迟
// OFDEL   - 填充字符是 DEL（否则为 NUL）
    
// NLDLY   - NL 延迟选择
//   NL0   - 无延迟
//   NL1   - 延迟约 0.10 秒
// CRDLY   - CR 延迟选择
// TABDLY  - 水平制表符延迟选择
// BSDLY   - 退格延迟选择
// VTDLY   - 垂直制表符延迟选择
// FFDLY   - 换页延迟选择
```



#### 终端控制函数

``` c
// 控制函数："tc" = Terminal Control（终端控制）; attr" = Attributes（属性）
int tcgetattr (int __fd, struct termios *__termios_p); // 获取终端属性
int tcsetattr (int __fd, int __optional_actions, const struct termios *__termios_p);
                             // TCSANOW  立即生效（Now）
                             // TCSADRAIN // 等待所有输出完成后再生效（Drain）
                             // TCSAFLUSH // 等待输出完成，并清空输入缓冲区后再生效（Flush）
	


// 清空串口的输入/输出缓冲区，在配置新参数前清除旧数据    
int tcflush(int fd, int queue_selector); // TCIFLUSH：刷新输入队列（接收缓冲区），即丢弃尚未读取的数据。
										 // TCOFLUSH：刷新输出队列（发送缓冲区），即丢弃尚未发送的数据。
										 // TCIOFLUSH：同时刷新输入和输出队列。

int tcdrain(int fd);  // 等待所有输出完成 - 确保数据全部发送完毕


int cfsetispeed (struct termios *__termios_p, speed_t __speed);   // 设置输入波特率
int cfsetospeed (struct termios *__termios_p, speed_t __speed);   // 设置输出波特率
```

## 驱动开发


### 示例程序

``` c
static int __init imx_serial_init(void)
{
	int ret = uart_register_driver(&imx_reg);

	if (ret)
		return ret;

	ret = platform_driver_register(&serial_imx_driver);
	if (ret != 0)
		uart_unregister_driver(&imx_reg);

	return ret;
}


static struct uart_driver imx_reg = {
	.owner          = THIS_MODULE,
	.driver_name    = DRIVER_NAME,
	.dev_name       = DEV_NAME,
	.major          = SERIAL_IMX_MAJOR,
	.minor          = MINOR_START,
	.nr             = ARRAY_SIZE(imx_ports),
	.cons           = IMX_CONSOLE,
};


static struct platform_driver serial_imx_driver = {
	.probe		= serial_imx_probe,
	.remove		= serial_imx_remove,

	.id_table	= imx_uart_devtype,
	.driver		= {
		.name	= "imx-uart",
		.of_match_table = imx_uart_dt_ids,
		.pm	= &imx_serial_port_pm_ops,
	},
};
```



# IIC

在 Linux 中，I2C 被抽象为 **“适配器（Controller）- 设备（Device）- 驱动（Driver）”** 三层模型，这是所有开发的基础：

1. **I2C 适配器（I2C Controller）**：对应硬件上的 I2C 控制器（比如 SOC 的 I2C 外设），Linux 内核为其提供`i2c_adapter`结构体，负责物理层的时序生成。系统中每个适配器会被分配一个编号在`/dev`中可以进行查看：如`i2c-0`、`i2c-1`。
2. **I2C 设备（I2C Device）**：挂在 I2C 总线上的从设备（比如温湿度传感器 SHT30、EEPROM AT24C02），内核用`i2c_client`结构体描述，包含设备地址、关联的适配器等信息。
3. **I2C 驱动（I2C Driver）**：针对具体 I2C 设备的驱动程序，内核用`i2c_driver`结构体描述，核心是实现`probe`（设备匹配成功时执行）、`remove`（设备移除时执行）等函数，以及和设备的通信逻辑。

**核心逻辑**：内核启动后，先注册 I2C 适配器；然后通过设备树（DTB）或板级代码注册 I2C 设备（`i2c_client`）；最后 I2C 驱动注册时，内核会根据 “设备名 / 地址” 匹配对应的`i2c_client`，匹配成功后调用`probe`函数，驱动开始工作。

## i2c-tool

``` shell
# Ubuntu/Debian系统
sudo apt install i2c-tools

# 查看系统中所有I2C适配器
i2cdetect -l
# 输出示例：i2c-1   i2c             rk3399-i2c.1                     I2C adapter

# 检测指定适配器（如i2c-1）上的从设备地址（0x00~0x7F）
i2cdetect -y 1
# 输出示例（0x44是设备地址，UU表示已被内核驱动占用，数字表示未被占用但存在设备）：
#      0  1  2  3  4  5  6  7  8  9  a  b  c  d  e  f
# 00:                         -- -- -- -- -- -- -- --
# 10: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
# 20: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
# 30: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
# 40: -- -- -- -- 44 -- -- -- -- -- -- -- -- -- -- --
# 50: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
# 60: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
# 70: -- -- -- -- -- -- -- --

# 读取设备寄存器（比如读取0x44设备的0x00寄存器值）
i2cdump -y 1 0x44
# 写入数据到设备（比如向0x44设备的0x01寄存器写入0x02）
i2cset -y 1 0x44 0x01 0x02
# 查看通信对应的芯片
cat /sys/bus/i2c/devices/1-0022/name
cat /sys/bus/i2c/devices/1-0042/name
```

## 应用层开发

内核将`/dev/i2c-*`封装为**文件**，通过标准的`open/read/write/ioctl`系统调用即可通信，核心是用`ioctl`设置从设备地址、执行读写操作。

``` c
#ifndef __MY_IIC_H__
#define __MY_IIC_H__
#include <fcntl.h>
#include <unistd.h>

#include <sys/ioctl.h>
#include <linux/i2c-dev.h>  // 应用开发主要关注这个头文件
#include <linux/i2c.h>

#define DEVICE_ADDR 0x70
#define I2C_FD "/dev/i2c-1"

#endif

```

``` c
#include "my_iic.h"
int main(){
    int fd = open(I2C_FD, O_RDWR);
    char buf[10];

    if(fd < 0){
        perror("open");
        return -1;
    }
    // 设置从设备地址
    if(ioctl(fd, I2C_SLAVE, DEVICE_ADDR) < 0){
        perror("ioctl");
        return -1;
    }

    struct i2c_msg msg[2];
    struct i2c_rdwr_ioctl_data packet;
    msg[0].addr = DEVICE_ADDR;
    msg[0].flags = 0;  // 0 表示写操作
    msg[0].len = 1;
    msg[0].buf = buf;

     // 准备读消息
    msg[1].addr = DEVICE_ADDR;
    msg[1].flags = I2C_M_RD;  // 读标志
    msg[1].len = 2;
    msg[1].buf = buf;
    
    packet.msgs = msg;
    packet.nmsgs = 2;
    
    if (ioctl(fd, I2C_RDWR, &packet) < 0) {
        perror("I2C_RDWR failed");
    }
        
    close(fd);
    return 0;
}

```

# RT-Linux

## `mlockall()`（锁内存页）

### 为什么实时程序会怕内存？

核心作用：**把进程的内存页锁在物理内存RAM中，避免被换出到swap**。它最主要的目的**不是“让内存访问更快”**，而是：**降低不可预测的 page falut / paging 延迟**。

普通 Linux 程序看到的是**虚拟内存（virtual memory）**。例如：

```c
double joint_pos[32];
```

从进程角度看，它有一个虚拟地址：

```
0x7f123456...
```

但这个虚拟地址对应的物理内存页，并不一定始终存在于 RAM。大概可以理解成：

```
程序虚拟地址
     │
     ▼
Virtual Page
     │
     ├── RAM 中       ← 快
     │
     └── swap / 尚未装入
```

如果 CPU 访问一个当前不在 RAM 中的页面，就可能产生：$$\boxed{\text{page fault}}$$，然后内核需要处理：

```
CPU access
   ↓
page fault
   ↓
进入 kernel
   ↓
找到 / 分配 physical page
   ↓
必要时从磁盘 swap 读取
   ↓
更新 page table
   ↓
恢复程序运行
```

这个过程对普通程序没什么。但对于：

```
EtherCAT RT thread
1000 Hz
period = 1 ms
```

如果某个周期理论预算是：$T=1 ms,T=1\text{ ms}$,却突然因为 page fault 卡：$50μs, 200μs, 1ms$，实时周期就可能 miss deadline。

### 如何使用？

#### 函数定义

```c
#include <sys/mman.h>

int mlockall(int flags);
```

Linux 手册定义的是：它可以把调用进程地址空间中全部或部分页面锁入 RAM，阻止这些页面被换出到 swap；**以完整的 `memory page` 为单位**。

```c
mlockall(MCL_CURRENT | MCL_FUTURE);
```

可以理解为：

```
           process virtual memory
                    │
       ┌────────────┴─────────────┐
       ▼                          ▼
currently mapped            future mappings
     pages                       pages
       │                          │
 MCL_CURRENT                 MCL_FUTURE
       │                          │
       └────────────┬─────────────┘
                    ▼
              locked in RAM
```

#### `MCL_CURRENT`

```c
mlockall(MCL_CURRENT);
```

意思是：$\boxed{\text{锁住当前已经映射进进程地址空间的所有页面}}$，包括很多东西，Linux 手册明确说明，**`mlockall()` 可以覆盖代码段、数据段、栈、共享库、共享内存以及 mmap 文件等当前映射**。

关键词是：

> **CURRENT**

假设：

```c
mlockall(MCL_CURRENT);

std::vector<double> x;
x.resize(10000000);
```

后面这次 `resize()` 新分配出来的内存：$\boxed{不一定被锁定}$，因为它是之后产生的 mapping。

#### `MCL_FUTURE`

所以实时程序经常还加：$\boxed{MCL\_FUTURE}$，即：

```c
mlockall(MCL_CURRENT | MCL_FUTURE);
```

含义是：$\boxed{\text{当前 + 将来映射的内存都进行锁定}}$，例如以后出现：

```c
malloc();
new;
mmap();
stack growth;
```

对应的新页面也进入 memory locking 范围。Linux 文档特别列出了 heap / stack growth、`mmap()`、`malloc()` 等后续映射场景。

所以实时程序里最常见的是：

```
if (mlockall(MCL_CURRENT | MCL_FUTURE) != 0) {
    perror("mlockall");
}
```

而不是单独：

```
MCL_CURRENT
```

#### `MCL_ONFAULT`

Linux 4.4 起还有$\boxed{MCL\_ONFAULT}$，例如：

```c
mlockall(
    MCL_CURRENT |
    MCL_FUTURE  |
    MCL_ONFAULT
);
```

它和普通模式稍微不同。普通是现在就把需要的页面弄 resident 并 lock，而`MCL_ONFAULT`的思想是：

```
先标记 mapping
        ↓
页面第一次真正 fault in
        ↓
再 lock
```

因此**对于地址空间很大，但只会用其中一小部分的程序**，`ONFAULT` 可以避免一上来锁大量实际上不会访问的页面。Linux 文档也说明 `MCL_ONFAULT` 是为了高效处理大型映射、但实际只使用少量页面的场景。

#### `munlockall()`（解除锁页）

对应的解除操作：

```
munlockall();
```

意思是：$\boxed{\text{解除当前进程所有 locked pages}}$，之后这些页面重新允许被内核换出。不过进程退出时锁也会自动解除，所以很多长期运行的 RT daemon 不一定显式调用。

### 为什么会失败？

典型代码应该永远检查返回值：

```c
if (mlockall(MCL_CURRENT | MCL_FUTURE) == -1) {
    perror("mlockall");
    return -1;
}
```

成功：`0`；失败：`-1`。同时设置：`errno`。

Linux 上最常见的原因之一就是：$\boxed{\texttt{RLIMIT\_MEMLOCK}}$，**它限制普通进程最多能锁多少 RAM**。当前 Linux 对非特权进程会根据 `RLIMIT_MEMLOCK` 限制可锁内存，而具有 `CAP_IPC_LOCK` capability 的特权进程不受这一限制。

#### `ulimit`命令

可以看：

```
ulimit -l
```

也可以看：

```
ulimit -a
```

#### `CAP_IPC_LOCK`

Linux 还存在 capability：

```
CAP_IPC_LOCK
```

它允许进程进行 memory locking。

所以一些实时程序会通过：

- systemd service；
- limits.conf；
- capabilities；

给进程合适的权限，而不是简单粗暴：

```
sudo ./robot
```

例如 systemd 服务里经常能看到类似配置：

```
LimitMEMLOCK=infinity
```

其目标就是允许实时进程锁住需要的 RAM。

#### 查看进程锁了多少？

Linux 可以通过：

```shell
cat /proc/<pid>/status
```

查看`VmLck:`这一项。

例如：

```
grep VmLck /proc/12345/status
```

可能得到：

```
VmLck:    82432 kB
```

它表示该进程目前锁住了多少内存。Linux man page 也明确指出 `/proc/PID/status` 中的 `VmLck` 字段可以观察 `mlock()`、`mlockall()` 等锁定的内存量。

你也可以：

```
grep VmLck /proc/$(pidof your_program)/status
```

### 深入理解

#### 是提高实时确定性

你可以把：

```
mlockall(MCL_CURRENT | MCL_FUTURE);
```

直接记成：

> **把这个实时进程现在和以后使用的内存尽可能钉在 RAM 里，避免实时循环因为 paging 突然卡住。**

即：

$\boxed{ \texttt{mlockall} \rightarrow \text{memory residency} \rightarrow \text{减少 paging/page-fault latency} \rightarrow \text{提高实时确定性} }$

而不是：

$\boxed{ \texttt{mlockall} \rightarrow \text{程序整体运行更快} }$

后者是常见误解。

#### 注意`fork()`

Linux 文档特别警告实时进程：

> 在 `mlockall()` 之后应避免 `fork()`。

原因是 `fork()` 会为地址空间准备：$\text{Copy-on-Write}$，之后一旦写：

```
write
 ↓
COW page fault
 ↓
allocate/copy page
```

可能出现明显 latency。

Linux man page 甚至明确指出，在 `mlockall()` / `mlock()` 后，对实时进程来说不应调用 `fork()`，即使是进程中的低优先级线程调用也应避免。

所以：

```
初始化
 ↓
fork / daemonize（如果需要）
 ↓
初始化资源
 ↓
mlockall
 ↓
进入 realtime
```

通常比：

```
mlockall
 ↓
RT running
 ↓
fork()
```

合理得多。

## 绑核

$\boxed{CPU \  affinity = 限制某个线程在哪些CPU \ core上运行}$，比如一台 8 核机器逻辑 CPU 编号为：

```
CPU0 CPU1 CPU2 CPU3 CPU4 CPU5 CPU6 CPU7
```

默认情况下，一个普通 Linux 线程可能这一毫秒在 CPU2：下一次被调度时又跑到 CPU5：RT thread ──> CPU5。如果设置：`affinity = {CPU6}`，那么：

```
RT thread
    │
    └────────> CPU6 only
```

Linux scheduler 以后只能在 CPU6 上调度它。

---

> 我的 RT thread 已经是 `SCHED_FIFO + priority 80` 了，为什么还需要 affinity？

因为这是**完全不同的问题**。`SCHED_FIFO + priority` 决定：$\boxed{\text{同一个 CPU 上，谁优先运行}}$；而 CPU affinity 决定：$\boxed{\text{这个线程允许去哪些 CPU 上运行}}$。例如：

```
Thread A: RT EtherCAT, FIFO 80
Thread B: policy, FIFO 70
Thread C: logging
Thread D: ROS
Thread E: kernel worker
```

如果不绑核，可能出现：

```
           t0        t1        t2        t3

RT       CPU3      CPU5      CPU2      CPU5
Policy   CPU1      CPU3      CPU4      CPU2
Logger   CPU5      CPU1      CPU6      CPU4
```

RT thread 在 CPU 之间迁移。这种行为叫：$\boxed{\text{CPU migration}}$，对于普通软件问题不大，但对实时系统不够理想。

### CPU migration 为什么会增加 jitter？

这是 affinity 最关键的意义之一。假设 RT thread 原来跑在 CPU3：

```text
CPU3:
L1 cache
L2 cache
TLB
branch predictor state
```

RT thread 最近使用的数据，例如：

```
motor_state
pdo_buffer
controller_state
setpoint
```

可能已经大量进入 CPU3 的 cache。下一周期 Linux 把线程迁移到 CPU6：

```
CPU3                    CPU6

L1: motor_state         L1: ???
L2: controller          L2: ???
     ↓
 RT thread migrates ────────>
```

CPU6 的本地 cache 中很可能没有这些数据。于是要重新：

```
L1 miss
   ↓
L2 miss
   ↓
LLC
   ↓
memory
```

这会增加执行时间的不确定性。实时系统最怕的其实不一定是：平均执行时间稍微长，而是：$\boxed{\text{最坏执行时间 / jitter 不稳定}}$。所以希望：

```
cycle 1      RT → CPU6
cycle 2      RT → CPU6
cycle 3      RT → CPU6
...
cycle 10000  RT → CPU6
```

而不是到处漂。

### 如何使用

#### 本质是 CPU mask

Linux 内核里，CPU affinity 通常不是 cpu = 6 这种单个数字概念。而是$\boxed{CPU \ mask}$，比如：

```c++
CPU0 CPU1 CPU2 CPU3 CPU4 CPU5 CPU6 CPU7
 0    0    0    0    0    0    1    0
```

意思是：

```c++
allowed CPUs = {6}
```

也可以写：

```c++
CPU0 CPU1 CPU2 CPU3 CPU4 CPU5 CPU6 CPU7
 0    0    0    0    1    0    1    0
```

代表：

```c++
allowed CPUs = {4, 6}
```

因此 affinity 并不一定是“绑死一个核”。它真正的含义是：

> scheduler 只能从这个 allowed CPU set 中选。

具体代码（**相关操作宏的参数都是先CPU序号，再集合**）：

``` c++
#include<pthread.h>			// 哪个线程		// 多少个 cpu			// cpu 集合
int pthread_setaffinity_np (pthread_t __th, size_t __cpusetsize, const cpu_set_t *__cpuset)

#include<sched.h>

cpu_set_t expected;
CPU_ZERO(&expected);

for (const int cpu : options.cpu_ids) {  // options.cpu_ids 是一个 vector 容器
    CPU_SET(cpu, &expected);
}

result = pthread_setaffinity_np(self, sizeof(expected), &expected);

if (result != 0) {
    return thread_setup_error("pthread_getaffinity_np", result);
}
```

验证是否绑核成功：

``` c
    // 验证 CPU 绑核是否成功
    cpu_set_t actual;
    CPU_ZERO(&actual);
    result = pthread_getaffinity_np(self, sizeof(actual), &actual);
    if (result != 0) {
        return thread_setup_error("pthread_getaffinity_np", result);
    }
    if (!CPU_EQUAL(&expected, &actual)) {
        return thread_setup_error("thread affinity verification", 0);
    }
```

#### `lscpu`（查看核分布）

RK3588（瑞芯微 Rockchip RK3588）采用 8 核 ARM CPU，4 个 Cortex-A76 大核 + 4 个 Cortex-A55 小核，属于异构多核（Heterogeneous Multi-Core）架构。

| CPU 编号 | 核心类型   | 最高标称频率 | 性能定位 | 调频策略组 |
| -------- | ---------- | ------------ | -------- | ---------- |
| CPU0     | Cortex-A55 | 1.8 GHz      | 小核     | policy0    |
| CPU1     | Cortex-A55 | 1.8 GHz      | 小核     | policy0    |
| CPU2     | Cortex-A55 | 1.8 GHz      | 小核     | policy0    |
| CPU3     | Cortex-A55 | 1.8 GHz      | 小核     | policy0    |
| CPU4     | Cortex-A76 | 2.4 GHz      | 大核     | policy4    |
| CPU5     | Cortex-A76 | 2.4 GHz      | 大核     | policy4    |
| CPU6     | Cortex-A76 | 2.4 GHz      | 大核     | policy6    |
| CPU7     | Cortex-A76 | 2.4 GHz      | 大核     | policy6    |

``` shell
cat@lubancat:~/robot_deploy$ lscpu -e
CPU SOCKET CORE L1d:L1i:L2:L3 ONLINE    MAXMHZ   MINMHZ       MHZ
  0      0    0 0:0:0:0          yes 1800.0000 408.0000 1008.0000
  1      0    1 1:1:1:0          yes 1800.0000 408.0000 1008.0000
  2      0    2 2:2:2:0          yes 1800.0000 408.0000 1008.0000
  3      0    3 3:3:3:0          yes 1800.0000 408.0000 1800.0000
  4      0    0 4:4:4:0          yes 2304.0000 408.0000 1416.0000
  5      0    1 5:5:5:0          yes 2304.0000 408.0000 1416.0000
  6      0    2 6:6:6:0          yes 2304.0000 408.0000  600.0000
  7      0    3 7:7:7:0          yes 2304.0000 408.0000  600.0000
```

#### `pthread_setaffinity_np()`

对于 C++ pthread 实时线程，最常见的是：

``` c++
pthread_setaffinity_np()
```

例如：

``` c++
cpu_set_t cpuset;
CPU_ZERO(&cpuset);		// 先清空 mask
CPU_SET(6, &cpuset);	// 允许 CPU6

int ret = pthread_setaffinity_np(	// 把当前 thread 限制到 CPU6
    pthread_self(),
    sizeof(cpu_set_t),
    &cpuset
);
```

但只意味着：

> **这个 RT thread 只能跑在 CPU6。**

它**不意味着**：

> CPU6 只能运行这个 RT thread。

也就是说，可能仍然有：

```
CPU6
│
├── your RT thread
├── kworker
├── softirq
├── timer
├── other process
├── kernel thread
└── random userspace task
```

所以：$\boxed{ \text{CPU affinity} \neq \text{CPU isolation} }$，这是非常重要的概念。

### 深入理解

#### 绑核是"线程级"理解

假设：

```
robot_controller process
│
├── EtherCAT RT thread
├── Policy thread
├── Monitor thread
├── IMU thread
└── Logger thread
```

它们虽然属于同一个 process，但 Linux scheduler 真正调度的是：$\boxed{\text{task / thread}}$，所以完全可以：

```
EtherCAT RT      → CPU6
Policy           → CPU4
IMU              → CPU3
Monitor          → CPU2
Logger           → CPU1
```

而不是：

```
整个 robot_controller process → CPU6
```

这也是为什么实时程序通常在线程创建后，对每个关键线程单独配置 affinity。

#### 真正的 RT CPU 通常是“绑核 + 隔离”

真正追求低 jitter 时，一般不是只做：

```
RT thread → CPU6
```

还希望：

```
                CPU6

RT thread ─────────────→ CPU6

normal process ──X─────→ CPU6
kworker        ──X─────→ CPU6
IRQ            ──X─────→ CPU6   （视配置而定）
```

这才接近：$\boxed{\text{dedicated realtime CPU}}$，Linux 中常见手段包括：

```
isolcpus
nohz_full
rcu_nocbs
cpuset
IRQ affinity
```

这些和 thread affinity 是配套关系。可以先把它理解成三个层级：

$\boxed{Thread \ affinity→CPU \ isolation→IRQ \ | \ kernel \ housekeeping \  isolation}$

## 调度策略与优先级

告诉 Linux scheduler，当多个 runnable thread 同时竞争 CPU 时，哪一个线程应该优先运行。它最主要的目的不是“让线程计算得更快”，而是：**让时间敏感的实时线程在需要运行时，能够尽快抢到 CPU，从而降低 scheduling latency 和 jitter。**

### 调度策略

Linux 常见 scheduling policy 包括：

```text
SCHED_OTHER    0   普通 Linux 调度

SCHED_BATCH    3   batch workload

SCHED_IDLE     5   极低优先级普通任务

SCHED_FIFO     1   实时 FIFO
SCHED_RR       2   实时 Round-Robin

SCHED_DEADLINE  6  deadline-based RT scheduling
```

### 如何使用

#### 查询系统支持的优先级

``` c
int min_priority = sched_get_priority_min(SCHED_FIFO);

int max_priority = sched_get_priority_max(SCHED_FIFO);
```

#### `pthread_setschedparam()`（设置策略和优先级）

你的 C++ pthread 程序里最常见的是：

```c++
#include <pthread.h>

int pthread_setschedparam(
    pthread_t thread,					// 线程
    int policy,							// 调度策略
    const struct sched_param *param		// 优先级
);
```

`pthread_setschedparam()` 同时设置：$\boxed{ \text{scheduling policy} + \text{scheduling priority} }$。

描述优先级的数据结构为：

``` c
struct sched_param {
    int sched_priority;
};
```

#### `pthread_setschedprio()`（只设置优先级）

如果线程已经是$\boxed{SCHED\_FIFO}$，只是想修改优先级，可以：

```c++
pthread_setschedprio(thread, 80);
```

#### `chrt`（查看线程优先级）

例如查看进程：

```shell
chrt -p <pid>
```

可能得到：

```shell
pid 1234's current scheduling policy: SCHED_FIFO
pid 1234's current scheduling priority: 80
```

`chrt` 可以查看或设置 `SCHED_OTHER`、`SCHED_FIFO`、`SCHED_RR` 等调度策略。也可以直接启动：

```
sudo chrt -f 80 ./robot_controller
```

意思：

```
-f
 ↓
SCHED_FIFO

80
 ↓
priority 80
```

### 注意事项

#### 解决锁带来的优先级翻转

解决经典 priority inversion 的一个办法是：$\boxed{\text{Priority Inheritance}}$，mutex 可以配置：

```c++
PTHREAD_PRIO_INHERIT
```

例如：

```c++
pthread_mutexattr_t attr;

pthread_mutexattr_init(&attr);

pthread_mutexattr_setprotocol(
    &attr,
    PTHREAD_PRIO_INHERIT
);

pthread_mutex_init(&mutex, &attr);
```

现在：

```
L priority 40
持有 mutex
```

H开始等待这个 mutex，系统临时把 L 提升：

```
L:

40
 ↓
80 temporarily
```

于是 M priority 60 无法再抢占 L。L 可以赶快：

```
finish critical section
      ↓
unlock
      ↓
H 获取 mutex
```

然后 L 再恢复原来的：

```
priority 40
```

POSIX 定义的 `PTHREAD_PRIO_INHERIT` 正是通过让 mutex owner 临时继承等待者的更高优先级，来限制这类 priority inversion。PREEMPT_RT 内核中的 `rtmutex` 也大量利用 priority inheritance。

#### 注意中断饿死

和MCU中的中断可以永远打断FreeRTOS的调度不同，PREEMPT_RT 很重要的一项改造是：$\boxed{\text{大多数 IRQ handler 被线程化}}$​，即：

```
NIC hardware interrupt
       ↓
minimal hard IRQ
       ↓
wake IRQ thread
       ↓
IRQ thread 由 scheduler 调度
```

内核当前文档说明，**PREEMPT_RT 中默认 threaded IRQ handler 使用**：

```
SCHED_FIFO
priority = 50
```

（具体系统仍应实际检查配置。）

于是你的系统可能实际存在：

```
EtherCAT RT thread      FIFO 80

EtherCAT NIC IRQ        FIFO 50
```

这时候就出现**用户 RT priority 太高可能反过来饿死设备 IRQ**。假设：

```
EtherCAT RT  = FIFO 80
NIC IRQ      = FIFO 50
```

如果 EtherCAT RT thread：

```c
while (...) {
    busy_wait();
}
```

因为：80>50那么 IRQ thread甚至可能无法运行。于是出现：

```
RT thread 等 NIC 数据
       ↑
       │
NIC IRQ thread 想处理数据
       │
       └── 被 RT 80 抢占
```

变成：$\boxed{\text{自己把自己依赖的 producer 饿死}}$所以 realtime priority 设计绝不能只看：

> “谁最重要？”

而应该看：$\boxed{\text{dependency graph}}$即：

> 谁依赖谁先完成工作？

以EtherCAT电机控制为例，现在大致是：

```
EtherCAT / motor RT    1 kHz
Policy                 50 Hz
IMU
diagnostics
logger
```

类似这样的优先级关系通常比较合理：

```
时间敏感程度

EtherCAT RT
    │
    │ high
    ▼
Policy
    │
    ▼
IMU / auxiliary RT
    │
    ▼
monitor
    │
    ▼
logger
```

例如作为初始实验配置：

```
EtherCAT RT       FIFO 80
Policy            FIFO 70
IMU               FIFO 60 或普通
Monitor           SCHED_OTHER
Logger            SCHED_OTHER
```



# 同步与互斥(内核)

## 内联汇编

在C语言中经常使用内联汇编来实现同步与互斥。

``` c
asm volatile (
    "汇编指令模板\n\t"       // 必选：要执行的汇编指令，用字符串表示(\n:换行\t:制表符)
    : 输出操作数列表     	  // 可选：汇编执行后，结果要写入的C变量
    : 输入操作数列表         // 可选：汇编执行前，需要读取的C变量
    : 被修改的寄存器列表      // 可选：告诉编译器哪些寄存器被汇编修改了（避免冲突）
);

int main(void) {
    uint32_t a = 0x1234, b = 0x5678, result;

    // 内联汇编核心：Thumb-2 指令实现 a + b
    asm volatile (
        "MOV R0, %1\n\t"    // 1. 将变量a的值移入R0寄存器（Thumb-2指令，无后缀）
        "MOV R1, %2\n\t"    // 2. 将变量b的值移入R1寄存器
        "ADD R0, R0, R1\n\t"// 3. R0 = R0 + R1（Thumb-2加法指令）
        "MOV %0, R0\n\t"    // 4. 将R0结果写回C变量result
        : "=r"(result)      // 输出操作数：result（只写，编译器选R0-R12）
        : "r"(a), "r"(b)    // 输入操作数：a和b（编译器选R0-R12）
        : "R0", "R1"        // 被修改的寄存器：告诉编译器R0/R1被改动
    );

    // 预期结果：result = 0x1234 + 0x5678 = 0x68AC
    while(1) {
        (void)result; // 防止编译器优化，实际项目可替换为串口输出
    }
}
```

用 `%0`、`%1`、`%2` 等**占位符指代后续操作数列表中的变量**（`%0` 对应第一个操作数，`%1` 对应第二个，依此类推）；如果要直接引用 CPU 寄存器（比如 `eax`），需要写 `%%eax`（双百分号转义，避免和占位符 `%0` 冲突）。

**输出操作数**：必须以 `=` 开头（表示 “只写”，汇编结果会写入这个变量），常见约束符：

- `r`：编译器自动选择任意通用寄存器（推荐，减少手动指定寄存器的麻烦）；
- `m`：直接操作变量的内存地址；
- `a`/`b`/`c`/`d`：强制使用 `eax`/`ebx`/`ecx`/`edx` 寄存器；

**输入操作数**：不需要 `=`，约束符和输出操作数一致，作用是把 C 变量的值传递给汇编指令。

**被修改的寄存器列表**（Clobber List）

- 告诉编译器：“这段汇编修改了这些寄存器，你不要把重要数据存在这些寄存器里”，避免编译器优化导致数据错误。
- 格式：直接写寄存器名（比如 `%eax`、`%ebx`），多个寄存器用逗号分隔。

## 编译乱序与执行乱序

``` c
#define barrier() _asm_ _volatile_("": : :"memory")
```

## 互斥

变量的修改分为三步：**读取，修改，写入**。任意步奏被打断都有可能会造成全局变量的错误，导致两个不同的进程都能同时访问一个共享资源。

如果是单核 CPU，**直接关闭中断（FreeRTOS的做法）**就可以；但是如果是多核 CPU 关闭中断只能关闭当前CPU核的中断，其他核运行的程序也可能会破坏共享资源。

## 原子操作*

原子操作是**不可中断的最小操作单元**—— 要么完全执行，要么完全不执行，不存在 “部分完成” 的中间状态。其核心价值在于解决多线程 / 多进程并发访问共享资源时的**竞态条件（Race Condition）**，是底层同步机制（如锁、信号量）的实现基础。

ARMv6以下直接通过关中断，不支持SMP。

ARMv7及以上本质是`atomic-ops`的不同宏展开，通过`ldrex strex (exclusive)`指令完成。

整数原子操作：
``` c
// include/linux/types.h
typedef struct {
    int counter;
} atomic_t;

// 64位版本
typedef struct {
    long counter;
} atomic64_t;
```
常见原子操作API：
``` c
// 初始化
ATOMIC_INIT(i)          // 静态初始化
atomic_set(v, i)        // 运行时设置(只需要一条指令)

// 读取
atomic_read(v)          // 读取原子变量的值(只需要一条指令)

// 算术运算
atomic_add(i, v)        // v += i
atomic_sub(i, v)        // v -= i
    
atomic_inc(v)           // v++
atomic_dec(v)           // v--

// 返回运算结果
atomic_add_return(i, v) // v += i，返回新值
atomic_sub_return(i, v) // v -= i，返回新值

// 测试操作
atomic_inc_and_test(v)  // ++v后测试是否为0
atomic_dec_and_test(v)  // --v后测试是否为0
atomic_sub_and_test(i, v)// v-=i后测试是否为0
```
本质实现：

``` assembly
atomic_inc:
    LDREX r1, [r0]    ; 从内存中读取原子变量值到r1，标记地址独占(其他的进行标记也会成功，进行覆盖)
    ADD r1, r1, #1    ; 计数+1  ADD <目标寄存器>, <源寄存器1>, <源操作数2>
    STREX r2, r1, [r0]; 尝试给内存写入新值(查看当前的独占标记是否还在)，r2=0表示成功，1表示失败
    CMP r2, #0        ; 判断是否成功
    BNE atomic_inc    ; 失败则重试
    
    DMB               ; 内存屏障，保证多核心可见性。原子操作必须有，前面的所有内存操作都完成后才能执行后续内存操作
    				  ; Data Memory Barrier
    				  
    MOV pc, lr        ; 返回
    


static inline void atomic_add(int i, atomic_t *v)
{
    unsigned long tmp;
    int result;
    
    asm volatile(
        "1: ldrex %0, [%3]\n"      ; 加载独占
        " add %0, %0, %4\n"        ; 执行加法
        " strex %1, %0, [%3]\n"    ; 存储独占
        " teq %1, #0\n"            ; 测试是否成功
        " bne 1b"                  ; 失败则向前找最近的标签1
        : "=&r" (result), "=&r" (tmp), "+Qo" (v->counter)
        : "r" (&v->counter), "Ir" (i)
        : "cc");
}
```

---

位操作：

``` c
set_bit(nr, addr)       // 设置addr地址的第nr位
clear_bit(nr, addr)     // 清除第nr位
change_bit(nr, addr)    // 翻转第nr位
test_bit(nr, addr)      // 测试第nr位

// 测试并操作
test_and_set_bit(nr, addr)
test_and_clear_bit(nr, addr)
test_and_change_bit(nr, addr)
```

`read`只有`ldr`操作，只有一条指令。

## harmful volatile



## 内核锁

### `<linux/spinlock.h>` 

它**不是**任何我们在应用层（C/C++）能用的标准库（如 glibc 或 C++ stdlib）。

它是 **Linux 内核源码树 (Linux Kernel Source Tree)** 提供的一个头文件。

- **绝对界限：** 你**不能**在普通的 C++ 应用程序（比如你的电机控制应用层进程）中 `#include <linux/spinlock.h>`。如果你这么做，编译器会直接报错找不到文件。
- **使用场景：** 它只能在编写 **Linux 内核模块 (Kernel Modules)**、**底层设备驱动 (Device Drivers)** 或修改 Linux 内核本身源码时使用。

### 自旋锁

自旋锁是Linux内核中用于**短期保护共享数据**的同步原语，在**读取 改写共享数据之前都尝试进行自旋锁的获取动作**，如果没有成功的获取到自旋锁，则一直在原地打转尝试获取。

---

#### 使用示例

``` c
#include<linux/spinlock.h>

// 多个CPU同时访问共享计数器
static spinlock_t counter_lock = SPIN_LOCK_UNLOCKED; // 或者使用 spin_lock_init(counter_lock)进行初始化
static int global_counter = 0;

void increment_counter(void)
{
    spin_lock(&counter_lock);      // CPU1在这里自旋等待（如果CPU0持有锁）
    global_counter++;              // 临界区
    spin_unlock(&counter_lock);    // CPU1现在可以获取锁
}
```
在中断上下文保护数据。关键点：**中断处理程序不能睡眠，所以必须使用自旋锁而不是互斥锁**。

**只要临界资源会被中断上下文中访问（无论是否涉及进程上下文），就必须使用关中断的自旋锁（`spin_lock_irq`/`irqsave`）；仅进程上下文访问时，用普通自旋锁即可**。

``` c
#include<linux/spinlock.h>

// 驱动中的硬件寄存器访问
static spinlock_t hw_reg_lock;
spin_lock_init(hw_reg_lock)；
    
static void *hardware_reg_base;

// 进程上下文访问硬件
void write_to_hardware(int value)
{
    unsigned long flags;
    
    // 保存中断状态并获取锁
    spin_lock_irqsave(&hw_reg_lock, flags);
    writel(value, hardware_reg_base + REG_OFFSET);
    spin_unlock_irqrestore(&hw_reg_lock, flags);
}

// 中断处理程序也访问同一硬件
irqreturn_t hardware_interrupt(int irq, void *dev_id)
{
    spin_lock(&hw_reg_lock);        // 中断上下文，不能睡眠
    // 读取硬件状态
    spin_unlock(&hw_reg_lock);
    return IRQ_HANDLED;
}
```
---
- 当锁被占用时，申请锁的线程不会像互斥锁那样休眠，而是**循环（自旋）检查锁的状态**，直到获取锁；
- 单核环境下，**自旋锁会退化为 “关闭内核抢占”**（避免自旋导致死锁）；如果递归使用一个自旋锁也会引发死锁问题，即拥有一个自旋锁的CPU再次尝试获取这个自旋锁则会导致这个CPU死锁。
- 适用场景：临界区执行时间**极短**（微秒级）、无休眠操作的场景（如中断上下文、多核共享数据保护）。

---

对于“自旋锁”，它的本意是：如果还没获得锁，我就原地打转等待。等待谁释放锁？

① 其他CPU。

② 其他进程/线程。

#### 结构体定义

``` c
// Linux 5.x+ 版本
typedef struct spinlock {
    union {
        struct raw_spinlock rlock;  // 真正的锁核心，和架构相关
	#ifdef CONFIG_DEBUG_LOCK_ALLOC
	# define LOCK_PADSIZE (offsetof(struct raw_spinlock, dep_map))
        struct {
            u8 __padding[LOCK_PADSIZE];
            struct lockdep_map dep_map;  // 调试用
        };
	#endif
    };
} spinlock_t;

// 原始自旋锁结构
typedef struct raw_spinlock {
    arch_spinlock_t raw_lock;  // 依据不同架构有不同的实现方式
    
	#ifdef CONFIG_DEBUG_SPINLOCK
    unsigned int magic, owner_cpu;
    void *owner;
	#endif
    
	#ifdef CONFIG_DEBUG_LOCK_ALLOC
    struct lockdep_map dep_map;
	#endif
} raw_spinlock_t;

typedef struct {
#ifdef __AARCH64EB__
    u16 next;
    u16 owner;
#else
    u16 owner;
    u16 next;
#endif
} __aligned(4) arch_spinlock_t;
```

#### 创建方式

有两种初始化方式，对应嵌入式开发中不同场景：

**静态初始化**（推荐全局锁）：

使用内核宏 `DEFINE_SPINLOCK`，源码定义如下：

``` c
// include/linux/spinlock.h
#define DEFINE_SPINLOCK(name) \
    spinlock_t name = __SPIN_LOCK_UNLOCKED(name)

// 底层依赖的宏（解锁状态初始化）
#define __SPIN_LOCK_UNLOCKED(name) \
    { .rlock = __RAW_SPIN_LOCK_UNLOCKED, }

#define __RAW_SPIN_LOCK_UNLOCKED \
    { .slock = 0 }  // 初始值0，表示锁未被持有

// 使用示例：
// 静态初始化一个自旋锁（嵌入式驱动中常见）
DEFINE_SPINLOCK(dev_spinlock);
```

---

**动态初始化**（推荐局部/动态创建的锁）：

使用 `spin_lock_init` 函数，源码实现如下：

``` c
// kernel/spinlock.c
void spin_lock_init(spinlock_t *lock) {
    raw_spin_lock_init(&lock->rlock);
}

void raw_spin_lock_init(raw_spinlock_t *lock) {
    lock->slock = 0;  // 核心：初始化为未锁定
#ifdef CONFIG_DEBUG_SPINLOCK
    lock->magic = SPINLOCK_MAGIC;
    lock->owner = NULL;
    lock->owner_cpu = -1;
#endif
}

// 动态初始化自旋锁（嵌入式驱动中动态分配锁时用）
spinlock_t *lock = kmalloc(sizeof(spinlock_t), GFP_KERNEL);
if (lock) {
    spin_lock_init(lock);
}
```

#### 获取与释放

​	**在单 CPU 系统中**：

​	对于单CPU系统，没有“其他CPU”；如果内核不支持`preempt`，当前在内核态执行的线程也不可能被其他线程抢占，也就“没有其他进程/线程”。所以，对于不支持preempt的单CPU系统，spin_lock是空函数，不需要做其他事情。

​	如果单CPU系统的内核支持`preempt`，即当前线程正在执行内核态函数时，它是有可能被别的线程抢占的。这时`spin_lock`的实现就是调用`preempt_disable()`：你想抢我，我干脆禁止你运行，**不对锁的值进行任何修改**。

​	在UP系统中`spin_lock()`就退化为`preempt_disable()`，如果用的内核不支持`preempt`，那么`spin_lock()`什么事都不用做。

<img src="Linux开发/自旋锁的调用.png" alt="自旋锁的调用" style="zoom:80%;" />

对于`spin_lock_irq()`，在UP系统中就退化为`local_irq_disable()`和`preempt_disable()`，如下图所示：

<img src="Linux开发/单核自旋锁的irq.png" alt="单核自旋锁的irq" style="zoom:80%;" />

对于`spin_lock_bh()`，在UP系统中就退化为禁止软件中断和`preempt_disable()`：

<img src="Linux开发/单核自旋锁bh实现.png" alt="单核自旋锁bh实现" style="zoom:80%;" />

对于`spin_lock_irqsave`，它跟`spin_lock_irq`类似，只不过它是先保存中断状态再禁止中断：

<img src="Linux开发/自旋锁的irqsave实现.png" alt="自旋锁的irqsave实现" style="zoom:80%;" />

---

**在多 CPU 系统中**：

`spin_lock`函数调用关系如下，核心是`arch_spin_lock`：

![arch_spin_lock](Linux开发/arch_spin_lock.png)

具体实现为**票据锁算法**：

![票据锁算法](Linux开发/票据锁算法.png)

### 读写自旋锁

​	自旋锁不关心临界区究竟在干什么操作，而读写自旋锁允许读的并发进行，而让写方面只能有一个进程/线程。

​	读操作需要锁不是为了 “防止修改”，而是为了**保证读取到的是 “完整、一致、未被篡改” 的数据** —— 即使不修改资源，其他执行流（进程 / 中断）的写操作也可能在读取的过程中修改资源，导致读到 “半更新” 的脏数据。调用`read_lock_irqsave(&rw_lock, flags)`之后**所有写的操作都会进行自旋**，当然如果正在写则读操作的进程/线程也会进行自旋。

### 顺序自旋锁

### 内核信号量

`semaphore`函数在内核文件`include\linux\semaphore.h`中声明。

#### 定义

![内核信号量定义](Linux开发/内核信号量定义.png)

#### 获取与释放

初始化`semaphore`之后，就可以使用`down`函数或其他衍生版本来获取信号：

![2a20b53b-e6c8-4cdd-a0e4-597866704095](C:/Users/CJ/AppData/Local/Temp/2a20b53b-e6c8-4cdd-a0e4-597866704095.png)

---

如果有其他进程在等待信号量，则`count`值无需调整，直接取出第 1 个等待信号量的进程，把信号量给它把它唤醒。

如果没有其他进程在等待信号量，则调整`count`。

整个过程需要使用`spinlock`来保护，代码如下：

![内核信号量up实现](Linux开发/内核信号量up实现.png)



### 内核互斥量 

`mutex`函数在内核文件`include\linux\mutex.h`中声明。

#### 定义

`mutex`的定义及操作函数都在Linux内核文件`include\linux\mutex.h`中定义：

![内核互斥量](Linux开发/内核互斥量.png)

### 自旋锁与互斥量

​	从严格意义上来讲互斥量与自旋锁属于不同层次的互斥手段，**互斥量的实现依赖于自旋锁**。互斥量本身的实现上为了保证互斥体结构存取的原子性需要自旋锁来互斥，所以自旋锁属于更底层的手段。

​	**互斥体是进程级**，用于多个进程之间对资源的互斥，如果竞争失败会发生进程上下文切换，当前进程进入睡眠状态CPU将允许其他进程，而进程上下文切换的开销很大，因此只有当进程占用资源时间较长时用互斥体才是较好的选择，当所要保护的临界区访问时间比较短时，用自旋锁是非常方便的，自旋锁的开销是等待获取自旋锁，由临界区执行时间决定。

---

​	互斥量所保护的临界区**可以包含**可能引起阻塞的代码，而自旋锁则绝对要避免用来保护包含这样代码的临界区。比如：

``` c
kmalloc(1024, GFP_KERNEL);   // 可能因内存不足而睡眠！

mutex_lock(&other_mutex);    // 试图获取另一个锁，可能阻塞！

copy_from_user(...);         // 访问用户空间，可能缺页中断/睡眠！
    
// 或者
schedule();                  // 主动让出CPU，绝对禁止！
```

​	阻塞意味着要进行进程切换，如果进程被切换出去后，另一个进程企图获取本自旋锁，死锁就会发生。**（自旋锁 + 阻塞 = 死锁）**

---

​	互斥量存在于进程上下文，因此如果**被保护的临界资源需要在中断或软中断情况下使用，则只能选择自旋锁**；如果一定要使用互斥量则只能使用`mutex_trylock()`方式进行，不能获取就立即返回以避免阻塞。

**根本原因**：当CPU执行中断处理程序时，它**借用**了被中断进程的堆栈。如果中断处理程序睡眠：

1. 调度器会尝试切换进程
2. 但中断处理程序不属于任何进程，没有独立的task_struct
3. 导致调度混乱、系统崩溃或死锁

# 如何编写一个驱动

## 设备号

### 作用及定义

字符设备通过主设备号来区别不同的物理设备类型，而次设备号标识同一设备类型下的不同具体设备。

**数据类型**：内核用`dev_t`（32 位整数）表示设备号，其中：

- 高 12 位：**主设备号**（`MAJOR`）：标识 “设备类型”（比如 UART、LED、LCD 各对应一个主设备号）；
- 低 20 位：**次设备号**（`MINOR`）：标识 “同类型下的具体设备”（比如 UART1、UART2 共用主设备号，用次设备号区分）。

``` c
#define MAJOR(dev) ((unsigned int)((dev) >> MINORBITS))  // 取主设备号
#define MINOR(dev) ((unsigned int)((dev) & MINORMASK))   // 取次设备号
#define MKDEV(ma, mi) (((ma) << MINORBITS) | (mi))       // 组合主/次设备号（MINORBITS=20）
```

**内核管理设备号的结构体：**

``` c
/* 内核用于管理字符设备号的核心结构体：每个设备号范围对应一个该结构体实例 */
struct char_device_struct {
    struct char_device_struct *next;  // 哈希表链表节点（解决哈希冲突）
    unsigned int major;               // 主设备号
    unsigned int baseminor;           // 次设备号起始值
    int minorct;                      // 申请的次设备号数量
    char name[64];                    // 设备名（关键：对应/proc/devices）
    struct cdev *cdev;                // 关联的字符设备结构体（可选）
};


/* 全局哈希表：存储所有已注册的字符设备号信息，哈希键是主设备号 */
static struct char_device_struct *chrdevs[CHRDEV_MAJOR_HASH_SIZE];
#define CHRDEV_MAJOR_HASH_SIZE       255  // 哈希表大小
static DEFINE_MUTEX(chrdevs_lock);       // 保护哈希表的互斥锁
```

### 申请方式

使用下面两种申请方式只是在内核中进行**占坑**的操作。

---

**静态申请设备号：**已知主设备号的情况下，设备号存储在`from`中，函数仅验证其合法性，无需返回。

``` c
int register_chrdev_region(dev_t from, unsigned count, const char *name)  
    					   //from:主设备号		        //name:驱动名（会显示在/proc/devices中，比如 "uart_drv"）
    											
{
 	struct char_device_struct *cd;
    dev_t to = from + count;  // 设备号范围的结束值（不含）
    dev_t n, next;

    /* 遍历设备号范围，按主设备号分段注册（处理跨主设备号的情况） */
    for (n = from; n < to; n = next) {
        // 计算下一个主设备号的起始（如当前是240:5，next是241:0）
        next = MKDEV(MAJOR(n) + 1, 0);
        if (next > to)
            next = to;
        
        // 核心：注册单个主设备号下的设备号范围
        cd = __register_chrdev_region(MAJOR(n), MINOR(n), next - n, name);
        if (IS_ERR(cd))  // 注册失败则回滚
            goto fail;
    }
    return 0;

fail:
    // 回滚：释放已注册的设备号
    to = n;
    for (n = from; n < to; n = next) {
        next = MKDEV(MAJOR(n) + 1, 0);
        kfree(__unregister_chrdev_region(MAJOR(n), MINOR(n), next - n));
    }
    return PTR_ERR(cd);  // 返回错误码
}


/* 内部核心函数：注册单个主设备号下的设备号范围 */
static struct char_device_struct *__register_chrdev_region(
    unsigned int major,    // 主设备号
    unsigned int baseminor,// 次设备号起始值
    int minorct,           // 次设备号数量
    const char *name       // 设备名
) {
    struct char_device_struct *cd, **cp;
    int ret = 0;
    int i;

    // 分配字符设备结构体内存（失败则返回内存不足错误）
    cd = kzalloc(sizeof(struct char_device_struct), GFP_KERNEL);
    if (!cd)
        return ERR_PTR(-ENOMEM);

    mutex_lock(&chrdevs_lock);  // 加锁保护哈希表

    /* 动态分配主设备号的逻辑（仅当major=0时触发，对应alloc_chrdev_region） */
    if (major == 0) {
        // 从哈希表末尾往前找未被占用的主设备号
        for (i = ARRAY_SIZE(chrdevs) - 1; i > 0; i--) {
            if (chrdevs[i] == NULL)
                break;
        }
        if (i == 0) {  // 所有主设备号都被占用
            ret = -EBUSY;
            goto out;
        }
        major = i;  // 分配到的主设备号
        ret = major;
    }

    // 填充字符设备结构体（核心：存储设备号和名称）
    cd->major = major;
    cd->baseminor = baseminor;
    cd->minorct = minorct;
    strscpy(cd->name, name, sizeof(cd->name));  // 拷贝设备名

    // 计算主设备号在哈希表中的索引
    i = major_to_index(major);

    /* 检查设备号范围是否冲突 */
    for (cp = &chrdevs[i]; *cp; cp = &(*cp)->next) {
        // 冲突条件：同主设备号，且次设备号范围重叠
        if ((*cp)->major > major ||
            ((*cp)->major == major &&
             ((*cp)->baseminor >= baseminor + minorct ||
              (*cp)->baseminor + (*cp)->minorct <= baseminor))) {
            continue;  // 无冲突，继续遍历
        }
        ret = -EBUSY;  // 有冲突，返回忙错误
        goto out;
    }

    // 无冲突：将结构体挂载到哈希表链表末尾
    cd->next = *cp;
    *cp = cd;

    mutex_unlock(&chrdevs_lock);
    return cd;

out:
    mutex_unlock(&chrdevs_lock);
    kfree(cd);  // 释放内存
    return ERR_PTR(ret);
}
```

**动态申请设备号（本质是申请主设备号，然后依据设备数量申请一个区间）：**会把申请到的设备号回写到`dev`中。

``` c
int alloc_chrdev_region(dev_t *dev, unsigned baseminor, unsigned count, const char *name)
{									// 起始的次设备号
    struct char_device_struct *cd;
    dev_t dev_tmp;
    // 1. 内核从“未被占用的主设备号池”中找一个可用的主设备号
    cd = __alloc_chrdev_region(baseminor, count, name);
    if (IS_ERR(cd))
        return PTR_ERR(cd);
    // 2. 组合主设备号+起始次设备号，写入dev指针（返回给驱动）
    dev_tmp = MKDEV(cd->major, cd->baseminor);
    *dev = dev_tmp;
    // 3. 标记设备号为已使用
    return 0;
}
```
---

上面只是在预留设备号区间，方便`cdev_add`的时候使用这些申请到的设备号：

``` c
static void globalmem_setup_cdev(struct globalmem_dev *dev, int index)  // index为第几个设备实例
{
    int err, devno = MKDEV(globalmem_major, index);  // 合成的设备号已经被申请了(预留操作)
    cdev_init(&dev->cdev, &globalmem_fops);
    dev->cdev.owner = THIS_MODULE;
    err = cdev_add(&dev->cdev, devno, 1);
    if (err)
    {
        printk(KERN_ERR "Error %d adding globalmem %d", err, index);
    }
}
```
## `cdev`

`struct cdev`（Character Device）是字符设备驱动的核心数据结构，定义在 `<linux/cdev.h>` 中，用于**将设备号与文件操作函数绑定**，**一个具体的设备对应一个`cdev`**。

`cdev` 是**"软件层面的设备实例"**，告诉内核："当用户访问这个设备号时，调用我提供的 `read/write/open` 等函数"。

`cdev` 完全是**内核态私有结构体**，用户层无法直接感知：

- 不会出现在 `/proc/sys/dev` 任何目录；
- 即便 `cdev` 注册成功，用户层也看不到任何设备文件，只能通过内核日志或 `cat /proc/devices` 间接知道设备号已被占用。

定义如下：

``` c
struct cdev {
	struct kobject kobj;
	struct module *owner;
	const struct file_operations *ops;	// cdev_init时创建联系
	struct list_head list;			
    
	dev_t dev;							// 完整设备号，cdev_add的时候写入，用于匹配
	unsigned int count;
} __randomize_layout;
```

使用下列宏可以从`dev_t`中**获取到主设备号和次设备号**以及通过主设备号和从设备号生成`dev_t`：

``` c
MAJOR(dev_t dev)
MINOR(dev_t dev)
    
MKDEV(int major, int minor)
```

**操作`cdev`结构体的函数**：

``` c
// 初始化函数主要是建立结构体与file_operations的联系：
void cdev_init(struct cdev *cdev, const struct file_operations *fops)
{
    memset(cdev, 0, sizeof *cdev);            // 清零整个结构体
    INIT_LIST_HEAD(&cdev->list);              // 初始化链表头
    kobject_init(&cdev->kobj, &ktype_cdev_default);  // 初始化kobject
    cdev->ops = fops;                         // 关联文件操作函数集
}

// 动态申请一个cdev内存(在内核堆中申请)
struct cdev *cdev_alloc(void)
{
    struct cdev *p = kzalloc(sizeof(struct cdev), GFP_KERNEL);
    if (p) {
        INIT_LIST_HEAD(&p->list);      // 初始化链表
        kobject_init(&p->kobj, &ktype_cdev_dynamic);  // 注意：这里是dynamic类型
    }
    return p;
}

// 注册的时候写入设备号，count为要注册的设备数量
int cdev_add(struct cdev *p, dev_t dev, unsigned count)
{
    int error;
    
    // 1. 设置设备号和设备数量
    p->dev = dev;
    p->count = count;
    
    // 2. 将cdev添加到内核的字符设备哈希表中：结果：内核现在有一个"数据库"：设备号 230:0 → cdev 指针 0x12345678
    error = kobj_map(cdev_map, dev, count, NULL,
                     exact_match, exact_lock, p);
    if (error)
        return error;
    
    // 3. 将cdev的kobject添加到内核的kobject层次结构中
    kobject_get(p->kobj.parent);
    
    return 0;
}
```

## 设备节点

`sysfs` 是 Linux 内核的虚拟文件系统（挂载在`/sys`），本质是 “内核对象（kobject）” 的可视化展示：

- 内核中的`struct class`/`struct device`等结构体，都会对应 `sysfs` 中的一个目录；
- udev/mdev（用户空间守护进程）会监听 `sysfs` 的事件（如设备添加 / 删除），并根据 `sysfs` 中的设备信息，自动在`/dev`目录下创建 / 删除设备文件。

---

`struct device` 是 Linux 内核对**所有设备（字符 / 块 / 网络）** 的通用抽象，设计目的是：

- 向用户层暴露设备的存在（生成 `/dev` 设备文件）；
- 通过 sysfs（`/sys`）展示设备的元数据（设备号、属性、所属类）；
- 作为 udev/mdev 创建设备文件的 “数据源”。

``` c
struct device {
    struct kobject kobj;                  // 核心：sysfs 内核对象（决定 /sys 节点名称、/dev 文件名）
    const char *init_name;                // 设备初始化名称（device_create 传入的 name）
    struct device *parent;                // 父设备（如总线、控制器，无则为 NULL）
    struct device_private *p;             // 内核私有数据（用户无需关注）
    struct kobj_type *ktype;              // kobject 类型（关联 sysfs 属性操作）
    struct class *class;                  // 所属设备类（来自 class_create）
    dev_t devt;                           // 绑定的设备号（与 cdev.dev 完全一致）
    void *driver_data;                    // 驱动私有数据（可存放设备专属信息）
    // 省略其他总线、驱动关联字段...
};
```

---

如何创建一个设备节点：

````c
#define class_create(owner, name) \
    __class_create(owner, name, &__class_create_deprecated)

struct class *__class_create(struct module *owner, const char *name,  // 这个名称绑定具体设备实例，用户层与设备交互的标志
                             struct lock_class_key *key);



//这会在 devtmpfs 中创建文件(inode)，并设置 inode->i_rdev = dev_num，此时 i_cdev 仍为 NULL。
struct device *device_create(struct class *class, struct device *parent,
                             dev_t devt, void *drvdata, const char *fmt, ...);
//参数说明：
// class：指向class_create创建的设备类；
// parent：父设备（一般为NULL，表示虚拟设备）；

// devt：设备对应的设备号(需要已经申请过)！！！

// drvdata：设备私有数据；
// fmt：设备名:显示在/device/设备名。
```
````

## `file`与`inode`与`cdev`

当用户执行 `open("/dev/globalmem")` 时，**真正的连接在此发生**。

```c
// fs/char_dev.c
static int chrdev_open(struct inode *inode, struct file *filp)
{
    struct cdev *p;
    
    // 1. 从 inode 取出设备号
    dev_t dev = inode->i_rdev;
    // 2. 在哈希表中查找对应的 cdev
    p = kobj_lookup(cdev_map, dev, &idx);  // 用 设备号 当钥匙查表
    
    // 3. 找到了！建立联系
    inode->i_cdev = p;  // ★★★ 就是这里！★★★
    
    // 4. 现在调用你的 open
    return p->ops->open(inode, filp);
}
```

**`struct file *filp`是`fd`的代言人，为了用户态的简单用`int fd`来代表当前进程对文件的打开，但是这次打开所蕴含的信息由`struct file`来记录**。

| 参数    | 来源                                   | 含义                                                         |
| ------- | -------------------------------------- | ------------------------------------------------------------ |
| `inode` | VFS 层从路径 `/dev/globalmem` 解析得到 | 设备文件的元数据，包含设备号 `i_rdev` 和字符设备指针 `i_cdev` |
| `filp`  | 内核为这次 `open()` 系统调用刚分配的   | 代表**这次打开**的上下文，后续 `read/write/ioctl` 都会用到它 |

通过`open`函数传入的字符串找到对应文件的`inode`，因此`open`函数形式为：

``` c
static int globalfifo_open(struct inode *inode, struct file *filp)
{
    // 每个设备实例有专属的cdev,对应不同的inode，但是可以使用同一个驱动程序
    struct globalfifo_dev *dev = container_of(inode->i_cdev, struct globalfifo_dev, cdev);
    filp->private_data = dev;
    return 0;
}
```



## 系统调用

### ioctl调用号

本质：32 位编码的 “操作指令”：Linux 内核通过**统一的宏**将 **“操作方向、设备类型、命令编号、参数数据结构大小”4 个关键信息**编码成一个 32 位整数（调用号），目的是：

- 区分不同设备子系统（如 V4L2、I2C、USB）；
- 区分同一子系统下的不同操作；
- 检查参数合法性（防止缓冲区溢出）。

``` c
// 分解调用号的4个字段（以32位为例）
#define _IOC_DIRSHIFT  30  // 方向位偏移（占2位）
#define _IOC_TYPESHIFT 8   // 类型位偏移（占8位）"幻数"
#define _IOC_NRSHIFT   0   // 编号位偏移（占8位）
#define _IOC_SIZESHIFT 16  // 参数结构体大小位偏移（占14位）

// 方向定义：数据传输方向（内核<->用户态）
#define _IOC_NONE    0U // 无数据传输
#define _IOC_READ    2U // 从内核读（用户态读）
#define _IOC_WRITE   1U // 向内核写（用户态写）
#define _IOC_READWRITE (_IOC_READ | _IOC_WRITE) // 双向

// 构造调用号的核心宏
#define _IOC(dir,type,nr,size) \
    (((dir)  << _IOC_DIRSHIFT) | \
     ((type) << _IOC_TYPESHIFT) | \
     ((nr)   << _IOC_NRSHIFT) | \
     ((size) << _IOC_SIZESHIFT))

// 简化宏：封装不同方向的调用号构造
#define _IOR(type,nr,size)  _IOC(_IOC_READ,     (type), (nr), (_IOC_TYPECHECK(size)))
#define _IOW(type,nr,size)  _IOC(_IOC_WRITE,    (type), (nr), (_IOC_TYPECHECK(size)))
#define _IOWR(type,nr,size) _IOC(_IOC_READWRITE,(type), (nr), (_IOC_TYPECHECK(size)))

// 提取命令序号（0-255）
#define _IOC_NRMASK     ((1 << _IOC_NRBITS)-1)  // 0xFF
#define _IOC_NR(nr)     (((nr) >> _IOC_NRSHIFT) & _IOC_NRMASK)
```

具体例子：

``` c
// linux/include/uapi/linux/videodev2.h
#define VIDIOC_QUERYCAP      _IOR( 'V',  0, struct v4l2_capability)
#define VIDIOC_ENUM_FMT      _IOWR('V',  2, struct v4l2_fmtdesc)

//幻数(Magic Number)：'V' (0x56)，标识V4L2子系统
//序号(Number)：命令的唯一编号
//数据大小(Size)：参数结构体的大小
```

### ioctl调用流程

#### 匹配调用号与函数

`IOCTL_INFO_STD`：APP发出的 ioctl 直接调用底层的`video_device->ioctl_ops->xxxx(....)`

`IOCTL_INFO_FNC`：APP发出的 ioctl ，交给`drivers\media\v4l2-core\v4l2-ioctl.c`，它先进行一些特殊处理后再调用底层的`video_device->ioctl_ops->xxxx(....)`

``` c
struct v4l2_ioctl_info {
	unsigned int ioctl;
	u32 flags;
	const char * const name;
	union {
		u32 offset;  // 偏移形式
		int (*func)(const struct v4l2_ioctl_ops *ops,  // 函数指针形式
				struct file *file, void *fh, void *p);
	} u;
	void (*debug)(const void *arg, bool write_only);
};

// 提取命令序号（0-255）
#define _IOC_NRMASK     ((1 << _IOC_NRBITS)-1)  // 0xFF
#define _IOC_NR(nr)     (((nr) >> _IOC_NRSHIFT) & _IOC_NRMASK)

// 标准ioctl：直接调用驱动提供的 v4l2_ioctl_ops 成员
#define IOCTL_INFO_STD(_ioctl, _vidioc, _debug, _flags)     \
    [_IOC_NR(_ioctl)] = { // 获取这个cmd的命令序号，下面就相当于在填写结构体数组某个序号位的结构体内容   \
        .ioctl = _ioctl,                                    \
        .flags = _flags | INFO_FL_STD,                      \
        .name = #_ioctl,                                    \
        .u.offset = offsetof(struct v4l2_ioctl_ops, _vidioc),  // offsetof 的作用：计算成员在结构体中的字节偏移
        .debug = _debug,                                    \
    }

/*************************************************/
static const struct v4l2_ioctl_ops my_ioctl_ops = {
    .vidioc_querycap = my_querycap,
    .vidioc_enum_fmt_vid_cap = my_enum_fmt,
    .vidioc_g_fmt_vid_cap = my_g_fmt,
    .vidioc_s_fmt_vid_cap = my_s_fmt,
    .vidioc_reqbufs = my_reqbufs,
    .vidioc_qbuf = my_qbuf,
    .vidioc_streamon = my_streamon,
    // ... 其他需要的回调
};
/************************************************/


// 函数ioctl：先由V4L2核心层处理，再调用驱动回调
#define IOCTL_INFO_FNC(_ioctl, _func, _debug, _flags)       \
    [_IOC_NR(_ioctl)] = { // 获取这个cmd的命令序号，下面就相当于在填写结构体数组某个序号位的结构体内容   \
        .ioctl = _ioctl,                                    \
        .flags = _flags | INFO_FL_FUNC,                     \
        .name = #_ioctl,                                    \
        .u.func = _func,                                    // 记录核心层函数指针
        .debug = _debug,                                    \
    }

// 示例：在编译时即填充好数组
static struct v4l2_ioctl_info v4l2_ioctls[] = {
	IOCTL_INFO_FNC(VIDIOC_QUERYCAP, v4l_querycap, v4l_print_querycap, 0),
	IOCTL_INFO_FNC(VIDIOC_ENUM_FMT, v4l_enum_fmt, v4l_print_fmtdesc, INFO_FL_CLEAR(v4l2_fmtdesc, type)),
	IOCTL_INFO_FNC(VIDIOC_G_FMT, v4l_g_fmt, v4l_print_format, 0),
	IOCTL_INFO_FNC(VIDIOC_S_FMT, v4l_s_fmt, v4l_print_format, INFO_FL_PRIO),
	IOCTL_INFO_FNC(VIDIOC_REQBUFS, v4l_reqbufs, v4l_print_requestbuffers, INFO_FL_PRIO | INFO_FL_QUEUE),
	IOCTL_INFO_FNC(VIDIOC_QUERYBUF, v4l_querybuf, v4l_print_buffer, INFO_FL_QUEUE | INFO_FL_CLEAR(v4l2_buffer, length)),
	IOCTL_INFO_STD(VIDIOC_G_FBUF, vidioc_g_fbuf, v4l_print_framebuffer, 0),
	IOCTL_INFO_STD(VIDIOC_S_FBUF, vidioc_s_fbuf, v4l_print_framebuffer, INFO_FL_PRIO),
	IOCTL_INFO_FNC(VIDIOC_OVERLAY, v4l_overlay, v4l_print_u32, INFO_FL_PRIO),
	IOCTL_INFO_FNC(VIDIOC_QBUF, v4l_qbuf, v4l_print_buffer, INFO_FL_QUEUE),
    /*...*/
```

#### 具体流程

以 V4L2 框架为例：APP调用 `ioctl()` 系统调用，进入内核 `v4l2_ioctl()`（通过 `v4l2_fops` 中的 `unlocked_ioctl` 指针）：

``` c
// drivers/media/v4l2-core/v4l2-dev.c
static const struct file_operations v4l2_fops = {
    .owner = THIS_MODULE,
    .unlocked_ioctl = v4l2_ioctl,  // 入口点
    // ...
};

static long v4l2_ioctl(struct file *filp, unsigned int cmd, unsigned long arg)
{
    struct video_device *vdev = video_devdata(filp);  // 获取video_device
    
    if (vdev->fops->unlocked_ioctl) {
        if (video_is_registered(vdev))
            ret = vdev->fops->unlocked_ioctl(filp, cmd, arg);  // 调用驱动的unlocked_ioctl
    }
    return ret;
}
```

驱动层通常将 `unlocked_ioctl`函数指针设置为指向内核提供的标准函数 `video_ioctl2`：

`video_usercopy()` 负责：

- 检查用户空间参数合法性。
- 将参数从用户空间拷贝到内核空间。
- 调用 `__video_do_ioctl` 执行实际处。

``` c
long video_ioctl2(struct file *file, unsigned int cmd, unsigned long arg)
{
    return video_usercopy(file, cmd, arg, __video_do_ioctl);
}
```

`__video_do_ioctl`是整个ioctl流程的**核心分发函数**：

``` c
static long __video_do_ioctl(struct file *file, unsigned int cmd, void *arg)
{
    struct video_device *vfd = video_devdata(file);
    const struct v4l2_ioctl_ops *ops = vfd->ioctl_ops;  // 驱动层实现的ioctl_ops
    void *fh = file->private_data;
    
    const struct v4l2_ioctl_info *info;
    // 根据cmd获取info
    if (v4l2_is_known_ioctl(cmd)) {
        info = &v4l2_ioctls[_IOC_NR(cmd)];
    }
    
    write_only = _IOC_DIR(cmd) == _IOC_WRITE;
    
    // 关键分支1：INFO_FL_STD - 直接调用驱动层ioctl_ops的对应函数
    if (info->flags & INFO_FL_STD) {
        typedef int (*vidioc_op)(struct file *file, void *fh, void *p);  // 定义一个vidioc_op函数指针
        const void *p = vfd->ioctl_ops;  // 共有的ioctl的实现函数都在ioctl_ops结构体中通过指针函数指向
        const vidioc_op *vidioc = p + info->u.offset;  // 通过偏移量定位函数指针
        
        ret = (*vidioc)(file, fh, arg);  // 直接调用，不经过核心层预处理
        
    // 关键分支2：INFO_FL_FUNC - 先调用V4L2核心层函数
    } else if (info->flags & INFO_FL_FUNC) {
        ret = info->u.func(ops, file, fh, arg);  // 传入ops，核心层再调用驱动层
        
    // 关键分支3：未知ioctl，调用驱动的vidioc_default
    } else if (!ops->vidioc_default) {
        ret = -ENOTTY;
    } else {
        ret = ops->vidioc_default(file, fh,
            vfh ? v4l2_prio_check(vfd->prio, vfh->prio) >= 0 : 0,
            cmd, arg);
    }
}
```

## 设备-总线-驱动模型

Linux 驱动设计的第一原则是**分离**和**分层**：

- **分离**：设备的**硬件信息**（寄存器地址、中断号）和**驱动逻辑**（初始化、读写操作）完全分离。比如：修改寄存器地址只需改设备描述，不用改驱动代码。
- **分层**：把通用逻辑（如总线管理、设备枚举）抽离到内核层，驱动开发者只需实现设备特有的逻辑（如硬件初始化）

**让设备端的信息从驱动中剥离出来，让驱动以某种标准的方法拿到这些设备的信息**。因此引入设备-总线-驱动模型：驱动只管驱动，设备只管设备，总线负责匹配设备和驱动，而驱动则以标准途径拿到板级信息，这样驱动就放之四海而皆准了。

在系统每注册一个设备的时候会寻找与之匹配的驱动，相反在系统每注册一个驱动的时候会寻找与之匹配的设备，而匹配由总线完成。

### `platform device`

`platform_device` 是 Linux 内核**设备模型**中针对 “平台设备” 的抽象结构体。“平台设备” 特指集成在 SOC / 主板上的片上外设（比如 SOC 内置的 I2C 控制器、SPI 控制器、LED 控制器、按键控制器等）。

`platform_device` 本质是对硬件设备的**信息抽象**，相当于给硬件设备做了一张 “信息卡”，核心作用是：

- 保存硬件的关键资源（比如寄存器物理地址、中断号、GPIO 号、DMA 通道等）；
- 提供设备名称（用于和 `platform_driver` 驱动匹配）；
- 依托 Linux 的 “platform 虚拟总线”，实现 “设备与驱动分离”（即硬件信息和驱动逻辑解耦）。

``` c
#include <linux/platform_device.h>
struct platform_device {
    const char  *name;      // 核心：设备类型名（匹配驱动的关键之一）
    int     id;             // 设备编号（同一类设备多个实例时用，如uart0/uart1，-1表示唯一）
    bool    id_auto;        // 自动分配id标识
    
    struct device   dev;    // 所有设备的基类（必须有，继承通用设备属性）
    
    u32     num_resources;  // 设备拥有的硬件资源数量（比如1个内存资源+1个中断资源=2）
    struct resource *resource; // 硬件资源数组（指向上面的struct resource）

    const struct platform_device_id *id_entry; // 传统id匹配表（无设备树时用）
    char *driver_override;  // 强制指定匹配的驱动名

    /* 设备树相关（现代Linux主流） */
    const struct of_device_id *of_match_ptr;
    struct fwnode_handle *fwnode;

    /* 私有数据 */
    struct pdev_archdata archdata;
};
```

绝大多数 “平台字符设备驱动” 中，`platform_device` 提供硬件资源，`cdev` 提供访问接口，流程如下：

1. `platform_device` 定义硬件资源（比如 LED 的寄存器地址、GPIO 号）；

2. `platform_driver`在其 `probe`函数（设备和驱动匹配成功后执行）中：

   - 从 `platform_device` 中获取硬件资源（比如通过 `platform_get_resource()` 获取寄存器地址）；
   - 初始化硬件（比如配置寄存器、申请中断）；
   - 初始化 `cdev` 结构体，绑定 `file_operations`（比如 LED 的亮 / 灭操作）；
   - 调用 `cdev_add()` 注册字符设备，创建 `/dev` 节点；

3. 用户空间通过 `/dev` 节点调用 `read`/`write` 等接口，最终通过 `cdev` 关联的函数操作硬件。

#### 注册/注销函数

Linux 3.x 之后倾向于依据设备树中的内容自动展开`platform_device`。

当注册进系统后，`sys/devices/platform`目录中会出现对应的子目录。

``` c
int  platform_add_devices(struct platform_device **devs, int num);
int  platform_device_register(struct platform_device *pdev);
void platform_device_unregister(struct platform_device *pdev);


// 第一层封装：专门针对platform驱动
#define module_platform_driver(__platform_driver) \
    module_driver(__platform_driver, platform_driver_register, \
                  platform_driver_unregister)

// 第二层封装：通用的驱动注册/注销模板（支持各类总线驱动）
#define module_driver(__driver, __register, __unregister, ...) \
static int __init __driver##_init(void) \
{ \
    return __register(&(__driver) , ##__VA_ARGS__); \
} \
module_init(__driver##_init); \
static void __exit __driver##_exit(void) \
{ \
    __unregister(&(__driver) , ##__VA_ARGS__); \
} \
module_exit(__driver##_exit);

// 1. 自动生成初始化函数：globalfifo_driver_init
static int __init globalfifo_driver_init(void) {
    // 调用platform驱动注册函数，传入驱动结构体地址
    return platform_driver_register(&globalfifo_driver);
}
// 2. 把初始化函数注册到内核模块入口
module_init(globalfifo_driver_init);

// 3. 自动生成退出函数：globalfifo_driver_exit
static void __exit globalfifo_driver_exit(void) {
    // 调用platform驱动注销函数
    platform_driver_unregister(&globalfifo_driver);
}
// 4. 把退出函数注册到内核模块出口
module_exit(globalfifo_driver_exit);
```

#### 资源

基于此方法可以让一个驱动支持多个设备实例。

``` c
struct resource {
    resource_size_t start;  // 资源起始地址（如内存/寄存器起始地址、中断号的开始/结束值）
    resource_size_t end;    // 资源结束地址
    unsigned long   flags;  // 资源类型：
                            // IORESOURCE_MEM（内存/寄存器）、IORESOURCE_IRQ（中断）、IORESOURCE_IO
};


#include <linux/module.h>
#include <linux/platform_device.h>

// 定义UART0的硬件资源：
// [0] = 第0个MEM（主寄存器区）
// [1] = 第1个MEM（配置寄存器区）
// [2] = 第0个IRQ（中断号30）
static struct resource uart0_res[] = {
    [0] = {
        .start = 0x10000000,  // 主寄存器起始地址
        .end   = 0x10000010,  // 主寄存器结束地址
        .flags = IORESOURCE_MEM,
    },
    [1] = {
        .start = 0x10000020,  // 配置寄存器起始地址
        .end   = 0x10000030,  // 配置寄存器结束地址
        .flags = IORESOURCE_MEM,
    },
    [2] = {
        .start = 30,          // 中断号（start=end）
        .end   = 30,
        .flags = IORESOURCE_IRQ,
    },
};

// 定义platform_device（UART0）
static struct platform_device uart0_dev = {
    .name = "my_uart",
    .id = 0,
    .num_resources = ARRAY_SIZE(uart0_res),  // 资源总数：3
    .resource = uart0_res,                   // 关联资源数组
};

// 模块初始化：注册设备
static int __init uart_dev_init(void) {
    return platform_device_register(&uart0_dev);
}

// 模块退出：注销设备
static void __exit uart_dev_exit(void) {
    platform_device_unregister(&uart0_dev);
}

module_init(uart_dev_init);
module_exit(uart_dev_exit);
MODULE_LICENSE("GPL");
```

---

`platform_get_resource`是 Linux 内核为`platform_device`专门提供的**资源提取接口**，作用是从`platform_device`结构体中安全、规范地获取指定类型、指定序号的硬件资源（比如寄存器地址、中断号）。

``` c
struct resource *platform_get_resource(
    struct platform_device *pdev,  // 参数1：设备指针
    unsigned int type,             // 参数2：资源类型
    unsigned int num               // 参数3：同类型资源的序号(某资源类型的第几个)
);
```
它替代了直接访问`platform_device->resource`数组的方式 —— 就像你取快递时，不用自己翻快递柜（易出错），而是告诉快递员 “取第 0 个顺丰包裹”（规范、安全）。
| 直接访问`pdev->resource`                  | 使用`platform_get_resource`    |
| ----------------------------------------- | ------------------------------ |
| 无边界检查（比如`num`超过资源总数会越界） | 内部做边界检查，避免越界       |
| 代码语义模糊（看不出要取哪种资源）        | 语义清晰（一眼知道取 MEM/IRQ） |
| 内核版本变化可能失效                      | 内核封装的标准接口，兼容性强   |

---

**为什么必须检查`platform_get_resource`的返回值？不检查会有什么后果？**

（1）必须检查的核心原因

`platform_get_resource`是**非安全接口**—— 它不保证一定能找到你要的资源（比如上述原因都会导致返回 NULL），而驱动代码中对 NULL 指针的解引用是 Linux 内核的致命错误，因此必须在使用返回值前检查是否为 NULL。

（2）不检查的严重后果

最核心的后果是**内核空指针异常（Oops）**，具体表现：

- 模块加载失败：驱动初始化（`probe`函数）崩溃，内核拒绝加载该驱动；
- 内核卡死 / 重启：空指针解引用会触发内核 panic，轻则当前进程崩溃，重则整个系统重启；
- 日志报错：内核会打印 Oops 日志（包含崩溃地址、调用栈），但新手难以定位问题根源；
- 资源泄漏：如果崩溃发生在资源申请后、释放前，会导致硬件资源（如中断、内存）无法释放。

### `platform_dirver`

``` c
#include <linux/platform_device.h>

struct platform_driver {
    int (*probe)(struct platform_device *);      // 设备匹配成功时调用
    int (*remove)(struct platform_device *);     // 设备移除时调用
    void (*shutdown)(struct platform_device *);   // 关机时调用
    int (*suspend)(struct platform_device *, pm_message_t);  // 挂起
    int (*resume)(struct platform_device *);      // 恢复
    
    struct device_driver driver;                  // 内嵌的通用驱动结构体
    
    const struct platform_device_id *id_table;    // 设备ID匹配表（可选）
    bool prevent_deferred_probe;                  // 防止延迟探测
};
```

### `platform_bus_type`

**匹配优先级**：设备树 compatible → ACPI → id_table → name 字符串

``` c
struct bus_type platform_bus_type = {
    .name           = "platform",
    .dev_groups     = platform_dev_groups,
    .match          = platform_match,           // ← 关键：匹配函数
    .uevent         = platform_uevent,
    .pm             = &platform_dev_pm_ops,     // 电源管理
};


// drivers/base/platform.c
static int platform_match(struct device *dev, struct device_driver *drv)
{
    struct platform_device *pdev = to_platform_device(dev);
    struct platform_driver *pdrv = to_platform_driver(drv);
    
    /* 1. 尝试 OF (设备树) 风格匹配 - 最优先 */
    if (of_driver_match_device(dev, drv))
        return 1;
    
    /* 2. 尝试 ACPI 匹配 */
    if (acpi_driver_match_device(dev, drv))
        return 1;
    
    /* 3. 尝试 id_table 匹配 */
    if (pdrv->id_table)
        return platform_match_id(pdrv->id_table, pdev) != NULL;
    
    /* 4. 回退到传统名称匹配 */
    return (strcmp(pdev->name, drv->name) == 0);
}
```



# 模块

​	Linux 内核模块（Kernel Module）是一段可动态加载到内核中运行的二进制代码，**无需重新编译整个内核**、无需重启系统，即可为内核新增功能（如硬件驱动、文件系统、网络协议扩展等），Linux设备驱动会以内核模块的形式出现。

​	可以使用`lsmod`和`cat /proc/modules`查看已经加载的模块，使用`modifo hello.ko`可以查看模块的信息，包括作者、说明以及支持的参数等；加载一个模块会在`sys/module`目录下创建对应模块的子文件夹；使用`insmod modprobe`来加载模块，使用`rmmod`来卸载模块。

---

一个通用的模组如下所示：

``` c
#include "linux/module.h"
#include "linux/init.h"
#include "linux/kernel.h"

static __init int hello_module_init(void)
{
    printk(KERN_INFO "Hello, world!\n");
    printk(KERN_INFO "Module loaded successfully!\n");
    return 0;
}

static __exit void hello_module_exit(void)
{
    printk(KERN_INFO "Module unloaded successfully!\n");
}

module_init(hello_module_init);
module_exit(hello_module_exit);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("cjy308");
MODULE_DESCRIPTION("A simple hello module");
MODULE_VERSION("1.0");

```

## 编译模块

模块对应的`makefile`文件：

``` makefile
ARCH := x86_64
CC := /usr/bin/gcc
CROSS_COMPILE :=

# 1. 定义内核源码目录
# 方式1：使用当前运行内核的源码目录
KERNEL_DIR ?= /lib/modules/$(shell uname -r)/build
# 方式2：手动指定内核源码目录（若有自定义编译的内核，替换为实际路径）
# KERNEL_DIR = /home/a/linux-5.15.0

# 2. 定义模块所在目录
PWD := $(shell pwd)

# 3. 编译目标：调用内核源码的Makefile进行模块编译
all:
	$(MAKE) -C $(KERNEL_DIR) M=$(PWD) modules

# 4. 内核模块编译目标：obj-m 表示要构建为可加载模块
	# 单文件模块（hello_module.c）：直接写 obj-m := 模块名.o（模块名与源码文件名一致），用内核的编译器得到.o文件
obj-m := hello_module.o  # 必须与.c文件名一致

# 5. 清理目标：删除编译生成的中间文件和模块文件
clean:
	$(MAKE) -C $(KERNEL_DIR) M=$(PWD) clean

```

# 中断与时钟

​	使用`cat /proc/interrupts`查看每个中断号在各个CPU上发生的次数。

​	**向量中断**指的是CPU为不同的中断分配不同的中断号，当检测到某中断号的中断到来后自动跳转到该中断号对应的地址执行，**不同的中断号有不同的入口地址**，而**非向量中断则多个中断共享一个入口地址**，进入该入口地址后再通过软件判断中断标志来识别具体是哪个中断。

​	针对 SPI (`Shared Peripheral Interrupt`)共享外设中断，内核可以通过：

```c
#include<linux/interrupt.h>
#include<linux/cpumask.h>
int irq_set_affinity(unsigned int irq, const struct cpumask *m);
irq_set_affinity(irq, cpumask_of(i));
```

来把中断`irq`绑定到某个CPU上面去，中断都是默认在 CPU0 上产生的。

## Linux中断

### 申请与释放中断

``` c
#include <linux/interrupt.h>

// 注册中断 (旧接口，了解即可)
int request_irq(unsigned int irq,      // 申请的中断号 
                irq_handler_t handler, // 对应的中断处理函数(顶半部)
                unsigned long flags,   // 触发方式及属性
                const char *name,      // 名称 
                void *dev_id);			   // 传递给中断处理函数的参数

// 推荐：带资源管理的注册 (Linux 4.x+)
int devm_request_irq(struct device *dev,
                     unsigned int irq,
                     irq_handler_t handler,
                     unsigned long flags,
                     const char *name,
                     void *dev_id);

// 注销
void free_irq(unsigned int irq, void *dev_id);

// 触发方式（三选一）
IRQF_TRIGGER_RISING      // 上升沿触发
IRQF_TRIGGER_FALLING     // 下降沿触发
IRQF_TRIGGER_HIGH        // 高电平触发
IRQF_TRIGGER_LOW         // 低电平触发

// 其他常用标志
IRQF_SHARED              // 允许多个设备共享同一中断线
IRQF_ONESHOT             // 硬中断处理后屏蔽，直到软中断完成
IRQF_NO_SUSPEND          // 系统挂起期间不关闭此中断
IRQF_THREADED            // 强制线程化中断（用于 request_threaded_irq）
```

### 使能和屏蔽中断

**屏蔽/开启指定中断号的中断：**

``` c
void disable_irq(int irq);		  // 等待指定的中断被处理完(无法在本中断的顶半部调用这个函数)
void disable_irq_nosync(int irq); // 立即返回
void enable_irq(int irq);
```

**屏蔽/开启本CPU的所有中断：**

``` c
#define local_irq_save(flags)		// 会把中断状态保留在flags中
#define local_irq_restore(flags)


void local_irq_disable(void);
void local_irq_enable(void);
```

### 底半部机制

#### tasklet

tasklet 的执行上下文是**软中断**，执行时机通常是顶半部返回的时候，因此只需要定义 tasklet 及其处理函数，并将二者关联即可：

``` c
#include <linux/interrupt.h>

// 方法1：静态定义（简单推荐）
DECLARE_TASKLET(my_tasklet, my_tasklet_handler, my_data);

// 方法2：动态初始化（需要传数据时）
static struct tasklet_struct my_tasklet;
tasklet_init(&my_tasklet, my_tasklet_handler, (unsigned long)my_data);


```
在中断的顶半部处理函数中用一个`tasklet_schedule()`函数就能让系统在合适的时候调度运行：

``` c
tasklet_schedule(&my_tasklet);
```

具体示例：

``` c
static void my_tasklet_handler(unsigned long data)
{
    // data 就是上面传进来的参数
    
    // ⚠️ 这里不能睡眠！不能调度！
    // ✅ 可以做的：处理数据、访问硬件寄存器、发信号等
    
    pr_info("Tasklet 执行了！data = %lu\n", data);
    
    // 比如：处理网卡数据包
    process_packets();
}
```

#### 工作队列

工作队列的用法和 tasklet 非常相似，但是工作队列的执行上下文是**内核线程**，因此**可以调度和睡眠**。

``` c
// 方式1：静态初始化（编译期）
DECLARE_WORK(my_work, my_work_handler);
DECLARE_DELAYED_WORK(my_dwork, my_work_handler);

// 方式2：动态初始化（运行时）
struct work_struct my_work;
INIT_WORK(&my_work, my_work_handler);

struct delayed_work my_dwork;
INIT_DELAYED_WORK(&my_dwork, my_work_handler);
```

在中断的顶半部处理函数中用调度函数就能让系统在合适的时候调度运行：

``` c
// 立即调度（加入队列，尽快执行）
schedule_work(&my_work);

// 调度到指定 CPU
schedule_work_on(cpu, &my_work);

// 延迟调度（指定时间后执行）
schedule_delayed_work(&my_dwork, msecs_to_jiffies(100));  // 100ms后

// 取消调度（如果还未执行）
cancel_work_sync(&my_work);      // 同步取消，等待完成
cancel_delayed_work_sync(&my_dwork);

// 刷新队列（等待所有工作完成）
flush_work(&my_work);
flush_scheduled_work();  // 刷新所有共享队列工作（危险！）
```

#### 软中断

一般来说驱动的编写者一般也不宜使用软中断。

``` c
// 软中断描述符（kernel/softirq.c）
static struct softirq_action softirq_vec[NR_SOFTIRQS] __cacheline_aligned;

struct softirq_action {
    void    (*action)(struct softirq_action *);  // 处理函数
    void    *data;                               // 私有数据
};

// 每CPU的软中断状态
typedef struct {
    unsigned int __softirq_pending;  // 待处理位图（32位，每位代表一类）
    unsigned int local_softirq_pending;
    
    // 统计信息
    unsigned int softirq_usecs[NR_SOFTIRQS];
    // ...
} softirq_data;

// 全局每CPU变量
DEFINE_PER_CPU(struct softirq_data, softirq_data);
```

核心 API:

``` C
// 1. 注册软中断（通常在子系统初始化时）
void open_softirq(int nr, void (*action)(struct softirq_action *), void *data)
{
    softirq_vec[nr].data = data;
    softirq_vec[nr].action = action;
}

// 2. 触发/标记软中断（可在任何上下文调用）
void raise_softirq(unsigned int nr)
{
    unsigned long flags;
    
    local_irq_save(flags);           // 关中断保护
    raise_softirq_irqoff(nr);        // 实际设置位图
    local_irq_restore(flags);
    
    // 如果在中断上下文外，唤醒ksoftirqd
    if (!in_interrupt())
        wakeup_softirqd();
}

// 内联快速版本（已关中断时调用）
void raise_softirq_irqoff(unsigned int nr)
{
    __raise_softirq_irqoff(nr);      // 设置 __softirq_pending 的第 nr 位
    
    // 如果不在硬中断/软中断上下文中，需要唤醒守护线程
    if (!in_interrupt())
        wakeup_softirqd();
}
```

## 内核定时器

### 内核定时器编程

软件意义上的定时器最终依赖硬件定时器来实现，**内核在时钟中断发生后检测各个定时器是否到期，到期后的定时器处理函数将作为软中断在底半部执行**。Linux内核提供了一组函数和数据结构来完成定时触发工作或者完成某周期性的任务：

**timer_list**

在Linux内核中，一个`timer_list`结构体的实例对应一个定时器。

```c
#include <linux/timer.h>

struct timer_list {
    struct hlist_node   entry;      // 哈希链表节点，用于将定时器加入内核的定时器链表
    unsigned long       expires;    // 到期时间（以 jiffies 为单位）
    void                (*function)(struct timer_list *);  // 回调函数
    u32                 flags;      // 定时器标志位
    // ... 其他内部字段
};

struct timer_list my_timer;
```

**初始化定时器**

``` c
static int __init my_init(void)
{
    // 方法1：使用 setup_timer 宏（推荐）
    timer_setup(&my_timer, my_timer_callback, 0);
    
    // 设置到期时间：当前时间 + 5秒
    my_timer.expires = jiffies + msecs_to_jiffies(5000);
    
    // 激活定时器
    add_timer(&my_timer);
    
    printk(KERN_INFO "定时器已启动，5秒后到期\n");
    return 0;
}
```

**修改和删除定时器**

``` c
// 修改定时器到期时间（如果定时器未激活，会自动激活）
mod_timer(&my_timer, jiffies + msecs_to_jiffies(1000));  // 改为1秒后

// 删除定时器
del_timer(&my_timer);           // 删除定时器（可能正在其他CPU运行）
del_timer_sync(&my_timer);      // 同步删除，确保回调不在任何CPU运行（不能在中断上下文使用）

// 检查定时器是否待处理（pending）
timer_pending(&my_timer);       // 返回 true/false
```

### `delayed_work`

`delayed_work` 是 **工作队列（workqueue）** 和 **定时器** 的结合体：

- 它在**指定时间后**将工作提交到工作队列执行
- 执行上下文是**进程上下文**（而非软中断），因此可以睡眠
- 适合需要延迟执行且可能阻塞的操作

``` c
#include <linux/workqueue.h>

// delayed_work 结构体（内部包含 timer_list 和 work_struct）
struct delayed_work {
    struct work_struct work;        // 实际要执行的工作
    struct timer_list timer;        // 内部定时器
    struct workqueue_struct *wq;    // 目标工作队列
    /* ... */
};
```

核心API:

``` C
// 静态初始化（推荐）
static DECLARE_DELAYED_WORK(my_delayed_work, my_work_handler);

// 或动态初始化
static struct delayed_work my_dw;
INIT_DELAYED_WORK(&my_dw, my_work_handler);
```

``` C
// 调度到系统默认工作队列（system_wq），延迟 msecs 毫秒
schedule_delayed_work(&my_delayed_work, msecs_to_jiffies(1000));

// 调度到指定工作队列
queue_delayed_work(my_wq, &my_delayed_work, msecs_to_jiffies(5000));

// 使用精确时间（jiffies）
queue_delayed_work(my_wq, &my_delayed_work, jiffies + HZ);  // 延迟1秒
```

``` C
// 取消延迟工作（返回 true 如果成功取消）
bool cancel_delayed_work(&my_delayed_work);

// 同步取消（等待完成，不能在中断上下文使用）
bool cancel_delayed_work_sync(&my_delayed_work);

// 检查是否正在等待执行（已调度但未执行）
bool delayed_work_pending(&my_delayed_work);

// 修改延迟时间（如果已在队列，会先取消再重新调度）
mod_delayed_work(my_wq, &my_delayed_work, new_delay);
```

## 内核延时

### 短延时

下面三种API分别对应实现了纳秒、微秒、毫秒延时：

``` c
void ndelay(unsigned long nsecs);
void udelay(unsigned long usecs);
void mdelay(unsigned long msecs);
```

实现的原理本质上是忙等待，根据CPU的频率进行一定次数的循环，与我们定义的软件延时原理类似：

``` c
void delay(unsigned int time){
    while(time--);
}
```

针对`ms`以上的延时内核提供了下面函数：

``` c
void msleep(unsigned int millisecs);
unsigned long msleep_interruptible(unsigned int millisecs);  // 可以被打断
void ssleep(unsigned int seconds);
```

### 长延时

在内核中进行长延时的一个很直观的方法就是比较当前的`jiffies`和目标`jiffies`，直到当前的`jiffies`达到目标`jiffies`。

``` c
unsigned long delay = jiffies + 100;
while(time_before(jiffies, delay));
```



