# token-ruler

[![CI](https://github.com/aidless/token-ruler/actions/workflows/ci.yml/badge.svg)](https://github.com/aidless/token-ruler/actions/workflows/ci.yml)

token-ruler 是一条命令量出两份文本之间省了多少 token、并把口径与结果一起落盘的离线 CLI。

## 安装与使用

```bash
pip install -e .                 # 可选；纯 stdlib，不装也能跑
python3 -m token_ruler measure --before examples/before_sample.txt --after examples/after_sample.txt
```

实测输出（默认 `char4`）：

```json
{"before_tokens": 156, "after_tokens": 87, "saved": 69, "saved_pct": 44.23, "method": "char4"}
```

批量 benchmark：`examples/` 下已有 `before_sample.txt` / `after_sample.txt` 一对。

```bash
python3 -m token_ruler bench --cases examples
```

```
| case | before_tokens | after_tokens | saved | saved_pct | method |
|---|---:|---:|---:|---:|---|
| sample | 156 | 87 | 69 | 44.23 | char4 |
| **均值 (n=1)** | 156.0 | 87.0 | 69.0 | 44.23 | char4 |
```

`--cases DIR` 下按 `before_<名字>.txt` / `after_<名字>.txt` 配对；缺配对直接非零退出。
可选 `--method char4|word|tiktoken`；`tiktoken` 未安装时自动降级 `char4`，输出的 `method` 字段如实写 `char4`，不报错、不联网。
离线最短路径：`python3 -m token_ruler ...`（无需 pip、无需网络）。

> Rust 试点在 [`rust/`](rust/README.md)：与 Python 版做 21 组逐字节对比，当前 21/21 一致；尚未替换入口。

<!-- claim:tests=12 -->

## 测的是什么、误差口径

上面那对样例**省了 69 个 token（44.23%）**：这是字符长度的代理量，不是账单。

- `char4`：`ceil(字符数 / 4)`，逐份向上取整。沿用本机 `compaction-probe` 的
  `CHARS_PER_TOKEN = 4.0`（`len(text)/4`）这一前提，见 `CENSUS.md`；差别是本工具按每份文件向上取整，
  保证 `saved` 是整数、可手算复算。
- 误差：真实 tokenizer 的每 token 字符数随语言与内容变。中文语料用 `chars/4` 通常**低估约 20%**；
  本工具不声称这是真实模型 token 数，也不把 `saved_pct` 当成省钱比例（缓存命中/单价另算）。
- `word`：`len(text.split())`，空白分词计数；`tiktoken`：本机已装时用 `cl100k_base` 真分词。
- `saved_pct = round(saved / before_tokens * 100, 2)`，**`before_tokens == 0` 时为 `null`**（分母无定义，不当 0% 上报；`bench` 汇总时只对已定义的 pct 求均值）。
- `bench` 的均值是逐 case 的**算术平均**（非按 token 加权）；每行都带 `method`，
  同一批文件 + 同一 method 可原样复算。

## 同套工具：判据工具链四仓

token-ruler 量"省了多少 token"，另外三仓分别管"判据从哪来 / 任意产物过不过规则 / 判读稿结构合不合格"——同一主题：把判据从注释变成会变红的退出码。都是从抖音收藏 63 批判读里长出来的可复用资产：

| 仓 | 回答的问题 | 核验数字 |
|---|---|---|
| [agent-judgment-skills](https://github.com/aidless/agent-judgment-skills) | 判据 skill 从哪来？ | 44 个逐字保留的 SKILL.md，6 类 |
| [token-ruler](https://github.com/aidless/token-ruler) | 省了多少 token、什么口径？ | char4/word/tiktoken 三方法，12 unittest |
| [gate-runner](https://github.com/aidless/gate-runner) | 任意产物过不过一组规则？ | 四类规则 + 正控/三注入违规 selftest |
| [judge-pipeline](https://github.com/aidless/judge-pipeline) | 一份判读稿结构合格吗？ | 五组断言 + tier63 真样例 A2/B6/C2 |

顶层汇总：[JUDGMENT_TOOLKIT.md](https://github.com/aidless/aidless/blob/master/JUDGMENT_TOOLKIT.md)。四仓均 v0.1.0、CI 全绿。

完整测试记录见 `TESTING.md`；为什么新建而不是复用已有仓见 `CENSUS.md`。
