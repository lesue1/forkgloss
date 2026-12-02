# Forkgloss 中文指南

换个 AI 编程助手继续做同一件事时，Forkgloss 告诉它上次做到哪了、下一步做什么，以及哪些文件变了。它只核对保存时选中的文件。

**[免安装试一次交接](https://lesue1.github.io/forkgloss/checkpoint.html)**。交接单写着“默认重试 3 次”。点一下，把配置改成 1 次，看看新助手会被提醒重读哪个文件。演示不读取你的项目。

## 在自己的项目用

需要 Python 3.11 或更新版本。两个助手都要能访问同一个项目目录，并在各自的终端里运行 `forkgloss`。在它们都能使用的 Python 虚拟环境中安装一次即可。

```sh
python -m pip install https://github.com/lesue1/forkgloss/releases/download/v0.3.1/forkgloss-0.3.1-py3-none-any.whl
```

**结束当前会话前**，把这句话发给正在工作的助手。

> 用 Forkgloss 命令行保存这次进度和下一步，把得出结论时实际用到的文件也选上。

**开一个新会话**，让新助手打开同一个项目，再发这句话。

> 用 Forkgloss 命令行读取交接单，先核对有变化的文件，再接着做下一步。

例如，保存时选了 `settings.toml`。内容没变，接手时会看到 `ready`。如果有人把重试次数从 3 改成 1，就会看到 `review_evidence` 和文件名 `settings.toml`。如果当时只选了 `README.md`，这次配置变更就不会被发现。

<details>
<summary>想自己在终端保存和读取？展开看命令</summary>

在有 `README.md` 的项目目录运行下面的例子。把目标、进度、下一步和文件名换成自己的内容；要核对多个文件，可以重复写 `--file`。

```sh
forkgloss save --repo . --goal "写安装指南" --summary "README.md 已写好安装步骤，还没在新环境验证。" --next-step "在干净环境中按指南安装一遍。" --file README.md
forkgloss resume --repo . --format markdown
```

`Files checked` 列出核对范围，`Files to review` 列出需要复查的文件。如果什么文件都没选，报告会说明没有检查项目文件。交接单保存在本项目的 `.forkgloss/checkpoint.json`。

第一次保存可直接用上面的命令。以后更新，先读取最新的 `revision`，在 `save` 加上 `--expected-revision` 和该值，传入完整的新进度、文件列表及要保留的规则。[更新命令和退出码](workspaces.md#update-without-overwriting-another-assistants-progress)

</details>

## 在别的环境接手

Forkgloss 的命令在本地运行，不需要模型 API 密钥。它不会搬运整段聊天记录。若要在另一台机器上接手，需要先同步交接单与项目文件，再让新助手运行命令。

如果希望在 Claude Code 或 Codex 里把 Forkgloss 当作 MCP 工具调用，可以按[项目配置说明](workspaces.md#connect-claude-code-or-codex)安装可选依赖并生成配置。接手时调用 `resume_checkpoint`，交接前调用 `save_checkpoint`。安装本身不会自动触发保存或读取。

文件名按项目目录写相对路径，Windows 也用正斜杠，例如 `src/main.py`。选项目内的普通文件。[路径限制和完整用法](workspaces.md#save-and-resume-from-the-command-line)

## 体验可执行需求规则

如果已经为一条未定需求写了可执行规则，可以在保存时用 `--document 规则文件.json` 附上它，接手后用 `forkgloss evaluate-saved 输入.json --repo .` 检验。规则会保留原先声明的文件指纹。

[打开判别实验台](https://lesue1.github.io/forkgloss/witness-lab.html)。缓存“保鲜十秒”有三种候选规则。在第十秒读一次，能看出边界是否包含第十秒；还需要一条最近访问过的记录，才能看出读取会不会续期。取消勾选这条记录，页面会列出剩下分不清的两种解释。你可以把选中的判别输入下载成 JSON，在本地复算。

```sh
python handoff.py distinguish examples/cache.handoff.json examples/cache.scenarios.json --repo .
```

这个自编用例共有 4 条观测。只发送首次分歧可区分 2/3 对，发送工具选出的 2 条可区分 3/3 对。交接规则和输入用紧凑 JSON 传输时分别为 784 和 813 字节，传全部观测为 871 字节。这里测的是样本中的分歧和字节数。跨模型任务准确率仍待实测。

打开[预算交接演示](https://lesue1.github.io/forkgloss/offline-handoff.html)。默认是两个人、每人 400 元。用户当初只说了“预算最多 600 元”，这张票按整单预算买不起，按每人预算可以买。把人数改成 1，两种理解给出同一答案。再改回 2，歧义会重新出现。你可以选择其中一种解释，并把带有这次澄清的交接文件下载到设备上。

代码示例沿用上一轮的分包项目，另写了一段刻意保留歧义的需求。发送方将摘录、两种计费规则和依赖的源码指纹写入一个 JSON 文件。接手者只需这个文件和同一份仓库。原会话已经关闭，也不影响评估。

| 接手者看到的状态 | 含义 |
| --- | --- |
| agree | 在当前输入上，文件列出的所有解释给出同一个结果；其他输入仍可能分歧。 |
| ask | 同一个输入会得到不同结果。返回待问问题和每种解释的结果。 |
| selected | 用户选过具体解释。结果采用该规则，原来的候选仍可审计。 |
| need_input | 本次判断缺少输入参数。 |
| review_evidence | 仓库中的依赖文件发生变化或找不到，需要重新核对。 |

复现命令见下文“从源码快速开始”。786 个确定性输入验证了 Python 与 JavaScript 对这套规范的实现。测试集里的候选解释是人工写的。若发送方一开始就漏掉正确解释，接手者仍可能自信地得到错误结论；这需要用自然语言原始会话另做端到端验证。


## 用户暂时不在线时

打开[草稿回放](https://lesue1.github.io/forkgloss/draft-review.html)，可以切换两条模拟回复，看暂定假设怎样进入代码复核或转入返工。原始草稿保留在 examples/stagger/local-draft.json。命令 python tests/patch_replay.py 会在临时副本中试跑草稿，直接验证第 5 行是否出现。这一模拟不会代表维护者作出选择。[查看草稿命令](drafts.md)。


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

## 在自己的代码里调用解释器

在应用的 Python 虚拟环境中运行 `python -m pip install /path/to/forkgloss`，即可通过 `from forkgloss import evaluate` 调用解释器。Node 项目可以先在源码目录运行 `npm pack`，再从应用目录运行 `npm install /path/to/forkgloss-0.3.1.tgz`。两个 SDK 都支持核对仓库文件并返回需要澄清的输入。源码包可直接本地安装；项目 checkpoint 与 MCP 工作流随 Python 包提供，JavaScript 包继续提供规则解释器。[Python 和 JavaScript 示例](advanced.md#use-forkgloss-in-another-project)

Python 的保存与恢复从 v0.3.0 起可用，Markdown 交接单从 v0.3.1 起列出所有核验的文件。两个解释器从 v0.2.1 起采用统一的文本规则，308 项跨语言检查涵盖中文、emoji、组合附加符和异常代理码位。
