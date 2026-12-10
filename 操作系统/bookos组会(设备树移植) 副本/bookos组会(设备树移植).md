# bookos组会\(设备树移植\) 副本

# 2023\.7\.21组会

## 单片机中的设备驱动

在单片机编程中，通常不存在复杂的驱动框架，所有关于设备本身以及使用设备的程序都混杂在一起。比如使用芯片`at24c08`，通常的做法是建立一个名为`at24c08.c`的源文件以及`at24c08.h`的头文件，然后在上述两个c语言文件中定义芯片使用的管脚、占用的中断、驱动程序等。在裸机开发中有很高的自由度，但需要针对同样的代码去适应不同的单片机时，需要大量的时间去移植代码进行修改。

## linux的总线\-设备\-驱动模型

linux支持众多的硬件，应用广泛，肯定不能靠复制来支持不同板子上的同一外设。linux采取的措施是尽可能抽象出共同的部分，仅保留差异的部分，比如外设的引脚占用的不同。不妨把差异（易变）的部分叫**设备信息**，而对同一型芯片的**驱动**往往是相同的。

![image\.png](图片和附件/image%2015.png)

## 引进设备树模型

将设备信息与驱动分开后，目前只需要维护一份驱动就可以支持多个设备信息的源文件。但是此时依然有大量的无用设备信息充斥在内核里。因为在嵌入式领域，就算芯片相同，但因为最终形成的板子不同，可能也会同一个引脚有不同的功能，每次改动设备信息，也意味着对内核的重新编译。所以要引进设备树实现一份内核镜像支持多种板子。

每当改变板子要修改板子设备信息时，只需要修改板子对应的设备树文件，然后单独用DTC工具编译为dtb的二进制文件，通过uboot传给内核，内核只需要解析该dtb文件就知道了板子的设备信息，并使能相关初始化函数。

![20200924114114643\.png](图片和附件/20200924114114643.png)

## 内核对设备树中平台信息的处理

在linux内核中对dtb文件地址处理，是从u\-boot传参到\_\_atags\_pointer。内核会在启动的汇编阶段把这个地址保存到全局变量\_\_atags\_pointer。

### Machine\_desc

一个kernel镜像通常会支持很多板子，针对每种板子，kernel都会为其定义一个`struct machine_desc`的结构，其中就记录各个板子的硬件信息，比如板子的ID号、名字、支持的中断数量、初始化函数等。在kernel启动的时候，会根据dtb文件中的compatible属性去筛选最合适的machine\_desc结构体。kernel会将一系列的machine\_desc集中存放在\.init\.arch\.info节中，形成如同数组一样的内存分布。

```C
.init.arch.info : {
  __arch_info_begin = .;
  *(.arch.info.init)
  __arch_info_end = .;
 }
```

并以符号`__arch_info_begin`和`__arch_info_end`记录该节的起始和结尾，如此一来，就可以向访问数组元素那样访问每个machine\_desc。

- **内存节省**: `.init` 段中的代码和数据在内核启动后通常可以被释放或忽略。这有助于节省内存，因为这些信息在内核运行时不会再被使用。这样，内核可以在运行时将这部分内存标记为可回收，从而为其他用途提供空间。

- **节省内存碎片**: 将所有 `machine_desc` 集中存放在一个特定的段中，有助于减少内存的分散和碎片化，使得内存的管理更加高效。

### 从dtb到struct device\_node

内核读取其节点信息，建立如下的由device\_node构成的树状结构

![20200920121735911\.png](图片和附件/20200920121735911.png)

### 将device\_node转换成platform\_device

在linux中什么样的设备是platform\_device，内核文档里是这么说的：

> 平台设备包括基于旧端口的设备和接到到外围总线的主机桥，以及大多数集成到片上系统平台的控制器\(如i2c控制器\)。它们通常的共同点是从CPU总线直接寻址\(对arm来说，这些设备的寄存器位于CPU的寻址空间，CPU可以像访存一样访问设备的寄存器\)。
> 
> 

- 含有`compatible`属性的**根节点的子节点**；

- **或者**，`compatibe`属性值为"simple\-bus"、“simple\-mfd”、“isa”、"arm,amba\-bus"的节点的**含有****`compatible`****属性的子节点**。

### device与driver的匹配

kernel为该节点创建platform\_device后，将其注册到platform\_bus\_type，根据kernel的总线\-设备\-驱动模型，如果该节点的compatible属性samsung,s3c2410\-i2c，匹配总线上的某个platform\_driver，那么该驱动的probe函数会被调用。

![image\.png](图片和附件/image.png)

> 还有中断系统与dtc文件编写格式等内容没描述
> 
> 

# 2023\.8\.13组会

## 对dtb文件进行解析

![image\.png](图片和附件/image%2012.png)

> dts文件的简单编写
> 
> 

![\]\_TVTB\}1V%X9\(\_7JM8X6L7G\.png](图片和附件/]_TVTB}1V%25X9%28_7JM8X6L7G.png)

![20200909224356428\.png](图片和附件/20200909224356428.png)

![image\.png](图片和附件/image%207.png)

## unflatten\_device\_tree

![image\.png](图片和附件/image%2017.png)

**创建device\_node结构体，主要是分配内存以及遍历节点进行赋值。**

# 2023\.9\.8组会

![image\.png](图片和附件/image%206.png)

## 生成platform总线

![image\.png](图片和附件/image%2016.png)

根据总线匹配需要将设备信息与驱动信息进行匹配，这就是**总线设备驱动模型架构**

总线匹配为虚拟总线platform，首先是设备资源这块，需要将设备树的资源转换成`platform_device`结构体，这一块是设备资源的注册，由内核自动完成，最后把资源注册为一个双向链表，挂载在总线下。

这里转换的规则较为简单，只要是根节点下面的子节点带有compatbile属性的就认为需要转换成platform\_device，后续可新增规则，比如子节点带有simple\-bus的可将子节点的子节点进行platform\_device的转换。



## 驱动的编写

驱动的编写规则也变得不一样了，之前在module\_init里面将自动进入驱动的init函数进行编写。现在有设备树后，将先进行驱动与设备树的匹配，匹配成功之后，才会进入驱动的init函数，并解析设备树的资源。

这里匹配规则也是用节点的compatible属性与驱动的of\_table进行匹配。



# 2023\.9\.17组会

# 从零开始写设备树

## 一、前言

如果你是一个驱动开发工程师，最离不开的应该就是设备树的编写，但对于大多数从单片机开发转到linux驱动开发的工程师来说，设备树是一个比较难懂的概念。而熟悉设备树的工程师呢，在驱动的开发中，更多的也是对设备树的修修补补，所以驱动工程师我们又称为"设备树工程师"。所以我们这回从底层理解设备树，从设备树的编写到设备树生成，再到驱动获取资源。

大多数目前的文章都是在linux的基础上来讲设备树，但linux设备树里面其实写的非常复杂，特别是在platform构造过程，如果想通过阅读linux源码来理解整个设备树过程是一个非常难的任务，如果你不是linux内核多年开发经验，几乎不太可能直接上手看。这里我采取对没有设备树功能的操作系统添加设备树的功能，来更简单的理解设备树的原理，linux很多复杂的设备树特性我们也不添加进去，目标是实现设备总线驱动模型，最终确保驱动能准确获得资源。



## 二、设备树的起源

在过去的ARM Linux中，arch/arm/plat\-xxx和arch/arm/mach\-xxx中充斥着大量的垃圾代码，很多代码都只是在描述板级细节，而这些板级细节对于内核来讲，不过是垃圾。

设备树是一种描述硬件的数据结构，它起源于OpenFirmware\(OF\)。在Linux2\.6中，ARM架构的板级硬件细节过多地硬编码在arch/arm/plat\-xxx和arch/arm/mach\-xxx中，采用设备树后，许多硬件的细节可以直接通过它传递给Linux，而不再需要在内核中进行大量的冗余编码。

设备树由一系列被命名的节点\(Node\)和属性\(Property\)组成，而节点本身可以包含子节点。所谓属性，其实就是成对出现的名称和值。在设备树中，可描述的信息包括\(原先这些信息大多被硬编码在内核中\):

- CPU的数量和类别

- 内存基地址和大小

- 总线和桥

- 外设连接

- 中断控制器和中断使用情况

- GPIO控制器和GPIO使用情况

- 时钟控制器和时钟使用情况

它基本上就是画一颗电路板上CPU、总线、设备组成的树，Bootloader会将这棵树传递给内核，然后内核可以识别这颗树，并根据它展开出Linux内核中的platform\_device、i2c\_client、spi\_device等设备，而这些设备用到的内存、IRQ等资源，也传递给了内核，内核会将这些资源绑定给展开的相应的设备。

设备树写出来是给驱动程序看的，也就是说驱动程序怎么写的，相应的设备树就该怎么写；或者反过来，先约定好设备树怎么写，在相应的设计驱动。驱动和设备树有着对应的关系，这种对应的关系也被称为bindings。具体的：

- 对于上游芯片厂商，应当按照devicetree\-specification推荐的设备树写法，遵守各种约定，确定好如何规范的描述设备，并提供相应的驱动程序。devicetree\-specification\-v0\.3的第四章给出了一些推荐的写法。

- 对于下游产品厂商，当使用芯片厂商的芯片做产品时，芯片厂商通常会提供驱动程序和设备树文件编写的参考文档，这些稳定位于linux内核源码树的Documentation/devicetree/bindings目录下。如果芯片厂商没提供相应文档的话，就要读驱动的源码，知道驱动怎么写的，自然也就知道如何写设备树了。



## **三、设备树的组成和结构**

### 1\.DTS

文件\.dts是一种ASCII文本格式的设备树描述，此文本格式非常人性化，适合人类的阅读习惯。基本上，在ARM Linux中，一个\.dts文件对应一个ARM的设备，一般放置在内核的arch/arm/boot/dts/目录中。值得注意的是，在arch/powerpc/boot/dts、arch/powerpc/boot/dts、arch/c6x/boot/dts、arch/openrisc/boot/dts等目录中，也存在大量的\.dts文件，这证明DTS绝对不是ARM的专利。 由于一个SoC可能对应多个设备（一个SoC可以对应多个产品和电路板），这些\.dts文件势必须包含许 多共同的部分，Linux内核为了简化，把SoC公用的部分或者多个设备共同的部分一般提炼为\.dtsi，类似于C语言的头文件。其他的设备对应的\.dts就包括这个\.dtsi。譬如，对于VEXPRESS而言，vexpress\-v2m\.dtsi就被vexpress\-v2p\-ca9\.dts所引用,vexpress\-v2p\-ca9\.dts有如下一行代码：

```C
/include/ "vexpress-v2m.dtsi"
```

当然，和C语言的头文件类似，\.dtsi也可以包括其他的\.dtsi，譬如几乎所有的ARM SoC的\.dtsi都引用了 skeleton\.dtsi。

下面以一个最简单的设备为例来看如何写一个\.dts文件。

![image\.png](图片和附件/image%2013.png)

1个双核ARM Cortex\-A932位处理器；ARM本地总线上的内存映射区域分布有两个串口（分别位于 0x101F1000和0x101F2000）、GPIO控制器（位于0x101F3000）、SPI控制器（位于0x10170000）、中断控制器（位于0x10140000）和一个外部总线桥；外部总线桥上又连接了SMC SMC91111以太网（位于 0x10100000）、I 2C控制器（位于0x10160000）、64MB NOR Flash（位于0x30000000）；外部总线桥上 连接的I 2C控制器所对应的I 2C总线上又连接了Maxim DS1338实时钟（I2C地址为0x58）

```C
1/ { 
     compatible = "acme,coyotes-revenge"; 
     #address-cells = <1>; 
     #size-cells = <1>; 
     interrupt-parent = <&intc>; 
      
     cpus { 
          #address-cells = <1>; 
          #size-cells = <0>; 
         cpu@0 { 
             compatible = "arm,cortex-a9"; 
             reg = <0>; 
         }; 
         cpu@1 { 
             compatible = "arm,cortex-a9"; 
             reg = <1>; 
         }; 
     }; 
     
     serial@101f0000 { 
         compatible = "arm,pl011"; 
         reg = <0x101f0000 0x1000 >; 
         interrupts = < 1 0 >; 
     }; 
      
     serial@101f2000 { 
         compatible = "arm,pl011"; 
         reg = <0x101f2000 0x1000 >; 
         interrupts = < 2 0 >; 
     }; 
      
     gpio@101f3000 { 
         compatible = "arm,pl061"; 
         reg = <0x101f3000 0x1000 
         0x101f4000 0x0010>; 
         interrupts = < 3 0 >; 
     }; 
      
     intc: interrupt-controller@10140000 { 
         compatible = "arm,pl190"; 
         reg = <0x10140000 0x1000 >; 
         interrupt-controller; 
         #interrupt-cells = <2>; 
     }; 
      
     spi@10115000 { 
         compatible = "arm,pl022"; 
         reg = <0x10115000 0x1000 >; 
         interrupts = < 4 0 >; 
     }; 
     
     external-bus { 
         #address-cells = <2> 
         #size-cells = <1>; 
         ranges = <0 0 0x10100000 0x10000 // Chipselect 1, Ethernet 
                   1 0 0x10160000 0x10000 // Chipselect 2, i2c controller 
                   2 0 0x30000000 0x1000000>; // Chipselect 3, NOR Flash 
     
         ethernet@0,0 { 
             compatible = "smc,smc91c111"; 
             reg = <0 0 0x1000>; 
             interrupts = < 5 2 >; 
         }; 
     
         i2c@1,0 { 
             compatible = "acme,a1234-i2c-bus"; 
             #address-cells = <1>; 
             #size-cells = <0>; 
             reg = <1 0 0x1000>; 
             interrupts = < 6 2 >; 
             rtc@58 { 
                 compatible = "maxim,ds1338"; 
                 reg = <58>; 
                 interrupts = < 7 3 >; 
              }; 
         }; 
     
         flash@2,0 { 
             compatible = "samsung,k8f1315ebm" , "cfi-flash"; 
             reg = <2 0 0x4000000>; 
         }; 
    }; 
};
```

在上述\.dts文件中，可以看出external\-bus是根节点的子节点，而I2C又是external\-bus的子节点，RTC又进一步是I2C的子节点。每一级节点都有一些属性信息。



### 2\.DTC

DTC是将\.dts编译为\.dtb的工具。在linux代码中DTC的源代码位于内核的scripts/dtc目录中，这里nxos采用在ubuntu系统中单独安装，命令如下:

```C
sudo apt-get install device-tree-compiler
```

编译dts文件:使用以下命令将dts文件编译成dtb文件:

```C
dtc -I dts -O dtb -o output.dtb input.dts
```

### 3\.DTB

DTB（Device Tree Blob）是设备树的二进制形式。在linux内核中对dtb文件地址处理，是从u\-boot传参到\_\_atags\_pointer。内核会在启动的汇编阶段把这个地址保存到全局变量\_\_atags\_pointer。但在nxos内核中采用在链接脚本nxos\.ld中定义dtb内存，在nxos中就可以调用\_\_dtb\_start获得dtb所在的内存起始地址。

```C
.dtb ALIGN(8): 
    {
    PROVIDE(__dtb_start = .);
    KEEP(*(.dtb))
    PROVIDE(__dtb_end = .);
    }
```

在i386\.S中定义dtb文件的插入

```C
.section .dtb, "a"
.incbin "/home/xiaoxiao/bookos/BookOS/kernel/src/platform/i386/dts/i386.dtb" /* path from current dir */
```

## 四、内核对设备树中运行信息的处理

### Machine\_desc

一个kernel镜像通常会支持很多板子，针对每种板子，kernel都会为其定义一个`struct machine_desc`的结构，其中就记录各个板子的硬件信息，比如板子的ID号、名字、支持的中断数量、初始化函数等。在kernel启动的时候，会根据dtb文件中的compatible属性去筛选最合适的machine\_desc结构体。kernel会将一系列的machine\_desc集中存放在\.init\.arch\.info节中，形成如同数组一样的内存分布。

```C
/{
    compatible = "i386","st,stm32mp157","risc-v"
}
```

```C
static const char * const arm_dt_compat[] = {
    "st,stm32mp157",
        NULL,
};

static const char * const i386_dt_compat[] = {
    "i386",
        NULL,
};

static const struct machine_desc  _mach_desc_arm
    __attribute__((__section__(".arch.info.init")))={
    .dt_compat = arm_dt_compat,
 };

static const struct machine_desc  _mach_desc_i386
    __attribute__((__section__(".arch.info.init")))={
    .dt_compat = i386_dt_compat,
 };

```

```C
static int of_fdt_is_compatible(
        const void *blob, unsigned long node, const char *compat)
{
        const char *cp;
        int cplen;
        unsigned long l, score = 0;

        cp = fdt_getprop(blob, node, "compatible", &cplen);
        key_logi("#compatible-test:%s\n", (char *)cp);

        if (cp == NULL)
                return 0;
        while (cplen > 0)
        {
                /*和第一个值比较成功分数为1，和第二个比较成功分数为2*/
                score++;
                if ((NX_StrCmpN(cp, compat, strlen(cp))) == 0)
                        return score;
                l = strlen(cp) + 1;
                cp += l;
                cplen -= l;
        }

        return 0;
}
```

### 根据dtb获取运行时的相关信息

![image\.png](图片和附件/image%209.png)

在setup\_machine\_fdt主要是获取compatible属性并匹配合适的machine\_desc以及获取运行时配置信息。并解析/chosen节点，获取根节点的\{size,address\}\-cells属性值，解析/memory节点。

```C
void early_init_dt_scan_nodes(void)
{
        int rc = 0;

        /* Retrieve various information from the /chosen node */
        /* 获取/chosen节点的信息 */
        rc = of_scan_flat_dt(early_init_dt_scan_chosen, boot_command_line);
        if (!rc)
                key_logi("No chosen node found, continuing without\n");

        /* Initialize {size,address}-cells info */
        /* 获取根节点的{size,address}-cells属性值，之后才方便解析根节点的子节点的reg属性 */
        of_scan_flat_dt(early_init_dt_scan_root, NULL);

        /* 解析/memory节点，设置内存信息 */
        of_scan_flat_dt(early_init_dt_scan_memory, NULL);
}
```

### 移植fdt相关的底层api函数

![image\.png](图片和附件/image%2011.png)

移植fdt相关调用api函数，这些底层代码跟操作系统和板子架构都没关系，所以直接移植就可以用。

获取代码相关

### 对dtb文件进行解析

![image\.png](图片和附件/image%205.png)

需要**注意**的是，**DTB文件使用****`大端模式`****存储数值**。

![image\.png](图片和附件/image%201.png)

![image\.png](图片和附件/image%202.png)

![image\.png](图片和附件/image%2010.png)



## 五、内核对设备信息的处理

### struct device\_node 和 struct property

DTB文件的`structure block`区域记录了很多设备节点，每个节点又有很多属性，对此，kernel使用`struct device_node`来描述节点，使用`struct property`来描述属性。下面就介绍一下这两个结构的主要成员：

```C
struct device_node {
        const char *name;  //来自节点的name属性，如果没有该属性，则设为"NULL"，**位于DTB的structure block**
        phandle phandle;   //节点的唯一的数字标识符
        const char *full_name; //节点的名字，node-name{@unit-address}
        struct        property *properties;  //节点的属性
        struct        property *deadprops;        /* removed properties */
        struct        device_node *parent;  //节点的父亲
        struct        device_node *child;                //节点的孩子(子节点)
        struct        device_node *sibling;        //节点的兄弟(同级节点)
};
```

```C
struct property {
        char        *name; //指向属性名字符串，位于DTB的strings block
        int        length;    //属性的长度
        void        *value;    //void *类型，指向属性值，位于DTB的structure block
        struct property *next;    //一个节点的所有属性构成一个链表
};
```

### 从DTB到struct device\_node示例

kernel调用`unflatten_device_tree`函数，将DTB文件中的设备节点转换为一个个的`struct device_node`，这些结构体有着树状的层次，在分析相关源码之前，我们不妨先看一个设备树完成转换之后的结果，建立起总体上的认知。

首先给出一个设备树文件的示例，这个设备树文件并不完整，只是用作示例：

```C
/ {
        model = "SMDK2416";
        compatible = "samsung,s3c2416";
        #address-cells = <1>;
        #size-cells = <1>;

        memory@30000000 {
                device_type = "memory";
                reg =  <0x30000000 0x4000000>;
        };

        pinctrl@56000000 {
                name = "example_name";
                compatible = "samsung,s3c2416-pinctrl";
        };
};
```

![image\.png](图片和附件/image%204.png)

调用`populate_properties`函数会为没有name属性的节点创建name属性

```C
static void populate_properties(const void *blob,
                                int offset,
                                void **mem,
                                struct device_node *np,
                                const char *nodename,
                                bool dryrun)
{
        struct property *pp, **pprev = NULL;
        int cur;
        bool has_name = false;

        pprev = &np->properties;
        for (cur = fdt_first_property_offset(blob, offset);
             cur >= 0;
             cur = fdt_next_property_offset(blob, cur)) {
                const NX_U32 *val;
                const char *pname;
                NX_U32 sz;

                val = fdt_getprop_by_offset(blob, cur, &pname, &sz);
                if (!val) {
                        key_logi("Cannot locate property at 0x%x\n", cur);
                        continue;
                }

                if (!pname) {
                        key_logi("Cannot find property name at 0x%x\n", cur);
                        continue;
                }

                if (!NX_StrCmp(pname, "name"))
                        has_name = true;

                pp = unflatten_dt_alloc(mem, sizeof(struct property),
                                        DEV_SIZE_CLASS_VALUE);
                if (dryrun)
                        continue;

                /* We accept flattened tree phandles either in
                 * ePAPR-style "phandle" properties, or the
                 * legacy "linux,phandle" properties.  If both
                 * appear and have different values, things
                 * will get weird. Don't do that.
                 */
                if (!NX_StrCmp(pname, "phandle") ||
                    !NX_StrCmp(pname, "linux,phandle")) {
                        if (!np->phandle)
                                np->phandle = be32_to_cpup(val);
                }
                /* And we process the "ibm,phandle" property
                 * used in pSeries dynamic device tree
                 * stuff
                 */
                if (!NX_StrCmp(pname, "ibm,phandle"))
                        np->phandle = be32_to_cpup(val);

                pp->name   = (char *)pname;
                pp->length = sz;
                pp->value  = (NX_U32 *)val;
                *pprev     = pp;
                pprev      = &pp->next;
        }

        /* With version 0x10 we may not have the name property,
         * recreate it here from the unit name if absent
         */
        if (!has_name) {
                /* 为没有name属性的节点创建name属性 */
                const char *p = nodename, *ps = p, *pa = NULL;
                int len;

                while (*p) {
                        if ((*p) == '@')
                                pa = p;
                        else if ((*p) == '/')
                                ps = p + 1;
                        p++;
                }

                if (pa < ps)
                        pa = p;
                len = (pa - ps) + 1;
                pp = unflatten_dt_alloc(mem, sizeof(struct property) + len,
                                        DEV_SIZE_CLASS_VALUE);
                if (!dryrun) {
                        pp->name   = "name";
                        pp->length = len;
                        pp->value  = pp + 1;
                        *pprev     = pp;
                        pprev      = &pp->next;
                        memcpy(pp->value, ps, len - 1);
                        ((char *)pp->value)[len - 1] = 0;
                        key_logi("fixed up name for %s -> %s\n",
                                 nodename, (char *)pp->value);
                }
        }
        if (!dryrun)
                *pprev = NULL;                
                 
}
```



### \_\_unflatten\_device\_tree分析

```C
void *__unflatten_device_tree(const void *blob,
                              struct device_node *dad,
                              struct device_node **mynodes,
                              void *(*dt_alloc)(NX_Size size),
                              bool detached)
{
        int size;
        void *mem;
        /* 打印一些信息并校验DTB文件 */
        key_logi(" -> unflatten_device_tree()\n");

        if (!blob) {
                key_logi("No device tree pointer\n");
                return NULL;
        }

        key_logi("Unflattening device tree:\n");
        key_logi("magic: %08x\n", fdt_magic(blob));
        key_logi("size: %08x\n", fdt_totalsize(blob));
        key_logi("version: %08x\n", fdt_version(blob));

        if (fdt_check_header(blob)) {
                key_logi("Invalid device tree blob header\n");
                return NULL;
        }

        /* First pass, scan for size */
        /* 第一次调用unflatten_dt_nodes，计算整个device_node树包括属性所需的全部内存 */
        size = unflatten_dt_nodes(blob, NULL, dad, NULL);
        if (size < 0)
                return NULL;

        size = NX_ALIGN_UP(size, 4);
        key_logi("  size is %d, allocating...\n", size);

        /* Allocate memory for the expanded device tree */
        /* 为整个device_node树申请内存 */
        mem = dt_alloc(size + 4);
        if (!mem)
                return NULL;
        /* 将这段内存清0 */
        memset(mem, 0, size);
        /* 在这段内存的末尾填充0xdeadbeef(大端模式) */
        *(NX_U32 *)(mem + size) = cpu_to_be32(0xdeadbeef);

        key_logi("  unflattening %p...\n", mem);

        key_logi("mem+size: %08x\n",
                           be32_to_cpup(*(NX_U32 *)(mem + size)));

        /* Second pass, do actual unflattening */
        /* 真正创建device_node树 */
        unflatten_dt_nodes(blob, mem, dad, mynodes);
        /* 根据之前在mem内存末尾填充的内容检查有没有踩内存 */
        if ( be32_to_cpup(*(NX_U32 *)(mem + size)) != 0xdeadbeef)
                key_logi("End of tree marker overwritten: %08x\n",
                            be32_to_cpup(*(NX_U32 *)(mem + size)));

        key_logi("  unflattening %p...\n", mem);
        key_logi(" <- unflatten_device_tree()\n");

        unsigned int  out_values;
        struct device_node *node = (struct device_node *)mem;
        key_logi(" test device_node :%s\n",node->properties->value);
        out_values = node->properties->next->value;
        of_property_read_u32(node,"#address-cells",&out_values);
        key_logi(" test device_node :%p\n",out_values);
        key_logi(" test device_node :%d\n",(node->properties->next->length));
        key_logi(" test device_node :%d\n",node->properties->length);
        key_logi(" test device_node :%s\n",node->child->sibling->name);

        of_root = node;
        return mem;
}

```

> 这里使用**踩内存的方法**检查是否对分配空间的赋值有超过分配的内存，通过检查填充的值是否被覆盖写。
> 
> 

## 六、设备总线驱动模型

### platform\_device结构体创建

![image\.png](图片和附件/image%208.png)

根据总线匹配需要将设备信息与驱动信息进行匹配，这就是**总线设备驱动模型架构**

总线匹配为虚拟总线platform，首先是设备资源这块，需要将设备树的资源转换成`platform_device`结构体，这一块是设备资源的注册，由内核自动完成，最后把资源注册为一个双向链表，挂载在总线下。

```C
struct platform_device {
        const char        *name;
        int                id;
        struct device_node        *of_node; //内存，中断等相关资源
        unsigned int         num_resources;
        struct list_head *list;    //链表节点

};
```

```C
struct list_head {
    struct list_head *next, *prev; 
        unsigned int *platform_addr;//platform_device地址
};
```

这里转换的规则较为简单，只要是根节点下面的子节点带有compatbile属性的就认为需要转换成platform\_device，后续可新增规则，比如子节点带有simple\-bus的可将子节点的子节点进行platform\_device的转换。

```C
/*
        bus     : 该节点可能需要创建platform_device
        matches : 如果bus节点的compatible属性能和matches匹配上，说明其孩子节点也要创建platform_device(比如compatible的值为"simple-bus")
        strict  : bus节点是否一定要具备compatibile属性
*/
static int of_platform_bus_create(struct device_node *bus,
                                  struct list_head * head,bool strict)
{

        struct platform_device *dev;
    key_logi(" device_node： %s\n", bus->name);
        /* 如果要求必须有compatible属性，那么对于没有该属性的节点直接返回 */
    if (strict && (!of_get_property(bus, "compatible", NULL))) {
                key_logi(" no compatible");
                return 0;
    }

        /* 为bus节点创建platform_device */
        dev = of_platform_device_create_pdata(bus,  head);

}

```

### platform\_match规则

根据compatible属性进行比较，得到最合适的platform\_device结构体

```C
int platform_match(struct platform_device *pdev, const struct of_device_id *matches)
{
    const struct of_device_id *best_match = NULL;
        int score, best_score = 0;

        if ((!matches) || (!pdev->of_node))
                return NULL;
        
                score = __of_device_is_compatible(pdev->of_node, matches->compatible);

                if (score > best_score) {
                        best_match = matches;
                        best_score = score;
                }
        
    if (score == 0)
        return NULL;
    
    key_logi("best_match:%s\n",best_match->compatible);

        return score;


}
```

### platform\_driver定义

```C
struct platform_driver {
    const char * name;
    int (*probe)(struct platform_device *); //匹配成功后调用该函数
    const struct of_device_id        *of_match_table; //与compatible属性匹配的字符串
    struct NX_Driver driver; //继承driver结构体
};
```

## 七、驱动举例

### rtc驱动

```C
static const struct of_device_id dts_device_rtc[ ]={
    { .compatible = "NXOS,rtc-cmos" },
};

static struct platform_driver snvs_rtc_driver = {
    .name = "rtc",
        .probe                = RTC_DriverInit,
    .of_match_table = dts_device_rtc,
};

void rtc_platform_init(void){
    platform_driver_register(&snvs_rtc_driver);
}

NX_DRV_INIT(rtc_platform_init);
NX_DRV_EXIT(RTC_DriverExit);
```

```C
ret = of_property_read_u32(pdev->of_node,"cmos_index",&CMOS_INDEX);
     if(!ret)
     {
        CMOS_INDEX = 0x70;
        NX_LOG_E("error search cmos_index:\n");
     }  
     NX_LOG_I("cmos_index: %p\n",CMOS_INDEX);

      ret = of_property_read_u32(pdev->of_node,"cmos_data",&CMOS_DATA);
     if(!ret)
     {
        CMOS_DATA = 0x71;
        NX_LOG_E("error search cmos_data:\n");
     }  
     key_logi("cmos_data: %p\n",CMOS_DATA);

```

读取设备节点np的属性名，为propname，属性类型为8、16、32、64位整型数组。对于32位处理器来说，最常用的是`of_property_read_u32_array`

```C
static inline int of_property_read_u32_array(const struct device_node *np,
                                             const char *propname,
                                             NX_U32 *out_values, NX_U32 sz)
{
        int ret = of_property_read_variable_u32_array(np, propname, out_values,
                                                      sz, 0);
        
        return ret;
}
```

在有些情况下，整型属性的长度可能为1，于是内核为了方便调用者。又在上述API的基础上封装出了更加简单的读单一整型属性的API，为**`of_property_read_u32`**

```C
int of_property_read_u32(const struct device_node *np,
                                       const char *propname,
                                       NX_U32 *out_value)
{
        return of_property_read_u32_array(np, propname, out_value, 1);
}
```

未实现的api，读取字符串，`of_property_read_string`,但最关键的of\_find\_property已经实现

```C
int of_property_read_string(const struct device_node *np, const char *propname,
                                const char **out_string)
{
        const struct property *prop = of_find_property(np, propname, NULL);
        if (!prop)
                return -EINVAL;
        if (!prop->value)
                return -ENODATA;
        if (strnlen(prop->value, prop->length) >= prop->length)
                return -EILSEQ;
        *out_string = prop->value;
        return 0;
}
```

### pci驱动

![image\.png](图片和附件/image%2014.png)



```C
static const struct of_device_id dts_device_pci[ ]={
    { .compatible = "NXOS,pci" },
};

static struct platform_driver snvs_pci_driver = {
    .name = "pci",
        .probe                = NX_PCI_Init,
    .of_match_table = dts_device_pci,
};

void pci_platform_init(void){
    platform_driver_register(&snvs_pci_driver);
}


NX_MODS_INIT(pci_platform_init);
```

```C
ret = of_property_read_u32(pdev->of_node,"PCI_CONFIG_ADDR",&PCI_CONFIG_ADDR);
     if(!ret)
     {
        PCI_CONFIG_ADDR = 0xCF8;
        NX_LOG_E("error search PCI_CONFIG_ADDR:\n");
     }  
     key_logi("PCI_CONFIG_ADDR: %p\n",PCI_CONFIG_ADDR);

      ret = of_property_read_u32(pdev->of_node,"PCI_CONFIG_DATA",&PCI_CONFIG_DATA);
     if(!ret)
     {
        PCI_CONFIG_DATA = 0xCFC;
        NX_LOG_E("error search PCI_CONFIG_DATA:\n");
     }  
     key_logi("PCI_CONFIG_DATA: %p\n",PCI_CONFIG_DATA);
```

# 2023\.11\.19 设备树使用描述

## 一、描述

设备树（Device Tree）是一种描述硬件设备的数据结构，用于在嵌入式系统中描述硬件设备和其属性。它是一个中立的、可扩展的、硬件描述语言，以树状的数据结构形式表示硬件设备及其连接关系。
传统的硬件描述方法（如静态平台数据结构、板级支持包等）存在一些问题，比如不灵活、不可扩展、不易维护等。设备树的出现解决了这些问题。通过使用设备树，硬件配置信息可以从操作系统内核中分离出来，使得硬件的添加、删除、修复等操作更加灵活和容易。
设备树可以描述各种硬件设备，包括处理器、内存、外设等，并且可以描述它们之间的连接关系。设备树使用一种特定的语法进行描述，通常以\.dts（设备树源文件）或者\.dtb（设备树二进制文件）的形式存在。在嵌入式系统中，设备树通常被用于描述板级支持包（Board Support Package，BSP），即硬件设备的初始化和配置。

## 二、原理

![image\.png](图片和附件/image%203.png)

利用dts描述板子的硬件信息，并使用dtc工具将dts文件转化为dtb文件。nxos代码自动识别dtb文件，将其转化为platform\_device。device将与driver匹配，所携带的硬件信息也将被驱动代码所读取。

## 三、使用

dts设备树默认不启用，需要使用时，需要进入kernel目录下。

```C
cd kernel
make menuconfig
```

选中enable dts使能设备树。

然后需要编写dts文件，以下为dts文件的编写示例：

![image\.png](图片和附件/image%2018.png)

1. compatible属性描述了板级信息，决定了内核代码使用什么样的初始化代码，该属性将与内核代码machine\_desc属性搭配使用。

2. address\-cells和size\-cells是设备树中用于描述设备地址和大小编码方式的特殊属性，address\-cells属性表示设备的地址的单元数。它指定了设备地址的编码方式，通常是一个整数值。例如，如果address\-cells的值为2，则表示每个地址由两个32位的数值组成，即64位的地址。这个值的大小取决于硬件设备的寻址能力。size\-cells属性表示设备的大小的单元数。它指定了设备大小的编码方式，也通常是一个整数值。例如，如果size\-cells的值为1，则表示设备大小由一个32位的数值表示，即32位的大小。

3. chosen节点里的bootargs为命令行参数

4. memory节点描述了内存设备的初始化信息。

5. 驱动节点\(待添加\)：需要根据驱动代码编写的具体内容，来添加驱动节点的具体信息。

编写好设备树后，需要安装dtc工具。

```C
sudo apt-get install device-tree-compiler
```

然后使用dtc工具将dts文件编辑为dtb文件。

```C
dtc -I dts -O dtb -o output.dtb input.dts
```

## 四、接口

先查找设备树第一个节点compatible属性，选择合适的machine\_desc，分数最高的为最佳machine\_desc

```C
static int of_fdt_is_compatible(
        const void *blob, unsigned long node, const char *compat)
```

获取chosen节点

```C
of_scan_flat_dt(early_init_dt_scan_chosen, boot_command_line);
```

获取根节点的\{size,address\}\-cells属性值，之后才方便解析根节点的子节点的reg属性

```C
of_scan_flat_dt(early_init_dt_scan_root, NULL);
```

解析/memory节点，设置内存信息

```C
of_scan_flat_dt(early_init_dt_scan_memory, NULL);
```

将设备树信息转为device\_node结构体并放入内存里

```C
void *__unflatten_device_tree(const void *blob,
                              struct device_node *dad,
                              struct device_node **mynodes,
                              void *(*dt_alloc)(NX_Size size),
                              bool detached)
```

只要是根节点下面的子节点带有compatbile属性的就认为需要转换成platform\_device，后续可新增规则，比如子节点带有simple\-bus的可将子节点的子节点进行platform\_device的转换。

```C
static int of_platform_bus_create(struct device_node *bus,
                                  struct list_head * head,bool strict)
```

根据compatible属性进行比较，得到最合适的platform\_device结构体。

```C
int platform_match(struct platform_device *pdev, const struct of_device_id *matches)
```



