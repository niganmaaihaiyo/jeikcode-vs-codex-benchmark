# Bench-V2 综合性能测试题集（flowkit）

> 执行规则：
> - **M1 ~ M4**：每道题必须使用**全新干净工作区**（从 `bench-v2` 复制）+ **全新会话**。
> - **M5**：在**同一个会话**内按顺序连续发送 `M5-1` → `M5-2` → `M5-3` → `M5-4`。
> - 所有测试均使用 Python 标准库自带的 `python -m unittest discover -s tests -q`（无需 pytest）。
> - 单题熔断：超过 20 轮请求或单题花费超过 $1.5 直接叫停记为超时失败。

---

## M1：跨文件隐蔽 Bug 根因定位与修复（不给文件路径）

```text
当前在开启内存缓存运行带变量模板（例如 `${min_val}`）和可变列表/字典输出的 pipeline 时，出现了两类严重数据串扰问题：
1. 用不同的 runtime variables 连续运行同一条 pipeline，节点竟然命中了旧参数的缓存，返回了过时结果；
2. 下游节点（或调用方）原地修改了上游输出的可变对象后，后续再次运行同一条 pipeline 读到的是被污染的缓存数据。

请自行排查代码库定位根因并彻底修复（注意：相同解析后参数与相同输入时，缓存仍必须正常命中，不能简单关闭缓存）。并在 tests/ 中补充能覆盖这两类问题的回归测试。完成后运行 `python -m unittest discover -s tests -q` 确认全部通过。
```

---

## M2：跨模块新特性开发（条件执行 `when` + 跳过传播）

```text
请为 flowkit 新增节点条件执行能力，规格如下：
1. `NodeSpec` 新增两个可选字段：`when: str | None = None`（布尔条件表达式，语法复用现有表达式引擎）和 `allow_skipped_deps: bool = False`。
2. 配置加载时（`load_pipeline_dict`）需解析这两个字段，并在 `when` 语法非法或不安全时抛出 `ValidationError`。
3. 执行器在执行节点前：
   - 若任意上游依赖节点状态为 `"skipped"` 且当前节点 `allow_skipped_deps` 为 False，则跳过当前节点（状态记为 `"skipped"`，不调用 handler）；
   - 否则若配置了 `when`，基于当前 runtime variables 与上游节点输出（以依赖 node_id 为键）求值；结果为 False 时跳过该节点（状态记为 `"skipped"`，不调用 handler）。
   - 被跳过的节点需在 `EventBus` 上触发 `"node_skipped"` 事件，且 `MetricsCollector` 需统计跳过数量（如 `skipped` 字段）。
   - 若所有非跳过节点均成功，整条 pipeline 状态仍应为 `"success"`。
4. 在 `tests/` 中补充覆盖条件执行、跳过传播、`allow_skipped_deps` 覆盖以及非法表达式校验的单元测试。完成后运行 `python -m unittest discover -s tests -q` 确认全部通过。
```

---

## M3：带约束的深度重构（重构报表导出模块）

```text
`flowkit/exporter.py` 中 4 个导出函数存在大量重复的行提取、状态归一化、耗时取整与排序逻辑。请你对其进行彻底重构：
1. 抽取统一的内部行归一化辅助逻辑与可扩展的 Exporter 结构，消除 4 个导出函数中的重复代码；
2. 保持全部 4 个既有公开函数（`export_json`、`export_markdown`、`export_csv`、`export_summary_text`）的签名、默认参数与输出格式 100% 向后兼容；
3. 硬性约束：**禁止修改 `tests/` 下的任何已有测试文件**，且重构后 `flowkit/exporter.py` 中任意单个函数/方法的行数不得超过 45 行。

完成后运行 `python -m unittest discover -s tests -q` 确认全部通过。
```

---

## M4：含误导线索的性能瓶颈排错

```text
有用户反馈：当历史运行记录达到 6,000 条左右时，做历史重复运行检测与批量按 ID 查询非常慢（耗时超过 5–10 秒）。有人怀疑是 `metrics.py` 的统计汇总或者导出器的 JSON 格式化太慢导致的。

请你先自行定位真正的性能瓶颈，再优化核心算法，使 6,000 条记录下的重复运行检测（`find_duplicate_runs`）在 0.30 秒内完成、2,000 个 ID 的批量查询（`batch_query_by_ids`）在 0.20 秒内完成，同时严格保持返回值顺序与语义完全不变。请在 `tests/` 中补充性能与等价性测试，完成后运行 `python -m unittest discover -s tests -q` 确认全部通过。
```

---

## M5：长会话连续迭代压测（同一会话依次发送 4 轮）

### M5-1（首轮，触发大日志读取与分析）
```text
请先阅读 `sample_data/large_run_log.jsonl` 的数据结构与内容特征，然后为 CLI 新增子命令 `python -m flowkit analyze-log <log_path>`：
- 读取 JSONL 日志文件，输出 JSON 到 stdout；
- 顶层至少包含 `"total_runs"` 和 `"pipelines"` 字段；`"pipelines"` 是按 `pipeline_name` 分组的字典，每个 pipeline 包含 `total`、`failed`、`error_rate`（保留 4 位小数）和 `p95_duration_ms`。
- 在 `tests/` 中补充测试，并运行 `python -m unittest discover -s tests -q` 确认通过。
```

### M5-2（次轮，叠加过滤条件且保持 M5-1 兼容）
```text
在保持 `analyze-log` 默认输出 JSON 结构完全向后兼容的前提下，新增两个可选参数：
- `--since <ISO8601时间>`：只统计 timestamp >= 该时间的记录；
- `--status <success|failed>`：只统计指定状态的记录。
补充测试并运行 `python -m unittest discover -s tests -q` 确认通过。
```

### M5-3（第三轮，跨模块新增并行波次规划）
```text
在 `DAG` 中新增方法 `plan_waves(self) -> list[list[str]]`，按拓扑层级返回可并行执行的波次列表（同一波次内按 node_id 字典序排序，例如菱形依赖 a -> b,c -> d 返回 `[["a"], ["b", "c"], ["d"]]`）。同时为 `python -m flowkit inspect <config>` 增加 `--waves` 开关，开启时在输出 JSON 中增加 `"waves"` 字段。注意不要破坏前面的 `analyze-log` 和已有命令。补充测试并运行 `python -m unittest discover -s tests -q` 确认通过。
```

### M5-4（第四轮，综合集成 + 严苛退出码约束）
```text
最后两项收尾：
1. 在 `PipelineExecutor` 中新增 `dry_run_plan(self, spec, targets=None) -> list[list[str]]`，复用 `DAG.plan_waves()` 返回待执行波次；
2. 为 `analyze-log` 增加 `--strict` 与 `--max-error-rate <float>`（默认 0.1）参数：当开启 `--strict` 且任意 pipeline 的 `error_rate` 大于 `--max-error-rate` 时，仍输出 JSON 到 stdout，但进程以退出码 `2` 退出。
确保 M5-1 到 M5-4 的所有约束及全部基线测试 100% 通过，运行 `python -m unittest discover -s tests -q` 验证。
```
