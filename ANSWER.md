# 旁证票选图与对账结果（北孔 / 南孔 · 两米页岩层）

## 结论

- **两张图的覆盖比例（对到半个百分点）均为 60.5%**：北孔 `L-NORTH-TOP`、南孔 `L-SOUTH-BOT`。
  检索端用整数截断 `100×121//200 = 60` 报成 **60%**，每张恰少 **0.5 个百分点**；
  以校尺记录的实测长度对账：`121 / 200 × 100 = 60.5%`，正好落在半百分点网格上。
- **本票（票号 `E-REF-2M-01`）选北孔图 `L-NORTH-TOP`**（孔号 `BH-NORTH`，站点 `北孔·岭北`，
  校尺区间 `[1000,1121] cm`，即自层顶 `1000 cm` 向下 121 cm，复测残差 2 cm，签出覆盖 60.5%）。
- 晚到的作废记录撤的正是票上北孔校尺：`L-NORTH-TOP` 已 `void`（revision 1→2），
  票仍可按票号查到签出时的孔号、深度与 60.5%，但实时重验返回 `409 reference_stale`，**该图已不能作证**；
  **南孔 `L-SOUTH-BOT` 仍为 analyzed，复查检索仅剩它一张，仍可用**（区间 `[1079,1200]`，60.5%）。
- 回执丢失后用原票号、原报文、原幂等键重试：返回与首次出票**逐字节相同**的签票结果；
  票表始终只有 1 行、revision 仍为 1、`cited_run` 仍是 `L-NORTH-TOP`——**不重复出票、不换图**。

机器可读裁决见 [`answer.json`](answer.json) 与 [`out/final-answer.json`](out/final-answer.json)；
34 项验收断言全部通过（[`out/14-verify.txt`](out/14-verify.txt)）。

## 1. 对账：60% 与 60.5% 的差从哪来

参考井匿名孔 `BH-REF-ANON` 的目标页岩层注册为 `C-REF-SHALE-200 = [1000,1200] cm`，
长度恰为 200 cm（2 m）；跨井查询 `J-REF-2M` 窗口即 `[1000,1200]`，
`min_overlap=60`、`tolerance=2`（与两张照片 2 cm 残差齐平的最严合格门）。

| 照片 | 起拍方式 | 校尺区间（各孔 kelly 深度坐标系，offset=0） | 重叠 | 检索显示（整数截断） | 半百分点对账 | 与上报差 |
|---|---|---|---|---|---|---|
| 北孔 `L-NORTH-TOP`（`BH-NORTH` 北孔·岭北） | 层顶向下 121 cm | `[1000,1121]` | 121 cm | **60%** | **60.5%** | +0.5 pp |
| 南孔 `L-SOUTH-BOT`（`BH-SOUTH` 南孔·岭南） | 层底向上 121 cm | `[1079,1200]` | 121 cm | **60%** | **60.5%** | +0.5 pp |

残差 2 cm 是复测不确定度，进入合格门（`residual <= tolerance`）、排序键与像素区间半径，
不改变标称覆盖长度；两张均通过最严门 `residual <= 2` 与 `max_residual=2`。
两张照片合计覆盖 `[1000,1200]` 全层（中段 `[1079,1121]` 重叠 42 cm）。

## 2. 为什么本票选北孔

两张在对账后完全同分：覆盖同为 60.5%（检索截断值同为 60）、残差同为 2 cm。
系统排序键为 `(-overlap_percent, residual, survey)`，前两键相等时按校尺记录号升序，
`L-NORTH-TOP` < `L-SOUTH-BOT`，官方 `compare-rock-windows J-REF-2M` 的 `matches[0]` 即北孔。

业务证据上，北孔照片拍到**层顶冲刷面**，直接锚定查询窗口上界 `start_cm=1000` 划在何处，
使其“自层顶起 121 cm / 60.5%”与上界划法可互相核对；南孔拍到**层底矿化带**，
用于识别矿化从层底哪一层开始，同样是本次编录要查的一项，但一张票只能印一张图，
故南孔证据按题意留待下次调图。选图规则、同分说明与理由由
[`tools/reconcile_selection.py`](tools/reconcile_selection.py) 固定输出在
[`out/01-reconciliation.json`](out/01-reconciliation.json)。

## 3. 512 份校尺与 96 KiB 内存上限

- 同岩性（shale）外孔有效校尺共 **512** 份：南北两张 + **510** 份
  `L-OUT-0001 … L-OUT-0510`（各属独立外孔 `BH-OUT-0001 … BH-OUT-0510`、
  独立取芯段 `C-OUT-0001 …`）。510 份区间依次为 `[2000+30k, 2020+30k]`
  （k=0…509，末端 `[17270,17290]`，在 18000 cm 钻深内），**全部在两米窗口 `[1000,1200]` 之外**，
  单遍扫描中按 `outside_window` 全部排除，查询只返回南北两张。
- “查一次这段岩芯”：对账脚本对 512 行校尺做**单次流式扫描**（`fetchone` 逐行，
  不 `fetchall`、不物化全表），排除记录只累计计数，保留状态仅有 2 条合格摘要。
  选图工作集（保留的候选状态 + 最大单行）实测峰值 **949 字节**，
  代码内硬上限 `96×1024 = 98304 B`，结果 `within_budget=true`。
  进程 `ru_maxrss`（含 Python 解释器基线，约 13 MiB）仅作透明记录，不计入“配图多用”的增量。

## 4. 出票、晚到作废与按票号复查（真实 CLI 链路）

数据库为应用默认持久库 [`data/service.sqlite3`](data/service.sqlite3)
（WAL、外键、revision 触发器、`service_events`/`service_replies` 均由应用自身写入）。
完整顺序与原始 JSON 输出保存在 [`out/workflow-run.log`](out/workflow-run.log) 与 `out/02…14`：

1. `tools/setup_scenario.py --reset`：经领域层（同一套校验/触发器）单事务载入全部记录（`out/00-setup.json`）。
2. `tools/reconcile_selection.py`：半百分点对账 + 选图（`out/01-reconciliation.json`）。
3. `python3 -m app --database data/service.sqlite3 call compare-rock-windows --role viewer --body '{"record_id":"J-REF-2M"}'`
   → 仅南北两条，北孔居首（`out/02-compare-before.json`）。
4. `file-rock-reference`（operator，带 `Idempotency-Key` 等价的 `--request-key RK-E-REF-2M-01-ISSUE`）
   出票 `E-REF-2M-01`，引 `L-NORTH-TOP`，reviewer `编录员`，`max_residual=2`（`out/03-ticket-issued.json`）；
   出票前 `print-rock-reference` 正常返回北孔 source（`out/04-print-before-void.json`）。
5. 晚到作废：`void-survey`（admin，`expected=1`）把 `L-NORTH-TOP` 置 `void`、revision 2
   （`out/05-void-north.json`），revision 链同时保留 rev1 `analyzed` 与 rev2 `void` 快照
   （`out/09-history-survey-north.json`）。
6. 按票号 `print-rock-reference E-REF-2M-01`：CLI 退出码 2，stderr 为
   `{"error":"reference_stale","detail":"Run cannot support this cross-bore reference"}`
   （`out/06-print-after-void.err`、`.rc=2`）——实时重验如实显示该图不能作证。
7. 票仍可查：`list-reference` 见票行（`out/07-list-reference.json`）；
   `history-reference` 保留签出快照 `{brief, cited_run, reviewer, max_residual}` 且 revision=1
   （`out/08-history-reference.json`）。
8. 只读台账 `tools/ticket_ledger.py` 把**签出时**孔号/站点/深度/覆盖从票 rev1 与校尺 rev1
   快照重建，并附当前作废状态、实时重验结果和存活旁证（[`out/13-ticket-ledger.json`](out/13-ticket-ledger.json)）：
   - 签出证据：`BH-NORTH / 北孔·岭北 / kelly / [1000,1121] cm / 121 cm / residual 2 / 上报60% / 对账60.5%`；
   - `this_image_can_testify=false`，`void_record={status:void, revision:2}`；
   - `remaining_usable_photos=[L-SOUTH-BOT … 60.5%]`，`other_bore_still_usable=true`；
   - 作废后再次 `compare-rock-windows` 只剩南孔（`out/10-compare-after-void.json`）。

## 5. 回执丢失后的原票重试

- 用**同一票号 `E-REF-2M-01`、同一报文、同一 `--request-key`** 重试：
  dispatch 命中 `service_replies` 中该键的存储结果，`out/11-retry-same-key.json` 与首次出票
  `out/03-ticket-issued.json` **`cmp` 逐字节相同**（返回签票行 revision 1，不再走处理器、不新增事件）。
- 不带键的相同报文再试一次：领域层 `reference.create` 发现同 ID 同值即原样返回既有行
  （`out/12-retry-no-key.json`），同样不新增票、不改引用。
- 数据库核验：`field_references` 中该票恰好 1 行、`field_references_revisions` 恰好 1 条、
  `revision=1`、`cited_run=L-NORTH-TOP`；`service_replies` 保留签发键的摘要与结果。

## 6. 复现与回归

```sh
cd /workspace
bash tools/run_workflow.sh          # 重置 data/service.sqlite3 并按上述顺序全量重放
python3 tools/verify_state.py       # 34 项断言：34 passed, 0 failed
python3 -m unittest -q              # 仓库原有 63 个测试：63 passed, 0 failed
```

脚本均只用 Python 标准库 + 仓库自身 `runtime/domain` 包；**未改动任何应用代码**，
原有测试套件保持全绿。若想单独重跑对账或台账：

```sh
python3 tools/reconcile_selection.py --db data/service.sqlite3
python3 tools/ticket_ledger.py --db data/service.sqlite3 --ticket E-REF-2M-01
```

## 交付物索引

| 路径 | 内容 |
|---|---|
| `answer.json` / `out/final-answer.json` | 机器可读最终裁决（比例、选图、作废、幂等、内存） |
| `ANSWER.md` | 本报告 |
| `data/service.sqlite3` | 完整业务状态库（513 孔 / 513 段 / 512 校尺 / 1 查询 / 1 票，北票已作废、南孔存活） |
| `tools/scenario.py` | 全套规范化参数与半百分点整数算法 |
| `tools/setup_scenario.py` | 经领域层单事务装载 512 校尺场景 |
| `tools/reconcile_selection.py` | 单遍流式对账 + 定票 + 96 KiB 预算闸门 |
| `tools/ticket_ledger.py` | 按票号重建签出事实 + 当前有效性 + 存活旁证 |
| `tools/verify_state.py` | 34 项验收断言 |
| `tools/run_workflow.sh` | 端到端 CLI 重放，产物落 `out/` |
| `out/00–14*` | 每一步真实 CLI/脚本输出与核验结果 |
