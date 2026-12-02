# 离线交接怎么用

## 先把自己的项目接起来

**[免安装试一次交接](https://lesue1.github.io/forkgloss/checkpoint.html)**。上一个助手说“客户端默认重试 3 次”，准备让你接着写文档。点一下，把配置改成 1 次，再看下一个助手接手时，Forkgloss 会提醒它打开哪个文件。网页展示真实命令的两次输出，不会读取你的项目。

要在自己的项目用，需要 Python 3.11 或更新版本。进入虚拟环境，安装 [v0.3.1 预发行版](https://github.com/lesue1/forkgloss/releases/tag/v0.3.1) 的 Python 包：

```sh
python -m pip install https://github.com/lesue1/forkgloss/releases/download/v0.3.1/forkgloss-0.3.1-py3-none-any.whl
```

然后切到自己的项目目录。下面以有 `README.md` 的项目为例；`--file` 换成你希望接手者核对的实际文件，可以重复写多个：

```sh
forkgloss save --repo . --goal "完成项目安装流程" --summary "安装说明已写好，尚未验证全新环境。" --next-step "在干净环境按说明安装并核对结果。" --file README.md
forkgloss resume --repo . --format markdown
```

记录存在项目自己的 `.forkgloss/checkpoint.json`。下一个助手用同一个项目目录，调用 `resume`，就能拿到目标、进度、下一步和文件检查结果。`ready` 表示记录完整、声明的文件与保存时一致；`review_evidence` 会列出变动或缺失的文件，需要先核对。它不会把“已完成测试”这种文字陈述自动当作经过验证的事实。

`--file` 使用相对于项目目录的路径；Windows 也用 `/`，例如 `src/main.py` 或 `notes/设计记录.md`。不支持绝对路径、`..`、反斜杠、冒号、以点或空格结尾的路径段，以及 `.git`/`.forkgloss` 内的文件。选择项目内的普通文件，不要选择符号链接。如果没有声明任何文件，结果会注明 `no_files_declared`，表示没有核对仓库证据。

从 v0.3.1 起，运行 `forkgloss resume --repo . --format markdown`，可以看到这次核对过哪些文件，以及哪些还要复查。最早发布的 v0.3.0 安装包没有在 Markdown 中列出完整核对范围。

再次保存时，先读 `resume` 返回的 `revision`，然后给 `save` 加上 `--expected-revision 那串revision`，并传入完整的新进度、文件列表和需要保留的规则。这样两个助手同时接力时，后来的保存不能悄悄覆盖别人刚写的进度。

### 让 Claude Code / Codex 直接调用

在 Forkgloss 源码目录、同一个 Python 环境中装上 MCP 可选依赖：

```sh
python -m pip install ".[mcp]"
```

切回要工作的项目，输出对应助手的配置：

```sh
forkgloss setup --repo . --client claude
forkgloss setup --repo . --client codex
```

Claude Code 的配置加到项目 `.mcp.json` 的 `mcpServers` 中；Codex 的配置加到受信任项目的 `.codex/config.toml`。命令只输出配置，不会覆盖已有设置。配置包含当前 Python 和项目的完整路径，支持中文与空格；换机器后需要重新生成。客户端正常要求的项目信任或 MCP 授权仍由客户端处理。[完整配置说明](workspaces.md#connect-claude-code-or-codex)

连好以后，可以直接这样说：

> 开始时先调用 Forkgloss 的 `resume_checkpoint`，读取目标、进度和下一步。看到 `review_evidence`，先看哪些文件变了，再判断旧结论还能不能用。

换助手之前说：

> 先读最新 checkpoint，再用 `save_checkpoint` 保存目标、完成情况、下一步和需要核对的文件。更新时带上刚读到的 `expected_revision`，原来的待决定事项或草稿假设照实保留。

安装本身不会自动触发会话开始/结束钩子，助手需要实际调用这些工具。它也不会把另一个聊天平台的全部记忆搬过来；不同机器之间需要先同步 checkpoint 和相应项目文件。Forkgloss 的保存、核对、解释器都在本地运行，不调用付费模型 API。

已有规则文件可以在保存时加 `--document 规则文件.json`，之后用 `forkgloss evaluate-saved 输入.json --repo 项目目录` 检验。原规则的证据哈希会保留：保存新进度不会把已经过期的规则自动变成有效规则。[英文完整用法与退出码](workspaces.md)

## 体验可执行需求规则

[打开判别实验台](https://lesue1.github.io/forkgloss/witness-lab.html)。缓存“保鲜十秒”有三种候选规则。在第十秒读一次，能看出边界是否包含第十秒；还需要一条最近访问过的记录，才能看出读取会不会续期。取消勾选这条记录，页面会列出剩下分不清的两种解释。你可以把选中的判别输入下载成 JSON，在本地复算。

```sh
python handoff.py distinguish examples/cache.handoff.json examples/cache.scenarios.json --repo .
```

这个自编用例共有 4 条观测。只发送首次分歧可区分 2/3 对，发送工具选出的 2 条可区分 3/3 对。交接规则和输入用紧凑 JSON 传输时分别为 784 和 813 字节，传全部观测为 871 字节。这里测的是样本中的分歧和字节数。跨模型任务准确率仍待实测。

直接打开 offline-handoff.html。默认是两个人、每人 400 元。用户当初只说了“预算最多 600 元”，这张票按整单预算买不起，按每人预算可以买。把人数改成 1，两种理解给出同一答案。再改回 2，歧义会重新出现。你可以选择其中一种解释，并把带有这次澄清的交接文件下载到设备上。

代码示例沿用上一轮的分包项目，另写了一段刻意保留歧义的需求。发送方将摘录、两种计费规则和依赖的源码指纹写入一个 JSON 文件。接手者只需这个文件和同一份仓库。原会话已经关闭，也不影响评估。

| 接手者看到的状态 | 含义 |
| --- | --- |
| agree | 在当前输入上，文件列出的所有解释给出同一个结果；其他输入仍可能分歧。 |
| ask | 同一个输入会得到不同结果。返回待问问题和每种解释的结果。 |
| selected | 用户选过具体解释。结果采用该规则，原来的候选仍可审计。 |
| need_input | 本次判断缺少输入参数。 |
| review_evidence | 仓库中的依赖文件发生变化或找不到，需要重新核对。 |

复现命令见 README。786 个确定性输入验证了 Python 与 JavaScript 对这套规范的实现。测试集里的候选解释是人工写的。若发送方一开始就漏掉正确解释，接手者仍可能自信地得到错误结论；这需要用自然语言原始会话另做端到端验证。


## 用户暂时不在线时

打开 draft-review.html，可以切换两条模拟回复，看暂定假设怎样进入代码复核或转入返工。原始草稿保留在 examples/stagger/local-draft.json。命令 python tests/patch_replay.py 会在临时副本中试跑草稿，直接验证第 5 行是否出现。这一模拟不会代表维护者作出选择。详细命令见 drafts.md。


## 零 API 使用方式

examples/stagger/handoff-note.md 是一份已经导出的交接便签，保留了草稿补丁、暂定假设、判别用例和待答问题，可以交给有相应代码仓库的现有聊天或编程助手。导出和核对都在本地完成。需要从一份 Markdown 恢复原 JSON 时，导出时加 --portable。不需要申请 Claude 或提供 OpenAI Key。外部模型双向实测目前搁置，新的公开数据复算报告在 evidence/opencheckpoint/report.md。

## 从源码快速开始

需要 Python 3.11 或更高版本。克隆后可以直接运行。

```sh
git clone https://github.com/lesue1/forkgloss.git
cd forkgloss
python handoff.py witness examples/headers.handoff.json examples/scenarios.json --repo examples/repo
```

输出中的 `ask` 表示两条 4 字节记录让两种解释第一次产生了不同结果。要核对 Python 和 JavaScript、草稿补丁及公开数据，安装 Node 18+ 和 Git 后运行 `python verify.py`。

## 比较接手效果

运行 `python bench/receiver.py prepare trial-out`，会得到六份接手者题包和一份组织者评分表。每份题包包含 18 个任务。只给接手者对应题包，在独立会话中留存原始答卷。六个条件比较精确自然语言、描述性 JSON 和带可执行规则的 JSON，并分别控制是否附带历史样例。

在一次熟悉题型的会话内试跑中，修正标签偏差后六种条件都答对了分到的三道题。对同一组 18 道题，单加可执行规则和指令使输入从自然语言的 17,839 字节增至 24,973 字节。这项小试验尚不能估计换模型接手真实代码后的收益。[实验说明与原始答卷](../bench/README.md)

## 核对便签正文和机器记录

用 `python export_note.py inspect portable.md --repo examples/repo` 分别检查正文、嵌入记录和当前仓库。例如有人只改了可见的预算，输出会给出 `body: changed`，恢复会提示正文校验失败。换行符从 LF 换为 Windows 的 CRLF 仍可正常恢复。旧便签只有机器记录校验，会标为 `unverified_legacy`；若接手流程要求正文也可核验，可在 `recover` 后加 `--require-body`。校验值与便签一起保存，验证作者身份另需可信来源。

## 两种规则写法实测

同一条规则可以写成 `sum(sizes) + header <= cap`。在相同的 18 条无历史观察的完整提示上，o200k_base 对精确自然语言、带前缀规则的 JSON、带算式的 JSON 分别计出 3,812、5,763、5,253 个文本 token。两组共 36 条提示都可以逆向恢复原文。算式也纳入了后续两款本地小模型的接收实验。运行 `python bench/notation.py --check` 可离线验证语料和字节数。[实验说明和完整数据](../bench/README.md#how-much-does-executable-notation-cost)

## 两个小模型实测

Qwen2.5-0.5B 和 SmolLM2-360M 各自对 18 道题的六种写法作答。216 次原始回答均未满足程序要求的输出结构。随后用同样的自然语言提示重跑，只给解码器加通用 JSON 约束。36 次里有 33 次格式合格，完整答对为 0 次。有一条 Qwen 回复同时给出了真和假，却宣告所有解释一致。这个结论只覆盖这两款量化模型和这 18 道构造题。

[交互查看 252 份回答](https://lesue1.github.io/forkgloss/receiver-lab.html) · [方案与数据](../bench/README.md#two-independent-local-receivers)

缓存示例使用 `handoff/0.2` 的严格小于运算 `lt`。年龄和期限都取 2,147,483,647 时，严格规则返回假，含等号规则返回真。原先用加一模拟小于的版本仍可用 `python study/witness_coverage.py --legacy` 复核。

## 模型会自己调用解释器吗？

新的预览补齐案例使用真实的 more-itertools 代码。Qwen 在 6 题里发起了 6 次工具调用，有 3 次参数和判断都正确。另有一次把宽度 1 写成 5，结论碰巧相同，实测按失败计。SmolLM2 在这套本地配置中没有发起调用。宿主直接传入原参数，6 次结果都与真实迭代器一致。[完整实验和原始调用](../bench/tool-study.md)

如果宿主已经持有输入文件，可以用 MCP 的 `--input` 固定这份输入。接手模型只需调用无参数工具，回执带原输入、输入文件摘要、交接文件摘要和判断。相同 6 题中，Qwen 的可验证判断从 3 次变为 6 次；SmolLM2 两轮均未调用。回执可用 `--verify-receipt` 在本机重验。[配置与核验命令](mcp.md#bind-a-particular-request)

## 两个模型互写交接

在三个公开 issue 上，两款模型各写自然语言和 JSON 请求两类交接，再让另一款模型回答后续问题。12 份交接中，没有一份把无便签时的错误答案改对，有一份反而把原来答对的题改错。四份交接包含较长或重复的上游引文，只公开摘要哈希与统计；其余八份便签和全部接收答案可检查。[双向实验、对照和复现命令](../next-trial/local-study.md)

## 用自己的项目做盲测

如果你有一条后来才澄清的需求，可以在模型作答前固定原始材料、后续问题和答案，先公开一串校验值。等接手模型和无便签对照都答完，再公开原文件和校验用的随机密钥，其他人就能核对前后是否为同一份材料。命令只需要 Python 标准库。[提交案例和复核方法](community.md#bring-a-held-out-case)

## 安装到自己的项目

在应用的 Python 虚拟环境中运行 `python -m pip install /path/to/forkgloss`，即可通过 `from forkgloss import evaluate` 调用解释器。Node 项目可以先在源码目录运行 `npm pack`，再从应用目录运行 `npm install /path/to/forkgloss-0.3.1.tgz`。两个 SDK 都支持核对仓库文件并返回需要澄清的输入。源码包可直接本地安装；项目 checkpoint 与 MCP 工作流随 Python 包提供，JavaScript 包继续提供规则解释器。[Python 和 JavaScript 示例](../README.md#use-forkgloss-in-another-project)

也可以在 [GitHub Releases](https://github.com/lesue1/forkgloss/releases) 下载已经发布的安装包。使用项目 checkpoint/MCP 工作流需要 0.3.0 或更新的 Python 包；若没有对应 wheel，请安装当前源码。两个运行时继续采用 0.2.1 起统一的文本规则，308 项跨语言检查覆盖中文、emoji、组合附加符、换行和异常代理码位。
