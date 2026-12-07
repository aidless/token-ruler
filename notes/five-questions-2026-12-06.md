# token-ruler 五问（2026-12-06）

范围：本轮新增 `scripts/hotpath.py` 后的收尾审视。所有数字均可在本仓复算。

## 1. 性能提升 100 倍

**裁决：不采纳“整体 100×”，采纳 profile-first。**

证据：`python3 scripts/hotpath.py --repeat 3 --limit 6`（6 组真实语料，交错 A/B）：

```text
tiktoken  Python 509.212 ms  Rust 474.490 ms  1.07x  Python 时间占比 74.4%
word      Python  93.137 ms  Rust   3.676 ms 25.33x  占比 13.6%
char4     Python  82.480 ms  Rust   3.324 ms 24.82x  占比 12.0%
```

瓶颈不是 Python 解释器，而是 tokenizer 表加载；`token_ruler/estimator.py:36` 每次调用 `tiktoken.get_encoding(...)`。真实可达收益是热点内部缓存/复用，而不是继续扩 Rust 表面。

## 2. 删掉一半代码，同时保留功能

**裁决：不采纳删半。** 当前 `wc -l token_ruler/*.py` = 153 行，CLI 110 行、估算器 37 行；Rust 309 行是为字节级 JSON/舍入/跨平台一致性付的成本。没有发现可删的死代码或重复抽象；`parity.py` 与 `parity_real.py` 分别覆盖手写边界与真实语料，不算重复。

功能证据：`python3 -m unittest discover -s tests` → `Ran 13 tests ... OK`；`scripts/parity.py` → `MATCH 21/21`。

## 3. 边界条件与逻辑漏洞

**裁决：已覆盖主要输入域，新增 profiler 的反证。**

- 输入域：空文本、1/4/5 字符、中文、emoji、组合字符、CRLF、空白、10 万字符长行、无尾换行、标点、数字、混合文本、half-even 舍入，见 `scripts/parity.py:36-55`。
- 失败注入：缺 before、缺目录、非法 method、无参数，见 `scripts/parity.py:64-71`。
- 跨平台：Windows cp1252 曾让 `bench` 崩溃，已在 `token_ruler/cli.py:98-104` 强制 UTF-8。
- 资源上限：`scripts/size_gate.py --limit 2097152` 限制示例语料；CLI 仍是全量读入，100 MB 输入会占约 200 MB + tokenizer 表，未做流式。
- profiler 反证：`--selftest` 5 条，含“1.25× 不得成为候选”“parity DIFF 必须阻断”。

未修：大文件流式（成本高，且当前没有 >2 MiB 的真实输入）。

## 4. 无限时间重做方案

**裁决：保留现状，暂不换入口。** 如果重做，会先定义 token 估算的稳定接口，再让 Python/Rust 共用同一 fixture 契约，而不是维护两套格式化逻辑。当前最贵的决定是“手写 JSON + Python 兼容舍入”，它带来 309 行 Rust；但迁移到别的输出格式会破坏既有 21/21 与 60×3 parity，回滚点是 `rust-pilot` 分支与 `v0.1.0-rust.2`。

使用证据：`python3 scripts/usage_stats.py` → 12 次调用、12 成功、p50 7.3 ms / p95 9.4 ms；低于 #1 的 100 次切换门槛。

## 5. 顶级工程师打磨

**裁决：采纳一项，已落地。** `scripts/hotpath.py` 把“是否继续 Rust 化”变成可复算判据：交错计时、按 Python 时间占比选热点、parity 先行、CI 跑 `--selftest`。文档见 `rust/README.md` 的 Hot-path profiling 节，CI 见 `.github/workflows/ci.yml` 的 `Hot-path profiler selftest`。

其余不列“优雅”项；没有判据的不做。

## 待办 / 未做

- 2026-12-20 按 #1 规则复核真实调用量；不足 100 次则继续保留 Python 入口。
- 若 `tiktoken` 仍占 >70%，下一步测“进程内复用 encoding”而不是继续重写；判据是同一 6 组语料上 Python 中位数下降且 parity 不变。
- 大文件流式未做；等待真实 >2 MiB 输入再立项。

**最值得先做的一件事：优化 tokenizer 的重复加载，而不是扩大 Rust 重写面。**
