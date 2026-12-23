# 审标书（bid-review）技能包

面向 AI 编程助手的「审标书」技能：输入招标文件与投标文件（PDF/DOCX），以纯文本方式逐项审查投标文件的响应质量，输出按页码排序、可直接对照修改的问题清单。

> 仅限非商业使用，详见 [LICENSE](LICENSE)。

## 特点

- 三轨独立审查：合规响应（A）、技术真实性（B，联网搜索）、前后一致性（C）
- 人工审批门：审查标准锁定后再开展三轨审查
- 脚本校验：合规覆盖率必须 100%，另有编号跳号、报价一致性初筛
- 合并去重：schema 校验 + 按页码排序的 Markdown 问题清单

## 目录结构

```
bid-review/
├── SKILL.md
├── scripts/
│   ├── extract-text.py
│   ├── check-numbering.py
│   ├── check-coverage.py
│   ├── check-price.py
│   ├── merge-tracks.py
│   └── requirements.txt
└── references/
    ├── extract-standards.md
    ├── review-bid-compliance.md
    ├── review-bid-technical.md
    ├── review-bid-consistency.md
    ├── synthesize-review.md
    └── general-standards.md
```

## 安装

把 `bid-review/` 复制到所用 AI 工具的 skills 目录：

- Qoder：`~/.qoder-cn/skills/bid-review/`（或项目 `.qoder/skills/bid-review/`）
- Claude Code：`~/.claude/skills/bid-review/`
- 其他支持 SKILL.md（YAML frontmatter）的 agent：放到对应技能目录

依赖：Python 3.7+；`pip install -r bid-review/scripts/requirements.txt`。

## 使用

技能触发词示例：审标书、审查投标文件、招标文件对照投标文件、检查标书响应有无遗漏/废标风险。

在工作目录下准备：

```
<工作目录>/
├── 1-输入/            # 招标文件、投标文件（pdf/docx）
├── 2-过程输出/
└── 3-输出/
```

按 `bid-review/SKILL.md` 中的流水线执行：提取文本 → 提取审查标准（人工审批门）→ 三轨审查 → 脚本校验 → 合并生成 `3-输出/问题清单.md`。

## 已知局限

- DOCX 目前只提取段落文本，不含表格内容。
- `check-price.py` 为启发式初筛，需人工复核。
- 合并去重规则较粗；多份投标的跨标比对尚未脚本化。
- 纯文本无法判断签章真伪、检测报告截图、保证金到账等，会在结果中标记为「图片搁置 / 外部验证」。

## 许可

**禁止商用（Non-Commercial）**：本仓库全部内容仅允许非商业使用；未经作者书面授权，不得用于任何商业目的。详见 [LICENSE](LICENSE)。
