# 建造前存在性普查：token-ruler

普查时间：2026-11-22（本地，未联网）。普查结论：**MUST_BUILD_NEW**。

## 1. 谓词（判据，不是名字）

> 存在这样一个**单一 CLI 入口**：给定压缩前 `F1` 与压缩后 `F2` 两份文本/日志，
> 一条命令同时输出 (a) 两侧 token 数之差与压缩率，(b) 一张按固定方法可复算的
> benchmark 表；且方法名随结果落盘，无网络依赖。

满足该谓词的最小字节必须同时具备：`measure --before F1 --after F2` 形状的入口、
`bench --cases DIR` 形状的批量入口、以及一个明确的 token 估算口径字段。
只有探针、只有论文数据、只有 CUDA kernel、只有 bench 脚本都判**不满足**。

## 2. 扫描域与预算（原样记录）

```
CAND_GLOBS = [
  "/home/liuzewen/F:\\deepseek/effective-context-lab/**",   # 论文 + data
  "/home/liuzewen/Projects/compaction-probe/**",             # 探针
  "/home/liuzewen/Projects/attn-reuse/**",                   # 论文 + data
  "/home/liuzewen/F:\\deepseek/kv-block-mass/**",
  "/home/liuzewen/F:\\deepseek/paged-kv/**",
  "/home/liuzewen/F:\\deepseek/kv-serve-lab/**",
  "/home/liuzewen/**/token*ruler*",                          # depth <= 3 名称扫描
  "/tmp/**/token*ruler*", "/tmp/**/*compaction*probe*",      # depth <= 3，排除 systemd/snap 私有目录
  "/home/liuzewen/gh-audit-20261103/{x,work}/**",            # 复制品登记用
  "/home/liuzewen/portfolio-min-audit-20261103/repos/**",
]
BUDGET = 六个主仓全量内容 grep（saved_pct|before_tokens|token-ruler|measure --before|bench --cases/
         console_scripts|entry_points），每仓文件清单 depth<=2（上限 25 条/仓），
         /tmp 与 home 名称扫描 depth<=3（上限 20 条/根）。
         非主仓的整盘逐字节全文扫描**未做**，域外字节不算证据。
WINDOW_FROM = 2026-11-01（六个主仓的当代窗口起点；六个全部在窗内，未剔除）。
```

## 3. 逐份摘要与去重

landed_digests（承载 token 估算思路的文件，sha256）：

| 路径 | sha256 | bytes | mtime |
|---|---|---|---|
| `/home/liuzewen/Projects/compaction-probe/probes/compaction_probe.py` | `9d437ddd309d7cec096983eb393bcb38e8038b71d0bb6ae1cf2788ea1286a554` | 14462 | 2026-11-21 00:16 |
| `/home/liuzewen/Projects/compaction-probe/probes/compact_summary_audit.py` | `90eebe3e879e28feb609149f66ca13af127914deb0c5b25a488111c32c010f7e` | 7355 | 2026-11-21 00:16 |
| `/home/liuzewen/Projects/compaction-probe/tests/run_all.sh` | `57aa17ce3b691554c73d7e8ce3b8178ffee61d36fa3caa5e7f6b96e7bde313c9` | 698 | 2026-11-21 00:21 |

skipped_not_candidate（理由如实登记）：

- `/home/liuzewen/gh-audit-20261103/{x,work}/*`、`/home/liuzewen/portfolio-min-audit-20261103/repos/*`、
  `/home/liuzewen/push-work-20261103/repos/paged-kv`、
  `/home/liuzewen/amd-cloud-control-20261106/evidence/.../kv-serve-lab`：`gh-audit/portfolio/push` 审计克隆，
  与主仓同名同项目谱系但不满足谓词；README 的 sha256 与主仓不同（例如
  `64c035e2…` vs `473ab28d…`、`86d05918…` vs `1884282d…`），故**不是字节级复发**，按"同项目副本"剔除。
- `/tmp` 系统私有目录：权限不可读，已 prune；域声明中显式排除，不计入证据。

## 4. 两遍比对

筛查遍（每仓全量 grep 谓词关键词）：六个仓的 `saved_pct|before_tokens|token-ruler|
measure --before|bench --cases` 命中数均为 **0**；`console_scripts|entry_points` 命中数均为 **0**。

全遍只对唯一含 token 算法痕迹的 `compaction-probe` 做：打开 `probes/compaction_probe.py`，
现读到 `CHARS_PER_TOKEN = 4.0  # 与 compact_summary_audit.py 同口径，粗估即可（只用于阈值）`
与 `(len(text) / CHARS_PER_TOKEN)`（第 45、136 行）。它读 DSH 会话事件做健康度判定，
输入是 `.jsonl.zstd` 轨迹而不是"两份文本"，输出是一行健康度/JSON 判定，
**没有 measure/bench 子命令，也没有 benchmark 表** → 判 `NOT_A_CLI`，早退。

| candidate | 与谓词的关系 | state | aligned | truncated |
|---|---|---|---|---|
| compaction-probe | 有 char/token 口径，无统一 CLI 与 bench 表 | `NOT_A_CLI` | 否 | 否 |
| effective-context-lab | 论文 + data 分数，无 CLI 入口 | `NOT_A_CLI` | 否 | 否 |
| attn-reuse | 论文 + data，无 CLI 入口 | `NOT_A_CLI` | 否 | 否 |
| kv-block-mass | CUDA/reclaim 测试，无 CLI 入口 | `NOT_A_CLI` | 否 | 否 |
| paged-kv | CUDA kernel + eval 脚本，无 CLI 入口 | `NOT_A_CLI` | 否 | 否 |
| kv-serve-lab | 证据 JSON + 集成脚本，无 CLI 入口 | `NOT_A_CLI` | 否 | 否 |

## 5. 自测（域声明生效的双向证据）

- **正控**：同一套 grep 能在 `compaction_probe.py` 命中 `CHARS_PER_TOKEN`/`char`/`token`
  （见第 3、4 节现读行），证明扫描能看见"确实存在的 token 算法"；故六仓谓词关键词
  全 0 不是扫描器空转。
- **负控**：`/tmp` 深度 3 名称扫描对 `*token*ruler*` 与 `*compaction*probe*` 返回空，
  证明临时根确实被查过且无候选；域外未扫目录未在证据内。
- 未写独立普查脚本，因此未做"注入违例夹具必须变红"的脚本级三例/漏根负控；
  本轮证据是人工两遍现读，结论限于上述域与预算。

## 6. 三态判决

```
verdict = MUST_BUILD_NEW
cost = 1 发（建一个收口 CLI；算法本身不重造）
```

缺的是**收口入口**，不是测量算法。新仓把 compaction-probe 的
`CHARS_PER_TOKEN = 4.0`（`len(text)/4`）思路搬成 `char4 = ceil(chars/4)` 的默认估算器，
并在输出中显式记 `method`；不复制它的会话事件解析与阈值判定逻辑。

**解释（引用前必读）**：本格只答存在性，`MUST_BUILD_NEW` 不等于"绿可发"；
也不把"六个仓 + /tmp 未命中"外推成"全盘任何地方都不存在"。
无候选时才可以建；建完的验收（测试全绿、离线可跑）另由 TESTING.md 承担。
