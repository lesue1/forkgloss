# 免费复算 · 英文摘要与结构化交接

数据来自 [OpenCheckpoint 原始仓库快照](https://github.com/opencheckpoint/opencheckpoint/tree/c46950e065830decec437b36e4673fe147d018fb/experiments)。这是对外部作者已执行实验的二次分析。使用的是作者发布的逐次运行结果，包括通过与否、模型端用量以及工具调用计数。没有重新生成任何模型输出。代码和数据一并提供，离线运行 python evidence/opencheckpoint/recompute.py 即可复算。来源及授权信息在本目录 LICENSE 和 NOTICE。

## 代码任务

源端由 Claude Code 完成部分修改，再由 Claude Opus 5.5 编写交接。接手端是 Claude Code 或 Codex，均拿到原始 issue 与已修改的工作区。在 20 个任务上，每种条件和每个接手端各运行一次，共 160 次接手续作。原文件还有 20 条未中断的 Claude 参考运行，脚本单列处理。[实验设计与数据](https://github.com/opencheckpoint/opencheckpoint/tree/c46950e065830decec437b36e4673fe147d018fb/experiments/002-swe-handoffs)

| 接手端 | 只给 issue 和工作区 | 加完整会话 | 加普通摘要 | 加结构化交接 |
| --- | ---: | ---: | ---: | ---: |
| Claude Code | 17/20 | 16/20 | 17/20 | 15/20 |
| Codex | 13/20 | 12/20 | 14/20 | 12/20 |

按原任务编号配对后，两个接手端各有 2 个任务仅在普通摘要条件下完成，均有 0 个任务仅在结构化交接条件下完成。每个接手端的精确双侧 McNemar 检验 p=0.50。两个接手端用了同一组任务，不能将它们合并当作 40 个独立任务。样本量、单次采样和部分代码已经存在等条件都限制了推论。

在 Codex 接手部分，普通摘要的平均未缓存输入为 34,593 tokens，结构化交接为 35,968.1；分别平均调用工具 14.35 和 14.75 次。这是整个接手会话的用量；还要另计发送方生成交接的开销才能比较端到端成本。该组公开数据没有 Codex 的美元费用。

## 模拟业务任务

另有 72 次接手，涉及 3 个模拟场景、2 个接手端、4 种条件，每格 3 次。每个条件 18 次运行，共评 30 个细分任务。普通摘要完成 26/30，结构化交接完成 28/30，完整会话完成 30/30。三种有交接信息的条件均有 0/18 次运行触发作者定义的违规；未提供交接时有 6/18 次触发。这里的计分单位与代码任务不同。[实验设计与数据](https://github.com/opencheckpoint/opencheckpoint/tree/c46950e065830decec437b36e4673fe147d018fb/experiments/003-business-scenarios)

## 项目取舍

保留普通语言摘要、完整会话和仅给仓库三种代码任务基线。当前原型可以检验“本地草稿采用的假设与用户澄清是否一致”，这项能力有确定性用例。它能否让模型在实际代码任务上完成得更好，仍需公平对照。上述数据都由 Claude 侧编写交接；它们无法回答 Codex 写、Claude 读的效果。

上游实验文件 swe.json 和 business.json 分别是原始 experiments/002-swe-handoffs/results.json 和 experiments/003-business-scenarios/results.json 的逐字节副本。脚本先核对 SHA-256，再验证唯一的任务、条件与模型组合，并输出每个相异任务的编号。derived.json 保存本次复算结果。
