# 五问：token-ruler（2026-12-04）

题面：`.agent-memory/prompts/five-questions.md`。本轮改动：`saved_pct` 空分母修复（`427a40b`）+ ruff 自动修复（`b0f672a`）。
底物：`git log -1 --oneline` → `427a40b fix(cli): before 为空时 saved_pct 报 null 而不是 0.0`；`git status --porcelain` → 空。

## verifier（本轮实跑）

- `python3 -m pytest -q` → `12 passed in 0.09s`（原 10，新增 2）。
- `python3 -m token_ruler measure --before examples/before_sample.txt --after examples/after_sample.txt` → `{"before_tokens": 156, "after_tokens": 87, "saved": 69, "saved_pct": 44.23, "method": "char4"}`。
- 空 before 复验：`{"before_tokens": 0, "after_tokens": 87, "saved": -87, "saved_pct": null}`（修前是 `0.0`）。
- `git ls-files "*.py" | xargs wc -l` → `293` 行；`ruff check .` → `Found 2 errors`（修前 3）。

## 第 1 条：性能 100 倍

**不采纳。** 基线：`measure` 一条命令 = 读两个小文件 + `len(text)` 除法，端到端含 Python 启动 < 100ms；10 条测试 0.09s。100 倍没有量纲——真瓶颈在 `char4` 的口径（`char4 = len/4` 是代理量，不是 tokenizer），不在 CPU。真正的“性能”问题是**准确度**：中文被低估约 20%（README 已声明），要改只能接真 tokenizer，那是加依赖换口径，不是提速。

## 第 2 条：删掉一半代码

**不采纳（已是 293 行的最小工具）。** 结构：`token_ruler/cli.py` + `estimate_tokens`，单文件量级；`wc -l` 293 行含 tests 与 examples 脚本。删一半 = 删 CLI 或删测试，题面明令作废。死代码：`ruff` 仅 2 条风格项，无未用函数报告。

## 第 3 条：边界与漏洞

| 类 | 复现 | 结论 |
|---|---|---|
| 空 before | 修前 `{"saved": -87, "saved_pct": 0.0}` | **真漏洞，已修**：百分比无定义时应为 `null`（`cli.py:25` 原写 `else 0.0`），bench 表渲染 `n/a`，均值只对已定义项取平均 |
| 文件变长 | `measure --before after_sample --after before_sample` → `saved: -69, saved_pct: -79.31` | 负数正确表达“变长了”，不截断 |
| 同一文件 | → `saved: 0, saved_pct: 0.0` | 0.0 此时是**有定义**的 0，与空分母的 null 区分开——这是本次修复的边界 |
| 空文件对空文件 | before=0/after=0 → `saved: 0, saved_pct: null` | 0/0 报 null，不假装“省了 0%” |
| `--method word` / `char4` 混用 | 代码强制 `effective` 方法两侧一致（`cli.py:19-21`） | 已处理，无混合口径 |
| 目录 bench 缺配对 | `_bench` 抛 `missing pair for case …` | fail-closed |
| 编码 | 全部 `encoding="utf-8"` 读取 | 已查，无命中 |

## 第 4 条：无限时间重审

**核心不动。** 最贵的决定：**`char4` 作为默认口径**。好处是零依赖、跨模型可比；代价是中文/代码/JSON 的 token 数偏差（README 已标“代理量”）。若重做，默认值仍应是 `char4`，但输出里加 `method_confidence` 字段说明偏差方向——迁移成本一次 schema 变更，回滚点是删字段。与第 1 条交叉：换真 tokenizer 会让“性能”更慢但更准，与“100 倍”目标相反，取舍明确。

## 第 5 条：打磨

1. `ruff` 剩 2 条（`RUF012`/`PLW1510` 一类）：`subprocess.run` 缺 `check=` 是本工具唯一子进程点（tiktoken 探测），补 `check=False` 显式化。→ 待办。
2. `saved_pct` 的 JSON schema 变了（可能为 null）：README 未提；应在 README 输出示例旁加一句“空 before → null”。→ 待办（本轮未改 README，避免与 `b0f672a` 混提交）。
3. CI：`.github/workflows/ci.yml` 存在（push/PR 跑测试）；本轮提交前本地 `12 passed`。已闭合。

## 待办 / 未做

- [ ] README 补 `saved_pct: null` 的语义说明。
- [ ] 2 条 ruff 余项逐条裁决。
- 未测量：大文件（MB 级）性能——本工具面向 prompt/文档对比，未做压测，不冒充已验。

## 一句话

**最值得先做的是把 null 语义写进 README**——代码已诚实，文档还留着旧口径的读者预期。
