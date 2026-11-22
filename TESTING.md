# 测试记录

环境：Python 3.12.3，仓库根目录 `/home/liuzewen/token-ruler`，全程本地、无网络。
`tiktoken` 在本机已安装；另用 `python3 -S` 屏蔽 site-packages 验证缺失时的自动降级。

## 1. unittest（全绿）

命令：`python3 -m unittest discover -s tests -v`（退出码 0）

```
test_bench_table_and_mean (test_cli.BenchTests.test_bench_table_and_mean) ... ok
test_measure_example_numbers (test_cli.MeasureTests.test_measure_example_numbers) ... ok
test_missing_file_returns_nonzero (test_cli.MeasureTests.test_missing_file_returns_nonzero) ... ok
test_saved_pct_formula (test_cli.MeasureTests.test_saved_pct_formula) ... ok
test_tiktoken_missing_falls_back_to_char4 (test_cli.MeasureTests.test_tiktoken_missing_falls_back_to_char4) ... ok
test_word_method (test_cli.MeasureTests.test_word_method) ... ok

----------------------------------------------------------------------
Ran 6 tests in 0.047s

OK
```

覆盖：measure 数字与样例一致、`saved_pct` 公式（400→100 字符得 100→25 token，75.0%）、
word 方法、tiktoken 缺失时 fallback、缺文件非零退出码、bench 表头/逐行/均值行。

## 2. CLI 实跑

```bash
$ python3 -m token_ruler measure --before examples/before_sample.txt --after examples/after_sample.txt
{"before_tokens": 156, "after_tokens": 87, "saved": 69, "saved_pct": 44.23, "method": "char4"}   # rc=0

$ python3 -m token_ruler measure --before examples/before_sample.txt --after examples/after_sample.txt --method word
{"before_tokens": 98, "after_tokens": 51, "saved": 47, "saved_pct": 47.96, "method": "word"}      # rc=0

$ python3 -m token_ruler measure --before examples/before_sample.txt --after examples/after_sample.txt --method tiktoken
{"before_tokens": 139, "after_tokens": 94, "saved": 45, "saved_pct": 32.37, "method": "tiktoken"} # rc=0（本机装了 tiktoken）

$ python3 -m token_ruler bench --cases examples
| case | before_tokens | after_tokens | saved | saved_pct | method |
|---|---:|---:|---:|---:|---|
| sample | 156 | 87 | 69 | 44.23 | char4 |
| **均值 (n=1)** | 156.0 | 87.0 | 69.0 | 44.23 | char4 |   # rc=0

$ python3 -m token_ruler measure --before /no/such/file --after examples/after_sample.txt
# stderr: token-ruler: cannot read /no/such/file: ...   rc=1
```

## 3. 离线降级实测

屏蔽 site-packages（此时 `import tiktoken` 失败）后请求 tiktoken，仍出结果且 `method` 如实为 `char4`：

```bash
$ PYTHONPATH=. python3 -S -m token_ruler measure --before examples/before_sample.txt --after examples/after_sample.txt --method tiktoken
{"before_tokens": 156, "after_tokens": 87, "saved": 69, "saved_pct": 44.23, "method": "char4"}   # rc=0
```

## 未测量清单

- 未实测真实模型的账单 token 数或费用；`char4` 与 `word` 都是代理量，费用口径需另接账单。
- 未实测 `pip install -e .` 在断网且有本地 setuptools 的全新 venv 中的行为；离线运行走 `python3 -m token_ruler` 已验证。
