{
  "http.proxy": "http://127.0.0.1:7897",
  "http.proxySupport": "override",
  "http.proxyStrictSSL": true,
  "http.noProxy": [
    "127.0.0.1",
    "localhost",
    "::1"
  ]
}

# 重构内核

## 卸载原内核

``` bash
dpkg --list | grep -E "linux-image-[0-9]|linux-headers-[0-9]|linux-modules-[0-9]"

hi  linux-headers-5.10.209-rk3588   5.10.209-rk3588-4    arm64        Linux kernel headers for 5.10.209-rk3588 on arm64
hi  linux-image-5.10.209-rk3588     5.10.209-rk3588-4    arm64        Linux kernel, version 5.10.209-rk3588

sudo apt remove linux-headers-6.1.99-rk3588 linux-image-6.1.99-rk3588
```

## 构建新内核

 [野火\]嵌入式Linux镜像构建与部署——基于LubanCat-RK系列板卡 文档 (embedfire.com)](https://doc.embedfire.com/linux/rk356x/build_and_deploy/zh/latest/building_image/lubancat_sdk/lubancat_gen_sdk.html)

![image-20260327174328726](./assets/SDK.png)

### 添加实时补丁

RT-Linux 的核心是 Linux 内核的一个实时扩展，它为实时任务提供了必要的调度机制和时间管理。通过采用抢占式调度策略，高优先级的实时任务可以打断低优先级的任务，确保实时任务能够及时响应。RT-Linux 对任务的调度和中断处理进行了改进，使得任务能够按照预定的时间要求执行。

与传统的 Linux 内核相比，RT-Linux 在实时性能方面有所提升，但它**并不是一个硬实时系统**，无法保证任务的执行时间绝对精确。对于对时间要求极高的应用，可能需要采用更专门的实时操作系统。

#### 获取纯净内核与补丁

[LubanCat/kernel: LubanCat-RK BSP kernel source (github.com)](https://github.com/LubanCat/kernel/tree/lbc-develop-6.1)

![image-20260328141625172](./assets/SDK仓库地址.png)

``` shell
# 打好补丁的内核
git clone --depth=1 -b lbc-develop-6.1-rt36 https://github.com/LubanCat/kernel.git kernel-6.1

# 纯净内核
git clone --depth=1 -b lbc-develop-6.1 https://github.com/LubanCat/kernel.git kernel-6.1
```

---

查看内核版本：

``` shell
make kernelversion
```

下载实时补丁：[Index of /pub/linux/kernel/projects/rt/6.1/older/](https://mirrors.edge.kernel.org/pub/linux/kernel/projects/rt/6.1/older/)

``` shell
# 进入纯净内核目录
cd 野火SDK路径/linux-sdk/kernel-6.1/
# 解压补丁
gzip -d patch-6.1.99-rt36.patch.gz
```

打补丁：

```shell
# 在纯净内核根目录执行（必须加-p1）
patch -p1 < patch-6.1.xx-rt36.patch

--- a/kernel/sched/core.c	2024-01-01 00:00:00
+++ b/kernel/sched/core.c	2024-01-01 00:00:00
```

#### 解决冲突文件

查找冲突文件：

``` shell
find . -name "*.rej"
```

冲突文件示例：

``` c
--- drivers/tty/serial/8250/8250.h
+++ drivers/tty/serial/8250/8250.h
// 从176行开始的12行->改为49行
@@ -176,12 +176,49 @@ static inline void serial_dl_write(struct uart_8250_port *up, int value)
 	up->dl_write(up, value);
 }
 
+static inline int serial8250_in_IER(struct uart_8250_port *up)
+{
+	struct uart_port *port = &up->port;
+	unsigned long flags;
+	bool is_console;
+	int ier;
+
+	is_console = uart_console(port);
+
+	if (is_console)
+		printk_cpu_sync_get_irqsave(flags);
+
+	ier = serial_in(up, UART_IER);
+
+	if (is_console)
+		printk_cpu_sync_put_irqrestore(flags);
+
+	return ier;
+}
+
+static inline void serial8250_set_IER(struct uart_8250_port *up, int ier)
+{
+	struct uart_port *port = &up->port;
+	unsigned long flags;
+	bool is_console;
+
+	is_console = uart_console(port);
+
+	if (is_console)
+		printk_cpu_sync_get_irqsave(flags);
+
+	serial_out(up, UART_IER, ier);
+
+	if (is_console)
+		printk_cpu_sync_put_irqrestore(flags);
+}
+
 static inline bool serial8250_set_THRI(struct uart_8250_port *up)
 {
 	if (up->ier & UART_IER_THRI)
 		return false;
 	up->ier |= UART_IER_THRI;
-	serial_out(up, UART_IER, up->ier);
+	serial8250_set_IER(up, up->ier);
 	return true;
 }
 
@@ -190,7 +227,7 @@ static inline bool serial8250_clear_THRI(struct uart_8250_port *up)
 	if (!(up->ier & UART_IER_THRI))
 		return false;
 	up->ier &= ~UART_IER_THRI;
-	serial_out(up, UART_IER, up->ier);
+	serial8250_set_IER(up, up->ier);
 	return true;
 }
 

```

#### 测试实时性

``` shell
# 安装工具
apt install -y python git

# 下载 cyclictest 的源码
git clone https://github.com/jlelli/rt-tests.git

# 进入源码目录
cd rt-tests

# 编译源码（如果有报错，应该是依赖没弄好，根据缺失的依赖安装即可）
make -j4
```

使用**cyclictest**工具进行测试，明确参数含义：

| 参数        | 含义                                                         | 对应你的测试场景                                             |
| ----------- | ------------------------------------------------------------ | ------------------------------------------------------------ |
| `-p 99`     | 设置测试线程的 SCHED_FIFO 实时优先级为 99（Linux 最高实时优先级） | 模拟 EtherCAT 主站线程的最高优先级调度                       |
| `-m`        | 锁定测试线程的内存，禁止 swap 交换到磁盘                     | 避免内存换入换出带来的延迟抖动，和 EtherCAT 工程最佳实践一致 |
| `-n`        | 使用`nanosleep`高精度纳秒级计时                              | 适配工业控制微秒级的实时精度要求                             |
| `-i 1000`   | 线程唤醒间隔为 1000us（1ms）                                 | 完全匹配 EtherCAT 最常用的 1ms 通信周期                      |
| `-l 100000` | 总计循环测试 10 万次                                         | 测试总时长约 100 秒，你当前截图是测试中途的结果              |
| `sudo`      | root 权限执行                                                | 只有 root 才能设置最高实时优先级，操作正确                   |

``` shell
sudo ./cyclictest -p 99 -m -n -i 1000 -l 100000
```

`cyclictest` 延迟 > 200μs → 通信易超时。

### 支持EtherCAT

#### 编译模块

``` shell
# 进入 ethercat_igh 目录
cd external/ethercat_igh

# 导出编译器路径到环境变量
 export PATH=/home/dev/LubanCat_Linux_SDK/prebuilts/gcc/linux-x86/aarch64/gcc-arm-10.3-2021.07-x86_64-aarch64-none-linux-gnu/bin:$PATH

 # 初始化构建环境
./bootstrap
./configure --prefix=/home/dev/LubanCat_Linux_SDK/external/ethercat_igh/output --host=aarch64-none-linux-gnu --with-linux-dir=/home/dev/LubanCat_Linux_SDK/kernel-6.1 --enable-8139too=no --enable-stmmac=yes --enable-generic=no --enable-wildcards=yes

# 编译
make -j8

# 将编译生成的内容安装到 output 目录
make install systemdsystemunitdir=/home/dev/LubanCat_Linux_SDK/external/ethercat_igh/output

# 编译内核外部模块
make modules ARCH=arm64 CROSS_COMPILE=aarch64-none-linux-gnu- -C /home/dev/LubanCat_Linux_SDK/kernel-6.1 M=$PWD -j3
```

编译生成的用户态文件保存在 ethercat_igh 的 `output` 目录下，生成的 `ko` 模块文件保存在 `master/ec_master.ko` 和`devices/stmmac/ec_stmmac.ko`。

## 安装新内核

``` shell
sudo dpkg -i linux-image-6.1.99-rt36-rk3588_*_arm64.deb
sudo dpkg -i linux-headers-6.1.99-rt36-rk3588_*_arm64.deb
```

# 从`yaml`文件加载配置

## 语法规则

YAML（YAML Ain't Markup Language）是一种用**文本**表示结构化数据的格式。可以把它理解为：把 C++ 结构体里面的数据，按照一种人类容易阅读的方式，写到文本文件中。例如：

``` yaml
robot_name: go2
num_dofs: 3
model_path: models/policy.onnx
enable_logging: true

stiffness: [20.0, 25.0, 30.0]
damping: [0.5, 0.6, 0.7]
```

这个文件表达了六个配置项。

| YAML 中的内容          | 含义           | 对应的 C++ 类型       |
| ---------------------- | -------------- | --------------------- |
| `robot_name: go2`      | 机器人名字     | `std::string`         |
| `num_dofs: 3`          | 关节自由度数量 | `int`                 |
| `model_path: ...`      | 模型路径       | `std::string`         |
| `enable_logging: true` | 是否记录日志   | `bool`                |
| `stiffness: [...]`     | 关节刚度       | `std::vector<double>` |
| `damping: [...]`       | 关节阻尼       | `std::vector<double>` |

### 无变量类型

YAML **不需要声明变量类型**。例如`num_dofs: 3`，它只是描述了一个键值对（Key-Value Pair）：

- Key：`num_dofs`
- Value：`3`

**程序读取时再根据要求把 `3` 转换为 `int`**。

### 三种基本节点类型

**三种基本结点类型：标量（Scalar）、映射（Mapping）、序列（Sequence）**。

- 标量（Scalar）：单个值：

  ``` yaml
  num_dofs: 12
  robot_name: go2
  ```

- 映射（Mapping）：多个键值对：

  ``` yaml
  policy:
    model_path: models/policy.onnx
    action_scale: 0.25
  ```

- 序列（Sequence）：有顺序的一组值：

  ``` yaml
  joint_ids_map: [2, 0, 1]
  ```

  也可以写成：

  ``` c++
  joint_ids_map:
    - 2
    - 0
    - 1
  ```

### 缩进非常重要

例如：

```yaml
policy:
  model_path: models/policy.onnx
  action_scale: 0.25

recorder:
  directory: logs
```

`model_path` 和 `action_scale` 属于 `policy`；`directory` 属于 `recorder`。这和 C++ 中的嵌套结构体很相似：

```c++
struct PolicyConfig {
    std::string model_path;
    double action_scale;
};

struct RecorderConfig {
    std::string directory;
};

struct RobotConfig {
    PolicyConfig policy;
    RecorderConfig recorder;
};
```

一个值得注意的区别是，YAML 的**映射并不承诺元素顺序，但序列会保留顺序**。因此，在机器人控制中，关节列表应该使用 Sequence，而不是依赖 Mapping 中键的排列顺序。

## `yaml-cpp`库

C++ 标准库本身没有 YAML 解析器，因此一般使用第三方库。这里使用 yaml-cpp，它支持读取 YAML 文件、访问节点、转换类型等功能。

### 安装库

``` shell
sudo apt update
sudo apt install libyaml-cpp-dev
```

### 读取文件

``` c++
#include <yaml-cpp/yaml.h>

YAML::Node config = YAML::LoadFile("deploy.yaml");
```

`YAML::LoadFile()` 将文件内容解析为 YAML 节点树。

这里的 `YAML::Node` 是 yaml-cpp 提供的数据结构，可以**将整个 YAML 文件读取成一棵节点树 或 表示 YAML 文件中的标量、序列或者映射**。

### 定位节点

``` c++
config["robot"]["name"]
```

它相当于从 YAML 文件中按照层级查找：

``` text
config
  └── robot
        └── name
```

###转换类型

``` c++
.as<std::string>()
```

表示将这个 YAML 节点转换为 C++ 的 `std::string`。类似地：

``` c++
.as<int>()
.as<double>()
.as<bool>()
.as<std::vector<double>>()
```

### 解析节点

``` c++
config.robot.num_dofs = root["robot"]["num_dofs"].as<int>();
```

## 编写配置加载器

> `src/inference/src/config/deploy_config.cpp`

 `DeployConfigLoader` 把 YAML 解析、参数合法性检查和机器人特有的参数转换集中在一个类中完成。

``` c
deploy.yaml
    │
    ▼
YAML::LoadFile()
    │
    ▼
YAML::Node root
    │
    ▼
DeployConfigLoader
    │
    ├── check_known_keys()       // 检查未知字段
    ├── load_joint_topology()    // 加载关节映射
    ├── load_motor_gains()       // 加载并重排 Kp/Kd
    ├── load_default_joint_pos() // 加载默认关节位置
    ├── load_commands()          // 检查速度指令配置
    ├── load_action()            // 加载神经网络动作配置
    └── load_observations()      // 加载观测参数
    │
    ▼
RobotInterfaceConfig
```

### 调用示例

> `src/inference/examples/policy_test.cpp`

``` c++
const std::string config_path = argc > 1 ? argv[1] : std::string(ROBOT_DEPLOY_CONFIG_PATH);

inference::RobotInterfaceConfig cfg;
std::string config_error;

// 加载 yaml 配置文件，覆盖默认值
if (!inference::load_deploy_config(config_path, cfg, config_error)) {
    std::cerr << "[ERROR] Failed to load deploy config: "
              << config_error << "\n";
    return 1;
}
```



### `DeployConfigLoader`

#### 成员变量

``` c++
std::string root_dir_;								// 保存项目根目录，用来处理模型文件等相对路径。
RobotInterfaceConfig& config_;						// 一个引用，直接指向调用者提供的 RobotInterfaceConfig。
std::array<int, kDof> model_to_motor_index_{};		// 保存所有映射
```

### 核心调用函数

#### `load_deploy_config()`：外部调用入口

``` c++
bool load_deploy_config(
    const std::string& yaml_path,
    RobotInterfaceConfig& config,
    std::string& error)
{
    DeployConfigLoader loader(
        ROBOT_INFERENCE_ROOT_DIR, config
    );

    return loader.load(yaml_path, error);
}
```

它只是创建一个 `DeployConfigLoader` 对象，然后调用 `load()`，真正的 YAML 解析逻辑不在这里。

#### `load()`：组织所有解析步骤

将整个 YAML 文件读取成一棵节点树：

``` c++
bool load(const std::string& yaml_path, std::string& error)
{
    // 将整个 YAML 文件读取成一棵节点树
    YAML::Node root;
    try {
        root = YAML::LoadFile(yaml_path);
    } catch (const YAML::Exception& exception) {
        error = "failed to parse deploy config " + yaml_path + ": " +
                exception.what();
        return false;
    }
```

---

**检查文件最外层是不是 Mapping（映射）**：

``` c++
    if (!root.IsMap()) {
        error = "deploy config root must be a map: " + yaml_path;
        return false;
    }
```

例如：

```yaml
step_dt: 0.02
stiffness: [20, 20, 20]
damping: [0.5, 0.5, 0.5]
```

最外层是键值对集合，满足 `IsMap()`。而如果整个文件是：

```yaml
- robot
- policy
- control
```

最外层就是 Sequence（序列），不满足 `IsMap()`。

---

创建`config_`，**给模型路径添加绝对路径：**

``` c++
config_ = RobotInterfaceConfig{};

config_.policy.model_path  = resolve_path(config_.policy.model_path).string();
config_.recorder.directory = resolve_path(config_.recorder.directory.string());
```

---

**检查必须存在的节点是否存在：**

``` c++
if (!check_known_keys(root,
                      {"joint_ids_map", "step_dt", "stiffness",
                       "damping", "default_joint_pos", "commands",
                       "actions", "observations"},
                      "root",
                      error)) {
    return false;
}
```

---

**加载节点：**

``` c++
    return load_joint_topology(root, error) &&
           require_finite_positive(root, "step_dt", config_.policy.step_dt,
                                   "root", error) &&
           load_motor_gains(root, error) &&
           load_default_joint_pos(root, error) &&
           load_commands(root, error) &&
           load_action(root, error) &&
           load_observations(root, error);
}
```

#### `load_joint_topology()`：读取 ID 映射

读取配置：

``` c++
bool load_joint_topology(const YAML::Node& root, std::string& error)
{
    std::vector<int> joint_ids_map;
    if (!read_int_vector(root, "joint_ids_map", "root",
                         joint_ids_map, error)) {
        return false;
    }
    if (joint_ids_map.size() != kDof) {
        return fail("joint_ids_map must have " + std::to_string(kDof) +
                    " elements, got " + std::to_string(joint_ids_map.size()),
                    error);
    }
```

检查索引是否重复：

``` c++
	// seen 来检查索引是否重复
    std::vector<unsigned char> seen(kMotorCount, 0U);
    for (std::size_t i = 0; i < joint_ids_map.size(); ++i) {
        // 遍历获取模型顺序对应的电机索引
        const int motor_index = joint_ids_map[i];
        if (!index_in_range(motor_index, static_cast<int>(kMotorCount))) {
            return fail("joint_ids_map element " + std::to_string(i) +
                        " is out of motor range [0, " +
                        std::to_string(kMotorCount) + "): " +
                        std::to_string(motor_index), error);
        }
        auto& slot = seen[static_cast<std::size_t>(motor_index)];
        if (slot != 0U) {
            return fail("joint_ids_map must be a permutation; duplicate motor " +
                        std::to_string(motor_index), error);
        }
        slot = 1U;
    }

```

写入脚踝电机物理 ID：

``` c++
    // 模型末四轴依次为左 pitch、右 pitch、左 roll、右 roll；
    // 对应的物理电机依次为左上、右上、左下、右下，由 YAML 指定。
    auto& left = config_.joint_mapping.left_ankle_parallel;
    auto& right = config_.joint_mapping.right_ankle_parallel;
    left.upper_motor_index = joint_ids_map[left.model_pitch_dof];
    left.lower_motor_index = joint_ids_map[left.model_roll_dof];
    right.upper_motor_index = joint_ids_map[right.model_pitch_dof];
    right.lower_motor_index = joint_ids_map[right.model_roll_dof];
```

写入其他电机物理 ID：

``` c++
    std::copy(joint_ids_map.begin(), joint_ids_map.end(),
              model_to_motor_index_.begin());

    config_.joint_mapping.model_to_motor_index.assign(
        joint_ids_map.begin(),
        joint_ids_map.begin() + kDirectDriveDofCount);

    return true;
}
```

#### `read_value()`：读取推理频率

直接调用`read_value()`来读取单个节点的值：

``` c++
read_value(root, "step_dt", "root", config_.policy.step_dt, error)
```

#### `load_motor_gains()`：读取电机增益

首先调用`read_double_array()`从节点读取`double`元素类型的数组：

``` c++
bool load_motor_gains(const YAML::Node& root, std::string& error)
{
    std::array<double, kDof> model_kp{};
    std::array<double, kDof> model_kd{};
    if (!read_double_array(root, "stiffness", "root",
                           model_kp, error) ||
        !read_double_array(root, "damping", "root",
                           model_kd, error)) {
        return false;
    }
    if (!finite_array(model_kp) || !finite_array(model_kd)) {
        return fail("stiffness/damping values must be finite", error);
    }
```

然后依据模型顺序遍历，将 KP 和 KD 写入 `config_`中：

``` c++
    for (std::size_t model_index = 0; model_index < kDof; ++model_index) {
        
        if (model_kp[model_index] < 0.0 || model_kd[model_index] < 0.0) {
            return fail("stiffness/damping values must be non-negative",
                        error);
        }
		// 找到模型 ID 对应的物理 ID
        const auto motor_index = static_cast<std::size_t>(model_to_motor_index_[model_index]);
        // 写入到依据 物理 ID 顺序存储的 config_
        config_.motor.mit_kp[motor_index] = model_kp[model_index];
        config_.motor.mit_kd[motor_index] = model_kd[model_index];
    }
```

针对脚踝电机，检查模型顺序中最后 4 项的刚度 `kp` 必须相同，阻尼 `kd` 也必须相同：

``` c++
// constexpr std::size_t kDirectDriveDofCount = kDof - 4;  也就是从 8 开始

	// 以第一个为基准
	const double ankle_kp = model_kp[kDirectDriveDofCount];
    const double ankle_kd = model_kd[kDirectDriveDofCount];
	
	// 将 9、10、11 和 8 号的进行比较
    for (std::size_t model_index = kDirectDriveDofCount + 1; model_index < kDof; ++model_index) {
        if (std::abs(model_kp[model_index] - ankle_kp) > kValueTolerance ||
            std::abs(model_kd[model_index] - ankle_kd) > kValueTolerance) {
            return fail("stiffness/damping for ankle motors must be identical", error);
        }
    }
	
	// 写入脚踝电机
    config_.ankle_torque.virtual_kp = {ankle_kp, ankle_kp};
    config_.ankle_torque.virtual_kd = {ankle_kd, ankle_kd};
    return true;
}
```

#### `load_default_joint_pos()`：读取电机初始角度

``` c++
bool load_default_joint_pos(const YAML::Node& root, std::string& error)
{	
    // 调用 read_double_array() 从 root/default_joint_pos 节点读取 double 类型的数组
    if (!read_double_array(root, "default_joint_pos",
                           "root", root_default_joint_pos_, error)) {
        return false;
    }
    if (!finite_array(root_default_joint_pos_)) {
        return fail("default_joint_pos values must be finite", error);
    }
    // 写入 config_ (模型顺序)
    config_.action.default_joint_pos_rad = root_default_joint_pos_;
    return true;
}
```

#### `load_commands()`：读取速度范围

``` yaml
commands:
  base_velocity:
    ranges:
      lin_vel_x: [-0.6, 1.0]
      lin_vel_y: [-0.5, 0.5]
      ang_vel_z: [-1.57, 1.57]
      heading: null
```

首先读取`commands`节点，然后检查`commands`节点下只有`base_velocity`节点，并读取`base_velocity`节点：

``` c++
bool load_commands(const YAML::Node& root, std::string& error)
{
    YAML::Node commands;
    if (!read_map(root, "commands", "root", commands, error)) {
        return false;
    }
    // commands 节点下只允许有 base_velocity 子节点
    if (!check_known_keys(commands, {"base_velocity"},
                          "commands", error)) {
        return false;
    }

    YAML::Node base_velocity;
    if (!read_map(commands, "base_velocity", "commands",
                  base_velocity, error)) {
        return false;
    }
    
```

然后然后检查`base_velocity`节点下只有`ranges`节点，并读取`ranges`节点：

``` c++
    // 检查子节点
	if (!check_known_keys(base_velocity, {"ranges"},
                          "commands.base_velocity", error)) {
        return false;
    }
	// 读取子节点
    YAML::Node ranges;
    if (!read_map(base_velocity, "ranges", "commands.base_velocity",
                  ranges, error)) {
        return false;
    }
```

最后从`ranges`节点下读取子节点`lin_vel_x`d等：

``` c++
    // 检查子节点
	if (!check_known_keys(ranges, {"lin_vel_x", "lin_vel_y",
                                   "ang_vel_z", "heading"},
                          "commands.base_velocity.ranges", error)) {
        return false;
    }
	
	// 读取子节点
    const auto read_range = [&](const char* key, std::optional<std::array<double, 2>>& output) {
        std::array<double, 2> range;
        if (!read_double_pair(ranges, key, "commands.base_velocity.ranges", range, error)) {
            return false;
        }
        output = range;
        return true;
    };

    return read_range("lin_vel_x", config_.command_ranges.lin_vel_x) &&
           read_range("lin_vel_y", config_.command_ranges.lin_vel_y) &&
           read_range("ang_vel_z", config_.command_ranges.ang_vel_z) &&
           check_null(ranges, "heading", "commands.base_velocity.ranges", error);
}
```

#### `load_action()`：读取电机处理参数

``` yaml
actions:
  JointPositionAction:
    clip:
    - [-0.22, 0.22]
    - [-0.22, 0.22]
    - [-0.28, 0.35]
    - [-0.28, 0.35]
    - [-0.16, 0.16]
    - [-0.16, 0.16]
    - [-0.22, 0.55]
    - [-0.22, 0.55]
    - [-0.14, 0.2]
    - [-0.14, 0.2]
    - [-0.12, 0.12]
    - [-0.12, 0.12]
    joint_names: [.*]
    scale: [0.16, 0.16, 0.32, 0.32, 0.1, 0.1, 0.55, 0.55, 0.18, 0.18, 0.1, 0.1]
    offset: [0.0, 0.0, -0.2, -0.2, 0.0, 0.0, 0.2, 0.2, -0.05, -0.05, 0.0, 0.0]
    raw_action_clip: 1.0
    min_inference_delay: 0
    max_inference_delay: 0
    min_communication_delay: 0
    max_communication_delay: 0
    joint_ids: null
```

首先读取`action`节点，然后检查是否只存在`JointPositionAction`节点：

``` c++
bool load_action(const YAML::Node& root, std::string& error)
{
    YAML::Node actions;
    if (!read_map(root, "actions", "root", actions, error)) {
        return false;
    }
    if (!check_known_keys(actions, {"JointPositionAction"},
                          "actions", error)) {
        return false;
    }

    YAML::Node action;
    if (!read_map(actions, "JointPositionAction", "actions",
                  action, error)) {
        return false;
    }
```

然后检查`JointPositionAction`下的节点：

``` c++
    // delay 字段保留为兼容键，不读取或校验其值。
    if (!check_known_keys(action, {"clip", "joint_names", "scale",
                                   "offset", "raw_action_clip",
                                   "min_inference_delay",
                                   "max_inference_delay",
                                   "min_communication_delay",
                                   "max_communication_delay",
                                   "joint_ids"},
                          "actions.JointPositionAction", error)) {
        return false;
    }
```

然后从`JointPositionAction`节点下的`clip`节点加载`action_clip`以及`scale`：

``` c++
	// 加载 `action_clip`以及`scale` 节点
	if (!load_action_clip(action, error) || !read_double_array(action, "scale",
                           "actions.JointPositionAction",
                           config_.action.action_scale, error)) {
        return false;
    }
	// 检查数组是否都是有限值
    if (!finite_array(config_.action.action_scale)) {
        return fail("actions.JointPositionAction scale values must be finite",
                    error);
    }
    for (double scale : config_.action.action_scale) {
        if (scale <= 0.0) {
            return fail("actions.JointPositionAction scale must be > 0 "
                        "for every model DOF", error);
        }
	}
```

``` c++
bool load_action_clip(const YAML::Node& action, std::string& error)
{
    // 读取 clip 节点
    const YAML::Node clip = action["clip"];
    if (!clip.IsDefined() || !clip.IsSequence()) {
        return fail("actions.JointPositionAction missing required "
                    "sequence key: clip", error);
    }
    if (clip.size() != kDof) {
        return fail("actions.JointPositionAction.clip must have " +
                    std::to_string(kDof) + " ranges, got " +
                    std::to_string(clip.size()), error);
    }
	// 遍历 clip 节点下的序列
    for (std::size_t i = 0; i < kDof; ++i) {
        const YAML::Node range = clip[i];
        if (!range.IsSequence() || range.size() != 2) {
            return fail("actions.JointPositionAction.clip[" +
                        std::to_string(i) + "] must be [lower, upper]",
                        error);
        }
        // 将值写入到 config_
        try {
            config_.action.action_clip[i][0] = range[0].as<double>();
            config_.action.action_clip[i][1] = range[1].as<double>();
        } catch (const YAML::BadConversion&) {
            return fail("actions.JointPositionAction.clip[" +
                        std::to_string(i) + "] must be two numbers",
                        error);
        }
    }
    return true;
}
```

读取`raw_action_clip`：

``` c++
    const YAML::Node raw_action_clip = action["raw_action_clip"];
    if (!raw_action_clip.IsDefined()) {
        return fail("actions.JointPositionAction missing required key: "
                    "raw_action_clip", error);
    }
    if (raw_action_clip.IsNull()) {
        config_.action.raw_action_clip.reset();
    } else {
        double clip = 0.0;
        if (!read_value(action, "raw_action_clip", "actions.JointPositionAction",
                        clip, error)) {
            return false;
        }
        config_.action.raw_action_clip = clip;
    }
}
```

#### `load_observations()`：读取观测帧处理参数

``` c++
observations:
  base_ang_vel:
    params: {}
    clip: null
    scale: [0.2, 0.2, 0.2]
    history_length: 15
  projected_gravity:
    params: {}
    clip: null
    scale: [1.0, 1.0, 1.0]
    history_length: 15
  velocity_commands:
    params: {command_name: base_velocity}
    clip: null
    scale: [1.0, 1.0, 1.0]
    history_length: 15
  /*...*/


```

首先读取`observations`节点，然后检查`observations`节点下的子节点：

``` c++
bool load_observations(const YAML::Node& root, std::string& error)
{
    YAML::Node observations;
    if (!read_map(root, "observations", "root", observations, error)) {
        return false;
    }
    if (!check_known_keys(observations, {"base_ang_vel",
                                         "projected_gravity",
                                         "velocity_commands",
                                         "gait_phase",
                                         "joint_pos_rel",
                                         "joint_vel_rel",
                                         "last_action"},
                          "observations", error)) {
        return false;
    }
```

判断是否启用步态相位，如果启用读取`gait_phase`：

``` c++
    const YAML::Node gait_phase = observations["gait_phase"];
    config_.policy.gait.enabled = gait_phase.IsDefined();
    if (config_.policy.gait.enabled) {
        if (!load_observation_item(observations, "gait_phase",
                                   config_.observation_scales.gait_phase_scale, error)) {
            return false;
        }
        YAML::Node params;
        if (!read_map(gait_phase, "params", "observations.gait_phase", params, error) ||
            !read_value(params, "period", "observations.gait_phase.params",
                        config_.policy.gait.period, error)) {
            return false;
        }
    }
```

读取`base_ang_vel`、`projected_gravity`、`velocity_commands`、`joint_pos_rel`、`joint_vel_rel`、`last_action`的缩放参数：

``` c++
    if (!load_observation_item(observations, "base_ang_vel",
                               config_.observation_scales.body_ang_vel_scale, error) ||
        !load_observation_item(observations, "projected_gravity",
                               config_.observation_scales.projected_gravity_scale, error) ||
        !load_observation_item(observations, "velocity_commands",
                               config_.observation_scales.command_scale, error) ||
        !load_observation_item(observations, "joint_pos_rel",
                               config_.observation_scales.dof_pos_scale, error) ||
        !load_observation_item(observations, "joint_vel_rel",
                               config_.observation_scales.dof_vel_scale, error) ||
        !load_observation_item(observations, "last_action",
                               config_.observation_scales.last_action_scale, error)) {
        return false;
    }
    return true;
}
```

##### `load_observation_item()`：读取子节点

首先检查子节点：

``` c++
template <std::size_t N>
bool load_observation_item(const YAML::Node& observations,
                           const char* name,
                           std::array<double, N>& output,
                           std::string& error)
{
    const std::string node_path = std::string("observations.") + name;
    YAML::Node item;
    if (!read_map(observations, name, "observations", item, error)) {
        return false;
    }
    // params 由对应观测分支按需读取；clip 仅保留为兼容键。
    if (!check_known_keys(item, {"params", "clip", "scale",
                                 "history_length"},
                          node_path, error)) {
        return false;
    }
```

读取`name`下的`scale`子节点：

``` c++
    if (!read_double_array(item, "scale", node_path, output, error)) {
        return false;
    }
    if (!finite_array(output)) {
        return fail(node_path + " scale values must be finite", error);
    }
```

读取`history_length`的值：

``` c++
    int history_length = 0;
    if (!read_value(item, "history_length", node_path, history_length, error)) {
        return false;
    }
    if (history_length != static_cast<int>(policy_observation::kFrameStack)) {
        return fail(node_path + " history_length must equal the compiled "
                    "frame stack (" +
                    std::to_string(policy_observation::kFrameStack) +
                    "), got " + std::to_string(history_length), error);
    }
    return true;
}
```



### 辅助函数

#### `resolve_path()`

把字符串转换为`std::filesystem::path`，并和`root_dir_`完成拼接：

``` c++
std::filesystem::path resolve_path(const std::string& raw) const
{
    std::filesystem::path path(raw);
    if (path.is_absolute() || root_dir_.empty()) {
        return path;
    }
    return std::filesystem::path(root_dir_) / path;
}
```

#### `read_map()`：读取`map`类型子节点

``` c++
static bool read_map(const YAML::Node& parent_node,
                     const char* key,
                     const std::string& node_path,
                     YAML::Node& output,
                     std::string& error)
{
    const YAML::Node node = parent_node[key];
    if (!node.IsDefined() || !node.IsMap()) {
        return fail(node_path + " missing required map key: " + key, error);
    }
    output = node;
    return true;
}
```

#### `check_known_keys()`：检查有无错误节点名

``` c++
// node 已由根节点检查或 require_map() 确认为 Map。
static bool check_known_keys(const YAML::Node& node,
                             const std::set<std::string>& allowed,
                             const std::string& node_path,
                             std::string& error)
{
    for (const auto& kv : node) {
        std::string key;
        try {
            key = kv.first.as<std::string>();
        } catch (const YAML::BadConversion&) {
            return fail(node_path + " contains a non-string key", error);
        }
        if (allowed.find(key) == allowed.end()) {
            return fail(node_path + " contains unknown key: " + key, error);
        }
    }
    return true;
}
```

#### `read_value()`：读取到基本类型

为一个函数模板：

``` c++
template <typename T>
static bool read_value(const YAML::Node& parent_node,	// 父节点
                       const char* key,					// 要读取的子节点名
                       const std::string& node_path,	// 父节点的 string，用于生成错误信息
                       T& output,						// 读取到哪里
                       std::string& error)
{
    // 从父节点获取当前节点
    const YAML::Node node = parent_node[key];
    if (!node.IsDefined() || !node.IsScalar()) {
        return fail(node_path + " missing required scalar key: " + key, error);
    }
    // 从节点读取值
    try {
        output = node.as<T>();
    } catch (const YAML::BadConversion&) {
        return fail(node_path + " key " + key + " has the wrong type", error);
    }
    return true;
}
```

#### `read_double_array()`：读取`double`类型的数组

``` c++
template <std::size_t N>
static bool read_double_array(const YAML::Node& parent_node,	// 父节点
                              const char* key,					// 要读取的子节点名
                              const std::string& node_path,
                              std::array<double, N>& output,
                              std::string& error)
{
    const YAML::Node node = parent_node[key];
    if (!node.IsDefined() || !node.IsSequence()) {
        return fail(node_path + " missing required sequence key: " + key, error);
    }
    if (node.size() != N) {
        return fail(node_path + " key " + key + " must have " +
                    std::to_string(N) + " elements, got " +
                    std::to_string(node.size()), error);
    }
    // 遍历读取
    for (std::size_t i = 0; i < N; ++i) {
        try {
            output[i] = node[i].as<double>();
        } catch (const YAML::BadConversion&) {
            return fail(node_path + " key " + key + " element " +
                        std::to_string(i) + " is not a number", error);
        }
    }
    return true;
}
```

#### `read_double_pair()`：读取到`double`类型的 pair（`array<double, 2>`）

``` c++
static bool read_double_pair(const YAML::Node& parent_node,	// 父节点
                             const char* key,				// 要读取的子节点名
                             const std::string& node_path,	
                             std::array<double, 2>& output,
                             std::string& error)
{
    const YAML::Node node = parent_node[key];
    if (!node.IsDefined() || !node.IsSequence()) {
        return fail(node_path + " missing required sequence key: " + key, error);
    }
    if (node.size() != 2) {
        return fail(node_path + " key " + key + " must be [min, max]", error);
    }
    try {
        output[0] = node[0].as<double>();
        output[1] = node[1].as<double>();
    } catch (const YAML::BadConversion&) {
        return fail(node_path + " key " + key + " must be two numbers", error);
    }
    
    if (!std::isfinite(output[0]) || !std::isfinite(output[1])) {
        return fail(node_path + " key " + key + " values must be finite", error);
    }
    if (output[0] > output[1]) {
        return fail(node_path + " key " + key + " min must be <= max", error);
    }
    return true;
}
```



# 线程

## 查看线程信息

> `/proc/self/task` 是 Linux `/proc` 文件系统中一个专门用于**透视当前进程内所有线程**的目录。它就像一份“线程花名册”，让你能逐一查看每个线程的详细运行状态。

> 这个目录的本质是一个**容器**，它包含了当前进程中**每一个线程**的一个子目录，子目录的名称就是该线程的数字**线程ID (TID)**，可通过 `gettid(2)` 获取。在一个多线程程序中，`/proc/self/task` 下会有多少个数字目录，就代表当前有多少个活跃线程。

### 调试与性能分析

#### 线程级 CPU 性能分析

这是最经典的用途。如果你想**找出是哪个线程在大量消耗 CPU**，可以遍历 `/proc/self/task/*/stat` 并解析其中的 utime（用户态时间）和 stime（内核态时间）字段。这种方式可以精确地将 CPU 负载归因到具体的线程，而不仅仅是整个进程的模糊汇总。

#### 诊断线程状态与阻塞

`/proc/self/task/<tid>/status` 文件包含了该线程的详细状态（如 `State: S (sleeping)`, `voluntary_ctxt_switches` 等）。`/proc/self/task/<tid>/wchan` 则能告诉你一个睡眠中的线程**正在等待哪个内核函数**，这对于分析死锁或意外阻塞至关重要。

#### 监控线程栈与内存

`/proc/self/task/<tid>/stack`（需要内核支持）可以获取该线程的内核栈回溯，是调试内核相关问题的直接证据。`/proc/self/task/<tid>/maps` 则展示了该线程的内存映射，有助于排查线程级别的内存泄漏或非法访问。

### 查看当前进程中的线程

``` c++
bool list_task_ids(std::set<pid_t>& ids, std::string& error)
{
    ids.clear();
    try {
        for (const auto& entry : std::filesystem::directory_iterator("/proc/self/task")) {
            const std::string name = entry.path().filename().string();
            std::size_t parsed = 0;
            const long value   = std::stol(name, &parsed);
            if (parsed == name.size() && value > 0) {
                ids.insert(static_cast<pid_t>(value));
            }
        }
    } catch (const std::exception& e) {
        error = std::string("failed to enumerate process threads: ") + e.what();
        return false;
    }
    return true;
}
```



## 线程实时化

### 锁页

#### 内存交换

核心作用：**把进程的内存页锁在物理内存RAM中，避免被换出到swap**。它最主要的目的**不是“让内存访问更快”**，而是：**降低不可预测的 page falut / paging 延迟**。普通 Linux 程序看到的是**虚拟内存（virtual memory）**。例如：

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

#### 线程栈

**进程负责提供资源和地址空间，线程负责执行代码，而栈负责保存线程执行过程中的函数调用状态。**但这句话只是第一层理解。我们需要进一步回答几个问题：

1. 为什么一个进程可以有多个线程，但每个线程都需要自己的栈？
2. 为什么线程之间可以访问彼此的栈，却还要为每个线程分配独立的栈？
3. 线程的栈和进程的堆（Heap）有什么本质区别？
4. CPU 是如何利用栈执行函数调用、处理中断和完成线程切换的？
5. 用户态栈（User Stack）与内核态栈（Kernel Stack）是什么关系？

下面按照 进程 → 地址空间 → 堆与栈 → 线程 → 函数调用 → 上下文切换 的逻辑来讲。

##### 保存线程的函数调用状态

一个进程内部可以存在多个执行流，这些线程处于同一个进程中，因此能够共享一些资源，但是它们各自具有独立的执行状态。

<img src="./assets/线程总览.png" alt="线程总览" style="zoom: 80%;" />

这里引出一个关键区别：**线程之间共享进程的虚拟地址空间，但是不共享同一套函数调用栈**。为什么？假设一个进程创建两个线程：

``` c
void worker()
{
    int counter = 0;

    counter++;

    do_something();
}
```

线程 A、B 同时执行 `worker()`。虽然它们执行的是同一份代码，但是运行过程完全独立。

![为什么线程要独立的栈](./assets/为什么线程要独立的栈.png)

此时：

- 线程 A 正在 `do_something()` 中，已经调用了另一个函数；
- 线程 B 还在 `worker()` 内执行；
- 两个线程的程序计数器 `PC` 不同；
- 两个线程的栈指针 `SP` 不同；
- 两个 `counter` 是两个不同的局部变量实例。

如果它们使用同一个栈，就会产生严重问题。线程 A 刚保存返回地址和局部变量，线程 B 可能就修改了相同的位置。线程 A 后续恢复执行时，函数调用现场已经被破坏，程序便无法正确运行。因此，每个普通线程都需要一块独立的栈空间。

##### 线程切换时栈保存上下文

假设同一进程有两个线程：

- Thread A：正在控制电机；
- Thread B：正在执行神经网络推理。

CPU 只有一个可用核心，两条线程必须交替执行。开始时：

```c
CPU 正在执行 Thread A

PC = A 当前执行地址
SP = A 的栈地址
```

突然发生定时器中断，操作系统决定调度线程 B。CPU 应该如何从线程 A 切换到线程 B？

**CPU 寄存器必须保存。**CPU 的寄存器是当前执行硬件线程的资源，不会天然为每个软件线程复制一套。例如：

```
Thread A:
PC = 0x1000
SP = 0x8000
ra = 0x1200

Thread B:
PC = 0x2000
SP = 0x9000
ra = 0x2300
```

CPU 准备执行 B 之前，必须保证 A 的必要寄存器状态得到保存。这样以后重新调度 A 时，才能继续从之前的位置执行。操作系统把这件事称为：上下文切换（Context Switch）。对用户线程而言，需要区分：

- 用户态执行现场：进入内核时保存的用户寄存器、用户 PC、用户 SP 等；
- 内核态调度现场：内核暂停当前任务、切换其他任务时需要保存的寄存器及内核栈位置。

在之前研究的 RISC-V 教学内核里，`__alltraps` 和 `__switch` 就分别与这两个层次相关。

<img src="./assets/上下文切换.png" alt="上下文切换" style="zoom: 80%;" />

假设发生切换时，线程 A 的调用栈是：

```c
Thread A 的用户栈
┌─────────────────────┐
│ send_command()      │
├─────────────────────┤
│ motor_control()     │
├─────────────────────┤
│ main()              │
└─────────────────────┘
```

线程 B 的调用栈是：

```c
Thread B 的用户栈
┌─────────────────────┐
│ forward()           │
├─────────────────────┤
│ infer()             │
├─────────────────────┤
│ policy_thread()     │
└─────────────────────┘
```

**线程 A 被切换出去，不意味着其调用栈被删除，栈仍然存在于内存中，只是 CPU 暂时不再使用它。**等到 A 再次获得 CPU，只需恢复相应执行状态，包括 `sp`，就可以继续使用 A 原来的调用栈。因此，线程能够被暂停、恢复，一个重要前提就是每个线程拥有可独立保留的调用栈及对应上下文。线程程切换并不需要复制整块栈内存，通常只需要保存和恢复必要的寄存器、栈指针及相关调度状态，**原有栈内容就留在原处**。

#### `mlockall()`：锁进程页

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

##### `MCL_CURRENT`

```c
mlockall(MCL_CURRENT);
```

意思是：$\boxed{\text{锁住当前已经映射进进程地址空间的所有页面}}$，包括很多东西，Linux 手册明确说明，**`mlockall()` 可以覆盖代码段、数据段、栈、共享库、共享内存以及 mmap 文件等当前映射**。关键词是：**CURRENT**。假设：

```c
mlockall(MCL_CURRENT);

std::vector<double> x;
x.resize(10000000);
```

后面这次 `resize()` 新分配出来的内存：$\boxed{不一定被锁定}$，因为它是之后产生的 mapping。

##### `MCL_FUTURE`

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

对应的新页面也进入 memory locking 范围。Linux 文档特别列出了 heap / stack growth、`mmap()`、`malloc()` 等后续映射场景。所以实时程序里最常见的是：

```
if (mlockall(MCL_CURRENT | MCL_FUTURE) != 0) {
    perror("mlockall");
}
```

而不是单独：

```
MCL_CURRENT
```

##### `MCL_ONFAULT`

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

##### 一定检查返回值

典型代码应该永远检查返回值：

```c
if (mlockall(MCL_CURRENT | MCL_FUTURE) == -1) {
    perror("mlockall");
    return -1;
}
```

成功：`0`；失败：`-1`。同时设置：`errno`。Linux 上最常见的原因之一就是：$\boxed{\texttt{RLIMIT\_MEMLOCK}}$，**它限制普通进程最多能锁多少 RAM**。当前 Linux 对非特权进程会根据 `RLIMIT_MEMLOCK` 限制可锁内存，而具有 `CAP_IPC_LOCK` capability 的特权进程不受这一限制。可以通过：

```
ulimit -l
```

也可以通过：

```
ulimit -a
```

Linux 还存在 `CAP_IPC_LOCK`，它允许进程进行 memory locking。所以一些实时程序会通过：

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

#### `munlockall()`（解除锁页）

对应的解除操作：

```
munlockall();
```

意思是：$\boxed{\text{解除当前进程所有 locked pages}}$，之后这些页面重新允许被内核换出。不过进程退出时锁也会自动解除，所以很多长期运行的 RT daemon 不一定显式调用。

#### 查看进程锁了多少？

Linux 可以通过：

```shell
cat /proc/<pid>/status
```

查看`VmLck:`这一项。例如：

```shell
grep VmLck /proc/12345/status
```

可能得到：

```shell
VmLck:    82432 kB
```

它表示该进程目前锁住了多少内存。Linux man page 也明确指出 `/proc/PID/status` 中的 `VmLck` 字段可以观察 `mlock()`、`mlockall()` 等锁定的内存量。也可以：

```shell
grep VmLck /proc/$(pidof your_program)/status
```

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

可能出现明显 latency。Linux man page 甚至明确指出，在 `mlockall()` / `mlock()` 后，对实时进程来说不应调用 `fork()`，即使是进程中的低优先级线程调用也应避免。所以：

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

### 绑核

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

> 绑核和设置线程调度策略和优先级的区别

`SCHED_FIFO + priority` 决定：$\boxed{\text{同一个 CPU 上，谁优先运行}}$；绑核决定：$\boxed{\text{这个线程允许去哪些 CPU 上运行}}$。例如：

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

RT thread 在 CPU 之间迁移。这种行为叫：$\boxed{\text{CPU migration}}$，对于普通软件问题不大，但对实时系统不够理想，这是 affinity 最关键的意义之一。假设 RT thread 原来跑在 CPU3：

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

#### 本质是 `CPU_mask`

Linux 内核里，CPU affinity 通常不是 cpu = 6 这种单个数字概念。而是$\boxed{CPU \ mask}$，比如：

```c++
CPU0 CPU1 CPU2 CPU3 CPU4 CPU5 CPU6 CPU7
 0    0    0    0    0    0    1    0
```

代表：

```c++
allowed CPUs = {6}
```

因此 affinity 并不一定是“绑死一个核”。它真正的含义是：**scheduler 只能从这个 allowed CPU set 中选。**具体代码（**相关操作宏的参数都是先CPU序号，再集合**）：

``` c++
#include<pthread.h>			// 哪个线程		// cpu 集合中的数量			// cpu 集合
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

**验证是否绑核成功：**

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

**CPU ID 列表转换为 `cpu_set_t`**：

``` c++
// 把 CPU ID 列表转换为 cpu_set_t
bool cpu_mask(const std::vector<int>& cpus, cpu_set_t& mask, std::string& error)
{
    CPU_ZERO(&mask);
    if (cpus.empty()) {
        error = "expected CPU set is empty";
        return false;
    }
    for (int cpu : cpus) {
        if (cpu < 0 || cpu >= CPU_SETSIZE) {
            error = "CPU id is outside cpu_set_t";
            return false;
        }
        CPU_SET(cpu, &mask);
    }
    return true;
}
```

**把位图转换为 CPU ID：**

``` c++
std::string format_mask(const cpu_set_t& mask)
{
    std::ostringstream out;
    out << '{';
    bool first = true;
    for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) {   // 扫描全部 1024 个可能的位
        if (!CPU_ISSET(cpu, &mask)) continue;       // 该位为 0 → 跳过
        if (!first) out << ',';                     // 不是第一个 → 先补逗号
        out << cpu;                                 // 输出该 CPU 编号
        first = false;
    }
    out << '}';
    return out.str();
}
```

**校验线程亲和性是否符合预期：**

``` c++
// 校验线程 affinity 是否符合预期
bool verify_task(pid_t tid, const cpu_set_t& expected,
                 const char* role, std::string& error)
{
    cpu_set_t actual;
    CPU_ZERO(&actual);
    if (::sched_getaffinity(tid, sizeof(actual), &actual) != 0) {
        error = std::string("sched_getaffinity failed for ") + role +
                " TID " + std::to_string(tid) + ": " + std::strerror(errno);
        return false;
    }
    if (!CPU_EQUAL(&actual, &expected)) {
        error = std::string(role) + " TID " + std::to_string(tid) +
                " affinity=" + format_mask(actual) +
                " expected=" + format_mask(expected);
        return false;
    }
    sched_param param{};
    const int policy = ::sched_getscheduler(tid);
    if (policy < 0 || ::sched_getparam(tid, &param) != 0) {
        error = std::string("failed to read scheduler for ") + role +
                " TID " + std::to_string(tid) + ": " + std::strerror(errno);
        return false;
    }
    if (policy != SCHED_OTHER || param.sched_priority != 0) {
        error = std::string(role) + " TID " + std::to_string(tid) +
                " expected SCHED_OTHER/0";
        return false;
    }
    return true;
}
```

#### `lscpu`：查看核分布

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

### 调度策略与优先级

告诉 Linux scheduler，当多个 runnable thread 同时竞争 CPU 时，哪一个线程应该优先运行。它最主要的目的不是“让线程计算得更快”，而是：**让时间敏感的实时线程在需要运行时，能够尽快抢到 CPU，从而降低 scheduling latency 和 jitter。**

#### 调度策略

Linux 常见 scheduling policy 包括：

```c
SCHED_OTHER    0   普通 Linux 调度

SCHED_BATCH    3   batch workload

SCHED_IDLE     5   极低优先级普通任务

SCHED_FIFO     1   实时 FIFO
SCHED_RR       2   实时 Round-Robin

SCHED_DEADLINE  6  deadline-based RT scheduling

// 本项目中定义调度策略：
enum class ThreadSchedulingPolicy {
    INHERIT,    // 继承，不修改当前线程的调度策略和优先级
    OTHER,      // SCHED_OTHER，普通调度策略，优先级为 0（用 nice 值）
    FIFO,       // SCHED_FIFO，实时调度策略，优先级范围为 [1, 99]
};
```

#### 查询系统支持的优先级

``` c
int min_priority = sched_get_priority_min(SCHED_FIFO);

int max_priority = sched_get_priority_max(SCHED_FIFO);
```

#### `pthread_setschedparam()`：设置线程的策略和优先级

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

#### `pthread_setschedprio()`：只设置线程的优先级

如果线程已经是$\boxed{SCHED\_FIFO}$，只是想修改优先级，可以：

```c++
pthread_setschedprio(thread, 80);
```

#### `chrt`：查看线程优先级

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

#### 注意锁带来的优先级翻转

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

和MCU中的中断可以永远打断FreeRTOS的调度不同，PREEMPT_RT 很重要的一项改造是：$\boxed{\text{大多数 IRQ handler 被线程化}}$，即：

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

变成：$\boxed{\text{自己把自己依赖的 producer 饿死}}$所以 realtime priority 设计绝不能只看：“谁最重要？”而应该看：$\boxed{\text{dependency graph}}$即：谁依赖谁先完成工作？以EtherCAT电机控制为例，现在大致是：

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

## 设置配置参数

### `ThreadRuntimeOptions`：保存线程属性

`src/inference/include/thread/thread_runtime.hpp`

`ThreadRuntimeOptions`存储每个线程的**实时性配置参数**：

``` c
// 调度策略
enum class ThreadSchedulingPolicy {
    INHERIT,    // 继承，不修改当前线程的调度策略和优先级
    OTHER,      // SCHED_OTHER，普通调度策略，优先级为 0（用 nice 值）
    FIFO,       // SCHED_FIFO，实时调度策略，优先级范围为 [1, 99]
};

// 线程运行时选项
struct ThreadRuntimeOptions {
    std::vector<int> cpu_ids;               // 允许线程运行的 CPU 集合(绑核)
    ThreadSchedulingPolicy scheduling_policy{ThreadSchedulingPolicy::INHERIT};  // 调度策略 
    int priority{0};                        // 调度优先级
    std::size_t stack_prefault_bytes{0};    // 进入业务循环前预触碰的栈空间
};
```

### `make_thread_options()`：配置线程属性

通过`make_thread_options()`将传入的配置参数配置为`ThreadRuntimeOptions`结构体：

``` c++
inline robot_base::ThreadRuntimeOptions make_thread_options(
    std::vector<int> cpu_ids,								// 许线程运行的 CPU 集合(绑核)
    robot_base::ThreadSchedulingPolicy scheduling_policy,	// 调度策略 
    int priority = 0,										// 调度优先级
    std::size_t stack_prefault_bytes = 0U)					// 进入业务循环前预触碰的栈空间
{
    robot_base::ThreadRuntimeOptions options;
    options.cpu_ids = std::move(cpu_ids);
    options.stack_prefault_bytes = stack_prefault_bytes;
    options.scheduling_policy = scheduling_policy;
    options.priority = priority;
    return options;
}
```

### 封装使用

#### `RuntimeThreadingConfig`：保存所有线程配置

> `src/inference/include/robot/robot_config.hpp`

``` c
struct RuntimeThreadingConfig {
    bool require_host_preflight{false};			// 是否需要硬件环境检查
    bool require_process_memory_lock{false};	// 是否需要锁内存

    robot_base::ThreadRuntimeOptions policy_main;
    // 保留独立电机工具的 FIFO80 默认调度，不指定 CPU 集合。
    robot_base::ThreadRuntimeOptions motor_rt{{}, robot_base::ThreadSchedulingPolicy::FIFO, 80, 0};
    robot_base::ThreadRuntimeOptions policy_command;
    robot_base::ThreadRuntimeOptions imu_reader;
    robot_base::ThreadRuntimeOptions background;
	
    // onnx 内部线程配置
    int onnx_intra_op_threads{1};
    int onnx_worker_cpu_id{-1};  // 双线程实验模式的额外 worker；单线程时不使用。
};


struct RobotInterfaceConfig {
	/*.其他配置结构体.*/
    
    // 线程运行配置
    RuntimeThreadingConfig runtime;
};
```

#### `make_rk3588_runtime_profile()`：构造配置所有线程属性

> `src/inference/include/robot/robot_config.hpp`

最终向外暴露`make_rk3588_runtime_profile`，**通过此函数得到配置完毕的`RuntimeThreadingConfig`**：

| 线程                          | CPU  | 调度策略 | 优先级 | 栈预触碰 |
| ----------------------------- | ---- | -------- | ------ | -------- |
| 策略主线程:`policy_main`      | 4    | OTHER    | 0      | 128 KiB  |
| EtherCAT 实时线程:`motor_rt`  | 7    | FIFO     | 80     | 128 KiB  |
| 策略命令线程:`policy_command` | 6    | FIFO     | 70     | 128 KiB  |
| IMU 接收线程:`imu_reader`     | 2    | OTHER    | 0      | 64 KiB   |
| 日志等后台线程:`background`   | 0、1 | OTHER    | 0      | 0        |

``` c
// 固定 RK3588 部署配置，由调用方显式选择。
inline RuntimeThreadingConfig make_rk3588_runtime_profile()
{
    RuntimeThreadingConfig profile;
    profile.require_host_preflight = true;
    profile.require_process_memory_lock = true;
    using robot_base::ThreadSchedulingPolicy;
    profile.policy_main     = make_thread_options({4}, ThreadSchedulingPolicy::OTHER,
                                                  0, 128U * 1024U);
    profile.motor_rt        = make_thread_options({7}, ThreadSchedulingPolicy::FIFO,
                                                  80, 128U * 1024U);
    profile.policy_command  = make_thread_options({6}, ThreadSchedulingPolicy::FIFO,
                                                  70, 128U * 1024U);
    profile.imu_reader      = make_thread_options({2}, ThreadSchedulingPolicy::OTHER,
                                                  0, 64U * 1024U);
    profile.background      = make_thread_options({0, 1}, ThreadSchedulingPolicy::OTHER);
    profile.onnx_intra_op_threads = 1;
    profile.onnx_worker_cpu_id = 5;
    return profile;
}

// src/inference/examples/policy_test.cpp 中调用
cfg.runtime = inference::make_rk3588_runtime_profile();
```

## 依据参数配置线程

### `ThreadSetupResult`：存储配置结果

``` c
// src/base/include/rt_thread_config/thread_runtime.hpp
// 线程启动握手的设置结果。
struct ThreadSetupResult {
    bool success{false};
    std::string error;
};
```
### `prefault_current_thread_stack()`：建立栈页映射

``` c++
[[gnu::noinline]] int prefault_current_thread_stack(
    std::size_t bytes) noexcept
{
    if (bytes == 0U) {
        return 0;
    }
    if (bytes > kMaxStackPrefaultBytes) {
        return E2BIG;
    }

    errno = 0;
    const long page_size_value = ::sysconf(_SC_PAGESIZE);
    if (page_size_value <= 0) {
        return errno != 0 ? errno : EINVAL;
    }

    const std::size_t page_size = static_cast<std::size_t>(page_size_value);
    const std::size_t rounded_bytes =
        ((bytes + page_size - 1U) / page_size) * page_size;
    volatile unsigned char* const stack_pages =
        static_cast<volatile unsigned char*>(::alloca(rounded_bytes));
    for (std::size_t offset = 0; offset < rounded_bytes; offset += page_size) {
        stack_pages[offset] = 0U;
    }
    stack_pages[rounded_bytes - 1U] = 0U;

    return 0;
}
```

### `configure_current_thread()`：依据参数配置线程

首先**检测线程名称的合法性**，如果合法则通过`pthread_setname_np`设置线程名称：

``` c
inline ThreadSetupResult configure_current_thread(
    const char* name,
    const ThreadRuntimeOptions& options)
{
    // 检测线程名称是否为空
    if (!name || name[0] == '\0') {
        return thread_setup_error("thread name is empty", EINVAL);
    }
    // 检测线程名称长度是否超过 Linux 的 15 字节限制
    if (std::strlen(name) > 15U) {
        return thread_setup_error("thread name exceeds Linux 15-byte limit", ERANGE);
    }
    // 获取当前线程的 pthread_t 对象 设置线程名称
    const pthread_t self = pthread_self();
    int result = pthread_setname_np(self, name);
    if (result != 0) {
        return thread_setup_error("pthread_setname_np", result);
    }
```

然后**进行 CPU 绑核**：

``` c
    // 进行 CPU 绑核
    if (!options.cpu_ids.empty()) {
        cpu_set_t expected;
        CPU_ZERO(&expected);
        for (const int cpu : options.cpu_ids) {
            if (cpu < 0 || cpu >= CPU_SETSIZE) {
                return thread_setup_error("CPU id is outside cpu_set_t", EINVAL);
            }
            CPU_SET(cpu, &expected);
        }

        result = pthread_setaffinity_np(self, sizeof(expected), &expected);
        if (result != 0) {
            return thread_setup_error("pthread_setaffinity_np", result);
        }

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
    }

```

**建立所需的栈页映射：**

``` c
    // 在进入可能的 FIFO 实时调度前建立所需栈页映射。
    const int prefault_error =
        prefault_current_thread_stack(options.stack_prefault_bytes);
    if (prefault_error != 0) {
        return thread_setup_error("stack prefault (maximum 1 MiB; valid page size required)",
                                  prefault_error);
    }
```

**设置调度策略以及优先级：**

``` c
    // 设置线程调度策略和优先级（采用带有时间片的是否更好？）
    if (options.scheduling_policy != ThreadSchedulingPolicy::INHERIT) {
        const int policy = options.scheduling_policy == ThreadSchedulingPolicy::FIFO ? SCHED_FIFO : SCHED_OTHER;
        // OTHER 策略的优先级必须为 0，FIFO 策略的优先级必须在 [1, 99] 范围内
        if (policy == SCHED_OTHER && options.priority != 0) {
            return thread_setup_error("SCHED_OTHER priority must be zero", EINVAL);
        }
        if (policy == SCHED_FIFO) {
            const int minimum = sched_get_priority_min(SCHED_FIFO);
            const int maximum = sched_get_priority_max(SCHED_FIFO);
            if (minimum < 0 || maximum < 0 || options.priority < minimum ||
                options.priority > maximum) {
                return thread_setup_error("SCHED_FIFO priority is out of range", EINVAL);
            }
        }
        sched_param requested{};
        requested.sched_priority = options.priority;
        result = pthread_setschedparam(self, policy, &requested);
        if (result != 0) {
            return thread_setup_error("pthread_setschedparam", result);
        }

        // 验证调度策略与优先级是否设置成功
        int actual_policy = 0;
        sched_param actual{};
        result = pthread_getschedparam(self, &actual_policy, &actual);
        if (result != 0) {
            return thread_setup_error("pthread_getschedparam", result);
        }
        if (actual_policy != policy || actual.sched_priority != options.priority) {
            return thread_setup_error("thread scheduling verification", 0);
        }
    }

    ThreadSetupResult success;
    success.success = true;
    return success;
}
```

### `start_configured_thread()`：启动并配置线程

> `src/inference/include/thread/thread_runtime.hpp`：函数模板必须定义在头文件。

```c
// 启动配置好的线程（用启动握手消除竞态）
template <typename Callable>
bool start_configured_thread(std::thread& output,   // 线程句柄对象
                             const char*  name,     // 线程名称
                             const ThreadRuntimeOptions& options,   // 线程运行时选项
                             Callable&& callable,   				// 线程执行函数
                             std::string& error)
{
    if (output.joinable()) {
        error = "thread is already joinable";
        return false;
    }

    // 一次性结果发送端（producer）
    std::promise<ThreadSetupResult> setup_promise;
    // 一次性结果接收端（consumer）
    std::future<ThreadSetupResult>  setup_future = setup_promise.get_future();

    try {
        output = std::thread(
            [name_string = std::string(name ? name : ""),
             options,
             setup_promise = std::move(setup_promise),
             function      = std::forward<Callable>(callable)
            ] () mutable {

                ThreadSetupResult setup;

                // 配置子线程
                try {
                    setup = configure_current_thread(name_string.c_str(), options);
                } catch (const std::exception& exception) {
                    setup.error = std::string("thread setup exception: ") +
                                  exception.what();
                } catch (...) {
                    setup.error = "thread setup exception";
                }

                // 传递配置结果给主线程
                setup_promise.set_value(setup);

                // 配置成功才执行线程函数（保证业务函数绝不会在配置成功前执行）
                if (setup.success) {
                    function();
                }
            });
    } catch (const std::exception& exception) {
        error = std::string("failed to create thread: ") + exception.what();
        return false;
    } catch (...) {
        error = "failed to create thread";
        return false;
    }

    // 父线程等待子线程配置完成（阻塞等待，直到子线程调用 set_value() 或者异常退出）
    ThreadSetupResult setup;
    try {
        setup = setup_future.get();  // 阻塞行为（休眠-唤醒）
    } catch (const std::exception& exception) {
        error = std::string("thread setup handshake failed: ") +
                exception.what();
        if (output.joinable()) {
            output.join();
        }
        return false;
    }
    if (!setup.success) {
        error = setup.error;
        if (output.joinable()) {
            output.join();
        }
        return false;
    }

    error.clear();
    return true;
}
```

## 硬件环境检查

### `environment_check()`

``` c
// src/inference/examples/policy_test.cpp 中调用
if (cfg.runtime.require_host_preflight && !robot_base::environment_check(config_error)) {
    std::cerr << "[ERROR] RK3588 RT host preflight failed: "
              << config_error << "\n";
    return 1;
}
```

`environment_check`中调用`deploy/rk3588/robot-rt-setup.sh`进行硬件环境检查：

``` c
// 调用固定 RK3588 部署脚本检查当前环境；检查规则由 robot-rt-setup 维护。
inline bool environment_check(std::string& error)
{
    error.clear();
    char executable[] = "/usr/local/sbin/robot-rt-setup";
    char check[] = "check";
    char* arguments[] = {executable, check, nullptr};
    pid_t child;
    const int spawn_error = ::posix_spawn(
        &child, executable, nullptr, nullptr, arguments, environ);
    if (spawn_error != 0) {
        error = std::string("cannot execute /usr/local/sbin/robot-rt-setup check: ") +
            std::strerror(spawn_error);
        return false;
    }

    int status;
    pid_t waited;
    do {
        waited = ::waitpid(child, &status, 0);
    } while (waited == -1 && errno == EINTR);
    if (waited == -1) {
        error = std::string("cannot wait for robot-rt-setup check: ") + std::strerror(errno);
        return false;
    }
    if (WIFEXITED(status)) {
        if (WEXITSTATUS(status) == 0) {
            return true;
        }
        error = "robot-rt-setup check failed: exit_status=" + std::to_string(WEXITSTATUS(status));
    } else if (WIFSIGNALED(status)) {
        error = "robot-rt-setup check terminated: signal=" + std::to_string(WTERMSIG(status));
    } else {
        error = "robot-rt-setup check did not exit normally";
    }
    return false;
}
```

### `robot-rt-setup.sh`

# 脚踝运动学解算



# 推理层

## `JointMapping`：处理电机映射

### 数据结构

#### `struct AnkleMap`：脚踝 ID 映射

``` c++
/* 脚踝并联机构：两个模型虚拟轴（pitch/roll）由上下两个物理电机并联驱动。 */
struct AnkleMap {
    int model_pitch_dof = -1;
    int model_roll_dof  = -1;

    int upper_motor_index = -1;
    int lower_motor_index = -1;
};
```

#### `struct JointMappingConfig`：模型 ID ->物理 ID 映射配置

``` c++
struct JointMappingConfig {
    /* 直驱模型 DOF（按模型顺序，跳过脚踝并联轴）→ 物理电机下标 */
    std::vector<int> model_to_motor_index = {0, 6, 1, 7, 2, 8, 3, 9};
    /* 物理电机顺序：电机方向与模型方向的关系，1 同向 / -1 反向 */
    std::array<int, 12> motor_to_model_direction = {
        -1, -1, 1, 1, -1, -1,
        -1, 1, 1, -1, -1, -1
    };
	/* 脚踝 目标角度索引查询 和对应的电机 ID */
    AnkleMap left_ankle  = {8, 10, 4, 5};
    AnkleMap right_ankle = {9, 11, 10, 11};
};
```

#### `class JointMapping`：电机 ID 转换器

本质只是对`inference::JointMappingConfig config_`的一层封装：

``` c++
class JointMapping {
public:
    // 非法配置抛出 std::invalid_argument；映射表在构造时生成。
    JointMapping(int dof_count, const JointMappingConfig& config);

    int dof_count() const noexcept { return dof_count_; }
	
    /* 获取脚踝映射 */
    const AnkleMap& left_ankle()  const noexcept { return config_.left_ankle; }
    const AnkleMap& right_ankle() const noexcept { return config_.right_ankle; }
    
	/* 模型 id 是否合法 */
    bool is_model_dof(int model_index) const;
    /* 通过模型 id 获取物理 id */
    int  get_motor_id(int model_index) const;
    /* 通过模型 id 判断电机是否需要反向 */
    int  get_motor_direction(int motor_index) const;

private:
    JointMapping() = default;
	std::array<int, 12> motor_direction_{};
    AnkleMap left_ankle_;
    AnkleMap right_ankle_;
    /* 保存 关节数量 */
    int dof_count_ = 0;
    /* 映射转换表，依据模型索引下标找到电机的物理 ID */
    std::vector<int> motor_id_map;
};
```

### 构造函数

``` c++
JointMapping::JointMapping(int dof_count, const JointMappingConfig& config)
{
    if (dof_count <= 0) {
        throw std::invalid_argument("dof_count must be positive");
    }

    if (static_cast<int>(config.motor_direction.size()) != dof_count) {
        throw std::invalid_argument("motor_direction must have one value per motor");
    }

    // 检查 左右脚踝 的索引是否在范围内
    if (!ankle_map_index_in_range(config.left_ankle,
                                  dof_count) ||
        !ankle_map_index_in_range(config.right_ankle,
                                  dof_count)) {
        throw std::invalid_argument("ankle parallel maps contain an out-of-range index");
    }
	
    // 脚踝索引查询表
    std::vector<unsigned char> is_ankle_dof(dof_count, 0U);
    const auto& left  = config.left_ankle;
    const auto& right = config.right_ankle;
    is_ankle_dof[left.model_pitch_dof]  = 1U;
    is_ankle_dof[left.model_roll_dof]   = 1U;
    is_ankle_dof[right.model_pitch_dof] = 1U;
    is_ankle_dof[right.model_roll_dof]  = 1U;
	
	// 按照模型顺序遍历，(不映射脚踝电机)
    motor_id_map.assign(static_cast<std::size_t>(dof_count), -1);
    int mapping_slot = 0;
    for (int model_index = 0; model_index < dof_count; ++model_index) {
        
        // 不映射脚踝电机
        if (is_ankle_dof[static_cast<std::size_t>(model_index)] != 0U) {
            continue;
        }

        const int motor_index = config.model_to_motor_index[static_cast<std::size_t>(mapping_slot)];
        ++mapping_slot;

        if (!index_in_range(motor_index, dof_count)) {
            throw std::invalid_argument("model_to_motor_index contains an out-of-range motor index");
        }
        motor_id_map_[static_cast<std::size_t>(model_index)] = motor_index;
    }

    motor_direction_ = config.motor_direction;
    left_ankle_  	 = config.left_ankle;
    right_ankle_ 	 = config.right_ankle;
    dof_count_ 		 = dof_count;
}
```

### 接口函数

#### `is_model_dof()`：判断是否配置

``` c++
bool JointMapping::is_model_dof(int model_index) const
{
    return motor_id_map[static_cast<std::size_t>(model_index)] < 0;
}
```

#### `get_motor_id()`：找到对应物理 ID

``` c++
int JointMapping::get_motor_id(int model_index) const
{
    return motor_id_map[static_cast<std::size_t>(model_index)];
}
```

#### `get_motor_direction()`：电机是否反向

``` c++
int JointMapping::get_motor_direction(int motor_index) const
{
    return config_.motor_direction[static_cast<std::size_t>(motor_index)];
}
```

## `ObservationBuilder`：构建观测帧

`ObservationBuilder` 负责把**电机反馈、机身状态、目标速度和历史动作，转换成策略模型需要的观测历史数组**。

``` mermaid
flowchart TD
    A[物理顺序的电机位置和速度] --> B[直驱关节：索引映射和方向转换]
    A --> C[脚踝：方向转换、FK 和 Jacobian]
    B --> D[模型顺序的关节位置和速度]
    C --> D
    D --> E[位置减默认姿态、各项缩放]
    F[机身角速度、投影重力、目标速度] --> E
    G[历史动作、可选步态相位] --> E
    E --> H[按观测项维护 15 帧历史]
    H --> I[PolicyObservation]
```

### 数据结构

#### `ObservationScaleConfig`：配置观测缩放系数

``` c++
/* 观测缩放：ObservationBuilder 消费。全部按模型 DOF 顺序。 */
struct ObservationScaleConfig {
    std::array<double, kDof> dof_pos_scale = {
        1.0, 1.0, 1.0, 1.0, 1.0, 1.0,
        1.0, 1.0, 1.0, 1.0, 1.0, 1.0
    };
    std::array<double, kDof> dof_vel_scale = {
        0.05, 0.05, 0.05, 0.05, 0.05, 0.05,
        0.05, 0.05, 0.05, 0.05, 0.05, 0.05
    };
    std::array<double, 3> command_scale      = {1.0, 1.0, 1.0};
    std::array<double, 3> body_ang_vel_scale = {0.2, 0.2, 0.2};
    std::array<double, 3> projected_gravity_scale = {1.0, 1.0, 1.0};
    std::array<double, kDof> last_action_scale = {
        1.0, 1.0, 1.0, 1.0, 1.0, 1.0,
        1.0, 1.0, 1.0, 1.0, 1.0, 1.0
    };
    std::array<double, 2> gait_phase_scale = {1.0, 1.0};
};
```

#### `struct ObservationTerms`：单帧观测

``` c++
struct ObservationTerms {
    std::array<float, policy_observation::kBaseAngVelSize> base_ang_vel{};
    std::array<float, policy_observation::kProjectedGravitySize> projected_gravity{};
    std::array<float, policy_observation::kVelocityCommandsSize> velocity_commands{};
    std::array<float, policy_observation::kJointPosRelSize> joint_pos_rel{};
    std::array<float, policy_observation::kJointVelRelSize> joint_vel_rel{};
    std::array<float, kDof> last_action{};
};
```

#### `class ObservationBuilder`

``` c++
class ObservationBuilder {
public:
    // config 和已构造的 mapping 在运行期不可变，且必须比本对象存活更久。
    ObservationBuilder(const RobotInterfaceConfig& config,
                       const JointMapping& mapping);

    // 保存上一动作，并将各分量裁剪到 [-1, 1]。
    void set_last_action(const PolicyAction& raw_action) noexcept;

    bool build(const MotorStateSnapshot&    motor_state,
            const    AhrsStateSnapshot&     ahrs_state,
            const    std::array<double, 3>& target_velocity,
            PolicyObservation&              observation,
            std::string& error);

    void          advance_frame() noexcept;
    std::uint64_t frame_index() const noexcept { return frame_index_; }


private:
    using MotorStateArray = std::array<double, motor_base::kMotorNum>;
    using JointTermArray  = std::array<float, kDof>;

    std::array<float, policy_observation::kGaitPhaseSize>
    build_gait_phase(
        const std::array<float, policy_observation::kVelocityCommandsSize>& velocity_commands) const;

    template <std::size_t TermSize>
    void update_stacked_term(std::size_t& offset,
                             const std::array<float, TermSize>& current_term);

    bool build_joint_terms(const MotorStateArray& q_motor_rad,      // 位置
                          const MotorStateArray& dq_motor_rad_s,    // 速度
                          JointTermArray& joint_pos_rel,
                          JointTermArray& joint_vel_rel,
                          std::string& error);

    bool build_ankle_joint_terms(const MotorStateArray& q_motor_rad,
                                  const MotorStateArray&  dq_motor_rad_s,
                                  const AnkleMap& ankle_map,
                                  ankle_motor_fk::Solver& state,
                                  JointTermArray& joint_pos_rel,
                                  JointTermArray& joint_vel_rel,
                                  std::string& error) const;
    
    // 保存关节映射
    const RobotInterfaceConfig& config_;
    const JointMapping&         mapping_;

    // 运动学正解求解器
    ankle_motor_fk::Solver left_ankle_fk_;
    ankle_motor_fk::Solver right_ankle_fk_;

    PolicyAction last_action_{};                // 需要裁剪到 [-1, 1] 的无量纲历史动作。
    PolicyObservation stacked_observation_{};   // 拼接完成的帧
    bool observation_history_ready_{false};     // 是否是首帧
    std::uint64_t frame_index_{0};
};
```

### 接口函数

#### `build()`：构建当前推理轮次的观测帧

首先对数据进行检查：

``` c++
// 构建当前推理轮次的观测帧
bool ObservationBuilder::build(
    const MotorStateSnapshot&    motor_state,       // 电机快照
    const AhrsStateSnapshot&     ahrs_state,        // AHRS快照
    const std::array<double, 3>& target_velocity,   // 目标速度
    PolicyObservation&           observation,       // 完整策略观测历史
    std::string& error)
{
    if (!ahrs_state.projected_gravity_valid) {
        error = "projected gravity is invalid";
        return false;
    }
    if (!finite_array(target_velocity)) {
        error = "velocity command is not finite";
        return false;
    }
    if (!finite_array(motor_state.position_rad) || !finite_array(motor_state.velocity_rad_s) ||
        !finite_array(ahrs_state.body_ang_vel)  || !finite_array(ahrs_state.projected_gravity)) {
        error = "observation source value is not finite";
        return false;
    }
```

然后按照每帧中数据的排布，**构建当前轮次的观测帧**：

``` c++
    // 构建当前推理轮次的观测帧
    ObservationTerms current_terms;
    // 构建 机身速度和姿态（project gravity） 项
    for (int i = 0; i < 3; ++i) {
        current_terms.base_ang_vel[i] = static_cast<float>(
            ahrs_state.body_ang_vel[i] * config_.observation_scales.body_ang_vel_scale[i]);
        current_terms.projected_gravity[i] =
            static_cast<float>(ahrs_state.projected_gravity[i] *
                               config_.observation_scales.projected_gravity_scale[i]);
    }
    // 构建 控制指令 项
    current_terms.velocity_commands = {
        static_cast<float>(target_velocity[0] * config_.observation_scales.command_scale[0]),
        static_cast<float>(target_velocity[1] * config_.observation_scales.command_scale[1]),
        static_cast<float>(target_velocity[2] * config_.observation_scales.command_scale[2])
    };
    // 构建 关节相对偏移和速度 项
    if (!build_joint_terms(motor_state.position_rad,
                           motor_state.velocity_rad_s,
                           current_terms.joint_pos_rel,
                           current_terms.joint_vel_rel,
                           error)) {
        return false;
    }
    // 构建 历史动作 项
    for (std::size_t i = 0; i < last_action_.size(); ++i) {
        current_terms.last_action[i] =
            static_cast<float>(last_action_[i] * config_.observation_scales.last_action_scale[i]);
    }
```

按模型要求的观测项顺序**更新整体观测数组**（由多个帧拼接而成）：

``` c++
    // 按模型要求的观测项顺序更新整体观测数组（由多个帧拼接而成）
    std::size_t offset = 0;
    update_stacked_term(offset, current_terms.base_ang_vel);
    update_stacked_term(offset, current_terms.projected_gravity);
    update_stacked_term(offset, current_terms.velocity_commands);

    // 如果开启了步态相位，则还需要构建步态相位
    if (config_.policy.gait.enabled) {
        auto gait_phase = build_gait_phase(current_terms.velocity_commands);
        for (std::size_t i = 0; i < gait_phase.size(); ++i) {
            gait_phase[i] = (gait_phase[i] * config_.observation_scales.gait_phase_scale[i]);
        }
        update_stacked_term(offset, gait_phase);
    }

    update_stacked_term(offset, current_terms.joint_pos_rel);
    update_stacked_term(offset, current_terms.joint_vel_rel);
    update_stacked_term(offset, current_terms.last_action);
    // 首此用首帧填充所有
    observation_history_ready_ = true;

    observation = stacked_observation_;
    error.clear();
    return true;
}
```

### 私有辅助函数

#### `build_joint_terms()`：构建关节观测

**按照模型顺序遍历关节**，因为观测是通过模型顺序排布：

``` c++
bool ObservationBuilder::build_joint_terms(
    const MotorStateArray& q_motor_rad,
    const MotorStateArray& dq_motor_rad_s, // 输入物理顺序的电机位置和速度
    JointTermArray& joint_pos_rel,         
    JointTermArray& joint_vel_rel,         // 输出模型顺序的关节的相对偏移和速度
    std::string& error)
{
    // 按照模型顺序遍历关节，因为观测是通过模型顺序排布
    for (int model_index = 0; model_index < kDof; ++model_index) {

        // 如果是脚踝模型的关节，则跳过，脚踝通过 build_ankle_joint_terms 构建
        if (mapping_.is_model_dof(model_index)) {
            continue;
        }

        // 得到模型 id 对应的电机 id
        const int motor_index = mapping_.get_motor_id(model_index);
        // 方向转换为模型方向
        const double direction = static_cast<double>(mapping_.get_motor_direction(motor_index));

        const double q_model   = direction * q_motor_rad[motor_index];
        const double dq_model  = direction * dq_motor_rad_s[motor_index];

        //  计算模型关节的相对偏移和速度，并进行缩放
        joint_pos_rel[model_index] =
            static_cast<float>((q_model - config_.default_joint_pos_rad[model_index]) *
                                config_.observation_scales.dof_pos_scale[model_index]);
        joint_vel_rel[model_index] =
            static_cast<float>(dq_model * config_.observation_scales.dof_vel_scale[model_index]);
    }
```

针对脚踝模型的关节，使用FK计算位置，并用解析 Jacobian 把电机速度映射为虚拟关节速度：

``` c++
    if (!build_ankle_joint_terms(   q_motor_rad,
                                    dq_motor_rad_s,
                                    mapping_.left_ankle(),
                                    left_ankle_fk_,
                                    joint_pos_rel,
                                    joint_vel_rel,
                                    error)) {
        return false;
    }
    if (!build_ankle_joint_terms(   q_motor_rad,
                                    dq_motor_rad_s,
                                   mapping_.right_ankle(),
                                   right_ankle_fk_,
                                    joint_pos_rel,
                                    joint_vel_rel,
                                    error)) {
        return false;
    }

    return true;
}
```

#### `build_ankle_joint_terms()`：构建脚踝观测

构建脚踝的 pitch 和 roll 的相对偏移和速度，使用 FK 和 Jacobian。首先得到脚踝电机的方向、位置、速度，将电机位置和速度转换为模型方向：

``` c++
bool ObservationBuilder::build_ankle_joint_terms(
    const MotorStateArray& q_motor_rad,
    const MotorStateArray& dq_motor_rad_s,
    const AnkleMap& ankle_map,              // 选取本次解算的是左脚踝还是右脚踝
    ankle_motor_fk::Solver& state,
    JointTermArray& joint_pos_rel,
    JointTermArray& joint_vel_rel,
    std::string& error) const
{

    // 首先得到脚踝电机的方向、位置、速度，将电机位置和速度转换为模型方向
    const int upper_motor_direction =
        mapping_.get_motor_direction(ankle_map.upper_motor_index);
    const int lower_motor_direction =
        mapping_.get_motor_direction(ankle_map.lower_motor_index);

    const double upper_motor_position = upper_motor_direction *
        q_motor_rad[static_cast<std::size_t>(ankle_map.upper_motor_index)];
    const double lower_motor_position = lower_motor_direction *
        q_motor_rad[static_cast<std::size_t>(ankle_map.lower_motor_index)];
    const double upper_motor_velocity = upper_motor_direction *
        dq_motor_rad_s[static_cast<std::size_t>(ankle_map.upper_motor_index)];
    const double lower_motor_velocity = lower_motor_direction *
        dq_motor_rad_s[static_cast<std::size_t>(ankle_map.lower_motor_index)];
```

**正解得到对应的脚踝的 pitch 和 roll 角度**：

``` c++
    const ankle_motor_fk::FootAngles foot =
        state.solve(upper_motor_position, lower_motor_position);
    if (!foot.reachable ||
        !std::isfinite(foot.pitch) ||
        !std::isfinite(foot.roll)) {
        error = "ankle FK failed while building observation";
        return false;
    }
```

计算脚踝关节的相对偏移并缩放，然后写入此帧的观测数组：

``` c++
    // 获取脚踝 pitch 和 roll 在观测数组中的索引
    const auto pitch_index = static_cast<std::size_t>(ankle_map.model_pitch_dof);
    const auto roll_index  = static_cast<std::size_t>(ankle_map.model_roll_dof);

    // 计算脚踝关节的相对偏移并缩放，然后写入观测数组
    joint_pos_rel[pitch_index] =
        static_cast<float>((foot.pitch - config_.default_joint_pos_rad[pitch_index]) *
                           config_.observation_scales.dof_pos_scale[pitch_index]);
    joint_pos_rel[roll_index] =
        static_cast<float>((foot.roll - config_.default_joint_pos_rad[roll_index]) *
                           config_.observation_scales.dof_pos_scale[roll_index]);
```

使用 q_v_dot = J q_m_dot 计算脚踝虚拟关节速度：

``` c++
    ankle_jacobian::Result jacobian;
    std::string jacobian_error;
    if (!ankle_jacobian::solve(foot.pitch,
                                     foot.roll,
                                     upper_motor_position,
                                     lower_motor_position,
                                     jacobian,
                                     jacobian_error)) {
        error = "failed to build ankle jacobian: " + jacobian_error;
        return false;
    }

    const double pitch_velocity =
        jacobian.virtual_from_motor[0][0] * upper_motor_velocity +
        jacobian.virtual_from_motor[0][1] * lower_motor_velocity;
    const double roll_velocity =
        jacobian.virtual_from_motor[1][0] * upper_motor_velocity +
        jacobian.virtual_from_motor[1][1] * lower_motor_velocity;
    if (!std::isfinite(pitch_velocity) || !std::isfinite(roll_velocity)) {
        error = "ankle jacobian velocity is not finite";
        return false;
    }
    // 缩放脚踝关节的速度，然后写入观测数组
    joint_vel_rel[pitch_index] =
        static_cast<float>(pitch_velocity * config_.observation_scales.dof_vel_scale[pitch_index]);
    joint_vel_rel[roll_index] =
        static_cast<float>(roll_velocity * config_.observation_scales.dof_vel_scale[roll_index]);

    return true;
}
```

#### `build_gait_phase()`：构建步态观测

``` c++
std::array<float, policy_observation::kGaitPhaseSize>
ObservationBuilder::build_gait_phase(
    const std::array<float, policy_observation::kVelocityCommandsSize>& velocity_commands) const
{
    const auto& gait_config = config_.policy.gait;
    const double command_norm = std::sqrt(
        static_cast<double>(velocity_commands[0]) * velocity_commands[0] +
        static_cast<double>(velocity_commands[1]) * velocity_commands[1] +
        static_cast<double>(velocity_commands[2]) * velocity_commands[2]);

    double gate = std::clamp(
        (command_norm - gait_config.stand_threshold) /
            (gait_config.move_threshold - gait_config.stand_threshold),
        0.0,
        1.0);
    gate = gate * gate * (3.0 - 2.0 * gate);

    constexpr double kTwoPi = 6.28318530717958647692;
    const double global_phase = std::fmod(static_cast<double>(frame_index_) * config_.policy.step_dt,
        gait_config.period) / gait_config.period;
    
    const std::array<float, 2> phase{
        static_cast<float>(std::sin(global_phase * kTwoPi)),
        static_cast<float>(std::cos(global_phase * kTwoPi))
    };
    
    return {
        static_cast<float>(phase[0] * gate),
        static_cast<float>(phase[1] * gate)
    };
}
```

#### `update_stacked_term()`：将此帧中的数据拼接到观测数组对应位置

首先找到当前观测项在历史记录数组中的位置：

``` c++
template <std::size_t TermSize>
void ObservationBuilder::update_stacked_term(
    std::size_t& offset, const std::array<float, TermSize>& current_term)
{
    /* 找到当前观测项在历史记录数组中的位置 */
    const auto begin = stacked_observation_.begin() + offset;
    const auto end   = begin + policy_observation::kFrameStack * TermSize; // kFrameStack 是拼接帧的数量
```

然后把当前帧的数据拼接进去，如果是首帧观测则用当前帧数据填充满数组：

``` c++
    /* 已经有历史数据 */
    if (observation_history_ready_) {
        // 左移一次的历史数据
        std::copy(begin + TermSize, end, begin);
        // 填充当前历史数据
        std::copy(current_term.begin(), current_term.end(), end - TermSize);
    } 
    /* 需要同时填充历史数据 */
    else {
        for (auto frame = begin; frame != end; frame += TermSize) {
            std::copy(current_term.begin(), current_term.end(), frame);
        }
    }
    offset += policy_observation::kFrameStack * TermSize;
}
```



## `ActionProcessor`：处理模型输出动作

``` mermaid
flowchart TD
    A[模型关节目标] --> B[复位路径]
    A --> C[策略控制路径]
    B --> D[普通关节：索引与方向映射]
    B --> E[脚踝：IK 转电机位置]
    C --> F[普通关节：生成阻抗目标]
    C --> G[脚踝：反馈 FK、虚拟关节 PD、力矩转换]
    D --> H[物理电机位置数组]
    E --> H
    F --> I[物理电机 setpoints]
    G --> I
```

### 数据结构

#### `AnkleControlConfig`：脚踝解算参数

``` c++
// src/inference/include/robot/robot_config.hpp
struct AnkleControlConfig {
    // 物理电机位置限位：[左上、左下、右上、右下]。
    std::array<double, 4> motor_pos_min_rad = {-1.1, -1.1, -1.1, -1.1};
    std::array<double, 4> motor_pos_max_rad = { 1.1,  1.1,  1.1,  1.1};

    // 虚拟关节增益：[pitch, roll]，左右脚共用。
    std::array<double, 2> virtual_kp = {187.0, 187.0};
    std::array<double, 2> virtual_kd = {9.07, 9.07};

    // 扭矩低通滤波；filter_dt_s 同时作为命令线程循环周期。
    double filter_cutoff_rad_s   = 100.0;
    double filter_dt_s           = 0.001;

    // 电机额定扭矩与输出扭矩限幅。
    double motor_rated_torque_nm = 10.5;
    double target_torque_limit_permille = 2000.0;    // 目标扭矩限制，单位为千分比，最大值为 32767
};
```

#### `LowPass2Coefficients`：保存滤波参数

``` c++
struct LowPass2Coefficients {
    double b0 = 0.0;
    double b1 = 0.0;
    double b2 = 0.0;
    double a1 = 0.0;
    double a2 = 0.0;
};
```

#### `struct ActionConfig`：模型输出数据处理参数

> src/inference/include/robot/robot_config.hpp

主要由 `default_joint_pos_rad、action_scale、action_clip、raw_action_clip` 组成：

``` c++
/* 动作后处理：ActionProcessor / RobotInterface::policy_step 消费。
   全部按模型 DOF 顺序。 */
struct ActionConfig {
    std::array<double, policy_observation::kDof> default_joint_pos_rad{};
    std::array<double, policy_observation::kDof> action_scale{};
    /* raw_action * action_scale 之后的偏移量限位: [lower, upper] */
    std::array<std::array<double, 2>, policy_observation::kDof> action_clip{};
    /* nullopt 表示不对策略原始输出做额外裁剪。 */
    std::optional<double> raw_action_clip = 1.0;
};
```

#### `struct PolicyMotorCommand`：电机控制命令数组

### 构造函数

``` c++
ActionProcessor::ActionProcessor(const RobotInterfaceConfig& config,
                                 const JointMapping& mapping)
    : config_(config),
      mapping_(mapping),
	  // 计算脚踝滤波参数
      low_pass_coeffs_(compute_lowpass2_coefficients(config.ankle)),
      left_ankle_torque_(
          config.default_joint_pos_rad[
              static_cast<std::size_t>(mapping.left_ankle().model_roll_dof)],
          config.default_joint_pos_rad[
              static_cast<std::size_t>(mapping.left_ankle().model_pitch_dof)]),
      right_ankle_torque_(
          config.default_joint_pos_rad[
              static_cast<std::size_t>(mapping.right_ankle().model_roll_dof)],
          config.default_joint_pos_rad[
              static_cast<std::size_t>(mapping.right_ankle().model_pitch_dof)])
{
}
```

### 接口函数

#### `make_model_target()`：处理模型输出的无纲量值

**主要是做`raw_action_clip`-->`action_scale`-->`action_clip`**：

``` c++
ActionProcessor::ModelJointPositions ActionProcessor::make_model_target(
    const PolicyAction& raw_action) const noexcept
{
    const auto& config = config_.action;
    ModelJointPositions target;
    for (std::size_t i = 0; i < target.size(); ++i) {
        const double action = static_cast<double>(raw_action[i]);
        /* 进行 raw_action_clip [-1，1]裁剪 */ 
        const double clipped_raw_action = config.raw_action_clip
            ? std::max(-*config.raw_action_clip, std::min(*config.raw_action_clip, action))
            : action;
        /* 先进行 action_scale 缩放 */
        const double scaled_action = clipped_raw_action * config.action_scale[i];
        /* 再进行 action_clip 裁剪 */ 
        const auto& clip = config.action_clip[i];
        target[i] = config_.default_joint_pos_rad[i] +
            std::max(clip[0], std::min(clip[1], scaled_action));
    }
    return target;
}
```

#### `build_motor_position_targets()`：生成电机目标关节角度

将模型输出的原始目标数据转换为电机可以直接接受的目标位置。**按照`model_index`顺序遍历**`target_model_rad`数组，写入到 `motor index` 的目标关节角度数组中：

``` c++
bool ActionProcessor::build_motor_position_targets()(
    const ModelJointPositions&                  target_model_rad,  // 模型顺序的关节目标角
    std::array<double, motor_base::kMaxMotors>& target_motor_rad,  // 电机目标角(引用传递)
    std::string& error)
{
    const int count = mapping_->dof_count();
	
    // 按照模型顺序遍历 target_model_rad
    for (int model_index = 0; model_index < count; ++model_index) {
        
        /* 先判断 model index 是否合法 */
        if (mapping_->is_model_dof(model_index)) {
            continue;
        }
        
        /* 获取 model index 对应的关节角度 */
        const int motor_index = mapping_->get_motor_id(model_index);
        double q = target_model_rad[static_cast<std::size_t>(model_index)];

        /* 写入到 motor index 的目标关节角度 数组中 */
        target_motor_rad[static_cast<std::size_t>(motor_index)] =
            mapping_->get_motor_direction(motor_index) * q;
    }
```

然后通过 ik 求解器通过目标 pitch/roll 求解对应电机的目标角度：

``` c++
    // 依据 pitch/roll 的模型关节角度，计算脚踝电机的目标角度，写入到 target_motor_rad 对应索引
    if (!apply_ankle_ik(target_model_rad,
                        target_motor_rad,
                        left_ankle_ik_,
                        error)) {
        return false;
    }
    if (!apply_ankle_ik(target_model_rad,
                        target_motor_rad,
                        right_ankle_ik_,
                        error)) {
        return false;
    }

    if (!validate_ankle_motor_limits(
            mapping_, config_.ankle,
            [&](std::size_t motor_index) { return target_motor_rad[motor_index]; },
            "target", error)) {
        return false;
    }

    error.clear();
    return true;
}
```

#### `build_policy_motor_command()`：生成电机下发的指令

根据**模型顺序的关节目标角** `target_model_rad` 和**电机顺序的反馈数据** `motor_feedback`生成所有电机的控制命令，写入 `command`：

- **普通关节电机**：目标位置 + 配置中的 `kp/kd`，由电机侧执行阻抗控制。
- **脚踝电机**：根据目标与反馈计算电机力矩，设置 `kp = kd = 0`。

正式策略流程中的 `target_model_rad` 已经过 `make_model_target()` 的裁剪、缩放和默认姿态偏移。该函数只生成命令，实际下发由调用方完成。

----

首先遍历电机反馈，检查每个电机是否处于可控状态，然后检查四个脚踝电机的**实际反馈位置**是否越限：

``` c++
bool ActionProcessor::build_policy_motor_command(
    const ModelJointPositions& target_model_rad,  // 模型顺序的目标关节角
    const MotorStateSnapshot&  motor_feedback,    // 电机顺序的反馈数据
    PolicyMotorCommand&   	   command,           // 输出：电机控制命令
    std::string& error)
{
    const int count = mapping_.dof_count();

    // 检查脚踝电机的反馈位置是否处于物理限位内。
    if (!validate_ankle_motor_limits(
            [&](std::size_t motor_index) { return motor_feedback.position_rad[motor_index]; },
            "feedback", error)) {
        return false;
    }
```

清空输出命令，并**按照 `model_index` 顺序遍历**目标关节角。跳过脚踝模型 DOF，将普通关节目标按映射和方向转换后，写入对应的 `motor_index`：

``` c++
    command = PolicyMotorCommand{};
    command.setpoint_count = static_cast<std::size_t>(count);
	
	// 按照 `model_index` 顺序遍历目标关节角。跳过脚踝模型 DOF
    for (int model_index = 0; model_index < count; ++model_index) {
        // 跳过脚踝模型 DOF，稍后单独计算脚踝力矩。
        if (mapping_.is_model_dof(model_index)) {
            continue;
        }

        const int motor_index = mapping_.get_motor_id(model_index);
        const auto motor_slot = static_cast<std::size_t>(motor_index);

        const double q = target_model_rad[static_cast<std::size_t>(model_index)];

        // 模型关节方向 → 物理电机方向。
        const double motor_target = mapping_.get_motor_direction(motor_index) * q;

        command.setpoints[motor_slot] =
            motor_base::ImpedanceSetpoint(
                motor_target,                       // 目标位置
                0.0,                                // 目标速度
                0.0,                                // 前馈力矩
                config_.motor.mit_kp[motor_slot],    // 位置增益
                config_.motor.mit_kd[motor_slot]);   // 速度增益
    }
```

最后分别计算左右脚踝的控制力矩。每次调用填入同侧两个脚踝电机的命令，两次调用覆盖四个脚踝电机：

``` c++
    if (!build_ankle_torque_command(
            ankle_motor_ik::AnkleSide::Left,
            target_model_rad, motor_feedback, command, error)) {
        return false;
    }

    if (!build_ankle_torque_command(
            ankle_motor_ik::AnkleSide::Right,
            target_model_rad, motor_feedback, command, error)) {
        return false;
    }

    error.clear();
    return true;
}
```

### 私有辅助函数

#### `compute_lowpass2_coefficients()`：计算滤波参数

在`struct AnkleControlConfig`中：

``` c++
struct AnkleControlConfig {

    /*...*/
    
    // 扭矩低通滤波；filter_dt_s 同时作为命令线程循环周期。
    double filter_cutoff_rad_s   = 100.0;
    double filter_dt_s           = 0.001;

};
```

根据两个配置参数计算：

- `filter_dt_s`：采样周期 \(T_s\)，默认 `0.001 s`。
- `filter_cutoff_rad_s`：截止角频率，默认 `100 rad/s`。

注意这里使用的是**滤波采样周期**，不是策略的 `step_dt`。令 $ u=T_s\omega_c $，代码采用以下公式：

$ D=2500u^2+7071u+10000 $

$   b_0=\frac{2500u^2}{D},\qquad  \qquad b_1=2b_0  b_2=b_0  $

$   a_1=\frac{20000-5000u^2}{D},\qquad a_2=-\frac{2500u^2-7071u+10000}{D} $

代入默认参数，得到：

```
b0 =  0.002329460
b1 =  0.004658920
b2 =  0.002329460
a1 =  1.858909254
a2 = -0.868227094
```

随后按照下面的递推公式过滤期望扭矩：

$ y_k=b_0x_k+b_1x_{k-1}+b_2x_{k-2}    +a_1y_{k-1}+a_2y_{k-2} $

其中，$x$ 是滤波前的期望扭矩，$y$ 是滤波后的扭矩。**系数在*`ActionProcessor`构造时计算一次**，控制循环中只更新历史输入、输出：

``` c++
ActionProcessor::ActionProcessor(const RobotInterfaceConfig& config,
                                 const JointMapping& mapping)
    /*...*/
    
      low_pass_coeffs_(compute_lowpass2_coefficients(config.ankle)),

{
}
```

具体计算函数：

``` c++
// filter_cutoff/filter_dt 已由配置加载器校验为有限正值，这里只做纯计算。
ActionProcessor::LowPass2Coefficients ActionProcessor::compute_lowpass2_coefficients() const
{
    const double ts = config_.ankle.filter_dt_s;
    const double wc = config_.ankle.filter_cutoff_rad_s;
    const double ts2wc2 = ts * ts * wc * wc;
    const double d = 2500.0 * ts2wc2 + 7071.0 * ts * wc + 10000.0;

    LowPass2Coefficients coeffs;
    coeffs.b0 = 2500.0 * ts2wc2 / d;
    coeffs.b1 = 5000.0 * ts2wc2 / d;
    coeffs.b2 = 2500.0 * ts2wc2 / d;
    coeffs.a1 = -(5000.0 * ts2wc2 - 20000.0) / d;
    coeffs.a2 = -(2500.0 * ts2wc2 - 7071.0 * ts * wc + 10000.0) / d;
    return coeffs;
}
```



#### `ankle_ik()`：IK 关节角得到电机角

首先判断此次求解是求解左脚踝还是右脚踝，**依据左右获取`AnkleMap`（保存模型索引和电机索引），进而得到求解目标（目标关节角度）**，即`roll`和`pitch`：

``` c++
bool ActionProcessor::ankle_ik(
    const ModelJointPositions&                  target_model_rad,   // 模型计算出的关节目标角
    std::array<double, motor_base::kMaxMotors>& target_motor_rad,   // 电机目标角(引用)
    ankle_motor_ik::Solver&                     solver,             // 脚踝IK求解器及其历史状态
    std::string& error)
{
    const bool      is_left    = solver.side() == ankle_motor_ik::AnkleSide::Left;
    const AnkleMap& ankle_map  = is_left ? mapping_->left_ankle() : mapping_->right_ankle();
    const char*     ankle_name = is_left ? "left" : "right";
    
    /* 依据 ankle_map 中的 pitch/roll 的模型索引 获取 target_model_rad 中存储的目标关节角 */
    const double pitch = target_model_rad[static_cast<std::size_t>(ankle_map.model_pitch_dof)];
    const double roll  = target_model_rad[static_cast<std::size_t>(ankle_map.model_roll_dof)];
```

创建 `candidate_solver` 先尝试求解，**两个电机都可达后，再更新原求解器的历史状态**并得到解算后的电机角度：

``` c++
    // 创建 candidate_solver 是为了先尝试求解，两个电机都可达后，再更新原求解器的历史状态
    ankle_motor_ik::Solver candidate_solver = solver;
    const ankle_motor_ik::MotorAngles result = candidate_solver.solve(roll, pitch);

    double upper_motor = 0.0;
    double lower_motor = 0.0;

	// 可达后再更新原求解器

	// 本次成功：使用新解，并更新历史
    if (result.reachable()) {
        upper_motor = result.motor1;
        lower_motor = result.motor2;
        solver = candidate_solver;
    }
	// 本次失败，但有历史有效解：保持上一次目标
	else if (solver.has_solution()) {
        upper_motor = solver.previous_motor1();
        lower_motor = solver.previous_motor2();
    } 
	 // 本次失败，且没有历史有效解：报错
	else {
        error = std::string(ankle_name) +
                " ankle IK unreachable before any valid solution: roll=" +
                std::to_string(roll) + " rad, pitch=" + std::to_string(pitch) +
                " rad, motor1_reachable=" +
                (result.motor1_reachable ? "true" : "false") +
                ", motor2_reachable=" +
                (result.motor2_reachable ? "true" : "false");
        return false;
    }
```

依据电机索引判断电机角度是否需要反向，然后将电机目标角度写入 `target_motor_rad`：

``` c++
    /* 依据电机索引判断电机角度是否需要反向，然后将电机目标角度写入 target_motor_rad */
    const int upper_motor_direction =
        mapping_->get_motor_direction(ankle_map.upper_motor_index);
    const int lower_motor_direction =
        mapping_->get_motor_direction(ankle_map.lower_motor_index);
    const double upper_motor_target = upper_motor_direction * upper_motor;
    const double lower_motor_target = lower_motor_direction * lower_motor;

    target_motor_rad[static_cast<std::size_t>(ankle_map.upper_motor_index)] =
        upper_motor_target;
    target_motor_rad[static_cast<std::size_t>(ankle_map.lower_motor_index)] =
        lower_motor_target;
    error.clear();
    return true;
}
```

#### `build_ankle_torque_command()`：计算单侧脚踝的两个电机力矩

根据单侧脚踝的目标 pitch/roll 和两个电机的反馈，完成以下计算：

```c
电机反馈位置 ──FK───────────→ 实际 pitch/roll
电机反馈速度 ──雅可比映射──→ 实际 pitch/roll 速度
                                      ↓
目标 pitch/roll ────────────→ 虚拟关节 PD
                                      ↓
                                 二阶低通滤波
                                      ↓
                           雅可比转置映射为电机力矩
                                      ↓
                         方向修正、千分比换算及限幅
                                      ↓
                            写入两个电机的控制命令
```

首先根据 `side` 选择左右脚踝映射及其历史状态，获取模型关节索引、电机索引和目标角度：

```c++
bool ActionProcessor::apply_ankle_torque_control(
    ankle_motor_ik::AnkleSide  side,
    const ModelJointPositions& target_model_rad,
    const MotorStateSnapshot&  motor_feedback,
    FixedPolicyMotorCommand&   command,
    std::string& error)
{
    const bool is_left = side == ankle_motor_ik::AnkleSide::Left;

    const auto& ankle_map =
        is_left ? mapping_.left_ankle() : mapping_.right_ankle();

    auto& state =
        is_left ? left_ankle_torque_state_ : right_ankle_torque_state_;

    const auto pitch_index =
        static_cast<std::size_t>(ankle_map.model_pitch_dof);
    const auto roll_index =
        static_cast<std::size_t>(ankle_map.model_roll_dof);
    const auto upper_index =
        static_cast<std::size_t>(ankle_map.upper_motor_index);
    const auto lower_index =
        static_cast<std::size_t>(ankle_map.lower_motor_index);

    const double desired_pitch = target_model_rad[pitch_index];
    const double desired_roll = target_model_rad[roll_index];
```

读取两个电机的位置和速度，并进行方向修正，转换到运动学求解器使用的方向。原始电机位置同时保留，后面用于填充命令的位置字段：

```c++
    const int upper_direction =
        mapping_.get_motor_direction(ankle_map.upper_motor_index);
    const int lower_direction =
        mapping_.get_motor_direction(ankle_map.lower_motor_index);

    // 物理电机反馈位置。
     const double upper_position_rad = motor_feedback.position_rad[upper_index];
    const double lower_position_rad  = motor_feedback.position_rad[lower_index];

    // 转换到运动学求解器方向。
    const double upper_motor = upper_direction * upper_position_rad;
    const double lower_motor = lower_direction * lower_position_rad;

    const double upper_motor_velocity =
        upper_direction * motor_feedback.velocity_rad_s[upper_index];
    const double lower_motor_velocity =
        lower_direction * motor_feedback.velocity_rad_s[lower_index];
```

通过 **FK 正运动学求解器**，由当前两个电机角度求出实际 pitch/roll。不可达或结果不是有限值时，返回失败：

```c++
    const ankle_motor_fk::FootAngles foot =
        state.fk_solver.solve(upper_motor, lower_motor);

    if (!foot.reachable ||
        !std::isfinite(foot.pitch) ||
        !std::isfinite(foot.roll)) {
        error = "ankle FK failed while building policy impedance command";
        return false;
    }
```

根据当前姿态计算雅可比矩阵。这里使用的 `virtual_from_motor` 将**电机角速度映射为虚拟关节角速度**，行顺序为 `[pitch, roll]`，列顺序为 `[upper, lower]`：

```c++
    ankle_jacobian::Result jacobian;
    std::string jacobian_error;

    if (!ankle_jacobian::solve(
            foot.pitch,
            foot.roll,
            upper_motor,
            lower_motor,
            jacobian,
            jacobian_error)) {
        error = "failed to build ankle torque jacobian: " + jacobian_error;
        return false;
    }

    const double pitch_velocity =
        jacobian.virtual_from_motor[0][0] * upper_motor_velocity +
        jacobian.virtual_from_motor[0][1] * lower_motor_velocity;

    const double roll_velocity =
        jacobian.virtual_from_motor[1][0] * upper_motor_velocity +
        jacobian.virtual_from_motor[1][1] * lower_motor_velocity;
```

然后在**虚拟 pitch/roll 关节空间**进行 PD 控制。目标角速度取 `0`，因此阻尼项直接为 `-Kd × 实际角速度`：

```c++
    const double pitch_torque_des =
        config_.ankle.virtual_kp[0] * (desired_pitch - foot.pitch) -
        config_.ankle.virtual_kd[0] * pitch_velocity;

    const double roll_torque_des =
        config_.ankle.virtual_kp[1] * (desired_roll - foot.roll) -
        config_.ankle.virtual_kd[1] * roll_velocity;
```

对 pitch/roll 力矩分别进行二阶低通滤波。`x1/x2` 保存前两次输入，`y1/y2` 保存前两次输出，每次计算后更新历史状态：

```c++
    auto apply_low_pass = [this](double input, LowPass2State& filter_state) {
        const double output =
            low_pass_coeffs_.b0 * input +
            low_pass_coeffs_.b1 * filter_state.x1 +
            low_pass_coeffs_.b2 * filter_state.x2 +
            low_pass_coeffs_.a1 * filter_state.y1 +
            low_pass_coeffs_.a2 * filter_state.y2;

        filter_state.x2 = filter_state.x1;
        filter_state.x1 = input;
        filter_state.y2 = filter_state.y1;
        filter_state.y1 = output;

        return output;
    };

    const double pitch_torque_lp =
        apply_low_pass(pitch_torque_des, state.pitch_filter);

    const double roll_torque_lp =
        apply_low_pass(roll_torque_des, state.roll_filter);
```

将滤波后的虚拟关节力矩，通过**同一雅可比矩阵的转置**映射为两个电机的力矩：

```c++
    const double upper_torque_nm =
        jacobian.virtual_from_motor[0][0] * pitch_torque_lp +
        jacobian.virtual_from_motor[1][0] * roll_torque_lp;

    const double lower_torque_nm =
        jacobian.virtual_from_motor[0][1] * pitch_torque_lp +
        jacobian.virtual_from_motor[1][1] * roll_torque_lp;
```

若记虚拟关节速度关系为 `dq_virtual = J × dq_motor`，则对应的电机力矩关系为 `tau_motor = Jᵀ × tau_virtual`。

随后将电机力矩从求解器方向转换回物理电机方向，由 `N·m` 换算为**额定力矩千分比**，再按配置进行对称限幅：

```c++
    const double scale =
        1000.0 / config_.ankle.motor_rated_torque_nm;

    const double upper_effort_permille = std::max(
        -config_.ankle.target_torque_limit_permille,
        std::min(
            config_.ankle.target_torque_limit_permille,
            upper_direction * upper_torque_nm * scale));

    const double lower_effort_permille = std::max(
        -config_.ankle.target_torque_limit_permille,
        std::min(
            config_.ankle.target_torque_limit_permille,
            lower_direction * lower_torque_nm * scale));
```

最后写入同侧两个电机的命令：位置字段填当前反馈位置，目标速度为 `0`，计算力矩写入 `effort_ff`，`kp/kd` 均置为 `0`。因此，这两个电机通过力矩项进行控制：

```c++
    command.setpoints[upper_index] =
        motor_base::ImpedanceSetpoint(
            upper_position_rad,     // 当前反馈位置
            0.0,                    // 目标速度
            upper_effort_permille,  // 额定力矩千分比
            0.0,                    // kp
            0.0);                   // kd

    command.setpoints[lower_index] =
        motor_base::ImpedanceSetpoint(
            lower_position_rad,
            0.0,
            lower_effort_permille,
            0.0,
            0.0);

    error.clear();
    return true;
}
```

## `PolicyCommandWorker`：电机命令下发线程

### 数据结构

#### `struct policyTargetWithRecordFrame`：槽发布的数据

由`publish_target()`函数构造：

``` c++
private:    
	struct PolicyTargetWithRecordFrame {
        PolicyTargetFrame target{};
        InferenceRecord   record{};
    };
```

#### `struct PolicyTargetFrame`：策略希望关节到哪里

**外部构造使用。**输入是模型目标，输出是电机命令：

``` c++
struct PolicyTargetFrame {
    std::uint64_t policy_seq{0};					// 标识这次策略输出
    std::int64_t  published_at_ns{0};				// 目标实际发布的时间
    std::int64_t  policy_valid_until_ns{0};			// 这个目标最多使用到什么时候
    std::int64_t  obs_to_action_age_us{0};			// 发布前采样的观测到动作年龄，供诊断使用
    std::array<double, kDof> target_model_rad{};	// make_model_target() 处理后的模型顺序关节目标角
};
```

`build_policy_motor_command()`输出的 `PolicyMotorCommand` 是 worker 线程中的**局部变量**：

```c++
PolicyMotorCommand command;

action_processor_->build_policy_motor_command(
    current_target.target_model_rad,
    motor_feedback,
    command,
    error);
```

随后拆出命令内容，交给电机模块：

```c++
motor_session_.apply_impedance_setpoints_realtime(
    command.setpoints,
    command.setpoint_count,
    timing);
```

`RobotMotorSession` 再将其封装成底层 `ControlCommand` 提交。

```
PolicyTargetFrame.target_model_rad ─┐
                                    ├─ ActionProcessor
最新电机反馈 ─────────────────────────┘
                                          ↓
                                 PolicyMotorCommand
                                          ↓
                           附加 CommandTiming 后提交
```

例如，`PolicyTargetFrame` 中存的是“左脚踝目标 pitch 为 `0.1 rad`”；`PolicyMotorCommand` 中存的是根据当前反馈计算出的“左脚踝上下两个电机分别输出多少力矩”。

**同一个 `PolicyTargetFrame` 可以生成多次不同的 `PolicyMotorCommand`**：目标没变，但反馈和滤波状态在变化。命令的时间信息由 worker 单独生成，不保存在 `PolicyMotorCommand` 中。


### 构造函数

构造函数主要是配置保护配置：

``` c++
PolicyCommandWorker::PolicyCommandWorker(
    const RobotInterfaceConfig&      config,
    RobotMotorSession&               motor_session,
    ActionProcessor&                 action_processor,
    const std::atomic<std::int64_t>& first_policy_inference_started_ns)
    : config_(config),
      motor_session_(motor_session),
      action_processor_(action_processor),

      /* 设置保护配置 */
      target_timeout_ns_(robot_base::seconds_to_ns(
          config.safety.policy_target_timeout_ms / 1000.0)),
      command_timeout_ns_(robot_base::seconds_to_ns(
          config.safety.control_command_timeout_ms / 1000.0)),
      max_feedback_age_ns_(robot_base::seconds_to_ns(config.sensor_guard.max_motor_sample_age_s)),

      first_policy_inference_started_ns_(first_policy_inference_started_ns)
{
}
```

### 析构函数

``` c++
PolicyCommandWorker::~PolicyCommandWorker() {
    stop();
}
```

### 接口函数

#### `start()`：线程接管前保持复位 / 启动`policy_cmd`线程

``` c++
bool PolicyCommandWorker::start(
    std::array<double, motor_base::kMotorNum> startup_hold_target_motor_rad)
{
    // 线程启动之前电机需要保持的角度
    startup_hold_target_motor_rad_ = std::move(startup_hold_target_motor_rad);
    {
        std::lock_guard<std::mutex> lock(error_mutex_);
        error_.clear();
        failed_.store(false);
    }

    std::string error;
    if (!motor_session_.check_health(error)) {
        std::cerr << "[PolicyCommandWorker] start rejected: " << error << "\n";
        return false;
    }
    // 在线程接管前刷新一次复位命令，为首次 worker 调度保留完整有效期。
    if (!submit_startup_hold()) {
        std::cerr << "[PolicyCommandWorker] start rejected: "
                     "failed to refresh startup reset pose\n";
        return false;
    }

    running_.store(true);

    std::string thread_error;
    if (!robot_base::start_configured_thread(
            worker_thread_, "policy_cmd", config_.runtime.policy_command,
            [this] { run(); }, thread_error)) {
        running_.store(false);
        std::cerr << "[PolicyCommandWorker] failed to start thread: "
                  << thread_error << "\n";
        return false;
    }

    return true;
}
```

#### `stop()`：停止函数

``` c++
void PolicyCommandWorker::stop()
{
    request_stop();
    if (worker_thread_.joinable()) {
        worker_thread_.join();
    }
}
```

#### `request_stop()`：请求停止

``` c++
void PolicyCommandWorker::request_stop() noexcept
{
    running_.store(false);
}
```

#### `check_health()`：检查是否正常

``` c++
bool PolicyCommandWorker::check_health(std::string& error) const
{
    if (failed_.load()) {
        std::lock_guard<std::mutex> lock(error_mutex_);
        error = error_;
        return false;
    }
    if (!running_.load()) {
        error = "policy command worker is not running";
        return false;
    }

    error.clear();
    return true;
}
```

#### `publish_target()`：发布完整策略目标帧

> 复制目标及日志 → 设置时间与截止期 → 发布完整帧 → 返回发布时间

**由`policy_step()`调用**接收策略目标及关联日志，设置有效期，再交给 `policy_cmd` 线程消费。**首先把本轮数据放入写槽**：

```c++
std::int64_t PolicyCommandWorker::publish_target(
    const PolicyTargetFrame& target,
    const InferenceRecord* 	 record) noexcept
{
    // 从 channel 中获取一个写槽
    auto& frame  = *target_channel_.acquire_write_slot();
    frame.target = target;
    if (config_.recorder.enabled) {
        frame.record = *record;
    }
    
    // 设置发布时间和截止期；worker 的 run() 循环会检查截止期，过期就触发故障停止。
    const std::int64_t published_at_ns = robot_base::monotonic_now_ns();
    frame.target.published_at_ns       = published_at_ns;
    frame.target.policy_valid_until_ns = published_at_ns + target_timeout_ns_;
```

**发布完整帧，并返回发布时间：**

``` c++
    target_channel_.publish_written();
    return published_at_ns;
}
```

**目标是否准入由 `policy_step()` 判断；发布后的命令计算和下发由 `policy_cmd` 线程完成。** 这个函数负责两者之间的数据交接。

#### ` try_consume_completed_record()`：获取一帧完整日志信息

由日志器调用。

``` c++
bool PolicyCommandWorker::try_consume_completed_record(InferenceRecord& record) noexcept
{
    return record_channel_.try_consume_latest(record);
}
```

### 私有辅助函数

#### `try_consume_target()`：获取策略目标帧

``` c++
bool PolicyCommandWorker::try_consume_target(PolicyTargetWithRecordFrame& frame) noexcept
{
    return target_channel_.try_consume_latest(frame);
}
```

#### `build_command_timing()`：构造电机命令的来源和有效期信息

**标记命令来源与生成时间**：

- `source_policy_seq`：这条命令由哪一轮策略目标生成。
- `produced_at_ns`：命令计算完成后采样的时间。

同一个策略目标可以生成多条命令，因此多条命令的策略序号相同，生成时间不同。

``` c++
motor_base::CommandTiming PolicyCommandWorker::build_command_timing(
    const PolicyTargetFrame& target,
    std::int64_t             produced_at_ns,
    std::int64_t feedback_valid_until_ns) const noexcept
{
    motor_base::CommandTiming timing;
    timing.source_policy_seq = target.policy_seq;
    timing.produced_at_ns    = produced_at_ns;
    timing.valid_until_ns    = std::min({
        target.policy_valid_until_ns,
        produced_at_ns + command_timeout_ns_,
        feedback_valid_until_ns});
    return timing;
}
```

| 截止期                                 | 约束                             |
| -------------------------------------- | -------------------------------- |
| `target.policy_valid_until_ns`         | 当前策略目标最晚可用到何时       |
| `produced_at_ns + command_timeout_ns_` | 本条电机命令最晚可用到何时       |
| `feedback_valid_until_ns`              | 本次计算使用的反馈最晚可用到何时 |

这三个值都是绝对截止时刻，单位是纳秒，**使用同一个单调时钟。** 

#### `run()`：线程执行函数

确定控制周期和调度起点：这里规定的是调度目标，实际执行仍会受到计算耗时和线程调度影响。

 ``` c++
 void PolicyCommandWorker::run()
 {
     // 每轮控制循环的目标周期，来自 `filter_dt_s`。例如配置为 `0.001`，就是每 **1 ms** 执行一轮。
     const auto period = std::chrono::nanoseconds(
         std::max<std::int64_t>(
             1,
             robot_base::seconds_to_ns(config_.ankle.filter_dt_s)));
 	// 记录下一次计划唤醒的时间。
     auto next_wake = std::chrono::steady_clock::now();
 ```

准备跨循环保留的数据：

``` c++
    // 当前使用的策略目标及关联记录
	// 这是引用，不是副本。后面更新 current_frame 的内容后，通过 current_target 读到的也是更新后的目标。
	PolicyTargetWithRecordFrame current_frame;			
    const auto& current_target = current_frame.target;
    bool has_current_target = false;
	
	// 保存本轮计算出的电机命令
    PolicyMotorCommand command;
    std::string error;
    std::uint64_t last_recorded_policy_seq = 0;
```

---

进入循环，**尝试获取最新策略目标**，每轮先推进下一次唤醒时间，再尝试从通道获取最新目标。

- 收到新目标：更新 `current_frame`。
- 没有新目标，但之前收到过：继续使用缓存的目标，后面检查它是否仍然有效。
- 从未收到目标：进入启动保持分支。

因此，**控制循环不要求每轮都有新的推理结果**。同一个策略目标可以在有效期内，用最新反馈反复计算电机命令。

``` c++
    while (running_.load()) {
        next_wake += period;
		
        if (!motor_session_.check_health(error)) {
            fail(error);
            break;
        }
        
        if (try_consume_target(current_frame)) {
            has_current_target = true;
        }
```

首个策略目标到来前，保持复位姿态：`refresh_startup_hold()` 会刷新 `startup_hold_target_motor_rad_`，让机器人保持复位完成后的姿态：

```c++
    if (!has_current_target) {
        if (!refresh_startup_hold()) {
            break;
        }
    }
```

不是首帧，则检查策略目标，并获取、检查电机反馈：

``` c++
    else {
        const std::int64_t now_ns = robot_base::monotonic_now_ns();
        if (now_ns >= current_target.policy_valid_until_ns) {
            fail(format_target_timeout_error(current_target, now_ns));
            break;
        }

        if (!motor_session_.refresh_command_feedback(error)) {
            fail(error);
            break;
        }

        std::int64_t feedback_valid_until_ns = 0;
        if (!motor_session_.validate_motor_feedback_timing(
                robot_base::monotonic_now_ns(), feedback_valid_until_ns, error)) {
            fail(error);
            break;
        }
        const auto& motor_feedback = motor_session_.command_feedback();

        error.clear();
```

接着找出参与控制的电机中，时间戳最早的一份反馈，检查它是否过期：（选择最旧反馈，是因为**整批反馈的时效性由最旧的那份限制**。缓存反馈也必须通过这项检查，不能无限复用）

``` c++
		if (!validate_motor_feedback_timing(*oldest_feedback, robot_base::monotonic_now_ns(), error)) {
            fail(error);
            break;
        }

        error.clear();
```

**根据目标和反馈，构建电机命令。**输出是 `command`，包含电机 setpoint 和数量。`ActionProcessor` 在这里完成关节映射、脚踝控制计算等工作。这一步只负责生成命令，尚未提交给电机会话。**计算完成后，再检查时效并确定命令截止期。**

``` c++
        if (!action_processor_.build_policy_motor_command(
                current_target.target_model_rad,	// 模型关节顺序的目标角度
                motor_feedback,						// 物理电机反馈 motor_feedback
                command,
                error)) {
            fail("failed to build policy impedance command: " + error);
            break;
        }
		
	   // 计算需要时间，所以先前有效的目标和反馈，到这里可能已经过期。
 	   // 两次检查分别保证：计算前：不使用已经过期的数据。计算后：不提交计算期间已经失效的结果。
       const std::int64_t produced_at_ns = robot_base::monotonic_now_ns();
        if (produced_at_ns >= current_target.policy_valid_until_ns) {
            fail(format_target_timeout_error(current_target, produced_at_ns));
            break;
        }
        if (!motor_session_.validate_motor_feedback_timing(*oldest_feedback, produced_at_ns, error)) {
            fail(error);
            break;
        }

        if (!motor_session_.check_health(error)) {
            fail(error);
            break;
        }

		// 构造命令时间信息
        const motor_base::CommandTiming timing =
            build_command_timing(current_target, produced_at_ns,
                                 oldest_feedback->host_timestamp_ns);
```

 **提交命令，并按策略帧发布记录。**把本轮计算的 setpoint 和时间约束提交给电机会话。返回成功表示提交操作成功，并不表示电机已经运动到目标位置。

``` c++
        const bool applied =
            motor_session_.apply_impedance_setpoints_realtime(
                command.setpoints,
                command.setpoint_count,
                timing);

        if (!applied) {
            fail("failed to apply policy impedance command");
            break;
        }
```

提交成功后，按需发布记录：

``` c++
       // 继续构建日志记录
        if (config_.recorder.enabled &&
            current_target.policy_seq != last_recorded_policy_seq) {
            publish_completed_record()(current_frame.record, command, timing);
            last_recorded_policy_seq = current_target.policy_seq;
        }
    }

    std::this_thread::sleep_until(next_wake);
    const auto now = std::chrono::steady_clock::now();
    if (now > next_wake + period) {
        next_wake = now;
    }
}
```

#### `refresh_startup_hold()`：持续提交复位姿态的保持命令

在命令线程尚未收到第一个策略目标时，持续提交复位姿态的保持命令，并限制等待首个目标的时间。**一旦收到第一个策略目标，就进入正常控制分支。** 后续暂时没有新目标时，会继续使用当前目标并检查其有效期，不会重新回到启动保持阶段。

它只在 `run()` 的这个分支调用：

```c++
if (!has_current_target) {
    if (!refresh_startup_hold()) {
        break;
    }
}
```
`first_policy_inference_started_ns_`由策略主线程在第一次调用模型推理前写入：

- `started_ns == 0`：正式推理尚未开始。
- `started_ns > 0`：正式推理已经开始，首个目标必须及时到达。

``` c++
bool PolicyCommandWorker::refresh_startup_hold()
{
    // 获取首次正式推理的开始时间
    const std::int64_t started_ns  = first_policy_inference_started_ns_.load(std::memory_order_acquire);
```

---

**然后确定首个策略目标的截止期**。当前默认规则是：

| 阶段           | 首个目标的等待限制                      |
| -------------- | --------------------------------------- |
| 正式推理开始前 | `deadline_ns = 0`，尚未启用首目标截止期 |
| 正式推理开始后 | 最晚等待到“首次推理开始时间＋60 ms”     |

这里始终使用第一次推理的起点，重复保持姿态不会把这 60 ms 延长。

```c++
// 确定首个策略目标的截止期
const std::int64_t deadline_ns = started_ns == 0 ? 0 : started_ns + target_timeout_ns_;
const std::int64_t now_ns      = robot_base::monotonic_now_ns();
```

---

**截止期内，刷新复位姿态命令**：`startup_hold_target_motor_rad_` 是 `reset_joints()` 最后成功提交的**物理电机位置目标**，在 worker 启动时传入。

``` c++
    // 首帧前复位命令也封顶首次正式推理的截止期。
    const bool refreshed = (deadline_ns == 0 || now_ns < deadline_ns) &&
        motor_session_.apply_targets_rad(
            startup_hold_target_motor_rad_, deadline_ns);
    if (!refreshed) {
        const std::int64_t failed_now_ns = robot_base::monotonic_now_ns();
        if (deadline_ns != 0 && failed_now_ns >= deadline_ns) {
            fail("first policy target deadline expired: deadline_ns=" +
                std::to_string(deadline_ns) + ", overdue_us=" +
                std::to_string(robot_base::ns_to_us(failed_now_ns - deadline_ns)));
        } else {
            fail("failed to refresh startup reset pose");
        }
        return false;
    }
    return true;
}
```

## `RobotMotorSession`：电机控制器

管理电机控制器、启停电机、提交控制目标、读取反馈及检查反馈时效。

给上层提供：**反馈信息**（电机位置、速度等状态），以及**控制入口**。

**`PolicyCommandWorker` 通过 `RobotMotorSession` 获取电机反馈并提交控制指令。** 因此电机 Session 同时服务于策略读取状态和命令线程下发目标。先记住边界：

- **Session 管理硬件访问与生命周期。** 策略推理、观测拼接、动作处理由其他模块承担。

### 数据结构

#### `enum ShutdownResult`：停机结果

``` c++
enum class ShutdownResult {
    Confirmed,              // stop 命令执行成功
    ReleasedWithCommLoss,   // stop 命令执行失败且通信故障 下 控制器释放
    RetryRequired,          // stop 命令执行失败但通信正常，需重试
};
```

#### `struct MotorStateSnapshot`：存储电机数据

``` c++
// inference层需要的电机数据，从底层的 MotorStatusSnapshot 获取
struct MotorStateSnapshot {
    std::int64_t timestamp_ns{0};   // 时间戳

    std::array<double, motor_base::kMotorNum> position_rad{};   // 位置
    std::array<double, motor_base::kMotorNum> velocity_rad_s{}; // 速度
    std::array<double, motor_base::kMotorNum> torque_percent{}; // 力矩

    std::array<std::uint8_t, motor_base::kMotorNum> comm_ok{};  // 通信状态
    std::array<std::uint8_t, motor_base::kMotorNum> enabled{};  // 使能状态
};
```

### 构造函数

**`background_thread_options_` 是多个后台线程共用的一套配置**，每个线程仍然独立运行。

``` c++
RobotMotorSession::RobotMotorSession(const RobotInterfaceConfig& config)
    : config_(config.motor),
      motor_rt_options_(config.runtime.motor_rt),				// rt 线程配置
      background_thread_options_(config.runtime.background),	// motor_status、rt_event、motor_mon 线程配置
      command_timeout_ns_ (robot_base::seconds_to_ns(config.safety.control_command_timeout_ms / 1000.0)),
      max_feedback_age_ns_(robot_base::seconds_to_ns(config.sensor_guard.max_motor_sample_age_s)) {}
```

### 接口函数

#### 控制器配置

##### `initialize()`：初始化配置

> **创建控制器、建立通信、启动控制线程、确认初始 STOP，再提交控制模式配置。**

首先检查是否允许初始化，清空命令线程的反馈缓存，**创建控制器，并进行连接**：

``` c++
bool RobotMotorSession::initialize()
{
    // 首先检查是否允许初始化，清空命令线程的反馈缓存
    if (initialized_.load()) {
        return true;
    }
    // A failed stop/initialization may still own an active RT controller.
    if (controller_) return false;

    command_feedback_ = {};
    has_command_feedback_ = false;
    // 使用工厂函数创建电机控制器
    controller_ = create_controller();
    // 连接电机
    std::cout << "[RobotMotorSession] connecting...\n";
    if (!controller_->connect()) {
        std::cerr << "[RobotMotorSession] connect failed.\n";
        controller_.reset();
        return false;
    }
    // 等待全部电机及通信就绪
    if (!controller_->wait_all_motors_ready(
        config_.wait_all_motors_timeout_ms,
        config_.wait_all_motors_poll_ms)) {
        release_controller();
        return false;
	}
```

基类的 `connect()` 调用驱动的 `connect_impl()`。当前 MYACT 实现最终调用 adapter 的 `init()`，初始化 EtherCAT 主站及通信资源。失败时销毁控制器并返回 `false`。这里尚未启动 RT 线程。

当前 MYACT 实现在调用线程中推进 EtherCAT 收发，检查从站是否配置就绪、链路是否正常、WKC 是否完整。默认最多等待 **40 秒**，要求连续 **10 个检查周期**满足条件。`poll_ms` 默认 100 ms，实际控制的是**进度日志间隔**；内部检查约每 1 ms 一次。这一阶段确认通信具备启动条件，电机尚未通过后面的 `restart()` 启动运行。

---

**配置状态打印**：指定需要打印状态的电机；空列表关闭打印。放在 `start()` 前，是因为打印选项只允许在启动前配置。当前驱动也会根据打印列表决定是否启动监控线程。

``` c++
    if (config_.print_motors_info) {
        controller_->set_print_info(config_.print_motor_ids);
    } else {
        controller_->set_print_info({});
    }
```

---

**启动控制线程：**`start()` 启动公共状态、事件处理及 RT 控制等线程，并检查线程配置是否成功。随后 RT 线程负责持续执行命令处理、驱动状态机和通信收发。失败时调用 `shutdown()` 清理可能已经启动的部分资源，再销毁控制器。

``` c++
   if (!controller_->start()) {
        std::cerr << "[RobotMotorSession] RT prerequisite failed: "
                  << "realtime scheduling is not active.\n";
		release_controller();
        return false;
    }
    rt_started_ = true;
	// RT 启动后失败时保留控制器，由调用方统一进入 shutdown()。
    if (!stop()) return false;
```

---

**提交各轴模式配置，标记初始化成功：**逐轴提交目标控制模式，默认是 `IMPEDANCE`。模式命令必须放在 STOP 确认之后，因为 STOP 会使较早的模式命令失效。

``` c++
    // STOP invalidates earlier mode commands, so configure only after its ACK.
    for (int i = 0; i < config_.num_motors; ++i) {
        if (!submit_discrete_command(
                motor_base::ControlCommand::set_mode(config_.control_mode, i),
                "set_mode")) return false;
    }
    initialized_.store(true);

    return true;
}
```

这里有一个重要区别：**`submit_discrete_command()` 只检查提交是否被接受，没有等待模式执行成功。** 因此，`initialize()` 返回 `true` 表示通信、线程、初始 STOP 及模式提交阶段已经完成。上层 `RobotInterface` 随后还会调用 `restart()`，请求启动电机并等待对应确认。

##### `shutdown()`：停机

通过`wait_for_discrete_command`发送`stop`命令：

``` c++
ShutdownResult RobotMotorSession::shutdown(const motor_base::CommandSubmitResult& request)
{
    const bool stop_confirmed = !rt_started_ || wait_for_discrete_command(request, "stop");
    // stop 命令没有执行成功但是通信链路完好，返回 RetryRequired
    if (!stop_confirmed &&
        !(controller_ && controller_->communication_fault_latched() &&
          !controller_->communication_healthy())) {
        return ShutdownResult::RetryRequired;
    }
    // 释放控制器。电机停机成功返回Confirmed，通信链路异常返回 ReleasedWithCommLoss
    release_controller();
    return stop_confirmed ? ShutdownResult::Confirmed
                          : ShutdownResult::ReleasedWithCommLoss;
}
```

> 为什么`shutdown`会有参数？不应该直接调用 stop 命令？

这个参数用于**确认之前已经提交的 STOP**。当前关闭流程分成三步：

```c++
const auto request = motor_session_.request_stop(); // 先提交 STOP
policy_command_worker_->stop();                    // 停止并等待命令线程退出
motor_session_.shutdown(request);                  // 确认该 STOP，再释放控制器
```

这样安排有两个目的：

- **STOP 尽早提交**，无需等待命令线程 `join()` 完成。
- **控制器最后释放**，确保命令线程已经退出，不会继续访问它。

参数 `request` 包含提交状态和 `command_id`，让 `shutdown()` 等待同一条 STOP。如果 `shutdown()` 内直接调用 `stop()`，就会再次提交 STOP：未完成时底层会复用原 ID；**如果原 STOP 已在等待线程退出期间完成，则会创建新请求，再等待一次确认。**

#### 离散控制命令

##### `request_stop()`：全轴停止（非阻塞）

通过`controller_`的`send_discrete_command`发送全轴停机命令。

``` c++
motor_base::CommandSubmitResult RobotMotorSession::request_stop()
{
    if (!controller_) {
        return {motor_base::CommandSubmitStatus::INVALID_COMMAND, std::nullopt};
    }
    return controller_->send_discrete_command(motor_base::ControlCommand::stop());
}
```

##### `stop()`：全轴停止（阻塞）

STOP 为 `PENDING` 时，默认最多等待 4 秒；提交失败、执行失败或超时则返回 `false`。**`request_stop()` 用于需要先发起停止、稍后再确认的场景：**

- 整机关闭：先提交 STOP，再停止命令线程，最后交给 `shutdown(request)` 确认并释放。
- 策略或命令线程故障：先提交 STOP，再处理线程退出和错误信息。
- 电机示例退出及会话析构：提交 STOP 后交给 `shutdown()`。

``` c++
bool RobotMotorSession::stop()
{
    return wait_for_discrete_command(request_stop(), "stop");
}
```

##### `restart()`：全轴重启（阻塞）

``` c++
bool RobotMotorSession::restart()
{
    if (!initialized_.load() || !controller_) {
        return false;
    }
    if (!controller_->is_realtime_scheduling_ready()) {
        std::cerr << "[RobotMotorSession] restart rejected: "
                  << "realtime scheduling is not active.\n";
        return false;
    }
    return wait_for_discrete_command(
        controller_->send_discrete_command(motor_base::ControlCommand::restart()),
        "restart");
}
```

##### `submit_discrete_command()`：提交离散命令

通过`controller_->send_discrete_command(command)`转发。

``` c++
bool RobotMotorSession::submit_discrete_command(
    const motor_base::ControlCommand& command, const char* context)
{
    const motor_base::CommandSubmitResult result =
        controller_->send_discrete_command(command);
    if (result.status == motor_base::CommandSubmitStatus::ACCEPTED) {
        return true;
    }

    std::cerr << "[RobotMotorSession] " << context
              << " command rejected: "
              << command_submit_status_name(result.status) << "\n";
    return false;
}
```

#### 连续控制命令

##### `submit_position_targets_rad()`：提交目标位置命令

**本质调用 ControlCommand 的工厂函数构造 Command**。

> 为什么这个函数没有构建序列号也能检测命令是否过期？

``` c++
// 仅构造 POSITION 模式的位置目标。
bool RobotMotorSession::submit_position_targets_rad(
    const std::array<double, motor_base::kMotorNum>& target_motor_rad,
    const motor_base::CommandTiming& timing)
{
    if (!initialized_.load() || !controller_) {
        return false;
    }
	// 是否允许调用 POSITION 控制
    if (config_.control_mode != motor_base::MotorControlMode::POSITION) {
        std::cerr << "[RobotMotorSession] submit_position_targets_rad requires position mode\n";
        return false;
    }
    
    // 调用 ControlCommand 的工厂函数构造并写入时间信息
    auto command = motor_base::ControlCommand::make_position_targets_rad(
        target_motor_rad.data(), target_motor_rad.size());
    
    // 通过 控制器的 send_continuous_command 函数发布
    const motor_base::CommandSubmitResult result =
        controller_->send_continuous_command(command);
    if (result.status != motor_base::CommandSubmitStatus::ACCEPTED) {
        std::cerr << "[RobotMotorSession] submit_position_targets_rad command rejected: "
                  << command_submit_status_name(result.status) << "\n";
        return false;
    }
    return true;
}
```

##### `submit_impedance_setpoints()`：提交力位混合控制命令

``` c++
bool RobotMotorSession::submit_impedance_setpoints(
    const std::array<motor_base::ImpedanceSetpoint, motor_base::kMotorNum>& setpoints,
    const motor_base::CommandTiming& timing)
{
    if (!initialized_.load() || !controller_) {
        return false;
    }
    if (config_.control_mode != motor_base::MotorControlMode::IMPEDANCE) {
        std::cerr << "[RobotMotorSession] submit_impedance_setpoints requires impedance mode\n";
        return false;
    }
    // 通过工厂函数构造并写入时间信息
    motor_base::ControlCommand command =
        motor_base::ControlCommand::make_impedance_targets(
            setpoints.data(),
            static_cast<std::size_t>(config_.num_motors));
    command.timing = timing;

    // 发送命令
    const motor_base::CommandSubmitResult result =
        controller_->send_continuous_command(command);
    if (result.status == motor_base::CommandSubmitStatus::ACCEPTED) {
        return true;
    }

    std::cerr << "[RobotMotorSession] submit_impedance_setpoints command rejected: "
              << command_submit_status_name(result.status) << "\n";
    return false;
}
```

#### 获取电机状态

##### `check_health()`：检查电机总线健康

查询底层锁存故障，不消费反馈或重新判断逐轴状态。

``` c++
bool RobotMotorSession::check_health(std::string& error) const
{
    if (!initialized_.load() || !controller_) {
        error = "motors are not initialized";
        return false;
    }
    if (controller_->terminal_fault_latched()) {
        error = "motor controller terminal fault is latched";
        return false;
    }
    error.clear();
    return true;
}
```

##### `refresh_feedback_for_command()`：更新`command`通道电机状态缓存

``` c++
bool RobotMotorSession::refresh_feedback_for_command(std::string& error)
{
    return refresh_feedback(feedback_for_command_, FeedbackChannel::Command, error);
}
```

##### `get_feedback_for_command()`：获取`command`通道电机信息缓存

``` c++
const MotorStateSnapshot& RobotMotorSession::get_feedback_for_command() const noexcept
{
    return feedback_for_command_.snapshot;
}
```

##### `refresh_feedback_for_policy()`：更新`policy`通道电机状态缓存

``` c++
bool RobotMotorSession::refresh_feedback_for_policy(std::string& error)
{
    return refresh_feedback(feedback_for_policy_, FeedbackChannel::Policy, error);
}
```

##### `get_feedback_for_policy()`：获取`policy`通道电机信息缓存

``` c++
const MotorStateSnapshot& RobotMotorSession::get_feedback_for_policy() const noexcept
{
    return feedback_for_policy_.snapshot;
}
```

##### `validate_feedback_timing_for_command()`：

``` c++
bool RobotMotorSession::validate_feedback_timing_for_command(
    std::int64_t  now_ns,
    std::int64_t& feedback_valid_until_ns,
    std::string& error) const
{
    if (!feedback_for_command_.has_feedback) {
        error = "policy motor feedback is not initialized";
        return false;
    }

    const auto timestamp_ns = feedback_for_command_.snapshot.timestamp_ns;
    const std::int64_t deadline_ns =
        timestamp_ns + max_feedback_age_ns_;
    if (timestamp_ns > 0 && now_ns < deadline_ns) {
        feedback_valid_until_ns = deadline_ns;
        error.clear();
        return true;
    }

    error = std::string(timestamp_ns <= 0
                ? "motor feedback timestamp missing: motor_index="
                : "motor feedback expired: motor_index=") +
        std::to_string(feedback_for_command_.oldest_motor_index) +
        ", feedback_age_us=" + std::to_string(robot_base::ns_to_us(
            now_ns - timestamp_ns)) +
        ", max_motor_age_us=" + std::to_string(robot_base::ns_to_us(max_feedback_age_ns_));
    return false;
}
```

### 私有辅助函数

#### `create_controller()`：创建电机控制器

是一个工厂函数：**集中创建通信适配器和具体电机驱动，返回统一基类指针。**

``` c++
std::unique_ptr<motor_base::MotorControllerBase>
RobotMotorSession::create_controller() const
{
    // 创建通信适配器
    auto adapter = std::make_shared<myactua::EthercatAdapterIGH>();
    // 准备驱动配置，再覆盖两类线程选项
    myactua::MyActMotorController::Options controller_options;
    controller_options.rt_thread_options = motor_rt_options_;
    controller_options.background_thread_options = background_thread_options_;
    // 创建并返回具体控制器
    return std::make_unique<myactua::MyActMotorController>(
        std::move(adapter), config_.num_motors, controller_options);
}
```

#### `release_controller()`：释放控制器

负责**关闭控制器、销毁对象，并重置会话状态**。

```c++
void RobotMotorSession::release_controller()
{
    if (controller_) controller_->shutdown();
    controller_.reset();
    rt_started_ = false;
    initialized_.store(false);
    command_feedback_     = {};
    has_command_feedback_ = false;
}
```

**1.停止控制器线程：**

```c++
if (controller_) controller_->shutdown();
```

控制器存在时，底层 `shutdown()` 会：

- 通知 RT 循环退出，并通过 `join()` 等待线程结束。
- 清除实时调度就绪状态。
- 调用驱动停止回调。
- 停止事件分发、状态发布等相关后台线程。

此时控制器对象仍然存在。

**2. 销毁控制器对象：**

``` 
controller_.reset();
```

`controller_` 是 `unique_ptr`，`reset()` 会销毁它持有的对象，并将指针置空。

基类具有虚析构函数，因此会正确执行 `MyActMotorController` 的析构。控制器持有的 adapter 随之释放；当 adapter 的最后一个共享引用消失时，其析构会释放 EtherCAT 主站。

驱动析构也会调用 `shutdown()`；前一步已关闭时，不会重复执行活动线程的停止流程。

**3. 重置生命周期标志**

```c++
rt_started_ = false;
initialized_.store(false);
```

- 会话不再持有已启动的 RT 控制器。
- 会话不再处于初始化成功状态。

**4. 清空命令侧反馈缓存**

```
command_feedback_     = {};
has_command_feedback_ = false;
```

清除旧反馈，并标记缓存无效。后续必须收到新反馈，才能继续使用命令侧反馈接口。

**调用前提很重要：这个函数本身不提交 STOP，也不确认电机停止。** RT 已启动时，外层 `shutdown(request)` 先确认 STOP，或确认满足通信故障释放条件，再调用它；初始化早期失败时也通过它清理资源。调用前还应确保命令生产线程已经退出，避免继续访问正在释放的控制器。

#### `wait_for_discrete_command()`：等待一条已提交的离散命令完成

> 这个函数**只等待结果，不负责提交命令。**

```c++
bool RobotMotorSession::wait_for_discrete_command(
    const motor_base::CommandSubmitResult& request, const char* context)
{
    // 检查命令是否提交成功
    if (request.status != motor_base::CommandSubmitStatus::ACCEPTED) {
        std::cerr << "[RobotMotorSession] " << context << " command rejected: "
                  << command_submit_status_name(request.status) << "\n";
        return false;
    }
    // 输出缺少命令 ID，后面使用 *request.command_id 取出 ID
    if (!request.command_id) {
        std::cerr << "[RobotMotorSession] " << context << " command missing command_id\n";
        return false;
    }
```

- `request`：提交结果，包含是否接受命令及对应的 `command_id`。
- `context`：日志标签，例如 `"stop"`、`"restart"`，便于判断是哪条命令出错。

---

**设置本次等待的截止时间：**使用 `steady_clock`，保证计算经过时间时不受系统日期或时间调整影响。计时从进入本次等待开始，而不是从命令最初提交时开始。

``` c++
     const auto deadline = std::chrono::steady_clock::now() +
            std::chrono::milliseconds(config_.discrete_command_completion_timeout_ms);
```

**在等待截至时间内不断遍历查看命令执行结果：**依据`ControlCommand.command_id`传递给`get_discrete_command_result()`函数查询结果。

``` c++
    for (;;) {
        const auto result = controller_->get_discrete_command_result(*request.command_id);
        switch (result) {
            case motor_base::DiscreteCommandResult::SUCCEEDED:
                return true;
            case motor_base::DiscreteCommandResult::FAILED:
                std::cerr << "[RobotMotorSession] " << context << " command failed\n";
                return false;
            case motor_base::DiscreteCommandResult::UNKNOWN:
                std::cerr << "[RobotMotorSession] " << context << " command result unknown\n";
                return false;
            case motor_base::DiscreteCommandResult::PENDING:
                break;
        }
        if (std::chrono::steady_clock::now() >= deadline) {
            std::cerr << "[RobotMotorSession] " << context
                      << " timed out waiting for command completion\n";
            return false;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
}
```

#### `refresh_feedback()`：从指定通道更新并获取电机状态

获取原始逐轴反馈信息：

``` c++
bool RobotMotorSession::refresh_feedback(FeedbackCache& cache, FeedbackChannel channel, std::string& error)
{
    if (!initialized_.load() || !controller_) {
        error = "policy motor feedback is not initialized";
        return false;
    }

    // 获取原始逐轴反馈信息
    std::array<motor_base::MotorStatusSnapshot, motor_base::kMotorNum> feedback{};
    const bool received = channel == FeedbackChannel::Policy
        ? controller_->try_consume_latest_feedback_for_policy(feedback)
        : controller_->try_consume_latest_feedback_for_command(feedback);
```

处理为 `MotorStateSnapshot`，推理层需要的信息：

``` c++
    if (received) {
        MotorStateSnapshot snapshot;
        snapshot.timestamp_ns    = feedback[0].host_timestamp_ns;
        cache.oldest_motor_index = feedback[0].motor_index;
        for (int i = 0; i < config_.num_motors; ++i) {
            const auto& motor = feedback[static_cast<std::size_t>(i)];
            if (motor.host_timestamp_ns < snapshot.timestamp_ns) {
                snapshot.timestamp_ns    = motor.host_timestamp_ns;
                cache.oldest_motor_index = motor.motor_index;
            }
            snapshot.position_rad[i]   = motor.position_rad;
            snapshot.velocity_rad_s[i] = motor.velocity_rad_s;
            snapshot.torque_percent[i] = motor.torque_percent;
            snapshot.comm_ok[i] = motor.comm_ok;
            snapshot.enabled[i] = motor.enabled;
        }
        
        cache.snapshot = snapshot;
        cache.has_feedback = true;
    }
    if (!cache.has_feedback) {
        error = "policy motor feedback is not initialized";
        return false;
    }
    error.clear();
    return true;
}
```

## `RobotImuSession`：IMU 控制器

### 数据结构

####  `struct AhrsStateSnapshot`：存储 IMU 数据

``` c++
struct AhrsStateSnapshot {
    std::uint64_t sample_timestamp_ns{0};   // IMU 采样时间戳，单位 ns；若 IMU 不提供则与 接受时间 相同
    std::int64_t  receive_timestamp_ns{0};  // IMU 接收时间戳，单位 ns；

    std::array<double, 3> body_ang_vel{0.0, 0.0, 0.0};          // roll_speed, pitch_speed, heading_speed
    std::array<double, 3> euler{0.0, 0.0, 0.0};                 // roll, pitch, heading 
    std::array<double, 3> projected_gravity{0.0, 0.0, -1.0};    // projected_gravity_x,_y,_z 

    bool projected_gravity_valid{false};
};
```

#### `class RobotImuSession`：IMU 控制器

``` c++
class RobotImuSession {
public:
    // 生命周期操作与状态读取须串行；AHRS 回调为单生产者，状态读取为单消费者。
    explicit RobotImuSession(const RobotInterfaceConfig& config);
    ~RobotImuSession();

    RobotImuSession(const RobotImuSession&) = delete;
    RobotImuSession& operator=(const RobotImuSession&) = delete;
	
    // 初始化函数
    bool initialize();
    void deinitialize();
    bool is_initialized() const noexcept { return reader_ != nullptr; }

    // policy/inference 线程独占；true 表示已有缓存，不表示本次有新帧或反馈未过期。
    bool refresh_feedback_for_policy(std::string& error);
    // 仅读取缓存；须先刷新成功，引用在下次刷新或生命周期重置前使用完毕。
    const AhrsStateSnapshot& get_feedback_for_policy() const noexcept;

private:
    // 配置
    imu_base::ReaderConfig config_;

    // 仅在 start 成功后持有；释放前须 stop 并等待回调结束。
    std::unique_ptr<imu_base::IMUReaderBase> reader_;

    // IMU 接收线程生产，仅 policy/inference 线程消费。
    robot_base::SpscLatestChannel<AhrsStateSnapshot> policy_feedback_channel_;
    AhrsStateSnapshot feedback_for_policy_;
    bool has_feedback_for_policy_{false};
};
```

### 构造函数

主要是配置：选取 IMU 的类型以及设备读取路径；如果为串口，则配置 波特率，如果为 CAN，则配置 CAN接口以及 CAN波特率；以及是否实时打印 IMU 数据 和 配置 IMU 线程选项。

``` c++
RobotImuSession::RobotImuSession(const RobotInterfaceConfig& config)
{
    config_.type   = config.imu.type;       // IMU 类型
    config_.device = config.imu.device;     // IMU 设备路径

    config_.baudrate = config.imu.baudrate;             // IMU 串口波特率

    config_.configure_can = config.imu.configure_can;   // 是否配置 CAN 接口
    config_.can_bitrate   = config.imu.can_bitrate;     // IMU CAN 波特率

    config_.print_imu  = config.imu.print_imu;          // 是否打印 IMU 数据
    config_.print_ahrs = config.imu.print_ahrs;         // 是否打印 AHRS 数据
    
    config_.thread_options = config.runtime.imu_reader; // IMU 读取线程选项
}
```

### 析构函数

``` c++
RobotImuSession::~RobotImuSession()
{
    deinitialize();
}
```

### 接口函数

#### `initialize()`：初始化控制器

首先初始化 SPSC 的消息通道：

``` c++
bool RobotImuSession::initialize()
{
    if (is_initialized()) {
        return true;
    }

    // 初始化通道
    policy_feedback_channel_.reset_empty();
    has_feedback_for_policy_ = false;
```

然后配置`IMUReaderBase`，并通过`move`语句给`reader_`：

``` c++
    // 初始化并持有 IMUReaderBase
    std::unique_ptr<imu_base::IMUReaderBase> reader;
	// 依据配置选择 IMU 类型
    switch (config_.type) {
        case imu_base::ReaderType::A100_SERIAL:
            reader = std::make_unique<imu::IMUReader>();
            break;
        case imu_base::ReaderType::XSENS_MTI_CAN:
            reader = std::make_unique<imu::XsensMtiCanReader>();
            break;
        default:
            std::cerr << "[RobotImuSession] Unsupported IMU reader type.\n";
            return false;
    }
	// 设置回调函数：先把数据处理为 AhrsStateSnapshot，然后发布在 policy_feedback_channel_ 通道
    reader->set_ahrs_callback([this](const imu_base::AHRSData& data) {
        AhrsStateSnapshot state;
        state.receive_timestamp_ns = data.receive_timestamp_ns;
        state.sample_timestamp_ns  = data.sample_timestamp_ns;

        state.body_ang_vel = {data.roll_speed, data.pitch_speed, data.heading_speed};
        state.euler = {data.roll, data.pitch, data.heading};
        state.projected_gravity = {data.projected_gravity_x,
                                  data.projected_gravity_y,
                                  data.projected_gravity_z};
        state.projected_gravity_valid = data.projected_gravity_valid;
        policy_feedback_channel_.publish(state);
    });

    if (!reader->start(config_)) {
        std::cerr << "[RobotInterface] IMU start failed.\n";
        reader->stop();
        policy_feedback_channel_.reset_empty();
        return false;
    }

    reader_ = std::move(reader);
    return true;
}
```

### 私有辅助函数

## `PolicySession`：模型推理控制器



是**模型推理与实时控制回路之间唯一的交界层**。它独占一个 ONNX Runtime 会话（含其线程池），把“675/705 维观测数组”变成“12 维原始动作”，并在加载阶段就把所有可能失败、可能分配内存、可能创建线程的动作全部做完，使运行期只剩一次`Run` 。

它属于本仓库已成型的一类“资源域会话”命名——与 RobotMotorSession、RobotImuSession 并列：

| 会话                | 独占资源                   | 生命周期 | 所有者线程    |
| ------------------- | -------------------------- | -------- | ------------- |
| `RobotMotorSession` | EtherCAT 主站 + 电机控制器 | 进程级   | `policy_cmd`  |
| `RobotImuSession`   | CAN 读线程 + 解析器        | 进程级   | `imu_can_rx`  |
| `PolicySession`     | ORT `Env`/`Session`/线程池 | 进程级   | `policy_main` |

三者共同特征：**不可拷贝、独占一类外部资源、单一所有者线程串行调用**。这正是 `Session` 这个词在这里的语义来源，而不是“一次 HTTP 会话”那种短生命周期含义。

### ORT

| 概念                   | 是什么                                                       | 类比            |
| ---------------------- | ------------------------------------------------------------ | --------------- |
| **ONNX**               | 一个**模型交换格式**（`.onnx` 文件），内部是 protobuf：计算图（graph）+ 权重（initializer）+ 算子集版本（opset） | `.o` 目标文件   |
| **ONNX Runtime (ORT)** | 一个**推理引擎**，负责读 `.onnx`、做图优化、分配内存、起线程、执行算子 | 链接器 + 运行时 |

配置对象**按“生命周期由长到短”排：**

``` c++
Ort::Env          	// 进程级：日志、线程池基础设施、EP 注册表      （全局一个）
Ort::SessionOptions // 会话级：线程数、图优化级别、执行模式、EP 选择
Ort::Session      	// 会话级：加载模型 → 图优化 → 内存规划 → 可执行图
    
Ort::RunOptions   	// 单次调用级：本次 Run 的日志级别、terminate 标志
Ort::Value          // 数据级：一个张量（含类型 + shape + 数据指针）
```

#### `Ort::Env`：全局环境对象

`Ort::Env` 是 ONNX Runtime 的**全局环境对象**，可以把它理解为整个 ORT 运行时的“根”或“宿主”。所有其他 ORT 组件（包括 `Session`）都直接或间接地依赖它而存在，它掌管着**进程级别**的日志系统和全局线程池等基础资源。

- **必须是单例，且最先创建**：在一个进程（或一个 JVM 生命周期）中，**最多只能存在一个** `Ort::Env` 实例。并且，**必须先创建 `Ort::Env`，然后才能创建任何 `Session`**。如果尝试创建第二个 Env，通常会返回已有的实例或引发异常。
- **资源的集中管理者**：它持有所有其他 ORT 对象共享的**全局状态**，主要包括**日志记录器（Logger）** 和可选的**全局线程池（Global Thread Pools）**。即使你不做任何配置，创建一个 Env 也会建立默认的日志系统。

##### 日志级别与自定义Logger

可以控制 ORT 输出的日志详细程度。日志级别从低到高包括 `VERBOSE`、`INFO`、`WARNING`、`ERROR` 和 `FATAL`，**默认级别是 `WARNING`**。

``` c++
typedef enum OrtLoggingLevel {
  ORT_LOGGING_LEVEL_VERBOSE,  ///< Verbose informational messages (least severe).
  ORT_LOGGING_LEVEL_INFO,     ///< Informational messages.
  ORT_LOGGING_LEVEL_WARNING,  ///< Warning messages.
  ORT_LOGGING_LEVEL_ERROR,    ///< Error messages.
  ORT_LOGGING_LEVEL_FATAL,    ///< Fatal error messages (most severe).
} OrtLoggingLevel;
```

基本创建：指定日志级别和用于标识的 logid：

``` c++
Ort::Env env(ORT_LOGGING_LEVEL_WARNING, "my_application");
```

如果需要将 ORT 日志接入你自己的日志系统，可以传入一个**自定义的日志函数**：

``` c++
Ort::Env env(ORT_LOGGING_LEVEL_VERBOSE, "my_app", my_logging_function, my_logger_param);
```

##### 全局线程池

|              | 含义                                                        | 类比               |
| ------------ | ----------------------------------------------------------- | ------------------ |
| **intra-op** | 单个算子**内部**并行，比如一个 675×256 的矩阵乘切成多块并行 | 一个部门内多人协作 |
| **inter-op** | 图里**不同节点之间**并行，比如两个独立分支同时算            | 多个部门并行开工   |

默认情况下，每个 `Session` 会创建和管理自己的线程池。但如果你的进程中需要加载**多个模型**，为每个 Session 单独创建线程池会导致线程数量膨胀，引发资源争用。

此时，可以在 `Ort::Env` 层面配置**全局共享线程池**，让所有（或部分）Session 复用同一组线程，从而更精细地控制系统总线程数。

``` c++
Ort::ThreadingOptions tp;
tp.SetGlobalIntraOpNumThreads(4); // 算子内并行线程数
tp.SetGlobalInterOpNumThreads(1); // 算子间并行线程数

// 使用 ThreadingOptions 创建 Env
Ort::Env env(&tp, ORT_LOGGING_LEVEL_WARNING, "my_app");
```

关于线程数设置，有明确的约定：**设为 `0`** 表示让 ORT 根据系统逻辑核心数自动决定；**设为 `1`** 则表示禁用线程池，直接使用调用线程执行。

> 需要注意，全局线程池生效的前提是：后续创建的 `Session` 通过 `SessionOptions::DisablePerSessionThreads()` 显式禁用了其私有线程池。

嵌入式实时控制里的通行做法（本仓库就是这么配的）：

- `intra_op = 1` （或 2，且严格绑核）——避免 ORT 自己起一堆线程和实时线程抢 CPU；
- `inter_op` 保持默认 1，配合`ORT_SEQUENTIAL` 让节点顺序执行；
- 关闭 spinning。

#### `Ort::Session`：控制器对象

```  c++
Ort::Session(env, "policy.onnx", options);
```

这一行内部完成了：

1. **模型加载与解析**：读取 ONNX 或 ORT 格式文件，构建内部计算图。
2. **图优化**：根据配置的优化级别，对计算图进行变换（如常量折叠、算子融合）。
3. **算子 kernel 绑定** ：每个节点绑定到 CPU EP 的具体实现。
4. **内核实例化与内存规划**：为选定的算子创建可执行的内核，并预先分配好内存。

---

**`Ort::Session` 依赖于 `Ort::Env` 对象**。一个常见的陷阱是：如果将 `Ort::Env` 声明在函数内部，当函数返回时，`Env` 会被销毁，而返回的 `Session` 所依赖的底层资源也随之失效，导致后续调用 `Run()` 时发生 **Segmentation Fault**。因此，**必须确保 `Ort::Env` 的生命周期长于所有依赖它的 Session**。

##### `TypeInfo`：获取 Type 信息

`session_.Get(Input/Output)TypeInfo(0)` 返回`Ort::TypeInfo` ，里面有两层信息：

``` c++
type.GetONNXType() == ONNX_TYPE_TENSOR     // 是不是张量（也可能是序列/映射）
  
const auto info = type.GetTensorTypeAndShapeInfo();
info.GetElementType() == FLOAT             // dtype 是不是 float32
info.GetShape()                            // 形状，动态维是 -1
```

##### `GetInput(Output)NameAllocated()`：获取端口名

ORT 老 API 是`GetInputName(0, allocator)` ，返回`char*` ， 内存由 allocator 拥有，调用方不知道何时释放 ——容易泄漏，也容易误 free。新 API 是`GetInputNameAllocated` ，返回`AllocatedStringPtr` （本质是`unique_ptr<char[]>` ）， 析构自动释放 。

代码里`.get()` 取出裸指针，赋给`std::string` —— 拷贝一份 ，然后`AllocatedStringPtr` 临时对象立刻析构，内存释放。这一步是安全的关键。

``` c++
impl_->input_name  = impl_->ort_session_.GetInputNameAllocated(0, allocator).get();
impl_->output_name = impl_->ort_session_.GetOutputNameAllocated(0, allocator).get();
```

##### `Run()`：运行模型推理

``` c++
std::vector<Ort::Value> Run(
    const RunOptions& run_options,	  // 通常传 Ort::RunOptions{nullptr} 表示默认配置
    
    const char* const* input_names,   // 输入名称数组：必须与模型输入名严格匹配
    const Value* input_values,        // 输入数据数组：顺序必须与 input_names 一一对应
    size_t input_count,               // 输入数量
    
    const char* const* output_names,  // 输出名称数组
    const Value* output_values,       // 输入数据数组：顺序必须与 input_names 一一对应
    size_t output_count,              // 输出数量
);
```



#### `Ort::SessionOptions`：配置容器

`SessionOptions` 是一个**轻量级的配置容器**，它本身不执行任何计算，只在 `Session` 的**构造阶段**被读取和使用。Session 创建完毕后，`SessionOptions` 的使命就基本结束了。

关键原则是：**它只影响 Session 的构建过程，不影响运行时的行为**。例如，你不能通过修改一个已存在的 `SessionOptions` 来改变一个已在运行的 Session 的线程数。

> `SessionOptions` 的配置项可以按目的分为几个核心维度。**除非你对某个改动有明确的把握，否则建议保留默认的优化设置**，因为 ORT 的默认值已经针对通用场景做了良好调优。

##### 执行提供器

这是决定**模型跑在什么硬件上**的首要配置。`SessionOptions` 允许你按**优先级顺序**追加多个 EP，ORT 会将计算图的节点分配给列表中靠前的、且能支持该算子的 EP。

在 C++ 中，通过 `AppendExecutionProvider` 系列方法添加：

```c++
#include <onnxruntime_cxx_api.h>

Ort::SessionOptions options;
options.AppendExecutionProvider_CUDA(0); // 优先使用 GPU 0
// CPU 作为隐式回退，通常无需显式添加
```

一个常见的策略是将最快的硬件 EP（如 CUDA、TensorRT）放在最前，让 CPU 作为最终的“安全网”。

##### 图优化

ORT 会在加载模型时对计算图进行变换，以提升运行效率。`GraphOptimizationLevel` 控制优化强度。

| 级别                  | 说明                                                         |
| :-------------------- | :----------------------------------------------------------- |
| `ORT_DISABLE_ALL`     | 关闭所有优化                                                 |
| `ORT_ENABLE_BASIC`    | 基础优化：常量折叠、冗余节点消除等                           |
| `ORT_ENABLE_EXTENDED` | 在基础之上，增加复杂的算子融合（如 Conv+BN、Gemm+Activation） |
| `ORT_ENABLE_ALL`      | **生产环境推荐**：启用所有优化，包括布局变换等               |

代码示例：
```c++
// 2. 图优化：生产环境启用全部
options.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_ALL);
```

##### 线程配置与执行模式

ORT 的线程模型围绕两个概念：**算子内并行**（Intra-op）与**算子间并行**（Inter-op）。

| 配置项              | 含义                         | 调优建议                                                     |
| :------------------ | :--------------------------- | :----------------------------------------------------------- |
| `IntraOpNumThreads` | 单个算子内部并行化的线程数   | 通常在 **2 到 4** 之间较优，过多会导致争用。设为 `0` 由 ORT 自动决定，设为 `1` 则禁用线程池，使用调用线程。 |
| `InterOpNumThreads` | 同时执行多个独立算子的线程数 | 在默认的**顺序执行模式**下通常设为 `1` 即可；仅在启用并行执行模式时才有意义。 |

此外，`ExecutionMode` 控制算子间的调度策略：`ORT_SEQUENTIAL`（默认，顺序执行）或 `ORT_PARALLEL`（在可能时并行执行独立算子）。并行模式可能提升吞吐，但也引入更多不确定性。

``` c++
// 3. 线程：算子内并行 4 线程，算子间顺序
options.SetIntraOpNumThreads(4);
options.SetInterOpNumThreads(1);
```

ORT 有`SEQUENTIAL` 和`PARALLEL` 两种执行模式。`PARALLEL` 会把图切分成多个流并行跑，需要 inter-op 线程池， 执行顺序不确定 。实时控制要的是 可预测 ：同样的输入，每次耗时分布应该稳定。并行执行会让最坏耗时变长（线程同步开销），所以这里必须选顺序执行。

``` c++
typedef enum ExecutionMode {
  ORT_SEQUENTIAL = 0,
  ORT_PARALLEL = 1,
} ExecutionMode;

options.SetExecutionMode(ExecutionMode::ORT_SEQUENTIAL);
```

ORT 线程池在等任务时有两种等待方式：

- **允许自旋（默认）** ：线程在循环里反复检查任务队列，占满 CPU，延迟极低但 烧核 ；
- 禁止自旋 ：线程睡眠在 futex/条件变量上，被唤醒才干活，延迟略高但 不占 CPU 。

在 RK3588 这种“策略跑在 CPU4，电机控制跑在 CPU7（FIFO80）”的布局里，如果 ORT 的 worker 在 CPU5 上自旋，就会：

- 拉高整板功耗和温度；
- 与实时线程竞争内存带宽和 LLC；
- 在核数紧张时直接被调度器判为“抢占者”。

> 实时系统里，自旋等待是用 CPU 换延迟；当你不是唯一用户时，这笔交易通常不划算。
>

``` c++
// 4. 进阶：开启自旋以降低延迟（可选）
options.AddConfigEntry("session.intra_op.allow_spinning", "0");  // "0" 为关闭自旋
```

**配置线程亲和性：**

``` c++
// ORT affinity 使用从 1 开始的编号，Linux CPU ID 从 0 开始。
const std::string cpu = std::to_string(threading.onnx_worker_cpu_id + 1);
options.AddConfigEntry(
    kOrtSessionOptionsConfigIntraOpThreadAffinities, cpu.c_str());
```



##### 内存优化

ORT 通过两种机制来优化内存分配：

- **`EnableCpuMemArena`**（默认 `true`）：启用 CPU 内存池。内存被池化复用，减少分配开销，但在多线程下可能增加峰值内存。
- **`EnableMemoryPattern`**（默认 `true`）：在首次运行时记录内存分配模式，供后续相同形状的输入复用，加速执行。

**何时需要关闭？** 如果你的模型**输入形状变化很大**（如动态 batch size），内存模式可能不再匹配，导致额外的开销或内存增长。此时可以考虑将 `EnableMemoryPattern` 设为 `false`，以空间换稳定。

##### 日志、性能分析与模型导出

- **日志**：`SetSessionLogId` 和 `SetSessionLogSeverityLevel` 可以覆盖 `Env` 级别的日志设置，为特定 Session 打上标签并控制输出详细程度。
- **性能分析**：`EnableProfiling` 开启后，ORT 会生成 JSON 格式的性能追踪文件，是定位算子级瓶颈的关键工具。
- **导出优化后的模型**：通过 `SetOptimizedModelFilePath`，可以将图优化后的模型保存下来。后续直接用这个文件创建 Session，可以**跳过优化步骤，显著缩短加载时间**。配合 `session.save_model_format=ORT`，还可以保存为体积更小的 `.ort` 格式。

``` c++
// 5. 导出优化后的模型，加速后续加载
options.SetOptimizedModelFilePath("optimized_model.onnx");

// 使用 options 构造 Session (options 此后不再影响该 Session)
Ort::Session session(env, "model.onnx", options);
```

#### `Ort::Value`：通用数据容器

`Ort::Value` 是 ONNX Runtime C++ API 中用于封装所有输入/输出数据的**通用容器**。它是对底层 C API `OrtValue` 的 RAII 包装，本质上是 ORT 推理管线与 C++ 数据之间的**唯一数据载体**。

在 ORT 的 C++ 接口中，无法直接将一个 `std::vector` 或原始指针传给 `Session::Run`。所有数据都必须先被“装入” `Ort::Value` 这个信封中，ORT 才能识别和处理。`Session::Run` 的返回值，也是一组 `Ort::Value`。这个“信封”可以容纳多种 ONNX 数据类型，最常见的是**张量（Tensor）**，但也支持**序列（Sequence）**和**映射（Map）**。

##### 创建方式

创建张量有两种根本不同的方式，核心区别在于**内存由谁分配、由谁释放**。

**方式一：ORT 分配内存（推荐用于输入数据）**

使用 `Ort::Value::CreateTensor<T>(memory_info, shape, shape_len)`。ORT 会根据你给定的形状和类型，自行分配内存。创建后，你通过 `GetTensorMutableData<T>()` 获取指针，再将数据**拷贝**进去。

```c++
// 创建由 ORT 管理内存的张量
auto tensor = Ort::Value::CreateTensor<float>(memory_info, shape.data(), shape.size());

float* data = tensor.GetTensorMutableData<float>();
std::copy(input_vector.begin(), input_vector.end(), data); // 将数据拷贝进去
```

这种方式下，**内存的生命周期完全由 `Ort::Value` 自身管理**，你无需干预释放，是最安全、最省心的选择。

**方式二：包裹用户内存（零拷贝，但责任自负）**

``` c++
//                                       指向用户内存的指针
Ort::Value::CreateTensor<T>(memory_info, data_ptr, data_size, shape, shape_len)
```

这种方式**不会拷贝数据**，而是直接将 `Ort::Value` 指向你提供的内存缓冲区。ORT 不拥有这块内存，只是包一层元数据（dtype、shape、strides）交给`Run` 。这就是所谓 zero-copy / user-provided buffer ：输入数据不需要在 ORT 内部再拷一份。

这里有一条必须遵守的铁律：**你提供的内存，其生命周期必须长于所有引用它的 `Ort::Value`**。`Ort::Value` 的析构**不会**释放这块用户内存。如果 `Ort::Value` 仍然存活，而你提前释放了底层数据，后续推理就会访问无效内存。

这种方式适合数据已经驻留在特定内存（如 GPU 显存、预分配的缓冲区）中，需要**避免拷贝开销的场景**。

##### 生命周期与所有权

`Ort::Value` 的设计围绕**移动语义（Move Semantics）** 和**引用计数**展开，理解这一点能避免许多常见错误。

**不可拷贝：**`Ort::Value` **没有可用的拷贝构造函数**。这意味着你不能用 `auto v2 = v1;` 来“复制”一个 `Ort::Value`。这从根本上防止了底层句柄被意外重复释放。

**按值传递，利用移动语义**：既然不可拷贝，那么如何传递 `Ort::Value`？答案是**按值传递（pass by value）**。`Ort::Value` **支持移动构造和移动赋值**，因此在函数间返回或传递时，资源所有权会被高效地“移动”过去，而不是复制。

一个典型的错误模式是试图返回 `Ort::Value` 的引用：`Ort::Value& func()`。由于 `CreateTensor` 返回的是一个临时对象，返回其引用会导致悬垂引用（dangling reference），是**未定义行为**。正确的方式是直接按值返回。

**引用计数保障安全共享**：在某些内部实现中，`Ort::Value` 的底层资源是引用计数的。虽然不能拷贝 `Ort::Value` 对象本身，但如果你通过某种方式持有多个指向同一底层资源的句柄，引用计数会确保资源在所有引用都消失后才被释放。不过，在常规使用中，遵循“移动而非拷贝”的原则就足够了。

##### 完整示例

``` c++
#include <onnxruntime_cxx_api.h>
#include <vector>

// 假设 session 已创建，且已知输入名称为 "input"
std::vector<float> input_data    = {1.0f, 2.0f, 3.0f, 4.0f};
std::vector<int64_t> input_shape = {1, 4}; // batch=1, features=4

auto memory_info = Ort::MemoryInfo::CreateCpu(
    OrtArenaAllocator, OrtMemTypeDefault);

// 创建由 ORT 管理内存的输入张量
auto input_tensor = Ort::Value::CreateTensor<float>(
    memory_info, input_shape.data(), input_shape.size());

// 将数据拷贝到 ORT 管理的内存中
float* tensor_data = input_tensor.GetTensorMutableData<float>();
std::copy(input_data.begin(), input_data.end(), tensor_data);

// 准备运行参数
const char* input_names[] = {"input"};
const char* output_names[] = {"output"};

// Run 接收 Ort::Value 数组的指针
auto output_tensors = session.Run(
    Ort::RunOptions{nullptr},
    input_names, &input_tensor, 1,   // 输入
    output_names, 1                  // 输出
);

// 访问输出数据
float* output_data = output_tensors[0].GetTensorMutableData<float>();
```

#### `Ort::MemoryInfo::CreateCpu()`：内存分配

| 参数                | 含义                                                         |
| ------------------- | ------------------------------------------------------------ |
| `OrtDevice::CPU`    | 内存所在设备                                                 |
| `OrtArenaAllocator` | 分配器类型：arena（内存池，一次大块分配、内部切分，避免频繁 malloc） |
| `OrtMemTypeDefault` | 用途：普通输入输出（对比 `OrtMemTypeCPUInput` 用于某些 EP 的“主机侧输入”） |

``` c++
inline MemoryInfo MemoryInfo::CreateCpu(OrtAllocatorType type, OrtMemType mem_type) {
  OrtMemoryInfo* p;
  ThrowOnError(GetApi().CreateCpuMemoryInfo(type, mem_type, &p));
  return MemoryInfo(p);
}
```

### 数据结构

#### `struct PolicyInferenceResult`：单次推理结果

``` c++
struct PolicyInferenceResult {
    std::array<float, kDof> raw_action{};   // 模型输出原始值
    std::int64_t inference_start_ns{0};     // 推理开始时间戳
    std::int64_t inference_end_ns{0};       // 推理结束时间戳
};
```

#### `struct PolicySession::Impl`：保存会话持久状态

```  c++
struct PolicySession::Impl {
    Ort::Env env{ORT_LOGGING_LEVEL_WARNING, "robot_policy"};
    Ort::Session ort_session_{nullptr};
    Ort::RunOptions run_options;
    std::string input_name, output_name;
    const char* input_names[1]{nullptr};
    const char* output_names[1]{nullptr};
    std::size_t input_size{0};
    PolicyObservation input_buffer{};        // 705 容量
    std::array<float, kDof> output_buffer{}; // 12
    Ort::Value input_tensor{nullptr};
    Ort::Value output_tensor{nullptr};
};
```

`pimpl` 在这里承担三件事：

- 头文件不暴露 ORT 。`policy_session.hpp` 只 include`policy_observation_config.hpp` 和标准库；任何包含它的翻译单元（如`robot_interface.hpp` ）都不需要`onnxruntime_cxx_api.h` 的 include 路径和宏定义。这是 CMake 里把`ONNXRuntime::onnxruntime` 设为 PRIVATE 链接的前提。
- `is_loaded()` 语义天然成立 ：`impl_ == nullptr` 就是未加载，不需要额外的 bool 标志去和真实状态同步。
- `shutdown()` 退化为`impl_.reset()` ：ORT 的线程池在`Ort::Session` 析构时由 ORT 自己 join，本模块不需要维护任何线程句柄。
命名上`ort_session_` 带下划线后缀，是为了与类名`PolicySession` 区分——避免读代码时把`impl_->session` 误认为“策略会话自身”。

### 接口函数

| 成员                      | 语义                                            | 失败表现                            |
| ------------------------- | ----------------------------------------------- | ----------------------------------- |
| `load(config, threading)` | 一次性初始化，内部自带 `shutdown()`，可重复调用 | 返回 `false`，原因在 `last_error()` |
| `shutdown()`              | 释放 `Impl`（连带 ORT 会话与线程池）            | 幂等，无异常                        |
| `is_loaded()`             | 只判断 `impl_ != nullptr`                       | 不产生副作用                        |
| `infer(obs, result)`      | 热路径，单次推理                                | 返回 `false`，原因在 `last_error()` |
| `last_error()`            | 返回 `const std::string&`，**noexcept**         | 热路径零拷贝                        |

#### `load()`：加载模型

`load` 的本质，是**把“所有可能失败、可能阻塞、可能分配内存、可能创建线程”的事情**，从 50 HZ 的控制周期里，全部搬到启动期的一次性初始化里做完。做完之后，`infer` 才能是三十行的纯热路径。

---

先`shutdown()` ：让`load` 可以重复调用（reload 场景）。不先释放旧会话就直接`make_unique<Impl>` 覆盖，旧线程池的析构时机就变成隐式行为，容易在“重载模型”时出现两个会话短暂共存、线程数翻倍的问题。`impl_.reset()` 会析构整个`Impl` ——包括`Ort::Session` 、`Ort::Env` 、两个`Ort::Value` 。ORT 的线程池在`Ort::Session` 析构时由 ORT 自己 join。

> 对应知识点 ：RAII。`shutdown()` 是显式版，析构函数是隐式版，两者都走`impl_.reset()` ，行为一致。

``` c++
bool PolicySession::load(const PolicyConfig& config,
                         const RuntimeThreadingConfig& threading)
{
    shutdown();
    last_error_.clear();
```

---

**进行参数校验**：

``` c++
    if (threading.onnx_intra_op_threads != 1 && threading.onnx_intra_op_threads != 2) {
        last_error_ = "ONNX intra-op threads must be 1 or 2";
        return false;
    }

	// intra_op_threads 的数量
    const bool dual = threading.onnx_intra_op_threads == 2;

    if (dual && (threading.policy_main.cpu_ids.size() != 1 ||
                 threading.onnx_worker_cpu_id < 0 ||
                 threading.onnx_worker_cpu_id >= CPU_SETSIZE ||
                 threading.policy_main.cpu_ids[0] == threading.onnx_worker_cpu_id)) {
        last_error_ = "two-thread ONNX mode requires distinct main and worker CPUs";
        return false;
    }
```

两个设计决策：

1. 只允许 1 或 2，不是`>= 1` 。为什么？因为超过 2 个 intra-op 线程在 RK3588 这种 8 核板子上会挤占实时核，而且`verify_onnx_workers` 的核验逻辑是“恰好 1 个 worker”，超出就得重写归因逻辑。 限制取值范围，比写一个通用但没人用的实现更工程化。

2. 双线程必须显式指定两个不同 CPU 。`cpu_ids.size() != 1` 意味着主线程必须恰好绑 1 个核——否则“worker 和 main 不同核”这个约束无法表达。

> 启动期“快速失败（fail fast）”。在碰任何系统资源之前把非法配置拒掉，错误信息明确到具体约束。

---

**构建 CPU 集合`cpu_set_t`：**

``` c++
    cpu_set_t main_mask{};
    if (!threading.policy_main.cpu_ids.empty() &&
        !cpu_mask(threading.policy_main.cpu_ids, main_mask, last_error_)) {
        return false;
    }

    cpu_set_t worker_mask{};
	// 在构造 ORT 对象前记录基线，准备、模型加载和核验期间不得启动其他后台线程。
    std::set<pid_t> tasks_before;
    if (dual) {
        CPU_SET(threading.onnx_worker_cpu_id, &worker_mask);
        if (!list_task_ids(tasks_before, last_error_)) return false;
    }
```

`list_task_ids` 枚举`/proc/self/task/` ，得到当前进程的所有线程的 TID 。在`Ort::Session` 构造和`warm_up()` 之后，再枚举一次， 差集 就是“ORT 新建的线程”。然后逐个核验它们的 CPU 亲和性。没有基线，就无法区分“ORT 起的线程”和“你自己起的线程” ，归因就失败了。

---

**获取观测维度 + 校验模型后缀：**

``` c++
    // 和 observation_size 一致
	const std::size_t input_size = policy_observation::observation_size(config.gait.enabled);

    if (std::filesystem::path(config.model_path).extension() != ".onnx") {
        last_error_ = "policy model path must name an .onnx file";
        return false;
    }
```

---

**设置`SessionOptions`：**

为什么不用`sched_setaffinity` 自己绑 ：ORT 的线程由 ORT 创建，你拿不到 TID 就无法在创建时绑定；只能通过 ORT 的配置项让它在创建时自己绑。核验则是事后用`/proc` 检查—— “让它自己配 + 事后核验”是处理第三方线程池的标准套路 。

``` c++

try {
        Ort::SessionOptions options;
        // 设置 intra-op 线程数
        options.SetIntraOpNumThreads(threading.onnx_intra_op_threads);
        // 设置执行模式为串行
        options.SetExecutionMode(ExecutionMode::ORT_SEQUENTIAL);
        // 设置图优化级别为所有优化
        options.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_ALL);
        // 禁用 intra-op 线程自旋等待
        options.AddConfigEntry("session.intra_op.allow_spinning", "0");
        options.AddConfigEntry("session.inter_op.allow_spinning", "0");
        // 设置 intra-op 线程亲和性
        if (dual) {
            // ORT affinity 使用从 1 开始的编号，Linux CPU ID 从 0 开始。
            const std::string cpu = std::to_string(threading.onnx_worker_cpu_id + 1);
            options.AddConfigEntry(
                kOrtSessionOptionsConfigIntraOpThreadAffinities, cpu.c_str());
        }
```

---

**构造`Impl` 与`Ort::Session`**：

``` c++
        impl_ = std::make_unique<Impl>();
        impl_->ort_session_ = Ort::Session(impl_->env, config.model_path.c_str(), options);
		// 端口校验
        if (impl_->ort_session_.GetInputCount()  != 1 ||
            impl_->ort_session_.GetOutputCount() != 1) {
            last_error_ = "ONNX policy requires exactly one input and one output";
            shutdown();
            return false;
        }
```

---

**校验模型输入和输出端口，并获取端口名：**

ORT 老 API 是`GetInputName(0, allocator)` ，返回`char*` ， 内存由 allocator 拥有，调用方不知道何时释放 ——容易泄漏，也容易误 free。新 API 是`GetInputNameAllocated` ，返回`AllocatedStringPtr` （本质是`unique_ptr<char[]>` ）， 析构自动释放 。代码里`.get()` 取出裸指针，赋给`std::string` —— 拷贝一份 ，然后`AllocatedStringPtr` 临时对象立刻析构，内存释放。这一步是安全的关键。

``` c++
        // 校验端口输入、输出
		std::string port_error;
        if (!validate_port(impl_->ort_session_.GetInputTypeInfo(0),
                           {1, static_cast<int64_t>(input_size)},
                           "input", port_error) ||
            !validate_port(impl_->ort_session_.GetOutputTypeInfo(0),
                           {1, static_cast<int64_t>(kDof)},
                           "output", port_error)) {
            last_error_ = port_error;
            shutdown();
            return false;
        }

		// 获取端口名
	    Ort::AllocatorWithDefaultOptions allocator;
        impl_->input_name  = impl_->ort_session_.GetInputNameAllocated(0, allocator).get();
        impl_->output_name = impl_->ort_session_.GetOutputNameAllocated(0, allocator).get();
		// C 风格
		impl_->input_names[0]  = impl_->input_name.c_str();
        impl_->output_names[0] = impl_->output_name.c_str();
```

---

**预分配张量(`Ort::Value`)：** **零热路径分配** 的核心。

> 如何避免推理时的数据拷贝？用 user-provided buffer 创建`Ort::Value` ，输入侧直接写、输出侧直接读，不经过 ORT 的 allocator。

``` c++
        const std::array<int64_t, 2>     input_shape{1 , static_cast<int64_t>(input_size)};
        constexpr std::array<int64_t, 2> output_shape{1, static_cast<int64_t>(kDof)};

        const auto memory = Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault);

        impl_->input_tensor = Ort::Value::CreateTensor<float>(
            memory, impl_->input_buffer.data(), input_size,
            input_shape.data(), input_shape.size());
        impl_->output_tensor = Ort::Value::CreateTensor<float>(
            memory, impl_->output_buffer.data(), impl_->output_buffer.size(),
            output_shape.data(), output_shape.size());
        impl_->input_size = input_size;
		// 预热
        if (!warm_up()) {
            shutdown();
            return false;
        }
    } catch (const std::exception& e) {
        last_error_ = "failed to load ONNX policy: " + std::string(e.what());
        shutdown();
        return false;
    }
```

**线程校验：**

``` c++
    if (dual) {
        const std::string error =
            verify_onnx_workers(main_mask, worker_mask, tasks_before);
        if (!error.empty()) {
            last_error_ = error;
            shutdown();
            return false;
        }
    }
    return true;
}
```

#### `shutdown()`：关闭控制器

``` c++
void PolicySession::shutdown()
{
    impl_.reset();
}
```

####  `infer()`：运行推理

``` c++
bool PolicySession::infer(const PolicyObservation& observation,  // 前 impl_->input_size 个有效
                          PolicyInferenceResult&   result)
{
    if (!is_loaded()) {
        last_error_ = "policy is not loaded";
        return false;
    }
    // 记录本次推理开始时间戳
    result.inference_start_ns = robot_base::monotonic_now_ns();
    try {
        // 首先检验观测是否为有限值，如果满足条件则继续推理
        if (!std::all_of(observation.begin(), observation.begin() + impl_->input_size,
                         [](float x) { return std::isfinite(x); })) {
            result.inference_end_ns = robot_base::monotonic_now_ns();
            last_error_ = "policy input contains non-finite value";
            return false;
        }

        // 复制观测到输入缓冲区
        std::copy_n(observation.begin(), impl_->input_size, impl_->input_buffer.begin());
        // 运行推理
        impl_->ort_session_.Run(impl_->run_options,
                           impl_->input_names, &impl_->input_tensor, 1,
                           impl_->output_names, &impl_->output_tensor, 1);
        // 复制推理结果到输出缓冲区
        std::copy(impl_->output_buffer.begin(), impl_->output_buffer.end(), result.raw_action.begin());
    } catch (const std::exception& e) {
        result.inference_end_ns = robot_base::monotonic_now_ns();
        last_error_ = "ONNX inference failed: " + std::string(e.what());
        return false;
    }
    // 记录本次推理结束时间戳
    result.inference_end_ns = robot_base::monotonic_now_ns();
    // 检验推理结果是否为有限值
    if (!std::all_of(result.raw_action.begin(), result.raw_action.end(),
                     [](float x) { return std::isfinite(x); })) {
        last_error_ = "policy output contains non-finite value";
        return false;
    }
    last_error_.clear();
    return true;
}
```



### 私有辅助函数

#### `validate_port()`：检查模型端口

> 模型上线前怎么检查端口？ 加载后读`GetInputTypeInfo` ，校验 dtype、shape、数量。

onnx 有如下类型：

``` c++
#include"onnxruntime_c_api.h"

// Synced with onnx TypeProto oneof
typedef enum ONNXType {
  ONNX_TYPE_UNKNOWN,
  ONNX_TYPE_TENSOR,
  ONNX_TYPE_SEQUENCE,
  ONNX_TYPE_MAP,
  ONNX_TYPE_OPAQUE,
  ONNX_TYPE_SPARSETENSOR,
  ONNX_TYPE_OPTIONAL
} ONNXType;
```

具体实现代码：

``` c++
bool validate_port(const Ort::TypeInfo& type,
                   const std::vector<int64_t>& expected,
                   const char* role, std::string& error)
{
    // 必须是 tensor 类型
    if (type.GetONNXType() != ONNX_TYPE_TENSOR) {
        error = std::string("ONNX ") + role + " must be a tensor";
        return false;
    }
    // 获取 tensor 的 type 和 shape
    const auto info = type.GetTensorTypeAndShapeInfo();
    if (info.GetElementType() != ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT) {
        error = std::string("ONNX ") + role + " must be float32";
        return false;
    }
    const auto shape = info.GetShape();
    // Model metadata may declare a dynamic batch; runtime tensors use batch 1.
    if (shape.size() != expected.size() ||
        (shape[0] != expected[0] && shape[0] != -1) ||
        !std::equal(shape.begin() + 1, shape.end(), expected.begin() + 1)) {
        std::ostringstream out;
        out << "ONNX " << role << " shape mismatch: expected [";
        for (std::size_t i = 0; i < expected.size(); ++i) {
            if (i) out << ',';
            out << expected[i];
        }
        out << "], got [";
        for (std::size_t i = 0; i < shape.size(); ++i) {
            if (i) out << ',';
            out << shape[i];
        }
        out << ']';
        error = out.str();
        return false;
    }
    return true;
}
```

#### `warm_up()`：预热模型

> 为什么检查输出有限性：零输入下输出是 NaN/Inf，通常意味着：模型权重里有 NaN、某些层对零输入做了`log(0)` /`1/x` 、或者量化反量化有溢出。 这类问题在真机上表现为“策略一启动就抽风”，在这里拦下来价值极大。

``` c++
bool PolicySession::warm_up()
{
    try {
        // This happens before any motor or IMU startup, outside the control loop.
        for (int i = 0; i < 20; ++i) {
            impl_->ort_session_.Run(impl_->run_options,
                                    impl_->input_names,
                                   &impl_->input_tensor,
                                    1,
                                   impl_->output_names,
                                  &impl_->output_tensor, 
                                   1);
        }
        if (!std::all_of(impl_->output_buffer.begin(),
                         impl_->output_buffer.end(),
                         [](float x) { return std::isfinite(x); })) {
            last_error_ = "ONNX warmup output contains non-finite value";
            return false;
        }
    } catch (const Ort::Exception& e) {
        last_error_ = "ONNX warmup failed: " + std::string(e.what());
        return false;
    }
    return true;
}
```

##### `verify_onnx_workers()`：校验`worker`

``` c++
```



## `RobotInterface`：顶层编排者

它不实现任何算法，只负责把「配置 → 会话 → 处理器 → 策略运行时 → 命令线程」按正确顺序组装起来，并对外暴露一个极窄的驱动面：`initialize()` /`policy_step()` /`shutdown()` 。

### 前置声明

``` c++
class ActionProcessor;
class ObservationBuilder;
```

这两个类型只在 .cpp 里使用（作为`unique_ptr` 的完整类型），头文件不需要它们的定义。

> 这是**典型的编译期解耦手法**——改`ActionProcessor` 的成员不会触发所有包含`robot_interface.hpp` 的翻译单元重编。

### 数据结构

#### `PolicyStepPhase`：策略的状态机

推理状态：

``` c++
private:
    enum class PolicyStepPhase : std::uint8_t {
        Idle,
        Precheck,
        SensorSnapshot,
        Observation,
        Inference,
        PostInference,
        Publish,
    };

	// 阶段诊断仅由控制线程维护和读取。
    PolicyStepPhase policy_step_phase_{PolicyStepPhase::Idle};	// 当前推理状态
    std::int64_t 	policy_step_phase_started_ns_{0};			// 本次推理开始时间
```

#### `enum ShutdownResult`：电机关闭结果

``` c++
enum class ShutdownResult {
    Confirmed,              // stop 命令执行成功
    ReleasedWithCommLoss,   // stop 命令执行失败且通信故障 下 控制器释放
    RetryRequired,          // stop 命令执行失败但通信正常，需重试
};
```

### 构造函数

**只保存配置，不做任何 I/O**。

``` c++
/* 保存外部传入的接口配置，后续由初始化函数按模块使用。 */
RobotInterface::RobotInterface(RobotInterfaceConfig config)
    : config_(std::move(config)),
      motor_session_(config_),
      imu_session_(config_)
{
}
```

### 析构函数

析构函数**只给一次机会** shutdown；`RetryRequired` 则 `std::terminate`。析构函数已经是保底路径，必须直接`terminate`。

``` c++
/* 析构仅尝试关闭一次；未获准释放时立即终止进程。 */
RobotInterface::~RobotInterface() noexcept {
    if (shutdown() == ShutdownResult::RetryRequired) {
        std::fputs("[RobotInterface] Fatal: destructor shutdown failed; "
                   "STOP not confirmed. Terminating process.\n", stderr);
        std::fflush(stderr);
        std::terminate();
    }
}
```

这是有意的安全取舍：STOP 未确认就销毁对象，等于把驱动器留在未知状态。与其静默地"尽力而为"，不如让进程明确死亡。调用方（如`policy_test` ）则可以在析构前显式循环重试`shutdown()` 。

### 接口函数

#### `initialize()`：初始化

##### 构建映射  / `processor`

``` c++
/* 编排机器人完整运行态：电机、策略、IMU 和站立姿态复位。 */
bool RobotInterface::initialize() {

    if (!initialize_processors()) {
        shutdown();
        return false;
    }
```

##### 加载策略模型

``` c++
    /* 模型 load/warmup、ORT worker 校验和内存锁定发生在电机、IMU 或
    recorder 线程启动之前，保证新增 TID 可归因且失败时不会触碰电机 */
    if (!policy_session_.load(config_.policy, config_.runtime)) {
        std::cerr << "[RobotInterface] load_policy failed: "
                  << policy_session_.last_error() << "\n";
        shutdown();
        return false;
    }
```

##### 配置线程运行环境（锁页）

> 关键意图： 策略加载和内存锁页都在电机/IMU 线程启动之前完成 ，这样失败时不会碰硬件，也避免新线程分配 TLB/栈页干扰 EtherCAT 实时性。`shutdown()` 则是严格逆序：先`request_stop()` → 停 worker → 电机 shutdown → 收尾记录 → 关 policy → 关 recorder → 关 IMU。

``` c++
    // 进程/主线程运行环境：模型就绪后、其他线程和硬件启动前完成。
    if (config_.runtime.require_process_memory_lock) {
        // 解决 MCL_FUTURE 在创建线程时一次性填充并锁定整个默认栈，
        // 拉长 EtherCAT 启动收发交接空档并导致失同步的问题。
        // 按需锁页，时序敏感线程仍在进入业务循环前预触碰所需栈页。
        if (::mlockall(MCL_CURRENT | MCL_FUTURE | MCL_ONFAULT) != 0) {
            const int saved_errno = errno;
            std::cerr << "[RobotInterface] mlockall(MCL_CURRENT | MCL_FUTURE | MCL_ONFAULT) "
                      << "failed: errno=" << saved_errno << " ("
                      << std::strerror(saved_errno)
                      << "). Check RLIMIT_MEMLOCK and CAP_IPC_LOCK.\n";
            shutdown();
            return false;
        }

        const int prefault_error =
            robot_base::prefault_current_thread_stack(
                config_.runtime.policy_main.stack_prefault_bytes);
        if (prefault_error != 0) {
            std::cerr << "[RobotInterface] policy_main stack prefault after "
                      << "mlockall failed: errno=" << prefault_error << " ("
                      << std::strerror(prefault_error)
                      << "); maximum 1 MiB and valid page size required\n";
            shutdown();
            return false;
        }
    }
```

##### 启动日志记录

``` c++
    // 日志生命周期：按已校验的观测维度启动独立记录器。
    if (config_.recorder.enabled) {
        const auto observation_size = policy_observation::observation_size(config_.policy.gait.enabled);
        if (!inference_recorder_.start(config_.recorder,
                                       observation_size,
                                       config_.runtime.background)) {
            std::cerr << "[RobotInterface] failed to open inference log: "
                      << inference_recorder_.last_error() << "\n";
            inference_recorder_failed_ = true;
            shutdown();
            return false;
        }
        std::cout << "[RobotInterface] inference log: "
                  << inference_recorder_.log_path() << "\n";
    }
```

##### 初始化电机

``` c++
    // 初始化电机
    if (!motor_session_.initialize()) {
        shutdown();
        return false;
    }
    if (!motor_session_.restart()) {
        shutdown();
        return false;
    }

    std::this_thread::sleep_for(std::chrono::milliseconds(500));
```

##### 初始化IMU

``` c++
    // 初始化 IMU
    if (!imu_session_.initialize()) {
        shutdown();
        return false;
    }

    std::this_thread::sleep_for(std::chrono::seconds(1));
```

##### 恢复到初始位置

``` c++
    // 恢复到初始位置
    std::array<double, motor_base::kMotorNum> startup_hold_target_motor_rad{};
    if (!reset_joints(startup_hold_target_motor_rad)) {
        shutdown();
        return false;
    }
```

##### 配置并开启策略命令线程

``` c++
   // 处理器和复位姿态就绪后，绑定 worker 的固定依赖。
    try {
        policy_command_worker_ = std::make_unique<PolicyCommandWorker>(
            config_, motor_session_, *action_processor_, first_policy_inference_started_ns_);
    } catch (const std::exception& error) {
        std::cerr << "[RobotInterface] failed to construct policy command worker: "
                  << error.what() << "\n";
        shutdown();
        return false;
    }

    // 开启策略命令线程
    if (!policy_command_worker_->start(std::move(startup_hold_target_motor_rad))) {
        std::cerr << "[RobotInterface] failed to start policy command worker\n";
        shutdown();
        return false;
    }

    initialized_ = true;
    return true;
}
```

#### `shutdown()`：显式关闭

显式关闭，失败可重试。**先请求一次电机停止并确认停止；仅在持续通信故障时允许未确认释放。**

``` c++
/* 先请求并确认停止；仅在持续通信故障时允许未确认释放。 */
ShutdownResult RobotInterface::shutdown() {

    // 首先请求一次电机停止命令
    const auto request = motor_session_.request_stop();
    initialized_ = false;

    // 会话释放控制器前，先结束仍可能访问控制器的命令线程。
    if (policy_command_worker_) {
        policy_command_worker_->stop();
    }

    // 如果之前非阻塞请求失败，则调用阻塞停机命令
    const auto result = motor_session_.shutdown(request);
    if (result == ShutdownResult::RetryRequired) { // 发生了通信故障
        return result;
    }
```

**记录已完成的策略帧，确保所有命令都被执行：**

``` c++
    // 记录已完成的策略帧，确保所有命令都被执行。
    if (policy_command_worker_) {
        record_completed_policy_frame(*policy_command_worker_);
        policy_command_worker_.reset();
    }
```

**关闭策略推理线程：**

``` c++
    policy_runtime_.shutdown();
```

**停止日志记录器：**

``` c++

    inference_recorder_.stop();
    inference_recorder_failed_ = false;
    policy_step_phase_ = PolicyStepPhase::Idle;
    policy_step_phase_started_ns_    = 0;
    last_policy_target_published_ns_ = 0;
    first_policy_inference_started_ns_.store(0, std::memory_order_release);
    imu_session_.deinitialize();
    return result;
}
```

#### `set_target_velocity()`：设置目标速度

主要是按 YAML 中配置的范围限制并保存目标速度，顺序为 [vx, vy, yaw_rate]。

``` c++
/* 按 YAML 中配置的范围限制并保存目标速度，顺序为 [vx, vy, yaw_rate]。 */
void RobotInterface::set_target_velocity(double vx, double vy, double yaw_rate) {
    if (config_.command_ranges.lin_vel_x) {
        const auto& range = *config_.command_ranges.lin_vel_x;
        vx = std::clamp(vx, range[0], range[1]);
    }
    if (config_.command_ranges.lin_vel_y) {
        const auto& range = *config_.command_ranges.lin_vel_y;
        vy = std::clamp(vy, range[0], range[1]);
    }
    if (config_.command_ranges.ang_vel_z) {
        const auto& range = *config_.command_ranges.ang_vel_z;
        yaw_rate = std::clamp(yaw_rate, range[0], range[1]);
    }
    target_velocity_ = {vx, vy, yaw_rate};
}
```

#### `policy_step()`：执行一次策略闭环

**一次推理状态从预检`PolicyStepPhase::Precheck`开始**：

``` c++
bool RobotInterface::policy_step() {
    // 一次推理状态从预检开始
    set_policy_step_phase(PolicyStepPhase::Precheck);
    // 首先检查 policy_command_worker 是否初始化
    if (!policy_command_worker_) {
        return handle_policy_step_failure("policy command worker is not initialized");
    }
    auto& worker = *policy_command_worker_;
    const std::array<double, 3> target_velocity = target_velocity_;
    std::string worker_error;
    // check_health 覆盖 worker 与 motor 会话状态，policy 加载状态在此一并检查。
    if (!worker.check_health(worker_error)) {
        return handle_policy_step_failure(worker_error);
    }
    // 检查 policy_session 是否已加载
    if (!policy_session_.is_loaded()) {
        return handle_policy_step_failure("policy is not loaded");
    }
```

**然后进入传感器数据读取`PolicyStepPhase::SensorSnapshot`阶段：**

``` c++
    // 进入传感器数据读取阶段
    set_policy_step_phase(PolicyStepPhase::SensorSnapshot);
    // 从电机会话获取最新状态快照
    if (!motor_session_.refresh_feedback_for_policy(worker_error)) {
        return handle_policy_step_failure(worker_error);
    }
    const MotorStateSnapshot motor_state = motor_session_.get_feedback_for_policy();
    // 从 IMU 会话获取最新状态快照
    if (!imu_session_.refresh_feedback_for_policy(worker_error)) {
        return handle_policy_step_failure(worker_error);
    }
    const AhrsStateSnapshot ahrs_state = imu_session_.get_feedback_for_policy();
    // 检查传感器数据是否有效
    const std::int64_t timing_now_ns = robot_base::monotonic_now_ns();
    const std::int64_t imu_receive_timestamp_ns = ahrs_state.receive_timestamp_ns;
    // 独立 latest-value 数据源只检查各自的时间戳和年龄。
    if (motor_state.timestamp_ns <= 0) {
        return handle_policy_step_failure(
            "motor timestamp missing: host_timestamp_ns invariant violated");
    }
    if (imu_receive_timestamp_ns <= 0) {
        return handle_policy_step_failure(
            "IMU timestamp missing: host_timestamp_ns invariant violated");
    }
    const std::int64_t imu_age_ns   = timing_now_ns - imu_receive_timestamp_ns;
    const std::int64_t motor_age_ns = timing_now_ns - motor_state.timestamp_ns;
    if (imu_age_ns   > robot_base::seconds_to_ns(config_.sensor_guard.max_imu_sample_age_s) ||
        motor_age_ns > robot_base::seconds_to_ns(config_.sensor_guard.max_motor_sample_age_s)) {
        return handle_policy_step_failure(
            "sensor timing guard failed: imu_age_us=" +
            std::to_string(robot_base::ns_to_us(imu_age_ns)) +
            ", motor_age_us=" + std::to_string(robot_base::ns_to_us(motor_age_ns)));
    }
    // 观测时间取两源中较老的时间戳：两份数据都不晚于该时刻，作为新鲜度的保守估计。
    const std::int64_t observation_time_ns = std::min(motor_state.timestamp_ns, imu_receive_timestamp_ns);
```

**利用传感器数据构建观测帧（`PolicyStepPhase::Inference`）：**

``` c++
    // 进入观测构建阶段
    set_policy_step_phase(PolicyStepPhase::Observation);
    PolicyObservation policy_observation;
    std::string observation_error;
    if (!observation_builder_->build(motor_state,
                                     ahrs_state,
                                     target_velocity,
                                     policy_observation,
                                     observation_error)) {
        return handle_policy_step_failure("failed to build policy observation: " +
                                          observation_error);
    }
```

**进入后处理阶段（`PolicyStepPhase::PostInference`），处理模型输出原始数据，并记录进recoder：**

``` c++
   // 进入后处理阶段：处理模型输出原始数据，并记录进recoder
    set_policy_step_phase(PolicyStepPhase::PostInference);
    if (!worker.check_health(worker_error)) {
        return handle_policy_step_failure(worker_error);
    }
    const auto target_model_rad = action_processor_->make_model_target(policy_result.raw_action);

    // 在 admission 前填充与准入无关的
    InferenceRecord log_record;
    if (config_.recorder.enabled) {
        log_record.frame_index = observation_builder_->frame_index();
        log_record.motor_sample_timestamp_ns = motor_state.timestamp_ns;
        log_record.rx_pos_rad     = motor_state.position_rad;
        log_record.rx_vel_rad_s   = motor_state.velocity_rad_s;
        log_record.torque_percent = motor_state.torque_percent;
        log_record.comm_ok        = motor_state.comm_ok;
        log_record.enabled        = motor_state.enabled;
        log_record.imu_sample_timestamp_ns = ahrs_state.sample_timestamp_ns;
        log_record.imu_receive_timestamp_ns = imu_receive_timestamp_ns;
        log_record.motor_age_us = robot_base::ns_to_us(timing_now_ns - motor_state.timestamp_ns);
        log_record.inference_start_ns = policy_result.inference_start_ns;
        log_record.inference_end_ns   = policy_result.inference_end_ns;
        log_record.policy_seq = policy_seq;
        log_record.policy_observation_time_ns = observation_time_ns;
        log_record.policy_observation = policy_observation;
        log_record.raw_action = policy_result.raw_action;
        log_record.target_model_rad = target_model_rad;
    }
```

**然后进行发布（`PolicyStepPhase::Publish`），把目标数据通过 SPSC 通道发布给`worker`线程：**

``` c++
    set_policy_step_phase(PolicyStepPhase::Publish);
    const std::int64_t decision_now_ns = robot_base::monotonic_now_ns();
    // 观测到动作的年龄超过门限即丢弃，首帧前保持年龄从首次推理时刻起计。
    const std::int64_t obs_age_ns      = decision_now_ns - observation_time_ns;
    const std::int64_t hold_started_ns = last_policy_target_published_ns_ != 0
        ? last_policy_target_published_ns_
        : first_policy_inference_started_ns_.load(std::memory_order_acquire);

    const bool result_dropped = obs_age_ns > kMaxObsToActionAgeNs;

    // 追加 admission 时效字段；两项年龄固定在 decision_now。
    if (config_.recorder.enabled) {
        log_record.obs_to_action_age_us = robot_base::ns_to_us(obs_age_ns);
        log_record.target_hold_age_us   = robot_base::ns_to_us(decision_now_ns - hold_started_ns);
        log_record.policy_result_dropped = result_dropped;
    }

    // 丢弃的结果不发布给policy_worker，不刷新发布时间。
    if (!result_dropped) {
        PolicyTargetFrame target;
        target.policy_seq       = policy_seq;
        target.target_model_rad = target_model_rad;
        // worker 的目标超时诊断也使用该年龄。
        target.obs_to_action_age_us = robot_base::ns_to_us(obs_age_ns);
        // 通过 target_channel 发布给 policy_worker 线程
        if (config_.recorder.enabled) {
            last_policy_target_published_ns_ = worker.publish_target(target, &log_record);
        } else {
            last_policy_target_published_ns_ = worker.publish_target(target);
        }
        observation_builder_->set_last_action(policy_result.raw_action);
    }

    // 推进观测帧计数；丢弃结果也会推进。
    observation_builder_->advance_frame();

    // 尝试从 record_channel 收取 worker 完成的记录。
    record_completed_policy_frame(worker);
	// 丢弃的直接由 record_policy_frame() 记录
    if (result_dropped && config_.recorder.enabled) {
        record_policy_frame(log_record);
    }


    // 进入空闲阶段
    set_policy_step_phase(PolicyStepPhase::Idle);
    return true;
}
```

### 私有辅助函数

#### `initialize_processors()`：构造`processor`

``` c++
bool RobotInterface::initialize_processors() {
    std::unique_ptr<const JointMapping> mapping;
    try {
        mapping = std::make_unique<const JointMapping>(static_cast<int>(kDof), config_.joint_mapping);
    } catch (const std::invalid_argument& error) {
        std::cerr << "[RobotInterface] initialize_processors failed: "
                  << error.what() << "\n";
        return false;
    }

    auto action_processor    = std::make_unique<ActionProcessor>(config_, *mapping);
    auto observation_builder = std::make_unique<ObservationBuilder>(config_, *mapping);

    // 先替换旧处理器，再释放它们引用的旧映射。
    action_processor_    = std::move(action_processor);
    observation_builder_ = std::move(observation_builder);
    joint_mapping_       = std::move(mapping);

    return true;
}
```

#### `reset_joints()`：初始化站姿

``` c++
/* 按平滑插值将关节恢复到 default_joint_pos_rad 初始姿态。 */
bool RobotInterface::reset_joints(
    std::array<double, motor_base::kMotorNum>& final_target_motor_rad) {
    // 获取配置的默认关节姿态
    const auto& target_model_q = config_.default_joint_pos_rad;
    std::string error;
    // 获取当前电机位置信息
    if (!motor_session_.refresh_feedback_for_policy(error)) {
        std::cerr << "[RobotInterface] reset_joints rejected: " << error << "\n";
        return false;
    }
    const MotorStateSnapshot motor_state = motor_session_.get_feedback_for_policy();
    if (motor_state.timestamp_ns <= 0 || !robot_base::finite_array(motor_state.position_rad)) {
        std::cerr << "[RobotInterface] reset_joints rejected: motor feedback is invalid.\n";
        return false;
    }

    // 从电机位置信息中提取当前关节姿态
    std::array<double, kDof> start_model_q{};
    if (!action_processor_->build_model_positions_from_motor(
            motor_state.position_rad, start_model_q, error)) {
        std::cerr << "[RobotInterface] reset_joints rejected: "
                  << error << "\n";
        return false;
    }

    const int ramp_steps = 100;
    const auto reset_period_us = std::max<std::int64_t>(
        1,
        static_cast<std::int64_t>(std::llround(
            config_.safety.control_command_timeout_ms * 500.0)));
    const auto dt = std::chrono::microseconds(reset_period_us);
    std::array<double, motor_base::kMotorNum> target_rad{};
    std::array<double, kDof> q_cmd_model{};

    for (int k = 1; k <= ramp_steps; ++k) {
        const double alpha = static_cast<double>(k) / static_cast<double>(ramp_steps);
        for (std::size_t i = 0; i < q_cmd_model.size(); ++i) {
            q_cmd_model[i] = start_model_q[i] * (1.0 - alpha) + target_model_q[i] * alpha;
        }
        if (!action_processor_->build_motor_position_targets_from_model(q_cmd_model, target_rad, error)) {
            std::cerr << "[RobotInterface] reset_joints failed: "
                      << error << "\n";
            return false;
        }
        motor_base::CommandTiming timing;
        timing.produced_at_ns = robot_base::monotonic_now_ns();
        timing.valid_until_ns = timing.produced_at_ns + robot_base::seconds_to_ns(
            config_.safety.control_command_timeout_ms / 1000.0);
        bool submitted = false;
        if (config_.motor.control_mode == motor_base::MotorControlMode::POSITION) {
            submitted = motor_session_.submit_position_targets_rad(target_rad, timing);
        } else if (config_.motor.control_mode == motor_base::MotorControlMode::IMPEDANCE) {
            const auto setpoints = ActionProcessor::make_position_impedance_setpoints(
                target_rad, config_.motor);
            submitted = motor_session_.submit_impedance_setpoints(setpoints, timing);
        }
        if (!submitted) {
            return false;
        }
        if (k < ramp_steps) {
            std::this_thread::sleep_for(dt);
        }
    }

    final_target_motor_rad = std::move(target_rad);
    return true;
}
```

#### `set_policy_step_phase()`：设置推理状态

``` c++
void RobotInterface::set_policy_step_phase(PolicyStepPhase phase) noexcept
{
    policy_step_phase_started_ns_ = robot_base::monotonic_now_ns();
    policy_step_phase_ = phase;
}
```

#### `record_completed_policy_frame()`：记录完整策略帧

``` c++
void RobotInterface::record_completed_policy_frame(PolicyCommandWorker& worker)
{
    if (!config_.recorder.enabled) {
        return;
    }
    InferenceRecord record;
    if (worker.try_consume_completed_record(record)) {
        record_policy_frame(record);
    }
}
```

#### `record_policy_frame()`：记录策略帧

``` c++
// 记录策略帧
void RobotInterface::record_policy_frame(const InferenceRecord& record) {
    if (!config_.recorder.enabled  || inference_recorder_failed_) {
        return;
    }

    if (!inference_recorder_.try_record(record)) {
        std::cerr << "[RobotInterface] failed to queue inference log: "
                  << inference_recorder_.last_error() << "\n";
        inference_recorder_failed_ = true;
    }
}
```

# 脉塔电机

### `set_target_velocity()`：设置速度

``` c++
private:
	std::array<double, 3> target_velocity_{0.0, 0.0, 0.0};  // [vx, vy, yaw_rate]


/* 按 YAML 中配置的范围限制并保存目标速度，顺序为 [vx, vy, yaw_rate]。 */
void RobotInterface::set_target_velocity(double vx, double vy, double yaw_rate) {
    if (config_.command_ranges.lin_vel_x) {
        const auto& range = *config_.command_ranges.lin_vel_x;
        vx = std::clamp(vx, range[0], range[1]);
    }
    if (config_.command_ranges.lin_vel_y) {
        const auto& range = *config_.command_ranges.lin_vel_y;
        vy = std::clamp(vy, range[0], range[1]);
    }
    if (config_.command_ranges.ang_vel_z) {
        const auto& range = *config_.command_ranges.ang_vel_z;
        yaw_rate = std::clamp(yaw_rate, range[0], range[1]);
    }
    target_velocity_ = {vx, vy, yaw_rate};
}
```

### `policy_step()`：执行一次策略闭环

# 脉塔电机

## EtherCAT

### 加载驱动

两个模块均来自**IgH EtherCAT Master**（Linux 系统下最主流的开源 EtherCAT 主站实现，广泛用于工业自动化、机器人运动控制等实时控制场景）：

1. `ec_master.ko`：EtherCAT 主站的**核心内核模块**。

   是整个 EtherCAT 协议栈的核心载体，负责 EtherCAT 总线拓扑管理、从站设备配置、PDO 过程数据 / SDO 邮箱通信、分布式时钟 DC 同步、数据帧封装与解析、总线状态机管理等核心功能，同时为用户态应用提供标准的控制接口（`/dev/EtherCATx`）。

2. `ec_stmmac.ko`：EtherCAT 主站针对 stmmac 网卡的**专用实时驱动模块**。

   stmmac 是 Synopsys DesignWare 系列以太网 MAC 控制器的标准驱动，广泛用于瑞芯微 RK 系列、STM32MP1、NXP i.MX 等 ARM 嵌入式平台。该模块是为 EtherCAT 深度优化的专用驱动，替代 Linux 标准网络栈，直接对接网卡硬件，为 ec_master 提供低延迟、低抖动的帧收发能力，相比通用驱动能大幅提升 EtherCAT 通信的实时性。

#### 手动加载

<img src="./assets/网卡IP.png" alt="c5d8d1705f6c2ba3eaddff4b8fffaa82" style="zoom:80%;" />

``` shell
# 完好铜柱
sudo insmod ec_master.ko main_devices=fa:fd:53:a0:a5:55

sudo insmod ec_master.ko main_devices=46:ff:1d:47:0f:c7
sudo insmod ec_stmmac.ko
```

#### 自动加载

首先**安装模块到系统内核目录，更新依赖数据库**：

``` shell
# 创建专用的模块存放目录
sudo mkdir -p /lib/modules/$(uname -r)/extra/ethercat/

# 将两个.ko模块文件复制到系统内核模块目录
sudo cp ec_master.ko ec_stmmac.ko /lib/modules/$(uname -r)/extra/ethercat/

# 更新内核模块依赖数据库，让系统识别模块和依赖关系
sudo depmod -a
```

然后配置模块固定启动参数：

**创建模块参数配置文件**，让系统每次加载 ec_master 时，自动带上指定的 MAC 地址参数：

``` shell
# 创建并编辑参数配置文件
sudo nano /etc/modprobe.d/ethercat.conf
```

在文件中写入以下内容，保存退出：

``` shell
options ec_master main_devices=fa:fd:53:a0:a5:55
```

---

其次配置开机自动加载，固定加载顺序：

**创建 systemd 开机加载配置文件，按正确顺序**指定要自动加载的模块：

``` shell
# 创建并编辑开机加载配置文件
sudo nano /etc/modules-load.d/ethercat.conf
```

在文件中按顺序写入模块名，保存退出：

``` shell
ec_master
ec_stmmac
```

验证配置有效性：

``` shell
# 手动触发systemd模块加载服务，测试配置是否正常
sudo systemctl restart systemd-modules-load.service

# 验证模块是否成功加载
lsmod | grep ec_

# 查看模块加载日志，确认无报错
dmesg | grep EtherCAT
```

验证无报错后，重启系统，再次执行`lsmod | grep ec_`，即可确认模块已开机自动加载。

#### 修改设备权限

![img](./assets/ethercat权限错误.png)

Linux 的 `/dev` 目录是**临时文件系统（tmpfs）**，**关机 / 重启后会清空**，所有设备节点（包括 `/dev/EtherCAT0`）会重新生成。

**驱动视角**：在 Linux 驱动中，硬件通常被抽象为三种：字符设备（按字节流访问，如串口、鼠标）、块设备（按数据块访问，如硬盘、U盘）和网络设备（不通过 /dev，走 Socket）。**当驱动程序向内核注册一个字符或块设备时，系统会在 `/dev` 下创建一个对应的文件**（例如 `/dev/ttyS0` 代表串口，`/dev/sda` 代表硬盘），应用程序通过标准的 C 语言文件 I/O 函数（`open、read、write、ioctl`）来操作这些文件。

---

查看命令权限：

``` shell
ls -l $(which ethercat)
```

修改权限：

``` shell
sudo nano /etc/udev/rules.d/99-ethercat.rules
# 输入：？
SUBSYSTEM=="ethercat", GROUP="users", MODE="0666"

# 重载udev规则
sudo udevadm control --reload-rules
# 触发规则生效
sudo udevadm trigger
```

### 安装`<ecrt.h>`库

``` shell
# 安装依赖
sudo apt update && sudo apt install linux-headers-$(uname -r) build-essential automake autoconf libtool

# 下载源码（替换为最新版本）
git clone https://gitlab.com/etherlab.org/ethercat.git
cd ethercat
./bootstrap
./configure --prefix=/opt/etherlab --enable-generic --enable-8139too
make -j$(nproc)
sudo make install
```

安装后，头文件默认路径为 `/opt/etherlab/include`，库文件为 `/opt/etherlab/lib`。

### `<ecrt.h>`库开发

该头文件仅归属于 `IgH EtherCAT Master` 开源主站，SOEM 等其他 EtherCAT 主站方案不使用该头文件。

#### 申请主站

在这个阶段，要告诉系统：我要用哪个主站？我要建几个域？网络里有哪些从站？它们各自需要交换什么数据？

---

首先需要请求并独占一个 `EtherCAT` 主站实例：

``` c++
//参数： master_index 通常为 0（代表申请系统中的第一个主站 eth0）。
//返回： ec_master_t* 主站句柄。

ec_master_t* ecrt_request_master(unsigned int master_index);
```

**一张物理网卡在同一时刻只能被一个 IgH EtherCAT 主站实例占用，但一个主站可以关联多张网卡**。

#### 创建数据域

然后在指定的 EtherCAT 主站 `master` 下创建一个新的**过程数据域**（process data domain；不是PDO，PDO是Process Data Object，过程数据对象），并返回对应的 `ec_domain_t*` 句柄。过程数据域**是一块连续的内存区域**，它将分散在各个从站的 `PDO`（其实是`PDO entry`） 聚合到主站的一块连续内存中。数据域**用于合并多个从站的数据**，以便用一个以太网帧进行交换：

``` c++
// 该函数会分配内存
ec_domain_t* ecrt_master_create_domain(ec_master_t *master);
```

它是：一组需要周期性交换的 PDO 数据，以及为了交换这些数据所建立的过程映像、FMMU 配置、EtherCAT datagram 和 Working Counter 状态的管理对象。IgH 内部的 `ec_domain` 包含：

- 所属的 `ec_master_t*`；
- **过程数据的大小，内存指针**；用于过程数据交换的 datagram；
- FMMU 配置，逻辑地址；
- 实际和期望 Working Counter。

可以把它想象成一个“周期通信数据包组”，假设控制两个伺服电机，每个电机交换以下数据：

``` c++
RxPDO：主站 → 从站
├── Control Word       2 字节
└── Target Position    4 字节

TxPDO：从站 → 主站
├── Status Word        2 字节
└── Actual Position    4 字节  
```

两个电机合起来，应用程序最终会看到类似这样的内存：

``` text
domain_pd
│
├── offset 0：Motor 1 Control Word
├── offset 2：Motor 1 Target Position
├── offset 6：Motor 1 Status Word
├── offset 8：Motor 1 Actual Position
├── offset 12：Motor 2 Control Word
├── offset 14：Motor 2 Target Position
├── offset 18：Motor 2 Status Word
└── offset 20：Motor 2 Actual Position
```

##### 分配内存地址

使用`uint8_t* domain_pd`指向 Domain 的一片过程数据内存。应用程序通过偏移量读取、写入：

``` c++
if(ecrt_master_activate(master))
{
    std::cerr << "激活主站失败\n";
    return false;
}

uint8_t *ecrt_domain_data(ec_domain_t *domain ;
domain1_pd = ecrt_domain_data(domain1));


/* 这些映射偏移量通过ecrt_domain_reg_pdo_entry_list()配置 */
uint16_t status_word = EC_READ_U16(domain_pd + offset_status_word);

int32_t actual_position = EC_READ_S32(domain_pd + offset_actual_position);

EC_WRITE_U16(domain_pd + offset_control_word, control_word);

EC_WRITE_S32(domain_pd + offset_target_position, target_position);
```

所以，Domain 的核心用途就是把分布在多个 EtherCAT 从站中的 PDO 数据映射为应用程序能够直接访问的一片过程数据内存。

#### 创建从站配置句柄

创建**指定主站**上**指定物理ID**对应的从站的配置句柄。它的作用不是“立刻向从站发送配置”，而是：

> 在 Master 内为指定从站获取或创建一个 `ec_slave_config_t` 对象，后续所有 PDO、DC、SDO 和状态查询都通过这个对象完成。

官方文档说明，若同一 `alias + position` 的配置对象已经存在，则会复用；若 Vendor ID 或 Product Code 不一致，则返回错误。该函数需要在主站激活前的非实时阶段调用。

后续通过`alias + position + vendor_id + product_code`在这个主站中找到这个对应的`ec_slave_config_t`。

``` c++
// 返回： ec_slave_config_t* 从站配置句柄。
ec_slave_config_t* ecrt_master_slave_config( ec_master_t *master,	// 主站
                                            
                                             uint16_t alias,		// 别名(一般为 0，依赖物理ID顺序)
                                             uint16_t position,		// 物理ID
                                             uint32_t vendor_id,	// 厂商ID
                                             uint32_t product_code);// 产品代码

// 具体应用实现
std::array<ec_slave_config_t *, kNumSlaves> sc = {};

for (std::size_t i = 0; i < kNumSlaves; i++) 
{   
    /*...*/
    const uint16_t position = kSlavePositions[i];
    sc[i] = ecrt_master_slave_config(master, 0, position, VID_PID);
    /*...*/
}
```

#### 配置从站（协议格式）

**注意这里PDO还没有在domain的内存位置中完成分配！~**

##### 从站对象字典

从站对象字典（Object Dictionary，OD）可以理解成从站对外提供的一张**变量说明表和逻辑地址表**。一个电机的对象字典中可能有：

``` c++
索引:子索引     名称                        类型
0x6040:00      Control Word               uint16
0x6041:00      Status Word                uint16
0x607A:00      Target Position            int32
0x6064:00      Actual Position            int32
0x60FF:00      Target Velocity            int32
0x606C:00      Actual Velocity            int32
0x6060:00      Mode of Operation          int8
0x6061:00      Mode Display               int8
0x1601         RxPDO Mapping Object
0x1A00         TxPDO Mapping Object

// 其中：0x6040:00 不是 Linux 内存地址，也不是网卡地址，而是这个变量在 CoE 对象字典中的逻辑编号。
```

从站的真实固件内部可能把这些对象存储在 RAM、寄存器或内部变量中，对象字典并不要求它们在物理内存中按照索引连续排列。**它是一个通信层面的逻辑访问模型**。IgH 的 PDO Entry 描述也明确使用对象字典的 Index、Subindex 和 Bit Length 来标识待映射变量。

因此本例程的完整的从站对象字典结构相当于：

``` c++
// 0x1601 是“包”；
// 0x6040 是“包里的字段”。

0x1601：RxPDO Mapping Object
├── Entry 1 → 0x6040:00
├── Entry 2 → 0x607A:00
├── ...
└── Entry 8

0x1A00：TxPDO Mapping Object
├── Entry 1 → 0x6041:00
├── Entry 2 → 0x6064:00
├── ...
└── Entry 7
```

**对象字典不是过程数据内存**，过程数据内存 = 从对象字典中选出少数实时变量，按顺序紧凑排列。

---

##### `ecrt_slave_config_pdos()`

为了配置从站要交互什么数据，IgH 使用了三层嵌套的结构体，从微观到宏观依次是：`PDO Entry -> PDO -> Sync Manager`，最终将最顶层的 `ec_sync_info_t` 数组传给 `ecrt_slave_config_pdos()` 函数。

- 这里**配置从站配置句柄**；

``` c++
int ecrt_slave_config_pdos( ec_slave_config_t* sc,
  							unsigned int n_syncs,
    						const ec_sync_info_t syncs[]
);
```

它的作用是：根据 `ec_sync_info_t` 中描述的 Sync Manager、PDO Assignment 和 PDO 映射，为**这个从站**设置完整的 PDO 配置。该函数实际上是多个底层配置函数的便捷封装，包括：

- 配置 Sync Manager；
- 清除和增加 PDO Assignment；
- 清除和增加 PDO 映射；
- 配置每个 PDO Entry 的索引、子索引和位长度。

---

##### `ec_sync_info_t`

这里**配置`sync`通道**，定义：

- 从`ec_pdo_info_t`**数组哪里开始**的**多少个** PDO 分配给这个Sync Manager；
- 数据方向；
- Watchdog 模式。

``` c++
/** 同步管理器配置信息
 *
 * 该结构体可用于配置多个同步管理器，包含PDO分配与PDO映射功能。
 * 在函数 ecrt_slave_config_pdos() 中作为入参类型使用。
 */

typedef struct {
    uint8_t index; 		 /* 同步管理器索引。有效值必须小于宏 #EC_MAX_SYNC_MANAGERS；
                     			 也可设置为 0xff 用于标记列表末尾。 */
    ec_direction_t dir;  /* 同步管理器数据方向。 */
    
    unsigned int n_pdos; /* PDO 数组内 多少个 PDO 分配给这个 sync manager */
    ec_pdo_info_t *pdos; /* 待分配 PDO 数组 */
    
    ec_watchdog_mode_t watchdog_mode; /* 看门狗工作模式。 */
} ec_sync_info_t;
```

应用示例：

``` c++
ec_sync_info_t EthercatAdapterIGH::device_syncs[] = {
    {0, EC_DIR_OUTPUT, 0, NULL, EC_WD_DISABLE},
    {1, EC_DIR_INPUT,  0, NULL, EC_WD_DISABLE},
    {2, EC_DIR_OUTPUT, 1, &EthercatAdapterIGH::device_pdos[0], EC_WD_ENABLE},
    {3, EC_DIR_INPUT,  1, &EthercatAdapterIGH::device_pdos[1], EC_WD_DISABLE},
    {0xff, EC_DIR_INVALID, 0, nullptr, EC_WD_DEFAULT}
};  
```

##### `ec_pdo_info_t`

这里**配置PDO的信息**，定义：

- PDO的从站对象字典中的 **PDO索引**；

- 从`ec_pdo_enry_info_t`**数组哪里开始**的**多少个** Entry 属于这个 PDO；

``` c++
/** PDO 配置信息
 *
 * 该数据类型为 ec_sync_info_t 结构体中 pdos 成员的类型。
 *
 * 参考函数 ecrt_slave_config_pdos()。
 */
typedef struct {
    uint16_t index; 		/* PDO 索引(帧索引) */
    
    unsigned int n_entries; /* 需要进行映射的 PDO Entry数量。数值为 0 代表使用从站默认映射配置
                              （该方式仅在总线配置阶段从站在线时可用） */
    
    ec_pdo_entry_info_t *entries; /* 待映射的 PDO Entry数组。可以为空指针 NULL，
                                    若非空，则数组至少包含 n_entries 个条目信息。 */
} ec_pdo_info_t;
```

应用示例：

``` c++
ec_pdo_info_t EthercatAdapterIGH::device_pdos[] = {
    // RX 主站发送
    {0x1601, 8, &EthercatAdapterIGH::device_pdo_entries[0]},
    // TX 主站接收
    {0x1a00, 7, &EthercatAdapterIGH::device_pdo_entries[8]},
};
```

##### `ec_pdo_entry_info_t`

这里才真正定义：

- Entry 的顺序，index 和 subindex；
- 每个 Entry 有多少 bit；

``` c++
/** PDO条目配置信息
 *
 * 该数据类型是 ec_pdo_info_t 结构体中 entries 成员对应的类型。
 *
 * 参考函数 ecrt_slave_config_pdos()。
 */
typedef struct { 
    uint16_t index;      /**< PDO条目的对象字典索引。 */
    uint8_t  subindex;   /**< PDO条目的对象字典子索引。 */
    uint8_t  bit_length; /**< PDO条目的数据长度，单位：比特。 */
} ec_pdo_entry_info_t;
```

应用示例：

``` c++
// ---定义静态配置模板---
ec_pdo_entry_info_t EthercatAdapterIGH::device_pdo_entries[] = {
    {0x6040, 0x00, 16},  // 控制字
    {0x607a, 0x00, 32},  // 目标位置
    {0x60ff, 0x00, 32},  // 目标转速
    {0x6071, 0x00, 16},  // 目标扭矩
    {0x2000, 0x00, 32},  // PVT_KP
    {0x2001, 0x00, 32},  // PVT_KD
    {0x6060, 0x00, 8},   // 设置运行模式
    {0x2ffd, 0x00, 8},   // 填充字节
    /* ========== RxPDO (主站从从站接收) ========== */
    {0x6041, 0x00, 16},   // 状态字
    {0x6064, 0x00, 32},   // 实际位置
    {0x606c, 0x00, 32},   // 实际转速
    {0x6077, 0x00, 16},  // 实际扭矩
    {0x603f, 0x00, 16},  // 错误码
    {0x6061, 0x00, 8},   // 运行模式
    {0x2ffe, 0x00, 8},   // 填充字节
};
```

##### 什么时候告诉从站

在完成配置并调用：

```c
int ecrt_master_activate(ec_master_t *master);
```

之后，IgH 主站会运行从站配置状态机。该状态机包含明确的：

```
PDO_CONF
PDO_SYNC
FMMU
DC
SAFEOP
OP
```

等阶段，其中 `PDO_CONF` 负责 PDO 配置，`PDO_SYNC` 负责配置过程数据 Sync Manager，随后还会写入 FMMU 配置。

IgH 内部还存在专门的 PDO 配置状态机：

```
ec_fsm_pdo
```

它使用 CoE 状态机和 SDO 请求与物理从站交互，并保存“期望 PDO 配置”与“从站实际出现的 PDO 配置”。

所以完整过程是：

```
用户代码描述 PDO
        ↓
ecrt_slave_config_pdos()
        ↓
配置暂存在主站的 ec_slave_config_t
        ↓
Master 激活并开始配置从站
        ↓
通过 EtherCAT 邮箱 / CoE SDO 写入从站
        ↓
从站获得 PDO Mapping 和 PDO Assignment
        ↓
主站配置 Sync Manager 和 FMMU
        ↓
进入 SAFEOP / OP
```

#### 配置程序读写数据位置

假设 `device_syncs` 已经配置好从站的 PDO 是：

```text
RxPDO，主站写给电机
├── 0x6040:00 Control Word       16 bit
├── 0x607A:00 Target Position    32 bit
└── 0x6060:00 Operation Mode      8 bit

TxPDO，电机返回主站
├── 0x6041:00 Status Word        16 bit
└── 0x6064:00 Actual Position    32 bit
```

主站现在知道从站的 PDO 排列，但 C++ 程序仍然不知道：控制字在 domain 内存的第几个字节？目标位置在哪里等信息？

##### `ecrt_domain_reg_pdo_entry_list()`

就是解决这个问题。它会**把配置好的需要与从站交互的信息和某个 Domain 关联起来**：

1. 根据 `alias + position + VID + PID` 找到从站的`ec_slave_config_t`；
2. 根据 `index + subindex` 找到指定 PDO Entry；
3. 将该 Entry 注册到 `domain1`；
4. 计算该 Entry 在 Domain 过程数据区中的字节偏移；把偏移写入提供的 `slave_offsets[i]` 成员。官方将其定义为一次性向 Domain 批量注册 PDO Entry；`ec_pdo_entry_reg_t::offset` 正是用来接收 Entry 在过程数据区中的字节偏移。

``` c++
int ecrt_domain_reg_pdo_entry_list( ec_domain_t *domain, 						/* Domain. */
        							const ec_pdo_entry_reg_t *pdo_entry_regs); 	/* Array of PDO */
```

它表达的是：

> 请在 `position` 位置的指定型号从站中，找到 `0x6040:00` 控制字，将它加入 `domain1`，然后把它在 Domain 过程数据内存中的字节偏移写入 `slave_offsets[i].off_ctrl_word`。

##### `ec_pdo_entry_reg_t`

``` c++
/** PDO条目批量注册用列表记录类型
 *
 * 该结构体用作函数 ecrt_domain_reg_pdo_entry_list() 的数组入参
 */
typedef struct {
    uint16_t alias; 		/* 从站别名地址 */
    uint16_t position; 		/* 从站物理地址（总线位置） */
    uint32_t vendor_id; 	/* 从站厂商ID */
    uint32_t product_code; 	/* 从站产品代码 */
    
    uint16_t index; 		/* PDO entry字典索引 */
    uint8_t	 subindex; 		/* PDO entry字典子索引 */
    
    unsigned int *offset; 		/* 指针，用于存放该PDO条目在过程数据域内的字节偏移地址 */
    unsigned int *bit_position; /* 指针，用于存放该数据在对应字节内的位偏移(0~7)。
                                  可赋值为NULL；若设为NULL，当PDO条目无法按字节对齐时，将返回报错。 */
} ec_pdo_entry_reg_t;
```

`ec_pdo_entry_reg_t` 的字段正是：从站地址、厂商和产品身份、PDO Entry 的 `Index/Subindex`，以及用于接收字节偏移和位偏移的指针。

具体应用示例：

``` c++
ec_pdo_entry_reg_t reg[] ={
    { 0, position, VID_PID, 0x6040, 0, &slave_offsets[i].off_ctrl_word, nullptr},
    { 0, position, VID_PID, 0x607A, 0, &slave_offsets[i].off_target_pos, nullptr},
    { 0, position, VID_PID, 0x60FF, 0, &slave_offsets[i].off_target_vel, nullptr},
    { 0, position, VID_PID, 0x6071, 0, &slave_offsets[i].off_target_torque, nullptr},
    { 0, position, VID_PID, 0x2000, 0, &slave_offsets[i].off_pvt_kp, nullptr},
    { 0, position, VID_PID, 0x2001, 0, &slave_offsets[i].off_pvt_kd, nullptr},
    { 0, position, VID_PID, 0x6060, 0, &slave_offsets[i].off_mode_of_op, nullptr},

    { 0, position, VID_PID, 0x6041, 0, &slave_offsets[i].off_status_word, nullptr},
    { 0, position, VID_PID, 0x6064, 0, &slave_offsets[i].off_pos, nullptr},
    { 0, position, VID_PID, 0x606C, 0, &slave_offsets[i].off_vel, nullptr},
    { 0, position, VID_PID, 0x6077, 0, &slave_offsets[i].off_torque, nullptr},
    { 0, position, VID_PID, 0x603F, 0, &slave_offsets[i].off_error, nullptr},
    { 0, position, VID_PID, 0x6061, 0, &slave_offsets[i].off_mode_disp, nullptr},
    { 0, 0, 0, 0, 0, 0, nullptr, nullptr} // 结束标志
};

if (ecrt_domain_reg_pdo_entry_list(domain1, reg)) 
{
    std::cerr << "注册从站 PDO 条目失败，逻辑索引 " << i
              << "，物理位置 " << position << "\n";
    return false;
}

```

存储反馈信息的结构体：

``` c++
struct SlaveOffsets
{
    unsigned int off_ctrl_word;     // 0x6040:00
    unsigned int off_target_pos;    // 0x607A:00
    unsigned int off_target_vel;    // 0x60FF:00
    unsigned int off_target_torque; // 0x6071:00
    unsigned int off_pvt_kp;        // 0x2000:00
    unsigned int off_pvt_kd;        // 0x2001:00
    unsigned int off_mode_of_op;    // 0x6060:00
    unsigned int off_reserved_tx;   // 0x2FFD:00
    unsigned int off_status_word;   // 0x6041:00
    unsigned int off_pos;           // 0x6064:00
    unsigned int off_vel;           // 0x606C:00
    unsigned int off_torque;        // 0x6077:00
    unsigned int off_error;         // 0x603F:00
    unsigned int off_mode_disp;     // 0x6061:00
    unsigned int off_reserved_rx;   // 0x2FFE:00
};

std::vector<SlaveOffsets> slave_offsets;
```



#### 配置从站DC时钟

在 EtherCAT 开发中，特别是涉及到**多轴伺服电机的同步插补控制**时，`ecrt_slave_config_dc()` 是必不可少的。它负责配置 EtherCAT 的核心杀手锏：**分布式时钟 (Distributed Clocks, 简称 DC)**。如果不配置 DC，主站发包到达各个从站的时间会有微小的网络延迟差（Jitter），导致多个电机动作不一致。配置了 DC 后，总线上的所有从站会根据一个“参考时钟”对齐时间，确保所有电机在**同一微秒**内同步执行指令。

``` c++
void ecrt_slave_config_dc(
    ec_slave_config_t *sc,  // 从站配置指针:在初始化阶段通过 ecrt_master_slave_config 拿到的那个句柄。
    
    uint16_t assign_activate,  // 同步分配激活字。是一个十六进制的控制字，告诉从站内部的芯片（ESC）如何使用内部时钟。0x0300 通常代表：激活 Sync0 信号（这是最常见的配置，让从站产生一个周期性的同步脉冲）。不同的从站这个值可能会有所不同，查阅该电机的XML 字典文件（通常在 <Dc><OpMode><AssignActivate> 节点下）。
    
    uint32_t sync0_cycle, 	   // Sync0 周期时间(ns)。硬件收到这个脉冲后，就会锁定当前的数据并驱动电机。这个值必须与主程序实时循环（CyclicTask）的周期严格一致！
    
    int32_t sync0_shift, 	   // Sync0 偏移时间(ns)。为什么需要偏移？因为主站计算数据并把以太网包发给从站需要时间。你设置 0.1ms 的偏移，意味着：在主程序的 1ms 周期开始后，从站会等待 0.1ms，确信主站的新数据已经到达网卡并被完全接收了，然后再触发Sync0 脉冲去执行。这能有效防止电机读到“旧”数据。
    
    uint32_t sync1_cycle,      // Sync1 的周期和偏移。通常复杂的应用（如某些特殊的采样需求）才会用到第二个同步信号。大多数标准伺服控制填 0 即可，表示禁用或跟随 Sync0。
    int32_t sync1_shift
);

// 在实际调试中，AssignActivate (0x0300) 和 Sync0 Shift (100000) 这两个参数是需要根据具体硬件手册和系统性能进行微调的。
```

**完整代码：**

``` c++
bool EthercatAdapterIGH::init(const char* ifname) 
{
    (void)ifname;
    master = ecrt_request_master(0);    // 请求主站控制权
    if (!master) 
    {
        std::cerr << "请求主站失败\n";
        return false;
    }

    domain1 = ecrt_master_create_domain(master); // 创建域
    if (!domain1) 
    {
        std::cerr << "创建域失败\n";
        return false;
    }

    // 配置从站实体
    for (std::size_t i = 0; i < kNumSlaves; i++) 
    {
        const uint16_t position = kSlavePositions[i];
        sc[i] = ecrt_master_slave_config(master, 0, position, VID_PID);
        if(!sc[i]) 
        {
            std::cerr << "配置从站失败，逻辑索引 " << i
                      << "，物理位置 " << position << "\n";
            return false;
        }
        
        if (ecrt_slave_config_pdos(sc[i], EC_END, device_syncs)) 
        {
            std::cerr << "配置从站 PDO 失败，逻辑索引 " << i
                      << "，物理位置 " << position << "\n";
            return false;
        }
        
        ecrt_slave_config_dc(sc[i], 0x0300, 1000000, 100000, 0, 0); // 配置 DC 时钟


        ec_pdo_entry_reg_t reg[] ={
            {0, position, VID_PID, 0x6040, 0, &slave_offsets[i].off_ctrl_word, nullptr},
            {0, position, VID_PID, 0x607A, 0, &slave_offsets[i].off_target_pos, nullptr},
            {0, position, VID_PID, 0x60FF, 0, &slave_offsets[i].off_target_vel, nullptr},
            {0, position, VID_PID, 0x6071, 0, &slave_offsets[i].off_target_torque, nullptr},
            {0, position, VID_PID, 0x6072, 0, &slave_offsets[i].off_max_torque, nullptr},
            {0, position, VID_PID, 0x6060, 0, &slave_offsets[i].off_mode_of_op, nullptr},

            {0, position, VID_PID, 0x6041, 0, &slave_offsets[i].off_status_word, nullptr},
            {0, position, VID_PID, 0x6064, 0, &slave_offsets[i].off_pos, nullptr},
            {0, position, VID_PID, 0x606C, 0, &slave_offsets[i].off_vel, nullptr},
            {0, position, VID_PID, 0x6077, 0, &slave_offsets[i].off_torque, nullptr},
            {0, position, VID_PID, 0x603F, 0, &slave_offsets[i].off_error, nullptr},
            {0, position, VID_PID, 0x6061, 0, &slave_offsets[i].off_mode_disp, nullptr},
            {0, 0, 0, 0, 0, 0, nullptr, nullptr} // 结束标志
        };

        if (ecrt_domain_reg_pdo_entry_list(domain1, reg)) 
        {
            std::cerr << "注册从站 PDO 条目失败，逻辑索引 " << i
                      << "，物理位置 " << position << "\n";
            return false;
        }
    }

    if(ecrt_master_activate(master))
    {
        std::cerr << "激活主站失败\n";
        return false;
    }

    if(!(domain1_pd = ecrt_domain_data(domain1))) 
    {
        std::cerr << "获取域数据失败\n";
        return false;
    }

    diag_enabled = parse_diag_enabled_from_env(diag_enabled);
    diag_interval_cycles = parse_diag_interval_from_env(diag_interval_cycles);
    std::cout << "[ECAT_DIAG] " << (diag_enabled ? "enabled" : "disabled")
              << ", interval_cycles=" << diag_interval_cycles
              << " (env: MYACTUA_ECAT_DIAG / MYACTUA_ECAT_DIAG_INTERVAL)" << std::endl;

    is_initialized = true;
    return true;    
```

#### 接收数据

``` c++
void EthercatAdapterIGH::receivePhysical() {
    // 1. 更新时间戳（DC 时钟基准）
    ecrt_master_application_time(master, TIMESPEC2NS(time));
    
    // 2. 接收 EtherCAT 帧（阻塞，等待帧返回）
    ecrt_master_receive(master);
    
    // 3. 处理 domain 数据（将帧中数据拷贝到 domain1_pd）
    ecrt_domain_process(domain1);
    
    // 4. 检查每个从站的在线/运行状态
    for (std::size_t i = 0; i < kNumSlaves; ++i) {
        ecrt_slave_config_state(sc[i], &sc_state[i]);
        slave_configured[i].store(sc_state[i].online && sc_state[i].operational, ...);
    }
}
```

#### 发送数据

``` c++
void EthercatAdapterIGH::sendPhysical() {
    // 1. 从 shadow 快照（线程安全）
    std::array<TxPDO, kNumSlaves> tx_snapshot = {};
    {
        std::lock_guard<std::mutex> lock(tx_shadow_mutex);
        tx_snapshot = tx_shadow;
    }
    
    // 2. 将所有电机数据写入 domain 内存
    for (std::size_t i = 0; i < kNumSlaves; ++i) {
        write_txpdo_to_domain(i, tx_snapshot[i]);
    }
    
    // 3. DC 时钟同步（每两个周期同步一次参考时钟）
    if (sync_ref_counter) {
        sync_ref_counter--;
    } else {
        sync_ref_counter = 1;
        ecrt_master_sync_reference_clock_to(master, TIMESPEC2NS(time));
    }
    ecrt_master_sync_slave_clocks(master);  // 每个周期都同步从站时钟
    
    // 4. 诊断输出（条件触发）
    // ...
    
    // 5. 将 domain 数据排队到 EtherCAT 帧 → 发送
    ecrt_domain_queue(domain1);
    ecrt_master_send(master);
}
```



#### 时钟相关

在 EtherCAT 网络中，为了让所有的从站（如伺服驱动器）能够在同一瞬间执行动作，需要一个统一的时间基准。这个函数就是把主控制器的系统时间（通常是 CPU 的纳秒级时间）传递给主站协议栈。

``` c
//master: 指向请求的 EtherCAT 主站实例的指针。
//TIMESPEC2NS(time): 一个宏，将 struct timespec 结构体（包含秒和纳秒）转换成一个 64 位整数（uint64_t）的纳秒值。
ecrt_master_application_time(master, TIMESPEC2NS(time));
```

在带有 **DC（分布式时钟）** 的系统中，同步过程通常分为三步：

1. **设置应用时间**：调用 `ecrt_master_application_time()`。你告诉主站：“现在我的控制器时间是 X”。
2. **参考时钟同步**：调用 `ecrt_master_sync_reference_clock()`。主站会计算你的应用时间与第一个具有 DC 功能的从站（参考时钟）之间的偏差，并发送补偿包。
3. **同步所有从站**：调用 `ecrt_master_sync_slave_clocks()`。将参考时钟的时间同步到网络中所有的其他从站上。

> **核心逻辑**： 控制器 (PC) 时间 → 参考从站 (Reference Clock) → 所有其他从站。

## 电机代码

### 代码框架

#### 架构

``` c
                ┌─────────────────────────────────────────────────────────────────────┐
                │                    用户层 / 业务层（非实时）                         │
                │  RobotInterface / motors_test                                       │
                │  - initial_and_start_motors()                                       │
                │  - apply_action()/send_command()                                    │
                │  - get_joint_q/get_status()                                         │
                └──────────────────────────────┬──────────────────────────────────────┘
                                               │
                                               │ ThreadSafeQueue<ControlCommand>
                                               ▼
                ┌─────────────────────────────────────────────────────────────────────┐
                │               MYACTUA 控制线程（实时，SCHED_FIFO，1ms）              │
                │  while (running_) {                                                  │
                │    process_commands();        // 处理异步命令队列                     │
                │    update();                  // 读通信状态+收PDO+状态机+写PDO         │
                │    update_status_snapshot();  // 发布快照（mutex保护）                │
                │    status_callback_(...);     // 可选回调                             │
                │    clock_nanosleep(ABSTIME);  // 1ms绝对时间周期                     │
                │  }                                                                    │
                └──────────────────────────────┬──────────────────────────────────────┘
                                               │ 通过 adapter->receive/send 访问PDO镜像
                                               ▼
                ┌─────────────────────────────────────────────────────────────────────┐
                │           EthercatAdapterIGH 线程（实时，SCHED_FIFO，1ms）           │
                │  rt_loop() {                                                         │
                │    ecrt_master_receive();                                            │
                │    ecrt_domain_process();                                            │
                │    更新 slave_configured = online && operational                     │
                │    DC时钟同步                                                        │
                │    ecrt_domain_queue();                                              │
                │    ecrt_master_send();                                               │
                │  }                                                                    │
                └──────────────────────────────┬──────────────────────────────────────┘
                                               ▼
                                         EtherCAT 总线 + 从站驱动器

```

#### 数据流图

电机链路全在 CPU/IGH EtherCAT 用户态 API 内。动作路径大致是：

`apply_action(rad vector) → 新建 target_deg vector → ControlCommand 入 mutex queue → _motors[i].desired → TxPDO → tx_shadow → tx_snapshot → domain1_pd → ecrt_master_send()`。

Rx 路径则是 ：`domain1_pd → RxPDO → MotorState.rx → status_snapshot_ → 查询时再生成 q/dq/tau vector`。

``` c
用户线程                           实时控制线程
   │                                    │
   │  send_command()                    │
   ├──────────────────────────────────► │ process_commands()
   │     ThreadSafeQueue                │      │
   │                                    │      ▼
   │                                    │  update() ──► EtherCAT
   │                                    │      │
   │                                    │      ▼
   │  get_status()                      │ update_status_snapshot()
   │ ◄──────────────────────────────────┤      │
   │     status_snapshot_               │      │
   │     (mutex protected)              │      ▼
   │                                    │  status_callback_()
   │                                    │
```

#### 执行流

``` c
用户线程调用：controller.start()
        │
        ▼
┌────────────────────────────────────────────────────────────┐
│ MYACTUA::start()                                            │
│ 1) if (running_) return;                                    │
│ 2) running_ = true;                                         │
│ 3) rt_thread_ = std::thread(&MYACTUA::rt_thread_func, this) │
│ 4) pthread_setschedparam(rt_thread_, SCHED_FIFO, prio=80)   │
│ 5) 打印“实时控制线程已启动”                                    │
└────────────────────────────────────────────────────────────┘
        │
        ├────────────► start() 立即返回（用户线程继续）
        │
        ▼
┌──────────────────────── 后台实时控制线程 ────────────────────────┐
│ rt_thread_func()                                                 │
│ - clock_gettime() 初始化 next_period                              │
│ - period_ns = 1,000,000 (1ms)                                    │
│ - while (running_) {                                              │
│     a) process_commands()                                         │
│        - 从 ThreadSafeQueue 取命令                                │
│        - SET_SETPOINTS: 更新 setpoint                             │
│        - STOP/RESTART/SET_MODE: 入离散命令队列                    │
│                                                                   │
│     b) update({})                                                 │
│        - 每电机：isConfigured() 判通信                             │
│        - 离线：offline计数+1，跳过收发                             │
│        - 在线：receive(PDO) -> 状态机 -> send(PDO)                │
│        - service_discrete_commands() 做离散命令重试/验收           │
│                                                                   │
│     c) update_status_snapshot()                                   │
│        - 加锁写 status_snapshot_                                   │
│                                                                   │
│     d) 可选 status_callback_(status_snapshot_)                    │
│                                                                   │
│     e) 绝对时间睡眠到下一个 1ms 周期                               │
│        next_period += 1ms; clock_nanosleep(TIMER_ABSTIME, ...)    │
│   }                                                               │
└───────────────────────────────────────────────────────────────────┘
        │
        ▼
用户线程任意时刻可调用：
- send_command(...) -> 入队（异步）
- get_status()/get_joint_*() -> 读快照（互斥锁保护）
- shutdown() -> running_=false + join，等待实时线程退出

```

### 运行模式切换

``` c++
void MYACTUA::handle_mode_switching(MotorState& motor)
{
    uint16_t sw = motor.rx.status_word;

    switch (motor.mode_switch_step)
    {
        case ModeSwitchStep::IDLE:
            motor.mode_switch_step = ModeSwitchStep::SET_MODE_CLEAR_DISABLE;
            break;

        case ModeSwitchStep::SET_MODE_CLEAR_DISABLE:
            motor.tx.op_mode = motor.target_mode;
            motor.tx.target_pos = motor.rx.pos;
            motor.tx.target_vel = 0;
            motor.tx.target_torque = 0;
            motor.tx.control_word = CMD_SHUTDOWN;
            motor.mode_switch_step = ModeSwitchStep::ENABLE;
            break;

        case ModeSwitchStep::ENABLE:
            if (!is_switched_on(sw) && !is_operation_enabled(sw)) {
                if (is_ready_to_switch_on(sw)) {
                    motor.tx.control_word = CMD_SWITCH_ON;
                    motor.mode_switch_step = ModeSwitchStep::OPERATING;
                } else {
                    motor.tx.control_word = CMD_SHUTDOWN;
                }
            } else
                motor.tx.control_word = CMD_SHUTDOWN;
            break;

        case ModeSwitchStep::OPERATING:
            if(is_switched_on(sw)){
                if (is_operation_enabled(sw)) {
                    motor.mode_switch_step = ModeSwitchStep::DONE;
                } else {
                    motor.tx.control_word = CMD_ENABLE_OPERATION;
                }
            }else
                motor.tx.control_word = CMD_SWITCH_ON;
            break;

        case ModeSwitchStep::DONE:
            if (motor.rx.op_mode == motor.target_mode) {
                motor.mode_switch_step = ModeSwitchStep::IDLE;
                motor.step = MotorStep::RUNNING;
            } else {
                motor.mode_switch_step = ModeSwitchStep::SET_MODE_CLEAR_DISABLE;
            }
            break;
    }
}
```

### 避免通信波动

> 负责 EtherCAT 多电机实时控制链路设计，针对总线抖动与瞬时失联，将离散指令设计为**事务化状态机**、连续指令设计为 **freshest-wins** 实时流，落地重试确认、**超时降级**与平滑恢复机制。

实时线程是 1kHz 周期，先处理上层命令，再执行一次 EtherCAT 周期，再更新状态快照，motor_control.cpp 。我会把它解释成：

- 控制面和数据面分离。
- 上层线程只投递命令，不直接碰实时 PDO。
- 实时线程统一仲裁命令、状态机和通信状态，避免多线程直接打控制字。

这点很加分，因为它体现了实时系统里“单写者模型”的意识。

**离散指令**
STOP / RESTART / SET_MODE 被建模成离散命令。每个电机各自有一个离散命令队列，并且命令不是“发出即完成”，而是经过：

`QUEUED -> APPLY_PENDING -> VERIFYING -> DONE / FAILED`。

> 对离散指令，我把它当成一个小事务。通信抖动时，不能因为主站发过一次就认为动作已经完成，而是要以从站状态字和模式反馈为准做闭环确认。

然后补上这几个硬指标，很像资深工程师：

- 掉线时不推进命令阶段，只冻结等待，motor_control.cpp (line 439)
- 每 10 个周期重试一次，motor_control.cpp (line 22)，最多重试 100 次
- 总超时 5 秒
- 必须连续 3 个周期满足判据才算成功，防止抖动时“误判成功”，motor_control.cpp (line 472)

> 离散命令的关键不是低延迟，而是抗抖动条件下的最终一致性。

---

**连续指令**
SET_SETPOINTS 在这套代码里**没有走事务状态机**，而是**只更新 setpoint 缓存**，motor_control.cpp (line 348)。上层 `apply_action()` 只是做限位和单位转换，再异步下发连续目标，robot_interface.cpp (line 245)。

然后在实时线程里，**每周期拿“当前最新 setpoint”生成目标值**；如果某个电机这一拍通信不正常，就直接跳过，不接收、不发送，也不覆写控制状态，motor_control.cpp (line 126)。

你可以把它总结成一句非常像专家的话：

> 连续指令不做补发语义，只做最新值语义。因为过期的速度、位置、力矩命令即使最终送达，也可能已经不再安全。

---

**为什么不能统一都做重试？**

> 因为两类命令的失效模型不一样。
> 离散命令是状态迁移，比如停机、重启、切模式，重试是合理的，因为目标状态在未来仍然有效。
> 连续命令是时序敏感量，比如某一时刻的速度或力矩，过了时效窗口再送达，物理意义就变了，盲目重传反而可能造成控制突变。

这段很关键，很多人答不到这个层次。

---

**进一步工程化时，会怎么增强**
这里要明确：下面是我基于当前代码的“工程升级思路”，不是说现在已经全做了。

1. 对连续指令加`freshness watchdog`

   如果最近 N 个周期没收到新的上层目标，或者总线连续异常超过阈值，就不要一直无限期保持旧值。

   更合理的是分层降级：

   - 短时抖动：保持上一拍命令
   - 中等时长：做斜坡减速或力矩衰减到 0
   - 长时失联：切 STOP 或 Quick Stop
   - 恢复后：不要瞬间恢复到最新大步长命令，而是重新对齐状态后再平滑接管

2. 对离散指令加优先级和抢占
   现在的队列设计已经不错，但如果工程再往前走，我会把 STOP / E-STOP 设成最高优先级，可以打断普通 SET_MODE。
   因为安全动作不应该排队等。

3. 对通信健康度做更细监控

   当前主要使用`isConfigured()` 判断链路是否正常。如果做量产级方案，还会加：

   - 周期级丢包统计
   - 连续丢包长度
   - 恢复次数
   - 状态字异常频率
   - 模式切换失败率
   - 控制环 jitter 统计

这样不只是“知道掉线了”，而是能知道“掉线模式是什么”。

---

**一段 1 分钟回答稿**
你可以直接说这段：

> 我处理通信波动时，首先会把命令分成离散指令和连续指令，因为两者语义完全不同。
> 对离散指令，比如停机、重启、模式切换，我按事务处理，核心是状态机、重试、超时和设备侧闭环确认。发出去不算成功，必须连续多个周期读到目标状态才算完成。
> 对连续指令，比如位置、速度、力矩目标，我按实时流处理，核心是最新值优先、过期值丢弃、短时保持、超时降级。因为连续命令关心的是时效性，不是必达性，盲目补发历史命令可能更危险。
> 这样做的结果是，系统在通信抖动时不会出现不可预测行为，而是能保持安全、平滑，并且恢复逻辑清晰。

**一段 3 分钟深挖版**
如果对方愿意继续听，你再补：

> 在实现上，我倾向于把上层命令和实时控制线程解耦。上层只投递命令，实时线程统一做仲裁，避免多线程直接操作控制字。
> 离散指令我会做 per-motor command queue，并给每条命令建模生命周期，比如 queued、apply、verifying、done、failed。遇到短时通信抖动时，不推进状态机；链路恢复后继续验证。这样能防止因为瞬时波动把一个本来应该成功的模式切换误判成失败。
> 连续指令我不会设计成 ACK 型协议，而是设计成 freshest-wins。因为控制目标是一个流，真正重要的是当前时刻的控制意图，而不是历史每一帧都必须执行。短抖动可以 hold，上层如果持续断流，则逐步衰减到安全状态，超过阈值再进入 stop 或 quick stop。
> 本质上，这是把“可靠性”和“实时性”拆开处理：离散指令要可靠，连续指令要实时。

**一个很加分的收尾**
最后你可以补一句：

> 我一般不把通信波动简单理解成“网络不好”，而是把它看成控制系统的一部分设计输入。真正好的方案不是尽量把包发出去，而是让系统在包丢了、延迟了、乱序了的时候，仍然表现出可解释的物理行为。



## 调试记录

### 进入SAFEOP

#### 问题复现

`ethercat slave`可以扫到从站，但是无法进入`OP(online && operational)`状态。

查看内核侧提示：

``` shell
dmesg -T | grep -Ei "EtherCAT|SAFEOP|watchdog|AL"
```

最常见是两类：

- Sync manager watchdog（经常表现为卡 SAFEOP）
- PDO/SM 配置不匹配（第二个从站对象或映射与第一个不完全一致）

![image-20260416101505233](./assets/image-20260416101505233.png)

---

排查方法：

1. 用实时调度运行程序，先排除主站周期抖动：

   ````shell
   sudo chrt -f 90 ./stop_read_status
   
   sudo ./stop_read_status
   
   sudo MYACTUA_ECAT_DC_ASSIGN_ACT=0 ./ID_test
   
   sudo MYACTUA_ECAT_DC_ASSIGN_ACT=0x300 MYACTUA_ECAT_DC_SYNC0_CYCLE_NS=1000000 MYACTUA_ECAT_DC_SYNC0_SHIFT_NS=200000 ./ID_test
   sudo MYACTUA_ECAT_DC_ASSIGN_ACT=0x300 MYACTUA_ECAT_DC_SYNC0_CYCLE_NS=1000000 MYACTUA_ECAT_DC_SYNC0_SHIFT_NS=300000 ./ID_test
   sudo MYACTUA_ECAT_DC_ASSIGN_ACT=0x300 MYACTUA_ECAT_DC_SYNC0_CYCLE_NS=1000000 MYACTUA_ECAT_DC_SYNC0_SHIFT_NS=500000 ./ID_test
   
   
   cd /home/cat/Myactua_Ethercat/src/motors/build
   
   ````

2. 固定网卡参数并关 EEE：
   ```shell
   sudo ethtool --set-eee enp8s0 eee off
   sudo ethtool -s enp8s0 speed 100 duplex full autoneg off
   ```

3. 再看状态是否仍报 0x001A：
   ``` shell
   sudo ethercat slaves -v
   dmesg -T | grep -Ei "EtherCAT|AL status|SAFEOP|Synchronization"
   ```

4. 做 A/B 交换测试（不改代码）：交换两台从站物理位置/网线，看错误是“跟设备走”还是“跟位置走”。

现在这组现象里，PDO 已匹配 + 0x001A，最可能就是 **DC 同步时序/实时性/物理链路质量** 这条线。 

#### 潜在原因

##### **Sync0 Shift Time (4.4ms) 严重偏大**

这是最可疑的参数。`sync0_shift = 4,400,000ns = 4.4ms`，而周期只有 `1ms`。

**Shift Time 的含义**：Sync0脉冲相对于参考时钟上升沿的相位偏移。它定义了从站应该在参考时间点之后多久触发Sync0中断来锁存PDO数据。

**4.4ms偏移的问题**：

- 从站期望在参考时钟后4.4ms收到Sync0信号
- 但主站周期只有1ms，意味着主站在每个1ms周期发送数据
- 从站等待4.4ms才触发Sync0，相当于要等4个多周期
- 这导致从站在Safe-OP状态下反复尝试同步但无法在预期时间窗口内完成数据交换
- IGH主站在DC同步过程中需要反复调整参考时钟漂移，直到从站确认同步成功
- **偏移值不合理使得同步收敛非常慢**，甚至可能需要多次重试才能进入OP

**合理的Shift Time应该是多少**：
- 通常Shift Time应远小于Cycle Time，典型值为0或几十微秒
- 它的目的是给从站留出处理时间（从收到帧到Sync0触发之间的时间）
- 对于1ms周期，Shift Time通常设为 `0` 或一个较小的值（如100~500μs），而不是4.4ms

##### **ESI中 CycleTimeSync0 默认为 0**

ESI文件中 `<CycleTimeSync0 Factor="1">0</CycleTimeSync0>` 默认值为0，表示从站没有预设的DC周期期望。虽然代码中设置了1ms，但从站固件可能需要一定时间来"适应"主站配置的DC周期，特别是在首次同步时。

##### **SafeopOpTimeout = 9秒**

ESI定义了9秒的Safe-OP到OP超时。当DC同步困难时，从站可能在这个超时内反复尝试同步，导致整体等待时间很长。

##### **多从站DC同步收敛**

系统配置了10个从站（含转发站），所有从站都需要同时完成DC同步才能进入OP。Shift Time不合理时，每个从站的同步都可能很慢，整体等待时间叠加。

---

#### 为什么需要DC时钟？

##### **伺服电机控制环路依赖DC同步**

这是最根本的原因。伺服电机（特别是CSP/CSV/CST模式）的内部控制环路需要精确的时序参考：

- **DC模式下**：从站的Sync0中断在每个周期的固定时刻触发，从站在该时刻锁存PDO数据并执行控制算法。主站和从站的控制环路严格同步，位置/速度/扭矩命令在确定性时刻被采样和执行。
- **无DC模式（SM-Sync）**：从站仅在收到新的SM事件（即收到主站帧）时处理数据，没有固定的时间基准。数据处理的时刻取决于帧到达的时间，而这个时间有抖动。

**对于CSP（周期同步位置）模式**，电机固件通常**强制要求DC同步**，因为：
- 位置插补需要精确的周期时序
- 多轴协调运动需要所有轴在同一时刻更新
- 没有DC同步，电机可能拒绝使能或无法正确执行位置命令

##### **从站内部控制环与PDO更新失步**

无DC时，从站的控制环以自身晶振频率自由运行，而PDO数据的更新时刻由主站帧到达时间决定（有抖动）。这导致：
- 从站在控制环周期中间收到新命令 → 命令被延迟到下一个控制周期执行
- 从站刚处理完一个周期，新数据又到达 → 数据被覆盖或丢失
- 控制环和PDO更新之间的相位关系不确定 → 通信看似正常但数据无效

##### **Sync Error Counter触发保护**

ESI中定义了 `Sync Error Counter Limit`（对象0x1C32:2 / 0x1C33:2），在无DC模式下，从站可能检测到同步错误（因为期望的同步机制不存在），累计超过阈值后进入错误状态，导致通信中断。

##### **Watchdog行为不同**

DC模式下，从站通过Sync0信号来重置看门狗；无DC模式下，从站通过SM事件重置看门狗。如果从站固件在无DC时对看门狗的处理不同，可能导致数据被认为无效。

#### 总结

| 现象             | 根因                                                | 优先级   |
| ---------------- | --------------------------------------------------- | -------- |
| DC开启时OP慢     | **Sync0 Shift Time = 4.4ms 远大于Cycle Time = 1ms** | ⭐⭐⭐ 最高 |
| DC开启时OP慢     | 多从站同步收敛叠加                                  | ⭐⭐       |
| 关闭DC后通信异常 | 电机CSP模式强制要求DC同步                           | ⭐⭐⭐ 最高 |
| 关闭DC后通信异常 | 控制环与PDO更新失步                                 | ⭐⭐       |

**核心结论**：问题不是"要不要用DC"（电机必须用DC），而是**DC参数配置不当**。最关键的修改方向是将 `sync0_shift` 从 `4400000` 调整为一个合理值（如 `0` 或一个小于cycle_time的值），这样DC同步应该能快速完成，从站可以正常进入OP并通信。

### EtherCAT启动死锁

> 最终根因：NetworkManager 在冷启动时自动 bring-up EtherCAT 专用网口 `eth0`，进入 `ec_stmmac` 的 `stmmac_open()` 路径后触发 RTNL / RT-mutex 锁问题，随后演化为 `scheduling while atomic` 和 RCU stall，导致整机逐步失去响应。

#### 问题复现

前一天在开发板上正常执行：

```bash
sudo poweroff
```

系统关机后再物理断电。第二天重新上电后，VS Code Remote-SSH 无法连接：

```text
ssh: connect to host 192.168.5.237 port 22: Connection timed out
```

Windows 上执行：

```cmd
ping 192.168.5.237
```

原始结果：

```text
正在 Ping 192.168.5.237 具有 32 字节的数据:
来自 192.168.5.179 的回复: 无法访问目标主机。
来自 192.168.5.179 的回复: 无法访问目标主机。
来自 192.168.5.179 的回复: 无法访问目标主机。
来自 192.168.5.179 的回复: 无法访问目标主机。
```

随后：

```cmd
arp -a
```

在 `192.168.5.179` 对应的局域网接口下没有发现：

```text
192.168.5.237
```

这里第一反应不能是“检查 sshd”或“重装 VS Code Remote-SSH”。因为 SSH 的数据路径至少是：

```text
SSH
↓
TCP/22
↓
IP
↓
ARP / 邻居发现
↓
Ethernet / Wi-Fi
```

当本机连 `192.168.5.237` 的 MAC 地址都解析不到时，TCP 22 根本还没有机会建立。因此：

```text
SSH timeout 是症状，
故障一定发生在 SSH 之前。
```

``` text
SSH timeout
→ 判断是否是网络层
→ 串口确认系统启动状态
→ 从大量 kernel log 中找到“第一条破坏性异常”
→ 顺着 call trace 定位到 NetworkManager / ec_stmmac
→ U-Boot + initramfs 无损救援
→ A/B 验证
→ sysfs 映射物理网口
→ 将 EtherCAT NIC 永久设为 NetworkManager unmanaged
```

#### 串口日志：追到内核死锁

开发板 HDMI 没有任何输出，SYS LED 先慢速双闪，之后常亮。于是接入 Debug UART。最初看到的原始串口信息是：

``` text
Debian GNU/Linux 12 lubancat ttyFIQ0

[username:password] root:root cat:temppwd

Modify information : /etc/issue

lubancat login: [    7.345331] rk_pcie_establish_link: 371 callbacks suppressed
[    7.345347] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.365555] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.386605] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.407644] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.428699] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.449730] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.470776] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.491818] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.512863] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.533899] rk-pcie fe170000.pcie: PCIe Linking... LTSSM is 0x3
[    7.744232] rk-pcie fe170000.pcie: PCIe Link Fail, LTSSM is 0x3, hw_retries=1
[    8.772430] rk-pcie fe170000.pcie: failed to initialize host
[   15.109993] platform mtd_vendor_storage: deferred probe pending
```

只要 `login:` 已经出现，就说明系统至少已经经过：

```text
BootROM
→ U-Boot
→ Linux kernel
→ rootfs
→ systemd/getty
```

所以此时不能下结论说“板子卡死在 PCIe 初始化”或“系统没有启动”。这也是嵌入式 Linux 调试中非常重要的一点：

```text
某个 driver probe fail
≠ 整个系统 boot fail
```

PCIe 的这些报错可能来自某一路没有连接有效设备。真正要做的是继续向前寻找**第一条会破坏系统调度或锁状态的异常**。

##### 出现`deadlock`

继续分析完整串口日志后，看到在 `NetworkManager` 启动、EtherCAT 网口开始初始化附近出现：

```text
Starting NetworkManager-di…nager Script Dispatcher Service...
[    5.592335] rk_gmac-dwmac-ethercat fe1c0000.ethernet eth0: Register MEM_TYPE_PAGE_POOL RxQ-0
[    5.592820] rk_gmac-dwmac-ethercat fe1c0000.ethernet eth0: Register MEM_TYPE_PAGE_POOL RxQ-1

[  OK  ] Started NetworkManager-dis…Manager Script Dispatcher Service.

[    5.670196] rk_gmac-dwmac-ethercat fe1c0000.ethernet eth0: PHY [stmmac-1:00] driver [RTL8211F Gigabit Ethernet] (irq=POLL)
[    5.670736] dwmac4: Master AXI performs any burst length
[    5.670757] rk_gmac-dwmac-ethercat fe1c0000.ethernet eth0: No Safety Features support found
[    5.670774] rk_gmac-dwmac-ethercat fe1c0000.ethernet eth0: IEEE 1588-2008 Advanced Timestamp supported
[    5.671016] rk_gmac-dwmac-ethercat fe1c0000.ethernet eth0: registered PTP clock
[    5.682334] rk_gmac-dwmac-ethercat fe1c0000.ethernet eth0: FPE workqueue start
[    5.682344] ------------[ cut here ]------------

[    5.682345] rtmutex deadlock detected

[    5.682351] WARNING: CPU: 2 PID: 1110 at kernel/locking/rtmutex.c:1642 __rt_mutex_slowlock_locked.constprop.0+0x128/0x160
[    5.682395] CPU: 2 PID: 1110 Comm: NetworkManager Tainted: G           O       6.1.99-rt36-rk3588 #6
```

这里已经出现了本次故障的第一条强证据：

```text
Comm: NetworkManager
rtmutex deadlock detected
```

也就是说，发生死锁检测时当前进程就是 `NetworkManager`，并且时间点正好位于：

```text
EtherCAT eth0 被打开
```

的过程中。

##### 查看`call trace`

**接着看 call trace**：

```text
Call trace:
 __rt_mutex_slowlock_locked.constprop.0+0x128/0x160
 mutex_lock+0x78/0x90
 rtnl_lock+0x18/0x20
 __stmmac_open+0x1c0/0x4c0 [ec_stmmac]
 stmmac_open+0x40/0xd0 [ec_stmmac]
 __dev_open+0xe4/0x1e0
 __dev_change_flags+0x198/0x220
 dev_change_flags+0x20/0x60
 do_setlink+0x5fc/0xdd0
 __rtnl_newlink+0x500/0x880
 rtnl_newlink+0x4c/0x74
 rtnetlink_rcv_msg+0x11c/0x384
 netlink_rcv_skb+0x58/0x124
 rtnetlink_rcv+0x14/0x20
 netlink_unicast+0x268/0x334
 netlink_sendmsg+0x198/0x3ec
 ____sys_sendmsg+0x214/0x27c
 ___sys_sendmsg+0x7c/0xd4
 __sys_sendmsg+0x64/0xc0
```

调用栈应该**从下往上理解调用方向**：

```text
用户态 NetworkManager
↓
通过 netlink 请求修改网卡状态
↓
rtnetlink_rcv_msg
↓
do_setlink / dev_change_flags
↓
__dev_open
↓
stmmac_open [ec_stmmac]
↓
__stmmac_open [ec_stmmac]
↓
rtnl_lock
↓
RT-mutex slow path
↓
deadlock detected
```

这里最值得关注的是：

```text
__dev_open
→ stmmac_open
→ __stmmac_open
→ rtnl_lock
```

Linux 网络设备的 open/状态修改本身就是在 RTNL 体系下进行的。如果驱动的 open 路径中又不恰当地获取 RTNL，就存在递归锁获取或错误锁上下文的可能。因此问题从“NetworkManager 网络配置错误”进一步缩小成：

```text
NetworkManager 是触发者；
ec_stmmac 的 open / locking path 是真正值得审查的底层代码。
```

几毫秒后，串口继续输出：

```text
[    5.689088] BUG: scheduling while atomic: NetworkManager/1110/0x00000002
[    5.689092] Modules linked in: ... stmmac ec_stmmac(O) ... ec_master(O)
[    5.689122] CPU: 2 PID: 1110 Comm: NetworkManager Tainted: G        W  O       6.1.99-rt36-rk3588 #6
[    5.689130] Call trace:
[    5.689159]  __schedule_bug+0x50/0x64
[    5.689166]  __schedule+0x470/0x64c
[    5.689173]  schedule+0x58/0xd0
[    5.689179]  __rt_mutex_slowlock_locked.constprop.0+0x13c/0x160
[    5.689187]  mutex_lock+0x78/0x90
[    5.689191]  rtnl_lock+0x18/0x20
[    5.689196]  __stmmac_open+0x1c0/0x4c0 [ec_stmmac]
[    5.689236]  stmmac_open+0x40/0xd0 [ec_stmmac]
[    5.689261]  __dev_open+0xe4/0x1e0
[    5.689266]  __dev_change_flags+0x198/0x220
[    5.689272]  dev_change_flags+0x20/0x60
[    5.689277]  do_setlink+0x5fc/0xdd0
```

这条信息的含义比普通 warning 严重得多：

```text
scheduling while atomic
```

表示当前执行上下文处于“不应该睡眠/调度”的状态，但代码却进入了会调度的路径。

结合前面的：

```text
rtnl_lock
→ mutex_lock
→ __rt_mutex_slowlock_locked
```

可以理解为：

```text
错误锁上下文
→ RT-mutex 进入慢路径
→ 尝试调度等待
→ 当前上下文又不允许这样调度
→ scheduling while atomic
```

此时系统虽然还能继续打印日志，但内核状态已经不健康了。大约 60 秒后，串口出现：

```text
[   66.413914] rcu: INFO: rcu_preempt detected stalls on CPUs/tasks:
[   66.413941] rcu:     4-...!: (1 GPs behind) idle=b84c/1/0x4000000000000000 softirq=0/0 fqs=0 rcuc=60003 jiffies(starved)
[   66.413972]  (detected by 0, t=60002 jiffies, g=3213, q=103617 ncpus=8)
...
[   66.414383] rcu: rcu_preempt kthread starved for 60002 jiffies! g3213 f0x2 RCU_GP_WAIT_FQS(5) ->state=0x0 ->cpu=4
[   66.414404] rcu:     Unless rcu_preempt kthread gets sufficient CPU time, OOM is now expected behavior.
```

##### 分析 RCU stall

这里不能把 RCU stall 当成一个独立的新问题。RCU 需要 CPU 和 task 定期推进 grace period。如果内核因为前面的锁问题导致 CPU/task 长时间不能正常调度，就会出现：

```text
RCU grace period 无法推进
→ rcu_preempt kthread 长期得不到 CPU
→ RCU stall
```

因此因果顺序应该理解成：

```text
rtmutex deadlock
→ scheduling while atomic
→ 调度 / 锁状态恶化
→ RCU stall
```

而不是：

```text
RCU 配置错误
→ 导致前面的 NetworkManager 死锁
```

这也帮助排除了当时正在调试的：

```text
isolcpus
rcu_nocbs
irqaffinity
```

作为第一根因的可能性。

更晚，在约 205 秒时串口又出现：

```text
[  205.439575] rockchip-spi feb20000.spi: RK SPI transfer timed out
[  205.439591] rk806 spi2.0: SPI transfer failed: -110
[  205.439607] rockchip-spi feb20000.spi: state=0
[  205.439619] rockchip-spi feb20000.spi: tx_left=0
[  205.439630] rockchip-spi feb20000.spi: rx_left=3
...
[  205.439725] spi_master spi2: failed to transfer one message from queue
[  205.439735] spi_master spi2: noqueue transfer failed
[  205.439754] cpu cpu0: mem: failed to set voltage (850000 850000 950000 uV): -110

Error reading from serial device
```

看到：

```text
rk806
failed to set voltage
SPI transfer timed out
```

很容易怀疑供电、PMIC 或 RK806 硬件损坏。

但时间轴告诉我们：

```text
5.68 s   rtmutex deadlock
5.69 s   scheduling while atomic
66.41 s  RCU stall
205.44 s SPI / RK806 timeout
```

所以更加合理的判断是：

```text
RK806 timeout 是系统长时间失稳后的 secondary failure，
而不是整件事的第一根因。
```

这次排查中非常重要的一条经验就是：

> **内核日志不要看“哪一条报错最吓人”，而要看“哪一条最早改变了系统的正常控制流”。**

#### 用 U-Boot / initramfs 修复

##### 进入 U-Boot并查看分区

因为正常启动后很快进入内核异常，无法可靠地在完整系统里修改配置，于是进入 U-Boot。上电时按 `Ctrl+C` 停止 autoboot，进入：

```text
=>
```

执行：

```text
ext4ls mmc 0:2 /
```

确认 boot 分区中存在：

```text
System.map-6.1.99-rt36-rk3588
boot.cmd
boot.scr
config-6.1.99-rt36-rk3588
dtb/
extlinux/
initrd-6.1
uEnv/
Image-6.1.99-rt36-rk3588
```

继续：

```text
ext4ls mmc 0:2 /dtb/
```

看到：

```text
rk3588-lubancat-5.dtb
rk3588-lubancat-5io.dtb
rk3588-lubancat-5-v2.dtb
...
```

##### 阻止NetworkManager

为了做最小变量 A/B，思路是：

```text
保留 kernel
保留 PREEMPT_RT
保留 ec_stmmac
保留 EtherCAT
只阻止 NetworkManager
```

也就是尝试在这一次启动中加入：

```text
systemd.mask=NetworkManager.service
```

第一次手工启动没有进入正常 rootfs，而是出现：

```text
[  212.673179] mmcblk0: mmc0:0001 EG1061 117 GiB
[  212.678818]  mmcblk0: p1 p2 p3
...
Begin: Waiting for root file system ...
Gave up waiting for root file system device.  Common problems:
 - Boot args (cat /proc/cmdline)
   - Check rootdelay= (did the system wait long enough?)
 - Missing modules (cat /proc/modules; ls /dev)
ALERT!  PARTUUID=614e0000-0000 does not exist.  Dropping to a shell!

BusyBox v1.30.1 ...
(initramfs)
```

这里首先看到：

```text
mmcblk0: p1 p2 p3
```

证明：

```text
eMMC 已经被内核识别
分区表也正常
```

但：

```text
PARTUUID=614e0000-0000 does not exist
```

说明问题是：

```text
kernel cmdline 指定了一个错误 / 不完整的 root PARTUUID
```

而不是 eMMC 坏了。在 `(initramfs)` 中执行：

```sh
cat /proc/cmdline
```

实际看到：

```text
storagemedia=emmc androidboot.storagemedia=emmc androidboot.mode=normal root=PARTUUID=614e0000-0000 boot_part=2 earlyprintk console=ttyFIQ0 consoleblank=0 loglevel=7 rootwait rw rootfstype=ext4 isolcpus=7 rcu_nocbs=7 irqaffinity=0-5 systemd.mask=NetworkManager.service ...
```

继续：

```sh
ls -l /dev/mmcblk*
```

看到：

```text
/dev/mmcblk0
/dev/mmcblk0p1
/dev/mmcblk0p2
/dev/mmcblk0p3
/dev/mmcblk0boot0
/dev/mmcblk0boot1
/dev/mmcblk0rpmb
```

然后：

```sh
blkid /dev/mmcblk0p3
```

得到：

```text
/dev/mmcblk0p3: UUID="c97af8b3-8f31-46cf-9839-e857d41119aa" BLOCK_SIZE="4096" TYPE="ext4" PARTLABEL="rootfs" PARTUUID="614e0000-0000-4b53-8000-1d28000054a9"
```

这一步把问题彻底分开了：

```text
真实 rootfs:
    /dev/mmcblk0p3
    PARTUUID=614e0000-0000-4b53-8000-1d28000054a9

手工启动使用:
    root=PARTUUID=614e0000-0000
```

所以：

```text
rootfs 没坏
eMMC 没坏
只是手工 bootarg 不正确
```

此时没有继续重刷系统，而是利用 initramfs 直接挂载真实 rootfs：

```sh
mkdir -p /mnt/root
mount -t ext4 /dev/mmcblk0p3 /mnt/root
ls /mnt/root
```

确认真实 Debian 根目录存在后，在 rootfs 上直接创建 systemd mask：

```sh
ln -s /dev/null /mnt/root/etc/systemd/system/NetworkManager.service
sync
umount /mnt/root
reboot -f
```

这等价于正常系统中的：

```bash
systemctl mask NetworkManager.service
```

**`mask` 的本质就是**：

```text
/etc/systemd/system/NetworkManager.service -> /dev/null
```

比 `disable` 更强，因为 systemd 即使被其他 unit 依赖，也无法再启动这个 service。

##### 进行A/B验证

重新按照原来的正常 U-Boot / `boot.scr` / `uEnv.txt` 路径启动，只保留 NetworkManager 被 mask 这一项变化。

这次串口出现：

```text
[  OK  ] Reached target network.target - Network.
[  OK  ] Reached target network-online.target - Network is Online.
...
Starting ssh.service - OpenBSD Secure Shell server...
...
[  OK  ] Started ssh.service - OpenBSD Secure Shell server.
[  OK  ] Started gdm.service - GNOME Display Manager.
...
[  OK  ] Reached target multi-user.target - Multi-User System.
[  OK  ] Reached target graphical.target - Graphical Interface.

Debian GNU/Linux 12 lubancat ttyFIQ0

[username:password] root:root cat:temppwd

lubancat login:
```

最关键的不是“看到 login”，而是这一次**完整日志中没有再出现**：

```text
rtmutex deadlock detected
BUG: scheduling while atomic
rcu_preempt detected stalls
```

而 EtherCAT 相关模块仍然正常加载。于是得到一个很强的 A/B 结论：

```text
原始状态：
NetworkManager + ec_stmmac
→ deadlock

实验状态：
保留 ec_stmmac / EtherCAT / PREEMPT_RT
只禁止 NetworkManager
→ 系统稳定
```

因此可以高置信度判断：

```text
NetworkManager 自动操作 EtherCAT NIC
是死锁的触发条件。
```

然后需要进一步确认：

```text
到底 eth0 / eth1 哪个物理口是 EtherCAT？
```

执行：

```bash
for i in eth0 eth1; do
    echo "===== $i ====="
    ethtool -i $i
    readlink -f /sys/class/net/$i/device
    cat /sys/class/net/$i/address
done
```

原始输出：

```text
===== eth0 =====
Cannot get driver information: Device or resource busy
/sys/devices/platform/fe1c0000.ethernet
fa:fd:53:a0:a5:55

===== eth1 =====
Cannot get driver information: Device or resource busy
/sys/devices/platform/fe1b0000.ethernet
f6:fd:53:a0:a5:55
```

`ethtool -i` 虽然因为设备 busy 没拿到 driver name，但：

```text
/sys/class/net/eth0/device
→ fe1c0000.ethernet
```

已经足够建立 Linux netdev 与 SoC GMAC 的映射。再结合启动日志：

```text
rk_gmac-dwmac-ethercat fe1c0000.ethernet
rk_gmac-dwmac fe1b0000.ethernet
```

可以确定：

```text
eth0 → fe1c0000 → EtherCAT 专用 GMAC
eth1 → fe1b0000 → 普通 Linux GMAC
```

于是永久配置 NetworkManager：

```bash
sudo mkdir -p /etc/NetworkManager/conf.d
sudo nano /etc/NetworkManager/conf.d/99-ethercat-unmanaged.conf
```

写入：

```ini
[keyfile]
unmanaged-devices=mac:fa:fd:53:a0:a5:55
```

这里使用 MAC，而不是：

```ini
interface-name:eth0
```

是为了避免未来驱动 probe 顺序变化导致 `eth0/eth1` 编号交换。MAC 更稳定地代表这一块 EtherCAT 物理 NIC。恢复 NetworkManager 后执行：

```bash
nmcli device status
ip -br link
ip -br addr
```

最终原始状态为：

```text
DEVICE          TYPE      STATE        CONNECTION
wlan0           wifi      已连接       JuShenShiYanShi_5G
lo              loopback  连接（外部） lo
p2p-dev-wlan0   wifi-p2p  已断开       --
eth1            ethernet  不可用       --
usb0            ethernet  不可用       --
can0            can       未托管       --
dummy0          dummy     未托管       --
eth0            ethernet  未托管       --
```

以及：

```text
lo      UNKNOWN  127.0.0.1/8 ::1/128
wlan0   UP       192.168.5.237/24 fe80::1036:5103:d359:a72f/64
eth0    DOWN
eth1    DOWN
usb0    DOWN
```

这里最终确认：

```text
192.168.5.237 = 开发板 wlan0
```

而：

```text
eth0 = EtherCAT，NetworkManager 未托管
```

这正是希望得到的最终架构：

```text
Management Plane
├── wlan0 → Wi-Fi / SSH / VS Code
└── eth1  → 普通 Ethernet

Real-Time Fieldbus Plane
└── eth0  → IgH EtherCAT / ec_stmmac
             NetworkManager unmanaged
```

所以最终修复并不是：

```text
永远关闭 NetworkManager
```

而是：

```text
让 NetworkManager 正常管理管理网络，
但永远不要触碰 EtherCAT 专用网口。
```

#### 问题原因

##### 安装脚本错误地把“逻辑接口名 eth0”当成“EtherCAT 物理网口”

上次安装脚本直接执行了：

```bash
mac="$(cat /sys/class/net/eth0/address)"
```

然后把这个 MAC 写入：

```text
ec_master main_devices
```

问题在于：

```text
eth0 / eth1
```

只是 Linux 动态分配的逻辑接口名，并不能永久代表某一块物理 GMAC。实际物理映射已经确认是：

```text
fe1c0000.ethernet
→ EtherCAT 专用 GMAC
→ 当前 netdev: eth0
→ MAC: fa:fd:53:a0:a5:55

fe1b0000.ethernet
→ 普通 Linux GMAC
→ 当前 netdev: eth1
→ MAC: f6:fd:53:a0:a5:55
```

而安装脚本运行时曾经读到：

```text
eth0 = f6:fd:53:a0:a5:55
```

于是把原本正确的：

```text
main_devices=fa:fd:53:a0:a5:55
```

错误改成：

```text
main_devices=f6:fd:53:a0:a5:55
```

这就是这次事故中最明确的配置错误。

------

##### 为什么“修改后当时还能正常”，直到后一次启动才彻底出问题

`/etc/modprobe.d/ethercat.conf` 被修改后，并不会自动改变已经加载到内核中的 `ec_master` 模块参数。也就是说可能发生：

```text
当前已经运行的 ec_master
仍然使用旧的正确 MAC fa:...
```

但磁盘上的：

```text
/etc/modprobe.d/ethercat.conf
```

已经被写成：

```text
main_devices=f6:...
```

因此脚本修改完成以后，当前系统仍可能继续正常运行。直到后续 reboot / cold boot：

```text
重新加载 ec_master
↓
重新读取 /etc/modprobe.d/ethercat.conf
↓
错误的 f6:... 第一次真正生效
```

所以用户体验会非常像：

```text
之前一直正常
→ 某次改完也没马上出问题
→ 关机以后第二天突然起不来
→ 此后每次启动都复现
```

这也能解释为什么过去做过很多次 cold boot 都没有问题：**以前磁盘上的 `main_devices` 还是正确的；真正改变的是后来的持久化配置。**

#####  `main_devices` 写错后，EtherCAT Master 没有正确匹配 EtherCAT 物理口

正确的 EtherCAT 口是：

```text
fa:fd:53:a0:a5:55
```

但 `ec_master` 被配置成寻找：

```text
f6:fd:53:a0:a5:55
```

因此 EtherCAT Master 无法按预期匹配：

```text
fe1c0000.ethernet
```

对应的 EtherCAT 物理接口。这里需要注意，严谨地说：

```text
main_devices 写错
```

和：

```text
NetworkManager 会去打开 EtherCAT NIC
```

不是完全等价的一步因果。更准确的是两个条件同时存在：

```text
EtherCAT Master 配置错误
+
EtherCAT NIC 没有提前设置为 NetworkManager unmanaged
```

于是这个实时专用网口仍有机会被普通 Linux 网络管理器操作。

------

##### NetworkManager 是直接触发死锁的条件

NetworkManager 启动后，把 EtherCAT `eth0` 当作普通 Ethernet 接口尝试 bring-up。串口日志的关键时序是：

```text
NetworkManager 启动
↓
rk_gmac-dwmac-ethercat fe1c0000.ethernet eth0 初始化
↓
PHY / PTP / FPE 初始化
↓
rtmutex deadlock detected
```

并且内核明确显示：

```text
PID: 1110
Comm: NetworkManager
```

调用链进一步给出：

```text
NetworkManager
→ netlink
→ rtnetlink
→ do_setlink
→ dev_change_flags
→ __dev_open
→ stmmac_open [ec_stmmac]
→ __stmmac_open [ec_stmmac]
→ rtnl_lock
→ RT-mutex slow path
```

因此可以确定：

```text
NetworkManager bring-up EtherCAT NIC
```

是这次内核死锁的**直接触发动作**。

------

##### `ec_stmmac` 本身还存在潜在的锁设计缺陷

即使 EtherCAT 专用网口原则上不应该由 NetworkManager 管理，一个健壮的网络驱动也不应该因为：

```bash
ip link set eth0 up
```

或者类似的 netlink 操作，就把整台 Linux 主机拖死。实际调用链中出现：

```text
__dev_open
→ stmmac_open
→ __stmmac_open
→ rtnl_lock
```

而网络设备 open 本身已经处于 RTNL 相关调用路径中，因此 `ec_stmmac` 内部再次获取 RTNL 很可疑。最终表现为：

```text
rtmutex deadlock detected
↓
BUG: scheduling while atomic
↓
RCU stall
↓
系统逐步失去响应
```

所以这次事故不能只归结为“MAC 配错了”。更完整的定义是：

```text
安装脚本设备识别错误
+
缺少 NetworkManager 隔离保护
+
ec_stmmac 潜在 locking bug
```

三者叠加。日志时间顺序非常重要：

```text
约 5.68 s
rtmutex deadlock detected

约 5.69 s
scheduling while atomic

约 66 s
rcu_preempt detected stalls

约 205 s
RK SPI transfer timed out
rk806 SPI transfer failed
failed to set voltage
```

因此合理的因果顺序是：

```text
网络驱动锁死
↓
调度状态异常
↓
RCU grace period 无法推进
↓
系统整体越来越失去响应
↓
其他驱动访问也开始 timeout
```

##### 为什么现在的 `NetworkManager unmanaged` 配置非常重要

现在增加：

```ini
[keyfile]
unmanaged-devices=mac:fa:fd:53:a0:a5:55
```

相当于给系统加了一道独立的安全防线。

以后即使：

```text
main_devices
```

再次被错误写坏，NetworkManager 也不会主动操作 EtherCAT 物理口。这样错误最多退化为：

```text
/dev/EtherCAT0 不出现
EtherCAT Master 启动失败
机器人程序 fail-fast
```

而不是：

```text
NetworkManager 打开 EtherCAT NIC
→ kernel deadlock
→ SSH 丢失
→ 整机失联
```

这体现了一个很重要的系统设计原则：配置错误应该让功能启动失败，而不应该让整台主机崩溃\boxed{ \text{配置错误应该让功能启动失败，而不应该让整台主机崩溃} }

##### 原因总体概括

```text
安装脚本假设 eth0 永远等于 EtherCAT 口
↓
某次运行时 eth0 实际对应普通 GMAC
↓
把 main_devices 从正确的 fa:... 错写成 f6:...
↓
配置文件被永久保存
↓
下一次重新加载 ec_master 时错误参数生效
↓
EtherCAT Master 没有正确匹配 fe1c0000
↓
EtherCAT NIC 又没有提前配置为 NetworkManager unmanaged
↓
NetworkManager 自动 bring-up EtherCAT eth0
↓
进入 ec_stmmac::stmmac_open()
↓
错误/重复的 RTNL / RT-mutex 锁路径
↓
rtmutex deadlock detected
↓
scheduling while atomic
↓
RCU stall
↓
整机逐步失去响应
```

所以一句话总结就是：

> **根本事故源头是安装脚本用动态接口名 `eth0` 识别 EtherCAT 物理设备，导致 `ec_master main_devices` 被持久化写错；同时系统没有预先隔离 EtherCAT NIC 与 NetworkManager，而 `ec_stmmac` 又存在潜在的 RTNL 锁缺陷，最终在下一次模块重新加载后由 NetworkManager bring-up 该网口触发整机死锁。**

#### 总结

这次问题可以压缩成s一个非常实用的故障分析框架：

```text
执行一个最小诊断命令
→ 看原始现象
→ 判断问题属于哪一层
→ 根据日志时间顺序找第一条破坏性异常
→ 顺着 call trace 找调用者和 driver
→ 做最小变量 A/B
→ 先恢复系统可维护性
→ 再做永久修复
```

几个关键知识点尤其值得记住。

**第一，SSH timeout 不等于 SSH 出错。**  
先用 `ping`、`arp` 判断 L2/L3 是否成立。如果 ARP 都不成立，就不要浪费时间检查 SSH key 和 VS Code。

**第二，Debug UART 是嵌入式 Linux 的生命线。**  
HDMI 没画面并不能说明 kernel 没启动，而 UART 可以判断系统到底在 BootROM、U-Boot、kernel、rootfs 还是 systemd 哪一层。

**第三，读 kernel log 时要看时间顺序。**  
这次最吓人的 `RK806 SPI transfer failed` 并不是根因。真正第一条破坏系统状态的是 5.68 秒的 `rtmutex deadlock detected`。

**第四，要学会读 call trace。**  
这次调用链不是抽象信息，而是直接告诉了问题路径：

```text
NetworkManager
→ netlink
→ rtnetlink
→ __dev_open
→ stmmac_open [ec_stmmac]
→ rtnl_lock
→ rtmutex deadlock
```

**第五，RCU stall 很多时候是“系统已经被前面的问题拖死”的表现。**  
不能看到 RCU stall 就立即归因于 `rcu_nocbs` 或 CPU isolation。

**第六，复杂问题最有效的方法是 A/B，不是同时改十个东西。**  
这次只改变 NetworkManager 一个变量，保留 EtherCAT、PREEMPT_RT、kernel、CPU isolation，从而建立了很强的因果证据。

**第七，U-Boot / initramfs 是恢复手段，而不是只用于刷机。**  
即使完整系统无法稳定进入 shell，只要 kernel 和 rootfs 还在，就可以从 initramfs 挂载真实 rootfs 修 systemd 配置，避免重刷系统。

简历中可以写成：

```text
RK3588 PREEMPT_RT / EtherCAT 系统级故障定位与恢复

- 在 RK3588 + Debian 12 + Linux PREEMPT_RT + IgH EtherCAT 平台上，
  定位冷启动后 SSH 失联及整机 stall 问题。
- 基于 ARP、Debug UART 与 kernel call trace，
  将问题从网络不可达下钻至
  NetworkManager → ec_stmmac → rtnl_lock 的 RT-mutex 锁异常，
  并分析 scheduling while atomic 与后续 RCU stall 的因果链。
- 使用 U-Boot / initramfs 挂载 eMMC rootfs 完成无重刷救援，
  通过最小变量 A/B 启动验证确认 NetworkManager 为 EtherCAT NIC 死锁触发条件。
- 基于 sysfs 建立 Linux netdev 与 RK3588 GMAC 映射，
  按 MAC 将 EtherCAT NIC 配置为 NetworkManager unmanaged，
  实现管理网络与实时 EtherCAT 数据平面隔离并恢复 Wi-Fi / SSH。
```

面试时最值得讲的不是“我会哪些 Linux 命令”，而是这一句话：

```text
我不是从 SSH 配置开始试，而是先判断故障层级；
不是看到最后一个 error 就猜根因，而是按时间轴找到第一条破坏性异常；
最后通过单变量 A/B 验证，把系统级现象收敛到了一个具体 driver locking path。
```

这才是这次排障最有价值的部分。

# Xsens陀螺仪

## 前置知识

### **大端序与小端序（Endianness）**

<img src="assets/大端序与小端序.png" alt="大端序与小端序" style="zoom:50%;" />

注意，大端序与小端序改变的是**字节的排列顺序**，不是每个字节内部的二进制位顺序，也不会改变正确解码后的数值。当前项目**按照大端序解析** Xsens 角速度报文。Linux 官方 SocketCAN 文档也明确指出，CAN 载荷没有统一规定的默认字节序，具体的解释方式由上层协议决定。

### 补码

> 在模系统中，减去一个数等于加上这个数对模的补数。

$b + b_{补} = 0 (mod)$，因此  $-b = b_{补}(mod)$， 因此 $a - b = a + b_{补}(mod)$。

> 为什么在计算机中是取反加 1 ？ 

假设位宽为 $n$，因此 $-b =  b_{补}(mod 2^n) = 2^n - b$ ，也就是$(2^n - 1) - b + 1$，$(2^n - 1)$在二进制中就是  $n$ 个 1，而**任何一个二进制数用全是 1 的二进制数去减，结果正好是将它的 0 变成 1，1 变成 0.**因此其实就是按绝对值位取反然后 + 1。

## CAN

### CAN帧的组成

<img src="assets/CAN帧组成.png" alt="CAN帧组成" style="zoom:50%;" />

在 Linux SocketCAN 开发中，CAN 控制器、驱动以及内核会处理许多底层通信细节，应用程序通常不需要自己计算 CAN 帧的 CRC，也不需要自行识别帧的起始和结束，Linux 提供的 `can_frame` 结构会向应用程序提供 ID、载荷长度及载荷等信息。

``` c++
struct can_frame {
    uint32_t can_id;    // 4 字节
    uint8_t  len;       // 1 字节
    uint8_t  __pad;     // 1 字节
    uint8_t  __res0;    // 1 字节
    uint8_t  len8_dlc;  // 1 字节
    uint8_t  data[8];   // 8 字节
};
```

#### CAN ID

当 Xsens IMU 发送一条消息时，总线上的其他节点都可以观察到该消息，并根据自身的接收规则决定是否处理。这种通信方式称为**广播通信（Broadcast Communication）**。Linux 主控并不是必须主动询问 IMU 当前的角速度是多少，IMU 可以按照配置主动、周期性地发送测量数据，Linux 主控负责接收并解析。

CAN ID 有两个主要作用：

- 在 CAN 协议层面，参与决定哪条消息优先获得总线使用权，即**仲裁（Arbitration）**：对于相同格式的 CAN 数据帧，**ID 数值越小，仲裁优先级越高**，但这不意味着高优先级报文可以打断一个已经开始正常传输的报文。
- 应用协议可以赋予它具体含义，在应用协议层面，用来**区分不同类型的消息**。

例如，Xsens MTi-600 系列协议文档中定义了以下消息：

| CAN ID（协议定义值） | 消息名称         | 含义               |
| -------------------- | ---------------- | ------------------ |
| `0x021`              | Quaternion       | 四元数姿态         |
| `0x032`              | RateOfTurn       | 角速度             |
| `0x034`              | Acceleration     | 加速度             |
| `0x035`              | FreeAcceleration | 去除重力后的加速度 |
| `0x051`              | Temperature      | 温度               |

这些定义来自 Xsens 官方协议手册，而不是 CAN 通用协议。

#####  **不是设备 ID**

<img src="assets/CANID不是设备ID.png" alt="CANID不是设备ID" style="zoom:50%;" />

同一个设备可以发送具有不同 ID 的消息。因此，CAN ID 更适合理解为**消息标识符**，而不是设备地址。

> 进一步思考：如果总线上同时存在两个 Xsens IMU，并且都使用 `0x032` 发送角速度数据，那么仅凭这个 ID，接收程序就无法区分数据来自哪个 IMU。这也是为什么实际工程中需要统一规划 CAN ID。

##### 总线仲裁

标准 CAN ID **使用 11 个二进制位**，因此其数值范围为：$ 0\sim 2^{11}-1=2047 $​。2047 转换成十六进制就是 `0x7FF`。CAN 总线存在两种逻辑状态：

| 逻辑值 | 名称   | 英文          |
| ------ | ------ | ------------- |
| 0      | 显性位 | Dominant Bit  |
| 1      | 隐性位 | Recessive Bit |

> 为什么要使用这两个特殊的名称？因为当多个节点同时向总线发送信号时，**0 可以覆盖 1，而 1 无法覆盖 0。（线与逻辑）**

**逐位仲裁（Bitwise Arbitration）**：假设两个不同节点分别发送这两个 ID 的标准数据帧，并同时竞争空闲的总线。首先将其转换成 11 位二进制：

| 消息   | 十六进制 | 十进制 | 二进制        |
| ------ | -------- | ------ | ------------- |
| 四元数 | `0x021`  | 33     | `00000100001` |
| 角速度 | `0x032`  | 50     | `00000110010` |

CAN ID 从最高有效位开始发送，每个节点在发送的同时监听总线。

<img src="assets/逐位仲裁.png" alt="逐位仲裁" style="zoom:50%;" />

**非破坏性仲裁（Non-destructive Arbitration）：**关键在于，当发送 `0x032` 的节点发现自己发送的是 1，而总线上实际出现的是 0，**它就知道存在优先级更高的竞争者**，于是主动退出仲裁。获胜节点不需要重新开始发送，其报文也没有因为这次竞争而被破坏。

 **非抢占性（Non-preemptive）**：优先级高不代表任何时候都能先发送，优先级决定的是竞争总线时谁获胜，而不是谁可以随时打断其他设备的通信。

##### `canid_t`：存储 CAN ID

- 标准帧（Standard Frame，SFF）：11 位 ID。
- 扩展帧（Extended Frame，EFF）：29 位 ID。
- Linux 的 `frame.can_id`：32 位无符号整数。

``` c++
#include <can.h>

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


/* special address description flags for the CAN_ID */
#define CAN_EFF_FLAG 0x80000000U /* EFF/SFF is set in the MSB */
#define CAN_RTR_FLAG 0x40000000U /* remote transmission request */
#define CAN_ERR_FLAG 0x20000000U /* error message frame */

/* valid bits in CAN ID for frame formats */
#define CAN_SFF_MASK 0x000007FFU /* standard frame format (SFF) */
#define CAN_EFF_MASK 0x1FFFFFFFU /* extended frame format (EFF) */
#define CAN_ERR_MASK 0x1FFFFFFFU /* omit EFF, RTR, ERR flags */
```

<img src="assets/canid数据结构.png" alt="canid数据结构" style="zoom:50%;" />

| 标志 | 全称                        | 作用                                 |
| :--- | :-------------------------- | :----------------------------------- |
| EFF  | Extended Frame Format       | 区分标准帧与扩展帧                   |
| RTR  | Remote Transmission Request | 远程请求帧（请求其他节点发送数据帧） |
| ERR  | Error Message Frame Flag    | 标记 Linux CAN 错误通知              |

### **SocketCAN**

#### 控制器、收发器、差分信号

- **控制器**：组装（识别） CAN 帧、仲裁、生成（校验） CRC；知道什么是 ID、数据帧、仲裁和 CRC。
- **收发器**：逻辑（差分）信号转换为差分（逻辑）电气信号；将逻辑上的 0 和 1 转换成总线上的电气信号，或者进行反向转换。

> 实际硬件中，CAN 控制器可能集成在处理器内部，也可能是独立芯片。收发器则常常是独立的硬件器件。

CAN 使用**差分信号**（Differential Signal）进行通信。接收端主要根据两根信号线之间的电压差判断逻辑状态： $V_{\mathrm{diff}}=V_{\mathrm{CAN\_H}}-V_{\mathrm{CAN\_L}} $。

<img src="assets/CAN差分信号.png" alt="CAN差分信号" style="zoom: 33%;" />

这也从物理层解释了我们上一轮学习的内容：**显性状态（有电压差，被主动拉高拉低）可以覆盖隐性状态**，从而实现总线仲裁。

#### **终端电阻**

对于常见的高速 CAN 总线，通常需要在总线的两个物理末端分别接入一个 120 Ω 的终端电阻。

<img src="assets/终端电阻.png" alt="终端电阻" style="zoom:33%;" />

终端电阻主要用于抑制信号反射。需要记住：

- 通常是总线两个末端各接一个，而不是每个设备都接一个。部分设备内部已经集成了终端电阻。
- **终端电阻配置不当可能导致通信不稳定。**在实际接线前需要查看设备说明书，不能盲目增加电阻。

#### 从硬件到 Linux 应用程序

<img src="assets/从硬件到应用程序.png" alt="从硬件到应用程序" style="zoom: 80%;" />

##### **什么是 can0？**

Linux 网络接口可以进行如下类比：

| 接口名称（示例） | 含义                |
| ---------------- | ------------------- |
| `eth0`           | 以太网接口          |
| `wlan0`          | 无线网络接口        |
| `lo`             | 本地回环接口        |
| `can0`           | CAN 网络接口        |
| `can1`           | 另一个 CAN 网络接口 |
| `vcan0`          | 虚拟 CAN 网络接口   |

Linux **将 CAN 纳入统一的网络设备和 socket 接口体系**，这就是 SocketCAN 的基本设计思想。`can0` 不是 Xsens IMU 的名称，而是 Linux 主机上的 CAN 网络接口名称。如果一条 CAN 总线上连接了多个设备，那么通过同一个 `can0` 接口就可以接收这些设备发送的报文。

## `socket_can_config`：端口属性配置

### 前置知识

### 数据类型

#### `struct nlmsghdr`：netlink 消息头

``` c++
// /usr/include/linux/netlink.h
struct nlmsghdr {
	__u32		nlmsg_len;		// Length of message including header
	__u16		nlmsg_type;		// Message content type
	__u16		nlmsg_flags;	// Additional flags
	__u32		nlmsg_seq;		// Sequence number
	__u32		nlmsg_pid;		// Sending process port ID
};
```

#### `struct LinkRequest`：netlink 消息

``` c++
// 构造发送给内核的消息
struct LinkRequest {
    nlmsghdr  header;       // 消息类型、长度、序列号、标志位（执行什么操作）
    ifinfomsg info;         // 接口索引、状态、修改范围（操作哪个网络设备）
    char attributes[1024];  // CAN波特率及其他扩展配置属性1（修改设备的哪些参数）
};


struct ifinfomsg {
	unsigned char	ifi_family;
	unsigned char	__ifi_pad;
	unsigned short	ifi_type;	/* ARPHRD_* */
	int				ifi_index;	/* Link index	*/
	unsigned		ifi_flags;	/* IFF_* flags	*/
	unsigned		ifi_change;	/* IFF_* change mask */
};
```

#### `struct FdGuard`：RAII 避免内存泄漏

``` c++
// RAII 保护
struct FdGuard {
    explicit FdGuard(int descriptor)
        : fd(descriptor)
    {
    }

    ~FdGuard()
    {
        if (fd >= 0) {
            ::close(fd);
        }
    }

    FdGuard(const FdGuard&) = delete;
    FdGuard& operator=(const FdGuard&) = delete;

    int fd;
};
```

### 辅助函数

#### `add_attr()`：向 一个 message 添加属性

扩展属性采用 TLV 的数据组织方式。

``` c++
// /usr/include/linux/rtnetlink.h
struct rtattr {
	unsigned short	rta_len;
	unsigned short	rta_type;
};


// 向 netlink 的一个 message 添加属性
bool add_attr(nlmsghdr*    header,
              std::size_t  max_length,
              int          type,
              const void*  data,
              std::size_t  data_length,
              std::string* error)
{
    // type + len 与 value 的长度(扩展属性采用 TLV 的数据组织方式)
    const std::size_t attr_length = RTA_LENGTH(data_length);
    // 内存对齐
    const std::size_t next_length = NLMSG_ALIGN(header->nlmsg_len) + RTA_ALIGN(attr_length);
    if (next_length > max_length) {
        set_error(error, "netlink request is too large");
        return false;
    }

    // 把属性添加到消息中
    auto* attr = reinterpret_cast<rtattr*>(
        reinterpret_cast<char*>(header) + NLMSG_ALIGN(header->nlmsg_len));
    attr->rta_type = type;
    attr->rta_len  = attr_length;
    if (data_length > 0) {
        std::memcpy(RTA_DATA(attr), data, data_length);
    }

    header->nlmsg_len = next_length;
    return true;
}
```

#### `begin(end)_nested_attr`：先占位，后回填

这两个函数实现的是 netlink 的**“容器属性”两阶段构造**：

- `begin_nested_attr` —— 先占一个 空壳 （只有`rta_len = 4` 的头，长度未知），并把游标推进到壳后面；
- `end_nested_attr` —— 子属性全部塞完后，回头 用游标位置反算并回填 容器的真实长度。

之所以要拆成两个函数，是因为**长度在写入时根本不知道** ：netlink 的`rtattr` 必须把自己的总长度写在头部（`TLV` 的 L），而容器里要装多少东西只有塞完才知道，所以只能“先占位、后回填”。这和`std::vector` 先`reserve` 再`push_back` 最后才知道`size()` 是同一类问题。

``` c++
rtattr* begin_nested_attr(nlmsghdr*    header,
                          std::size_t  max_length,
                          int          type,
                          std::string* error)
{
    // 只先占 4 字节的容器头(type + len)
    const std::size_t attr_length = RTA_LENGTH(0);
    // 内存对齐
    const std::size_t next_length = NLMSG_ALIGN(header->nlmsg_len) + RTA_ALIGN(attr_length);
    if (next_length > max_length) {
        set_error(error, "netlink nested request is too large");
        return nullptr;
    }

    // 把属性添加到消息中
    auto* attr = reinterpret_cast<rtattr*>(
        reinterpret_cast<char*>(header) + NLMSG_ALIGN(header->nlmsg_len));
    attr->rta_type = type;
    attr->rta_len  = attr_length;

    header->nlmsg_len = next_length;
    return attr;
}


void end_nested_attr(nlmsghdr* header, rtattr* attr)
{
    attr->rta_len = static_cast<unsigned short>(
        reinterpret_cast<char*>(header) + header->nlmsg_len -
        reinterpret_cast<char*>(attr));
}
```

#### `send_request_and_wait_ack()`：发送请求并等待确认

构造要发送的完整的 `message`：

``` c++
// 发送请求并等待确认
bool send_request_and_wait_ack(int                fd,
                               nlmsghdr*          request,
                               const std::string& operation,
                               std::string*       error)
{
    // 结构体被零初始化，其 nl_pid 为0，表示通信目标是 Linux 内核
    sockaddr_nl kernel_address{};
    kernel_address.nl_family = AF_NETLINK;

    // 指定要发送的数据及其长度
    iovec iov{};
    iov.iov_base = request;
    iov.iov_len  = request->nlmsg_len;

    // 要发送的完整 message
    msghdr message{};
    message.msg_name    = &kernel_address;
    message.msg_namelen = sizeof(kernel_address);
    message.msg_iov     = &iov;
    message.msg_iovlen  = 1;
```

调用`sendmsg()`发送`message`：

``` c++
    const auto deadline = std::chrono::steady_clock::now() + kAckTimeout;
    if (::sendmsg(fd, &message, MSG_DONTWAIT) < 0) {
        set_error(error, errno_message(operation + " send", errno));
        return false;
    }
```

随后利用**`pollfd`和非阻塞查询结果**：

``` c++
    char buffer[8192];
    while (true) {
        const auto remaining_time = deadline - std::chrono::steady_clock::now();
        if (remaining_time <= std::chrono::steady_clock::duration::zero()) {
            set_error(error, operation + ": ACK timeout after 1000 ms");
            return false;
        }
        // 向上取整至毫秒；中断或无关消息不能重置本请求的截止时间。
        const int timeout_ms = static_cast<int>(
            std::chrono::ceil<std::chrono::milliseconds>(remaining_time).count());

        // poll 等待数据到达
        pollfd pending{fd, POLLIN, 0};
        const int ready = ::poll(&pending, 1, timeout_ms);
        if (ready < 0) {
            if (errno == EINTR) {
                continue;
            }
            set_error(error, errno_message(operation + " poll ack", errno));
            return false;
        }
        if (ready == 0) {
            set_error(error, operation + ": ACK timeout after 1000 ms");
            return false;
        }
        if ((pending.revents & (POLLERR | POLLHUP | POLLNVAL)) != 0) {
            set_error(error, operation + ": ACK poll revents=" +
                      std::to_string(pending.revents));
            return false;
        }
        if ((pending.revents & POLLIN) == 0) {
            continue;
        }
```

`POLLIN` 了，调用 `recv()` 从 socket 接受数据：

``` c++
        const ssize_t received = ::recv(fd, buffer, sizeof(buffer), MSG_DONTWAIT);
        if (received < 0) {
            if (errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK) {
                continue;
            }
            set_error(error, errno_message(operation + " receive ack", errno));
            return false;
        }

        int remaining = static_cast<int>(received);
        for (auto* header = reinterpret_cast<nlmsghdr*>(buffer);
             NLMSG_OK(header, remaining);
             header = NLMSG_NEXT(header, remaining)) {
            // 通过序列号检查是否是本请求的确认
            if (header->nlmsg_seq != request->nlmsg_seq) {
                continue;
            }
            // 发生错误
            if (header->nlmsg_type == NLMSG_ERROR) {
                if (header->nlmsg_len < NLMSG_LENGTH(sizeof(nlmsgerr))) {
                    set_error(error, operation + ": short netlink error ack");
                    return false;
                }

                const auto* ack =
                    reinterpret_cast<const nlmsgerr*>(NLMSG_DATA(header));
                if (ack->error == 0) {
                    return true;
                }

                set_error(error, errno_message(operation, -ack->error));
                return false;
            }
            // 确认完成
            if (header->nlmsg_type == NLMSG_DONE) {
                return true;
            }
        }
    }
}
```

### 接口函数

#### `configure_socket_can_interface()`：一次完整配置

> 由`XsensMtiCanReader::start()`调用。

首先把接口名转换为接口索引：

``` c++
// 配置 SocketCAN 接口的 bitrate；如果 error 不为空，则返回失败原因。
// ip link set can0 down（关闭 CAN 接口）
// ip link set can0 type can bitrate 250000（设置 CAN 接口波特率）
// ip link set can0 up  （重新启用 CAN 接口）
bool configure_socket_can_interface(const std::string& interface_name,
                                    int                bitrate,
                                    std::string*       error)
{
    std::string local_error;
    std::string* out_error = error != nullptr ? error : &local_error;

    // 校验参数合法性
    if (!validate_socket_can_config(interface_name, bitrate, out_error)) {
        if (error == nullptr) {
            std::cerr << "[HARDWARE ERROR] Cannot configure CAN interface "
                      << interface_name << ": " << local_error << std::endl;
        }
        return false;
    }

    // 把接口名转换为接口索引
    const unsigned int ifindex = if_nametoindex(interface_name.c_str());
    if (ifindex == 0) {
        set_error(out_error,
                  errno_message("find CAN interface " + interface_name, errno));
        if (error == nullptr) {
            std::cerr << "[HARDWARE ERROR] Cannot configure CAN interface "
                      << interface_name << ": " << local_error << std::endl;
        }
        return false;
    }
```

创建与内核通信的 Netlink socket：

``` c++
    // 创建与内核通信的 Netlink socket
    FdGuard fd{::socket(AF_NETLINK, SOCK_RAW | SOCK_CLOEXEC, NETLINK_ROUTE)};
    if (fd.fd < 0) {
        set_error(out_error, errno_message("open rtnetlink socket", errno));
        if (error == nullptr) {
            std::cerr << "[HARDWARE ERROR] Cannot configure CAN interface "
                      << interface_name << ": " << local_error << std::endl;
        }
        return false;
    }
    // 保存接口原来的 UP/DOWN 状态
    ifreq interface{};
    std::strncpy(interface.ifr_name, interface_name.c_str(), IFNAMSIZ - 1);
    if (::ioctl(fd.fd, SIOCGIFFLAGS, &interface) < 0) {
        set_error(out_error, errno_message("read original CAN interface flags", errno));
        if (error == nullptr) {
            std::cerr << "[HARDWARE ERROR] Cannot configure CAN interface "
                      << interface_name << ": " << local_error << std::endl;
        }
        return false;
    }
    const bool originally_up = (interface.ifr_flags & IFF_UP) != 0;
```

依次关闭接口、设置波特率、重新启用：

``` c++
    unsigned int sequence = 1;
    if (!set_link_up(fd.fd, sequence++, ifindex, false, out_error)   ||
        !set_can_bitrate(fd.fd, sequence++, ifindex, bitrate, out_error) ||
        !set_link_up(fd.fd, sequence++, ifindex, true, out_error)) {
        // 即使 ACK 超时，请求也可能已生效；恢复也只尝试一次并受同样超时约束。
        // 只恢复原 UP/DOWN，不回滚可能已经改变的 bitrate。
        std::string recovery_error;
        const std::string original_state = originally_up ? "UP" : "DOWN";
        if (set_link_up(fd.fd, sequence++, ifindex, originally_up, &recovery_error)) {
            *out_error += "; original " + original_state + " state restored";
        } else {
            *out_error += "; failed to restore original " + original_state +
                          " state: " + recovery_error;
        }
        if (error == nullptr) {
            std::cerr << "[HARDWARE ERROR] Cannot configure CAN interface "
                      << interface_name << ": " << local_error << std::endl;
        }
        return false;
    }

    std::cout << "[HARDWARE] SocketCAN configured: " << interface_name
              << " bitrate=" << bitrate << std::endl;
    return true;
}
```

#### `set_link_up()`：开启/关闭 CAN 口

``` c++
bool set_link_up(int          fd,
                 unsigned int sequence,
                 unsigned int ifindex,
                 bool         up,
                 std::string* error)
{
    LinkRequest request{};
    request.header.nlmsg_len   = NLMSG_LENGTH(sizeof(ifinfomsg));
    request.header.nlmsg_type  = RTM_NEWLINK;
    request.header.nlmsg_flags = NLM_F_REQUEST | NLM_F_ACK;
    request.header.nlmsg_seq   = sequence;
    request.info.ifi_family    = AF_UNSPEC;
    request.info.ifi_index     = static_cast<int>(ifindex);
    request.info.ifi_flags     = up ? IFF_UP : 0;
    request.info.ifi_change    = IFF_UP;

    return send_request_and_wait_ack(
        fd, &request.header, up ? "set CAN interface up" :
                                  "set CAN interface down", error);
}

```

#### `set_can_bitrate()`：配置 CAN 口波特率

``` c++
bool set_can_bitrate(int          fd,
                     unsigned int sequence,
                     unsigned int ifindex,
                     int          bitrate,
                     std::string* error)
{
    LinkRequest request{};
    request.header.nlmsg_len   = NLMSG_LENGTH(sizeof(ifinfomsg));
    request.header.nlmsg_type  = RTM_NEWLINK;
    request.header.nlmsg_flags = NLM_F_REQUEST | NLM_F_ACK;
    request.header.nlmsg_seq   = sequence;
    request.info.ifi_family    = AF_UNSPEC;
    request.info.ifi_index     = static_cast<int>(ifindex);

    rtattr* link_info =
        begin_nested_attr(&request.header, sizeof(request), IFLA_LINKINFO, error);
    if (link_info == nullptr) {
        return false;
    }
    const char can_kind[] = "can";
    if (!add_attr(&request.header,
                  sizeof(request),
                  IFLA_INFO_KIND,
                  can_kind,
                  sizeof(can_kind),
                  error)) {
        return false;
    }

    rtattr* info_data =
        begin_nested_attr(&request.header, sizeof(request), IFLA_INFO_DATA, error);
    if (info_data == nullptr) {
        return false;
    }

    can_bittiming bit_timing{};
    bit_timing.bitrate = static_cast<__u32>(bitrate);
    if (!add_attr(&request.header,
                  sizeof(request),
                  IFLA_CAN_BITTIMING,
                  &bit_timing,
                  sizeof(bit_timing),
                  error)) {
        return false;
    }

    end_nested_attr(&request.header, info_data);
    end_nested_attr(&request.header, link_info);

    return send_request_and_wait_ack(
        fd, &request.header, "set CAN bitrate", error);
}
```





## `socket_can_port`：接受内核数据

### 前置知识

#### `struct can_frame`：CAN 帧

``` c++
/usr/include/linux/can.h
    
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

#### `struct msghdr`：消息头

``` c++
/* Structure describing messages sent by `sendmsg' and received by `recvmsg'.  */
struct msghdr
  {
    void *msg_name;		/* Address to send to/receive from.  */
    socklen_t msg_namelen;	/* Length of address data.  */

    struct iovec *msg_iov;	/* Vector of data to send/receive into.  */
    size_t msg_iovlen;		/* Number of elements in the vector.  */

    void *msg_control;		/* Ancillary data (eg BSD filedesc passing). */
    size_t msg_controllen;	/* Ancillary data buffer length.
				   !! The type should be socklen_t but the
				   definition of the kernel is incompatible
				   with this.  */

    int msg_flags;		/* Flags on received message.  */
  };
```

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

<img src="../Linux/Linux开发/CAN过滤.png" alt="CAN过滤" style="zoom:50%;" />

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

### 数据结构

#### `enum ReadIssue`：读取失败的原因

``` c++
// 接收失败或丢帧的原因，用于日志与诊断。
enum class ReadIssue {
    None,
    TimestampMissing,   // 内核未附带 RX 时间戳
    TimestampInvalid,   // 时间戳换算结果非法
    ClockSampleWindowExceeded,
    ClockSampleUnavailable,
    ClockStepDetected,
    TimestampTooOld,
    TimestampNonMonotonic,
    SocketError,
    ClockBaselineRecovered,
    ClockRecoveryFailed,
};

ReadIssue last_read_issue_{ReadIssue::None};    // 诊断最后一次 socket 读取失败原因
ReadIssue last_read_issue() const { return last_read_issue_; }
```



### 接口函数

#### `open()`：通过 socket 绑定端口

> 把一个接口名字符串，变成一个"已绑定、非阻塞、带时间戳与丢包统计、并且时钟基线已就绪"的 CAN RAW socket 。它是整个端口对象从"空闲"到"可用"的唯一入口，失败时保证对象仍处于"未打开"状态。

首先进行幂等重置和接口名长度检查：让`open` 可以被重复调用：先回收资源，再把 6 个运行时状态清零。

``` c++
bool SocketCanPort::open(const std::string& interface_name)
{
    // 关闭旧资源，重置本次打开的状态
    if (fd_ >= 0) {
        close();
    }
    last_published_ns_ = 0;
    clock_offset_ns_   = 0;
    clock_uncertainty_ns_   = 0;
    last_socket_drop_count_ = 0;
    socket_rx_dropped_ = 0;
    last_read_issue_   = ReadIssue::None;
    
    // 检查接口名长度
    if (interface_name.size() >= IFNAMSIZ) {
        std::cerr << "[HARDWARE ERROR] CAN interface name is too long: "
                  << interface_name << std::endl;
        return false;
    }
```

创建 CAN RAW socket，并且设置为**非阻塞模式**：标准"先读再改"的写法：必须`F_GETFL` 拿到原有标志再`| O_NONBLOCK` ，不能直接`F_SETFL, O_NONBLOCK` （那会清掉其他标志） 。

``` c++
    // 创建 CAN RAW socket
    fd_ = ::socket(PF_CAN, SOCK_RAW, CAN_RAW);
    if (fd_ < 0) {
        std::cerr << "[HARDWARE ERROR] Cannot open SocketCAN socket: "
                  << std::strerror(errno) << std::endl;
        return false;
    }

    // 把 socket 设置成非阻塞
    const int flags = fcntl(fd_, F_GETFL, 0); // 先读已有flag
    if (flags < 0 || fcntl( fd_, F_SETFL, flags | O_NONBLOCK) < 0) {  // 添加非阻塞
        std::cerr << "[HARDWARE ERROR] Cannot set CAN socket nonblocking: "
                  << std::strerror(errno) << std::endl;
        ::close(fd_);
        fd_ = -1;
        return false;
    }
```

通过`setsockopt()`配置 socket 属性：**启用接收时间戳和溢出计数**：

``` c++
    // 启用接收时间戳和溢出计数
    const int enable_timestamp = 1;
    if (::setsockopt(fd_, SOL_SOCKET, SO_TIMESTAMPNS_NEW,
                     &enable_timestamp, sizeof(enable_timestamp)) < 0) {
        std::cerr << "[HARDWARE ERROR] Cannot enable CAN RX timestamps: "
                  << std::strerror(errno) << std::endl;
        ::close(fd_);
        fd_ = -1;
        return false;
    }

	// 启用接收队列溢出计数
    const int enable_overflow = 1;
    if (::setsockopt(fd_,
                     SOL_SOCKET,
                     SO_RXQ_OVFL,
                     &enable_overflow,
                     sizeof(enable_overflow)) < 0) {
        std::cerr << "[HARDWARE ERROR] Cannot enable CAN socket RX drop accounting: "
                  << std::strerror(errno) << std::endl;
        ::close(fd_);
        fd_ = -1;
        return false;
    }
```

**启用投递控制器错误**：raw socket 默认 `err_mask` 为 0，不投递错误帧；开启后控制器溢出、bus-off、RESTARTED 错误帧会投递到应用层，便于统计和告警。

``` c++
    const can_err_mask_t err_mask = CAN_ERR_CRTL | CAN_ERR_BUSOFF | CAN_ERR_RESTARTED;
    if (::setsockopt(fd_,
                     SOL_CAN_RAW,
                     CAN_RAW_ERR_FILTER,
                     &err_mask,
                     sizeof(err_mask)) < 0) {
        std::cerr << "[HARDWARE ERROR] Cannot enable CAN error frames: "
                  << std::strerror(errno) << std::endl;
        ::close(fd_);
        fd_ = -1;
        return false;
    }
```

然后**查询接口名对应的内核索引（socket绑定 sockaddr_can 地址使用）**：

``` c++
    // 查询接口名对应的内核索引
    ifreq ifr = {};
    std::strncpy(ifr.ifr_name, interface_name.c_str(), IFNAMSIZ - 1);
    if (ioctl(fd_, SIOCGIFINDEX, &ifr) < 0) {
        std::cerr << "[HARDWARE ERROR] Cannot find CAN interface "
                  << interface_name << ": " << std::strerror(errno)
                  << std::endl;
        ::close(fd_);
        fd_ = -1;
        return false;
    }
    // socket绑定sockaddr_can地址(其实就是查询到的内核索引)
    sockaddr_can addr = {};
    addr.can_family   = AF_CAN;
    addr.can_ifindex  = ifr.ifr_ifindex;

    // 绑定前，先建立两个主机时钟之间的转换基准
    detail::ClockSample initial_sample;
    const auto initial_status = sample_clock_with_retry(initial_sample);
    if (initial_status != detail::ClockSampleStatus::Ok) {
        last_read_issue_ = initial_status == detail::ClockSampleStatus::WindowExceeded
                              ? ReadIssue::ClockSampleWindowExceeded
                              : ReadIssue::ClockSampleUnavailable;
        std::cerr << "[HARDWARE ERROR] Cannot establish CAN timestamp baseline: "
                  << read_issue_name(last_read_issue_) << std::endl;
        ::close(fd_);
        fd_ = -1;
        return false;
    }
    clock_offset_ns_      = initial_sample.realtime_ns - initial_sample.monotonic_ns;
    clock_uncertainty_ns_ = initial_sample.uncertainty_ns;

    // 进行绑定
    if (bind(fd_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) < 0) {
        std::cerr << "[HARDWARE ERROR] Cannot bind CAN interface "
                  << interface_name << ": " << std::strerror(errno)
                  << std::endl;
        ::close(fd_);
        fd_ = -1;
        return false;
    }

    interface_name_ = interface_name;
    std::cout << "[HARDWARE] SocketCAN opened: " << interface_name_
              << std::endl;
    return true;
}
```

#### `close()`：显示关闭

``` c++
void SocketCanPort::close()
{
    last_published_ns_ = 0;
    last_read_issue_   = ReadIssue::None;
    if (fd_ >= 0) {
        ::close(fd_);
        fd_ = -1;
        std::cout << "[HARDWARE] SocketCAN closed" << std::endl;
    }
}
```

#### `wait_readable()`：事件等待

事件等待（Event-driven I/O）：

``` c++
int SocketCanPort::wait_readable(int timeout_ms)
{
    if (fd_ < 0) {
        return -1;
    }

    // 使用 poll 监听 socket 可读事件
    pollfd pfd{};
    pfd.fd     = fd_;
    pfd.events = POLLIN; // 等待 socket 有数据
    const int ready = poll(&pfd, 1, timeout_ms);
    if (ready < 0) {
        if (errno == EINTR) {
            return 0;
        }
        std::cerr << "[HARDWARE ERROR] CAN poll failed: "
                  << std::strerror(errno) << std::endl;
        return -1;
    }
    if (ready == 0) {
        return 0;
    }

    if ((pfd.revents & (POLLERR | POLLHUP | POLLNVAL)) != 0) {
        std::cerr << "[HARDWARE ERROR] CAN poll revents=0x"
                  << std::hex << pfd.revents << std::dec << std::endl;
        return -1;
    }

    if ((pfd.revents & POLLIN) != 0) {
        return 1;
    }
    return 0;
}
```

#### `read_nonblocking()`：非阻塞读取

``` c++
// 非阻塞读取 （Non-blocking I/O）
int SocketCanPort::read_nonblocking(can_frame& frame, std::int64_t* receive_timestamp_ns)
{
    if (receive_timestamp_ns != nullptr) {
        *receive_timestamp_ns = 0;
    }
    last_read_issue_ = ReadIssue::None;
    if (fd_ < 0) {
        last_read_issue_ = ReadIssue::SocketError;
        return kReadFatal;
    }

    // 存储控制消息的缓冲区（时间戳和溢出计数）
    alignas(cmsghdr) unsigned char control[
        CMSG_SPACE(sizeof(__kernel_timespec)) + CMSG_SPACE(sizeof(std::uint32_t))];
    msghdr message{};    
    iovec payload{&frame, sizeof(frame)};
    ssize_t bytes_read;

    // 调用 recvmsg 读取 CAN 帧和控制消息（时间戳、溢出计数）
    do {
        std::memset(control, 0, sizeof(control));
        message = {};
        message.msg_iov     = &payload; // 接受数据缓冲区描述符
        message.msg_iovlen  = 1;
        message.msg_control     = control;
        message.msg_controllen  = sizeof(control);
        bytes_read = ::recvmsg(fd_, &message, 0);
    } while (bytes_read < 0 && errno == EINTR);
    if (bytes_read < 0) {
        if (errno == EAGAIN || errno == EWOULDBLOCK) {
            return kReadNoData;
        }
        last_read_issue_ = ReadIssue::SocketError;
        std::cerr << "[HARDWARE ERROR] CAN read failed: "
                  << std::strerror(errno) << std::endl;
        return kReadFatal;
    }
    // 读取到的数据字节数不对
    if (bytes_read != CAN_MTU) {
        last_read_issue_ = ReadIssue::SocketError;
        std::cerr << "[HARDWARE ERROR] CAN read returned " << bytes_read
                  << " bytes, expected " << CAN_MTU << std::endl;
        return kReadFatal;
    }

    detail::ReceiveMetadata metadata;
    const bool metadata_valid = detail::receive_metadata(message, metadata);
    if (metadata.has_socket_drop_count) {
        // 内核计数为 uint32，显式无符号差值同时处理首次累计值及回绕。
        socket_rx_dropped_ += static_cast<std::uint32_t>(
            metadata.socket_drop_count - last_socket_drop_count_);
        last_socket_drop_count_ = metadata.socket_drop_count;
    }
    if (!metadata_valid) {
        // 内核时间戳缺失属于配置/API 故障，逐帧丢弃会变成静默失效，保持致命。
        last_read_issue_ = ReadIssue::TimestampMissing;
        std::cerr << "[HARDWARE ERROR] CAN RX timestamp missing or invalid; "
                     "reopen required" << std::endl;
        return kReadFatal;
    }

    detail::ClockSample sample;
    const auto sample_status = sample_clock_with_retry(sample);
    if (sample_status 	!= detail::ClockSampleStatus::Ok) {
        last_read_issue_ = sample_status == detail::ClockSampleStatus::WindowExceeded
                              ? ReadIssue::ClockSampleWindowExceeded
                              : ReadIssue::ClockSampleUnavailable;
        return kReadDropped;
    }
    if (detail::clock_step_detected(clock_offset_ns_, clock_uncertainty_ns_, sample)) {
        return recover_clock_baseline() ? kReadDropped : kReadFatal;
    }
    clock_offset_ns_ = sample.realtime_ns - sample.monotonic_ns;
    clock_uncertainty_ns_ = sample.uncertainty_ns;

    std::int64_t monotonic_ns = 0;
    const auto conversion = detail::convert_frame_timestamp(
        metadata.realtime_ns, sample, last_published_ns_, monotonic_ns);
    if (conversion != detail::FrameTimestampStatus::Ok) {
        switch (conversion) {
            case detail::FrameTimestampStatus::BackwardStep:
                last_read_issue_ = ReadIssue::ClockStepDetected;
                return kReadFatal;
            case detail::FrameTimestampStatus::TooOld:
                last_read_issue_ = ReadIssue::TimestampTooOld;
                break;
            case detail::FrameTimestampStatus::NonMonotonic:
                last_read_issue_ = ReadIssue::TimestampNonMonotonic;
                break;
            default:
                last_read_issue_ = ReadIssue::TimestampInvalid;
                break;
        }
        return kReadDropped;
    }

    last_published_ns_ = monotonic_ns;
    if (receive_timestamp_ns != nullptr) {
        *receive_timestamp_ns = monotonic_ns;
    }
    return kReadFrame;
}
```

### 私有辅助函数

#### `recover_clock_baseline()`：重建时间映射

``` c++
bool SocketCanPort::recover_clock_baseline()
{
    // open() 重置会话状态；内部恢复须保留已交付时间和已观测到的累计丢包数。
    const std::string interface_name = interface_name_;
    const auto last_published_ns = last_published_ns_;
    const auto socket_rx_dropped = socket_rx_dropped_;
    for (int attempt = 0; attempt < kMaxClockRecoveryAttempts; ++attempt) {
        // 关闭旧 socket 同时丢弃跨校时积压，禁止用新基准换算旧队列。
        if (open(interface_name)) {
            last_published_ns_ = last_published_ns;
            socket_rx_dropped_ = socket_rx_dropped;
            last_read_issue_ = ReadIssue::ClockBaselineRecovered;
            return true;
        }
    }
    last_published_ns_ = last_published_ns;
    socket_rx_dropped_ = socket_rx_dropped;
    last_read_issue_   = ReadIssue::ClockRecoveryFailed;
    return false;
}
```

## `xsens_reader()`：读取控制器

### 前置知识



### 接口函数

#### `start()`：启动

清理上一次运行留下的数据和诊断状态并**根据配置决定是否需要代码配置 CAN 接口：**

``` c++
bool XsensMtiCanReader::start(const robot_base::ThreadRuntimeOptions& thread_options)
{
    // 判断是否允许启动
    if (running_.load()) {
        return true;
    }

    if (worker_thread_.joinable()) {
        set_last_error("start rejected: call stop() to reclaim the previous reader thread");
        return false;
    }

    // 清理上一次运行留下的数据和诊断状态
	/*...*/

    // 根据配置决定是否需要代码配置 CAN 接口
    if (config_.configure_bitrate &&
        !configure_socket_can_interface(config_.interface_name,
                                        *config_.configure_bitrate,
                                        &config_error)) {
        set_last_error("CAN configuration failed: " + config_error);
        std::cerr << "[ERROR] " << last_error() << std::endl;
        return false;
    }
```

调用 `can_port_.open()`，**创建一个 Socket 并绑定 CAN 接口**：

``` c++
    // 调用 can_port_.open()，创建一个 Socket 并绑定 CAN 接口
    if (!can_port_.open(config_.interface_name)) {
        std::string error = "SocketCAN open/configuration failed: " + config_.interface_name;
        if (can_port_.last_read_issue() != ReadIssue::None) {
            error += std::string(": ") + read_issue_name(can_port_.last_read_issue());
        }
        set_last_error(std::move(error));
        return false;
    }
```

**以当前打开的接口统计为基准**，后续的增量代表本次 Reader 运行期间的内核丢弃：

``` c++
    // 以当前打开的接口统计为基准，后续的增量代表本次 Reader 运行期间的内核丢弃。
    last_kernel_rx_drop_check_time_ = std::chrono::steady_clock::now();
    std::uint64_t base_count = 0;
    if (read_kernel_rx_dropped(config_.interface_name, base_count)) {
        kernel_rx_dropped_baseline_ = base_count;
    } else {
        std::cerr << "[HARDWARE WARNING] Cannot read rx_dropped for "
                  << config_.interface_name
                  << "; kernel RX drop accounting unavailable" << std::endl;
    }
```

然后**配置 IMU 运行线程：**

``` c++
    running_.store(true);
    std::string thread_error;
    if (!robot_base::start_configured_thread(
            worker_thread_,
        	"imu_can_rx", thread_options,
            [this] { worker_entry(); }, thread_error)) {
        set_last_error("Xsens MTi CAN reader thread setup failed: " + thread_error);
        running_.store(false);
        can_port_.close();
        std::cerr << "[ERROR] Xsens MTi CAN reader thread setup failed: "
                  << thread_error << std::endl;
        return false;
    }
    std::cout << "[INFO] Xsens MTi CAN reader thread started." << std::endl;
    return true;
}
```



### 辅助函数

#### `read_kernel_rx_dropped()`：读取指定接口的内核丢弃数

``` c++
// 读取接口累计 RX 丢弃数；本 socket 接收队列溢出由 SO_RXQ_OVFL 单独统计。
bool read_kernel_rx_dropped(const std::string& interface_name,
                               std::uint64_t& dropped)
{
    std::ifstream statistics("/sys/class/net/" + interface_name +
                             "/statistics/rx_dropped");
    return static_cast<bool>(statistics >> dropped);
}
```

#### `update_kernel_rx_dropped()`：更新内核 RX 丢帧数

``` c++
// 更新内核 RX 丢帧数
void XsensMtiCanReader::update_kernel_rx_dropped()
{
    // 每 1s 更新一次
    const auto now = std::chrono::steady_clock::now();
    if (now - last_kernel_rx_drop_check_time_ < std::chrono::seconds(1)) {
        return;
    }
    last_kernel_rx_drop_check_time_ = now;

    // 读取本次内核 dropped 累计值
    std::uint64_t total = 0;
    if (!read_kernel_rx_dropped(config_.interface_name, total)) {
        return;
    }

    // start()时读取失败，以首次成功读取时为基准
    if (!kernel_rx_dropped_baseline_) {
        kernel_rx_dropped_baseline_ = total;
        return;
    }

    // 有新 drop 的帧，更新统计并发布
    const std::uint64_t dropped =
        total >= *kernel_rx_dropped_baseline_ ? total - *kernel_rx_dropped_baseline_ : 0;
    if (dropped != kernel_rx_dropped_) {
        kernel_rx_dropped_ = dropped;
        publish_statistics();
    }
}
```





## `can_parser`：协议数据解析

### 本质状态机

两种 `fresh` 标志组合起来，构成了四种状态。

<img src="assets/can_parser.png" alt="can_parser" style="zoom:50%;" />

当前状态机只有一个核心发布条件：

``` c++
quaternion_fresh_ && rate_of_turn_fresh_
```

它没有记录两个字段分别属于哪个采样周期。因此，当前实现更准确的名称是：**基于最新值的快照组装（Latest-value Snapshot Assembly），而不是同步采样组装（Synchronized Sample Assembly）。**

### 生命管理

> 我的设计原则是：**尽可能通过所有权约束消除并发问题，而不是通过增加同步机制解决原本不存在的并发需求。**

# A100陀螺仪

查看是否连接：

``` shell
dmesg | tail -n 20
```
## CRC校验

### 为什么选择异或

#### 算术除法的局限性

可以从**硬件灾难**和**数学隔离**两个维度来彻底讲透。

如果用算术除法来算校验码，在数学上是能算出余数的，但它有两个致命的缺陷：

 **硬件实现的“阿喀琉斯之踵”：进位与借位**

普通的加减法存在**进位（Carry）**和**借位（Borrow）**。 比如二进制算术加法：`0111 + 0001 = 1000`。 仅仅是最低位加了个 1，居然导致前面 3 个位全部发生了翻转（从 1 变成了 0，这就是进位涟漪效应，Ripple Effect）。

- **速度极慢：** 在底层芯片（如网卡、FPGA）里，算术除法器需要等待低位算完、把进位传给高位后，高位才能计算。这会严重拖慢网络传输的百兆、千兆速率。
- **异或的优势：** 异或是**无进位加法**。每一位的计算是绝对独立的，不需要等其他位。在硬件里只需要一排并行的逻辑门电路，数据流光速穿过即可算出结果。

**错误的“蝴蝶效应”**

因为算术除法有进位和借位，导致数据位之间是**互相耦合**的。如果传输中某个 bit 出错了，由于借位/进位机制，这个错误会在算术除法中蔓延到其他位，使得底层的错误分析变得极其复杂，甚至导致多个错误互相抵消（掩盖）。

---

#### 满足分配律

为了解决互相耦合的问题，数学家们把目光投向了抽象代数中的 **伽罗瓦域 $GF(2)$（Galois Field of 2）**。

在 $GF(2)$ 中：

- 只有两个数字：`0` 和 `1`。
- **没有任何进位和借位，因此加法和减法都是异或（XOR），而异或本质就是加法，因此具有加法在代数中的所有性质**。

将数据放到 $GF(2)$ 的多项式中进行模 2 除法，带来了数据校验领域最伟大的一项特性：**完美的线性叠加原理，并可以表达具体哪一位发生了数据反转。**

假设：

- 发送端算出的正确数据多项式为 $T(x)$
- 传输过程中发生的错误多项式为 $E(x)$（发生翻转的位为，没翻转的位为 0）
- 接收端收到的被污染数据为 $T'(x) = T(x) \oplus E(x)$
- 生成多项式为 $G(x)$

当接收端对收到的数据做校验（除以 $G(x)$）时，因为异或具有完美的分配律，公式可以拆解为：

$$\frac{T'(x)}{G(x)} = \frac{T(x) \oplus E(x)}{G(x)} = \frac{T(x)}{G(x)} \oplus \frac{E(x)}{G(x)}$$

由于除法过程是自顶向下不断进行异或反馈的，最高位的一个微小改变，会决定下一步是否执行异或操作，这就像多米诺骨牌一样，一层层向后方传递。一个比特的翻转，会在计算过程中引发一连串后续比特的翻转（雪崩效应），最终导致算出的余数面目全非。

---

### 校验除数需要几位

**为了得到一个最大为 8 位的余数，必须使用一个 9 位的除数。**

CRC 的本质是**模 2 除法（异或）**。可以把它类比普通除法：

- 如果用一个数除以 $10$，余数只可能是 $0 \sim 9$（1位数）；如果你用一个数除以 $100$，余数则可能是 $0 \sim 99$（2位数）。
- **同理：**模 2 除法相比普通除法来说只是没有进位，因此如果想要得到一个 **8 位（$n$ 位）**的校验码（余数），“除数”（多项式）就必须是 **9 位（$n+1$ 位）**。

---

**校验的本质是“指纹”：** 我们希望校验码的取值范围尽可能大（8位空间），这样**不同的数据产生相同余数（碰撞）的概率才会降到最低**（$1/256$）。如果用 8 位除数也就是得到 7 位余数，则**永远不可能**得到 `1000 0000`（128）及以上的余数。少了一半的编码空间，检错能力直接折半。

**校验原始数据最后一组位时，只有校验位为 1 才会进行异或相除**。

### 为什么要（可以）补位

在末尾补 0 的操作，数学上称为**“移位预留空间”**。

- **数学原理：** 假设原始数据是多项式 $M(x)$，CRC-8 的除数是 $G(x)$。在数据末尾补 8（$r$）个 0，相当于将原始数据左移了 8（$r$）位，即 $M(x) \cdot x^8 = Q(x)G(x) + R(x) = Q(x)G(x) ⊕ R(x)$；**$R(x)$是模除法的余数**，且因此**必然最多是 8 ($r$) 位**。

  **补位后得到的余数异或回原始数据必然可整除：**既然 $R(x)$ 也是最多 8 ($r$) 位，把它直接和 $M(x) \cdot x^8$ 的后 8 个零做异或，就相当于把 $R(x)$ 直接放进了腾出的空位里。得到：$T(x) = M(x) \cdot x^8 ⊕ R(x) = Q(x)G(x) ⊕ R(x) ⊕ R(x)$。在异或世界里：$R(x) ⊕ R(x)$一定等于 0，**因此用 $T(x) $ 除以 $G(x)$，余数必然为 0**。

![crc](./assets/crc.png)

> 每次找到当前中间结果中最高位为 1 的位置，然后用生成多项式去异或它，使这个最高位被消掉。然后继续从原始数据后面“落下一位”参与下一轮运算。

### 为什么选择CRC

- **CRC（方法B）漏检条件**：传输中发生的错误多项式 `E(x)` **本身是 G(x) 的倍数**。
  因为原码字是 G 的倍数，加了错误后要余数仍为 0，错误必须刚好是 G 的倍数。这是一个非常苛刻的条件，尤其是当 G 选得好时，几乎所有的常见错误模式（单比特错、双比特错、奇数个错、长度不超过 n 的突发错）**都不会**是 G 的倍数，因此全都能检测出来。
- **不补零方案（方法A）漏检条件**：设数据部分错误为 `E₁`，校验码部分错误为 `E₂`。
  原始正确时有 `M mod G = R`。
  收方看到 `M+E₁` 和 `R+E₂`，计算 `(M+E₁) mod G`，若等于 `R+E₂` 就漏检。
  这个条件化简后就是：**`E₁ mod G = E₂`**。
  也就是说，**只要数据部分错误引起的余数变化，恰好等于校验码部分的错误值，错误就检测不出来**。这比“错误本身是 G 的倍数”要容易发生得多。
  举个极端例子：如果数据部分和校验码部分恰好发生完全相同的错误模式（比如同一根干扰线导致 `E₁ = E₂`），且 `E₁ mod G = E₁`（当 E₁ 次数小于 n 时），那么方法A会漏检，而方法B只要 `E₁·xⁿ + E₁` 不是 G 的倍数就能检测到。

---

- **CRC 接收端**：不需要事先知道数据在哪儿结束、校验码在哪儿开始。直接把收到的整个比特流从高位到低位送进线性反馈移位寄存器（LFSR），最后一个比特送完后，看寄存器是不是全零即可。**极为简单高效**，硬件上可以一边收数据一边算，不用停等、不用分割。
- **不补零方案接收端**：必须先精确地知道数据部分和校验码部分的边界。算余数只能对数据部分进行，算完后再把校验码取出来做比较。这意味着**不能用一个连续的除法器通吃整个码流**，需要额外的控制逻辑来分离两部分，或者至少要在算完后额外做一次比较运算。

### 代码实现

#### 计算法

逻辑拼接：如果老老实实拼接（**数据前面的位除法得到的余数**和**数据后面的位**进行拼接），我们需要动用 `uint16_t`，并在 16 位的维度上进行移位和对齐。这不仅费事，而且在老式的 8 位单片机上运行效率很低。

``` c++
uint8_t crc8_atm_slow(const uint8_t* data, std::size_t length) {
    // 完整的 9 位生成多项式是 1 0000 0111，即 0x107
    const uint16_t poly = 0x107;

    // remainder 需要能暂存 9 位，所以用 uint16_t
    uint16_t rem = 0;

    // 处理原始数据的每一位
    for (std::size_t i = 0; i < length; ++i) {
        uint8_t byte = data[i];
		//  从高位往低位处理
        for (int bit = 7; bit >= 0; --bit) {
            uint8_t input_bit = (byte >> bit) & 0x01;  // 获取当前位
            rem = static_cast<uint16_t>((rem << 1) | input_bit);  // 拼接进待除寄存器

            // 如果当前余式已经达到 9 位并且最高位是 1，就异或生成多项式
            if (rem & 0x100) {
                rem ^= poly;
            }
        }
    }

    // 2. 补 8 个 0
    for (int i = 0; i < 8; ++i) {
        rem <<= 1;
        if (rem & 0x100) {
            rem ^= poly;
        }
    }

    // 3. 最终低 8 位就是 CRC (第 9 位肯定为 0)
    return static_cast<uint8_t>(rem & 0xFF);
}
```

---

它每次只处理 1 bit。对于 CRC-8，`rem` 最多暂时变成 9 位，如果第 9 位是 1，就用 9 位生成多项式 `0x107` 去异或。**而优化版本则一次处理 8 bit**。

``` c++
uint8_t crc8_atm_by_raw_remainder(const uint8_t* data, std::size_t length) {
    uint8_t rem = 0x00;

    // 并进行除法计算
    for (std::size_t i = 0; i < length; ++i) {
        uint16_t temp = static_cast<uint16_t>((rem << 8) | data[i]);  // 余数与新数据拼接进待除寄存器
        rem = mod2_divide_16_by_crc8_poly(temp);  // 进行除法计算
    }

    // 第二步：最后补 8 个 0
    uint16_t final_temp = static_cast<uint16_t>(rem << 8);
    rem = mod2_divide_16_by_crc8_poly(final_temp);

    return rem;
}

uint8_t mod2_divide_16_by_crc8_poly(uint16_t temp) {
    // 完整生成多项式：1 0000 0111 = 0x107
    const uint16_t poly = 0x107;

    // 检查最高 8 个位置开始的最高位是否为 1
    for (int shift = 7; shift >= 0; --shift) {
        if (temp & (1u << (shift + 8))) {
            temp ^= static_cast<uint16_t>(poly << shift);
        }
    }

    // 剩下低 8 位就是余数
    return static_cast<uint8_t>(temp & 0xFF);
}
```

---

现在已经掌握了“维护原始余数”的版本，接下来**只需要做一个状态替换：把中间变量从“消息本身的余数”换成“当前消息后面补 8 个 0 后的余数”。这样 `crc ^= data[i]` 就自然出现了（递推法，得到$crc_{k+1}$与$crc_k$之间的关系）**。

 把当前数据移位后取模得到的 CRC 余数记为： ${crc}_k = (M_k \cdot x^{n}) mod{G(x)} $

现在来了一个新字节： $B $， 则新的消息是：$ M_{k+1}=M_k \cdot x^8 + B $

那么新的 CRC 状态应该是：${crc}_{k+1}=M_{k+1} \cdot x^n mod{G(x)}=\bigl(M_k \cdot x^{8}+B\bigr)\cdot x^n  mod{G(x)}$

展开： ${crc}_{k+1}=M_k \cdot x^{n+8} mod{G(x)}+ B\cdot x^n mod{G(x)} = crc_k \cdot x^{8} + B\cdot x^n mod{G(x)}$

于是： ${crc}_{k+1}=\bigl({crc}_k \cdot x^8+B\cdot x^n\bigr)mod{G(x)} =({crc}_k+B \cdot x^{n-8})\cdot x^{8}mod{G(x)}$

在 CRC 的模 2 运算里，加法就是异或，因此：$ {crc}_{k+1}=({crc}_k \oplus B \cdot x^{n-8})\cdot x^8mod{G(x)}$

这句话翻译成 C++ 就是：

```c++
crc ^= data[i];
```

然后再把它左移 8 位并除以生成多项式。

``` c++
uint8_t crc8_atm(const uint8_t* data, std::size_t length) {
    uint8_t crc = 0x00;
    const uint8_t poly = 0x07;

    for (std::size_t i = 0; i < length; ++i) {
        crc ^= data[i];

        for (int bit = 0; bit < 8; ++bit) {
            if (crc & 0x80) {
                crc = static_cast<uint8_t>((crc << 1) ^ poly);
            } else {
                crc <<= 1;
            }
        }
    }

    return crc;
}
```

#### 查表法

最原始的 CRC 校验（直接计算法）是基于**多项式除法**的。在代码中，它需要对数据的每一个 bit（位）进行循环判断、移位和异或（XOR）操作。

- **直接计算法：** 处理 1 个字节（8 bits）需要进行 8 次循环和位操作，非常消耗 CPU 算力。
- **查表法：** 既然 1 个字节只有 256 种可能的值（0x00 到 0xFF），我们可以在程序编译前或初始化时，提前把这 256 种情况经过 8 次移位异或后的**最终余数**算出来，存进一个长度为 256 的数组里（也就是代码中的 `CRC8Table`）。运行时，直接按索引取值即可，将 8 次循环压缩成了 1 次内存读取。

---

参考化简公式：$(R_{old} \oplus D_{new}) \times 2^8 \pmod P$

- 第一步：先算 **$R_{old} \oplus D_{new}$**。这对应了代码里的 **`crc8 ^ value`** ！（旧余数异或新数据）。

- 第二步：把第一步的结果 **$\times 2^8 \pmod P$** （也就是左移8位并除以多项式求余数）。

  这对应了代码里的什么？这就是 **`CRC8Table[ ]`** 这个查表动作！因为这个表里存的，正是0~255这256个数字，各自“左移8位并除以多项式的最终余数”。

---

8 位 CRC 校验方法：

``` `c++
uint8_t IMUParser::CRC8_Table(const std::vector<uint8_t>& data) {
    uint8_t crc8 = 0x00;
    for (uint8_t value : data) {
        crc8 = CRC8Table[crc8 ^ value];  // crc8 变量：相当于上一轮除法留下来的“旧余数”，异或（XOR）就等同于“不进位的加减法”。
    }
    return crc8;
}
```