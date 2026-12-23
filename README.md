# 飞书论文精读

把论文 PDF 或链接交给 Codex，生成带结构图和源码索引的中文精读笔记。可以保存为本地 Markdown，也可以写入飞书文档。

**论文解决了什么问题？代码里怎么实现？实验能支持哪些结论？** 每篇笔记先回答这三个问题，再展开模型细节。

[安装](#安装) · [读第一篇论文](#读第一篇论文) · [效果预览](#效果预览) · [核查加速结论](#核查论文里的加速结论) · [写入飞书](#新建或更新飞书文档)

## 安装

在 **Codex 对话框**里粘贴下面这条指令。只生成本地笔记时，无需配置飞书。

```text
$skill-installer install https://github.com/YAnG-0419/yang-paper-reading/tree/main/skills/feishu-paper-reading
```

安装后，在 Codex 新对话中输入 `$`，搜索 `feishu-paper-reading`。如果列表里还没有它，重启 Codex 再试。

<details>
<summary>手动安装</summary>

1. [下载仓库 ZIP](https://github.com/YAnG-0419/yang-paper-reading/archive/refs/heads/main.zip) 并解压。
2. 把解压目录下的 `skills/feishu-paper-reading` 整个文件夹复制到 `~/.agents/skills/`。如果目标目录不存在，先创建它。
3. 确认 `~/.agents/skills/feishu-paper-reading/SKILL.md` 存在，且同级有 `agents`、`assets` 和 `scripts` 三个目录。

两种方式任选一种即可。详见 [Codex 技能安装说明](https://github.com/openai/skills#installing-a-skill)和[本地技能目录](https://developers.openai.com/codex/skills)。

</details>

## 读第一篇论文

把下面的示例直接粘贴到 Codex 即可试用。阅读其他论文时，换成对应的 PDF 或链接，有官方仓库也一并提供。

```text
用 $feishu-paper-reading 精读这篇论文，生成本地 Markdown 笔记和配套示意图。
论文 https://www.pi.website/download/pi05.pdf
源码 https://github.com/Physical-Intelligence/openpi/tree/215abfb217dbac7d5f1273282331b9b1866c0479

以“拿起盘子”为例，画出从图像、指令到动作的完整过程。
放大其中一层，解释动作分支如何读取图像信息，哪些计算可以复用。
标出关键源码位置，并说明哪些结论还需要实验验证。
```

## 效果预览

以下三张图依据 [π0.5 论文](https://www.pi.website/download/pi05.pdf)和 [openpi 源码](https://github.com/Physical-Intelligence/openpi/tree/215abfb217dbac7d5f1273282331b9b1866c0479)重绘。点击图片可查看大图。

### 从指令到动作

机器人收到“拿起盘子”的指令后，SigLIP 先提取图像特征。Gemma 将这些特征与指令、机器人状态一起编码，动作专家再逐步生成一段连续动作。

![模型总图，蓝色为输入编码，橙色为动作生成，箭头标出逐层传递的键和值](skills/feishu-paper-reading/assets/pi05-architecture.svg)

**迭代 10 次，图像也要编码 10 次吗？** 一次采样只需编码一次。[`sample_actions`](https://github.com/Physical-Intelligence/openpi/blob/215abfb217dbac7d5f1273282331b9b1866c0479/src/openpi/models/pi0.py#L217-L270) 在循环前算好输入前缀的键和值（K/V），每轮更新动作时都复用这份缓存。要量化它节省的端到端耗时，还需要在相同条件下分别开启和关闭缓存进行计时。

### 单层结构

把总图中的第 1 层展开。两条分支分别做投影和前馈计算，动作分支在注意力计算时读取同层的前缀 K/V。可从 [`Block`](https://github.com/Physical-Intelligence/openpi/blob/215abfb217dbac7d5f1273282331b9b1866c0479/src/openpi/models/gemma.py#L284-L333) 追到 [`Attention`](https://github.com/Physical-Intelligence/openpi/blob/215abfb217dbac7d5f1273282331b9b1866c0479/src/openpi/models/gemma.py#L158-L235)。

![单层结构图，展示两条分支的归一化、注意力、残差连接和前馈网络](skills/feishu-paper-reading/assets/pi05-block.svg)

### 注意力掩码

按行读图。行表示谁在查询，列表示它能读取哪些信息。看右图最后一行，动作可以读取图像、文本、状态和整段动作。对应代码见[动作分支的掩码构造](https://github.com/Physical-Intelligence/openpi/blob/215abfb217dbac7d5f1273282331b9b1866c0479/src/openpi/models/pi0.py#L239-L265)。

![注意力掩码图，展示联合训练和连续动作采样时各类输入的可见范围](skills/feishu-paper-reading/assets/pi05-attention.svg)

## 更多用法

### 核查论文里的加速结论

附上论文和代码链接。如果有评测日志，也一起提供。

```text
用 $feishu-paper-reading 查清楚这篇论文为什么快。
沿一次请求追踪模型调用和外部工具，画出时序图，标出计时起点和终点。
哪些步骤被省掉了？哪些只是交给了封装好的工具？工具执行时间算进去了吗？
把论文报告的数字、源码能确认的事实和仍缺的实验分开写。
```

### 新建或更新飞书文档

先为 Codex 配置可读写文档的飞书工具，例如[飞书官方 CLI](https://github.com/larksuite/cli)，并完成授权。新建文档需要目标文件夹的创建权限，更新已有文档需要编辑权限。将下面的占位符替换为实际链接。

**新建文档**

```text
用 $feishu-paper-reading 精读附件中的论文，结合官方源码，在 <飞书文件夹链接> 新建文档。
把核心结论放在开头，主图下方紧跟单层结构图。完成后发我文档链接。
```

**按评论更新已有文档**

```text
用 $feishu-paper-reading 阅读 <飞书文档链接> 和最新的评论。
只补充评论提到的实现细节，附上对应的函数和行号。
保留原有标题、插图和评论位置，完成后发我修改段落的链接。
```

<details>
<summary>开发者检查</summary>

在仓库根目录运行标题编号脚本的测试，需要 Python 3。

```bash
python3 -B -m unittest discover -s tests
```

测试使用虚构文档，覆盖标题编号、重复运行、评论位置和特殊格式保护。脚本只生成待审阅的更新请求，不会自行修改飞书文档。请将个人文档快照和访问凭据放在仓库外。

</details>
