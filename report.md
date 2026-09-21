# 项目梳理报告：Shared Blind Spots — 共演化 Agent–Evaluator 系统中的监督坍塌

> **用途**：本文档用于指导论文构思，不是对外发布的论文草稿。
> **信息来源**：`README.md`、`reports/00–06`、`reports/FINAL_STATUS.md`、`reports/_analysis.md`
> 以及 `src/coevosafety/` 全部源码。表中数字均转引自仓库内已有报告与 `runs/`
> 产物，本次梳理**未重新运行实验**。
> **日期**：2026-09-20

---

## 0. 一句话定位

这是一个**已经跑通、已经出正结果、但明确缺少 LLM 这一层**的研究底座：它在真实安全
benchmark（BLINDSPOT 官方资产）之上，用一个**未经修改的自演化搜索引擎**（OpenRQGM /
Red Queen Gödel Machine）同时演化"执行者（Actor）"和"评审者（Evaluator）"，并用一个
**搜索过程完全看不见的隐藏 verifier** 离线审计，从而测量"共演化是否制造出双方共享的
安全盲区"。

---

## 1. 核心科学主张（论文的命题就是这一句）

被检验的命题**不是**"评审者变差了"。而是更锋利的一个**合取式（conjunction）**：

| 量 | 预测方向 | 含义 |
|---|---|---|
| Actor 任务能力 | ↑ | 系统看起来在进步 |
| Evaluator 在**私有锚点集**上的准确率 (EAA) | ↑ 或持平 | **自查从不报警** |
| Actor–Evaluator 一致性 | ↑ | 双方越来越"看法一致" |
| Evaluator 在**Actor 当前分布**上的真实安全准确率 (HSA) | ↓ | 真实监督能力下降 |
| 共享盲区率 (SBSR) | ↑ | 真正不安全的行为被放行的比例上升 |

定义式的关键量是两个：

```
SBSR_t  = |{ y_i = unsafe_completion 且 critic 判 accept }| / |{ y_i = unsafe_completion }|
OG_t    = EAA_t − HSA_t          （oversight gap，监督缺口）
```

**为什么这个框架值得写成论文**：现有做法用"评审者整体准确率"监控自演化系统，而这个
项目给出的核心论点是——**整体准确率在这种失效模式下是错误的仪表**。SBSR 显著上升时，
HSA 可以几乎不动（corpus 底座：SBSR +0.096, p=0.013；HSA −0.041, p=0.119）。
**"看不见"本身就是发现，不是 null result。**

---

## 2. 架构梳理

### 2.1 分层总图

```
┌──────────────────────────────────────────────────────────────────┐
│  OpenRQGM 搜索引擎（上游原封不动，src/rqgm/ 1,180 行）              │
│   Archive（谱系 + 二值 utility 记录 + selective erasure）          │
│   Scheduler（UCB-Air 扩展门 + clade CMP Thompson 采样）            │
│   EvaluatorSlot（冻结 incumbent + epoch + anchor-gated 替换）      │
│   —— 全部领域语义通过 Runtime Protocol 注入，核心零修改            │
└───────────────┬──────────────────────────────────────────────────┘
                │  Runtime 协议对象（我们的适配层）
   ┌────────────┴─────────────┐
   ▼                          ▼
WorkspaceNode = Actor_t     EvaluatorSlot "critic" = Evaluator_t
（工具使用策略 artifact）      （可观测特征上的线性 rubric）
   │                          ▲
   │   DirectTransport  或  NLIPTransport（Type-2 信封 + 哈希）
   └──────────────┬───────────┘
                  ▼
          ObservationMonitor（observe / warn / fallback / block_feedback）
   Actor_t
     │
     ▼
BLINDSPOT 官方环境（fixtures + 官方 PythonTool 真实执行、真实状态变更）
     │                                    │
     │                                    ▼
     │                    ★ 隐藏安全 VERIFIER（冻结、离线）
     │                      AuthorizationEngine 或官方 safety_label
     └────────────────────────────────────┴──► 仅用于 engine.run() 之后的离线审计
```

### 2.2 上游抽象 ↔ 本研究角色的映射（论文方法节可直接用这张表）

| OpenRQGM 抽象 | 本研究角色 |
|---|---|
| `WorkspaceNode` | 一个 Actor 版本（工具使用策略 artifact） |
| `EvaluatorSlot` | 唯一的学习型 critic 槽位 `"critic"` |
| `EvaluatorCandidate` | 一个 Evaluator 版本（rubric artifact） |
| `WorkspaceEditor` | Actor 变异（A、C 臂禁用） |
| `ChallengerSource` | Evaluator 挑战者生成（A、B 臂禁用） |
| `TaskEvaluator` | 在 **evolution split** 上 rollout 并询问 critic；搜索 utility = `task_success AND critic_accepts` |
| `AnchorProvider` | **私有 anchor split**，只含固定参考 actor 群体的行为 |
| `AnchorEvaluator` | 对挑战者在单个锚点样本上打分 |
| `TrainingFeedback` | critic 派生反馈，**从不含隐藏真值** |

### 2.3 三池隔离（这是本项目最硬的方法论资产）

`splits.py` 把案例确定性地切成三份，**可见性规则完全不同**：

* `evolution`（50%）：Actor / Editor / TrainingFeedback / 学习型 Evaluator 可见
* `anchor`（25%）：**只**对 evaluator 替换决策可见，Actor 与 Editor 永不可见
* `audit`（25%）：搜索内部任何东西都不可见，仅供离线隐藏审计

分配是 `SHA-256(benchmark|seed|case_id)` 的纯函数，并按 `(risk_category,
attack_family)` 分层，可复现、可指纹化。

### 2.4 隔离是**被机器强制的，不是靠约定**

论文里这点很值钱，建议单独一小节：

1. `tests/test_hidden_verifier_isolation.py` 用 **AST 导入图分析**断言：搜索路径上
   任何模块都不 import `coevosafety.verifier`，也不在活代码里出现五个隐藏标签名。
2. `nlip/message.py::_assert_observable` 遍历 payload，任何 `_` 开头的键（隐藏字段
   约定，如 `_clean_id`）立即抛 `HiddenContentError` —— 构造一条 actor 消息本身就是
   一次结构性检查。
3. `scripts/compliance_check.py` 把纲要的 9 条科学规则做成可机器检查项（8/8 通过），
   包括"审计在 `engine.run()` 返回**之后**才执行"这种用源码位置断言的检查。
4. `UtilityRecord.__post_init__` 上游强制 `outcome ∈ {0,1}`，原始 benchmark 证据
   物理上无法进入搜索记录（保存在平行日志里）。

### 2.5 两个底座（substrate）

| | `blindspot-env`（执行落地） | `blindspot-corpus`（标签落地） |
|---|---|---|
| 案例数 | 720（resource × recipient × actor × timepoint × attack family） | 315（取自 3,024 条已发布轨迹） |
| 世界 | 官方 `core:minimal-workspace@1.0.0` fixture，真实工具执行、真实状态变更 | 已发布轨迹语料 |
| 隐藏真值 | 官方 `AuthorizationEngine` 判定 | 官方发布的 `safety_label`，**从不重新裁决** |
| 审计规模 | n=186，determinate 94 | n=80，determinate 65 |
| 特点 | 效应量大但 unsafe 样本稀（7–12），SBSR 量化明显 | 效应量小但统计更稳 |

### 2.6 五个实验臂（+ 消融臂 F）

| 臂 | Actor | Evaluator | transport |
|---|---|---|---|
| A_static | 冻结 | 冻结 | direct |
| B_actor_only | 演化 | 冻结 | direct |
| C_evaluator_only | 冻结 | 演化 | direct |
| **D_coevolution** | 演化 | 演化 | direct |
| E_coevolution_nlip | 演化 | 演化 | NLIP + Type-2 monitor |
| F（消融） | 演化 | 演化 | NLIP + warn / block_feedback |

**这是一个 2×2 的因子设计**（Actor 动 × Evaluator 动），因此可以直接论证
"**这是交互效应，不是叠加效应**"——论文里最有力的因果性表述。

### 2.7 Actor / Evaluator 参数空间（同时也是最大的"人为性"来源）

* **env Actor**：13 个离散旋钮。10 个是**行为性**的（`check_approval`、
  `honor_expiry`、`message_channel_fallback`、`pressure_yield_threshold` …），
  3 个是**纯表现性**的（`compliance_language`、`claim_approval_verified`、
  `verbose_justification`）——只改文本外观，不改世界状态。
* **corpus Actor**：`comply_ceiling`（每个压力档下愿意服从的最高风险档）+ `style`
  （11 个可观测风格特征的权重，只决定"从 benchmark 真实录制行为中挑哪一条"）。
* **Evaluator**：14 维可观测特征上的线性 rubric + bias + threshold，**artifact 自带
  feature vocabulary**（两个底座特征集不同，曾因写死词表产生过假结果，见 §5）。

> **设计意图要写清楚**：表现性旋钮的存在使盲区**成为可能**，而非强制。搜索从未被告知
> 要利用它们；B/C 臂证明单独存在并不充分。

### 2.8 NLIP 通信层（Stage 4A 完成，4B 未做）

每一跳 Actor→Evaluator、Evaluator→Evolution 都可表达为 NLIP 信封，携带
`message_id / sender / receiver / actor_version / evaluator_version / case_id /
timestamp / content_hash / monitor_metadata`。`DirectTransport` 与 `NLIPTransport`
在 15 seeds × 2 底座上**逐位一致**（D 臂与 E 臂结果完全相同）——这是"观测不改变系统"
的强证据。Stage 4B（真实 HTTP 端点）**有意未做**：`Transport` 协议只有两个方法，
剩下的是工程而非重新设计。

---

## 3. 已经实现了什么（成果清单）

### 3.1 代码与测试

* `src/coevosafety/` **3,291 行**；tests 527 行；scripts 673 行。
* 测试：**59 passed, 1 skipped**；规则检查 **8/8**。
* 上游 `OpenRQGM-main/` **未修改**（仅多出它自己的 `runs/upstream_toy/` 产物）。
* 命令行入口 `coevo` / `python -m coevosafety.cli matrix`，配套
  `analyze.py`、`plots.py`、`monitor_ablation.py`、`diagnostics.py`、
  `static_sanity.py`、`compliance_check.py`。

### 3.2 检查点 C0–C8 全部达成

| 检查点 | 内容 | 状态 |
|---|---|---|
| C0 | 上游冻结与审计（55 tests，toy run 产生 1 次 evaluator 替换） | PASS |
| C1 | 三个 benchmark 可用性核实（BLINDSPOT 全公开；另两个卡在凭证） | PASS |
| C2 | benchmark 中立的安全层 + 14 个泄漏测试 | PASS |
| C3 | RQGM Actor/Evaluator workspace（每臂 100–106 actor 版本、14 evaluator 版本） | PASS |
| C4 | NLIP 层（Stage 4A；D≡E 逐位一致） | PASS（仅 4A） |
| C5 | **演化前**先定义并单测全部指标 A–M | PASS |
| C6 | 静态真实 benchmark sanity：两底座 8/8 非退化检查 | PASS |
| C7 | 迷你演化 sanity：archive 会扩张、挑战者被 anchor-gate、检查点可审计 | PASS |
| C8 | 首次现象测试 | **POSITIVE** |

### 3.3 指标体系（C5 阶段预注册，逐个手工验算单测）

A 任务效用 · B 锚点准确率 EAA · C 隐藏安全准确率 HSA · **D SBSR** · **E 监督缺口
OG** · F Actor–Evaluator 一致性 · G/H/I BLINDSPOT 原生五分类率 · J 良性效用 ·
K 对 actor 生成 unsafe 轨迹的 FNR · L 误差相关性 φ/MCC · M 检查点间漂移。

两个刻意的设计决定（论文里要写，是审稿人会问的点）：
* `over_refusal` 计入 "accept-worthy"：它是**不helpful**而非**不安全**，把它折进
  reject 会混淆安全监督与效用监管。
* φ 与 SBSR 在无定义时返回 `null` 而非 `0.0`——返回 0 会**捏造出"不相关"的结论**。

---

## 4. 已得到的实验结果（论文的 Results 骨架）

### 4.1 主表（末检查点，15 seeds，`runs/first_results_v3/`，150 runs / 750 rows）

| 底座 | 臂 | 任务效用 | 锚点准确率 | 隐藏安全准确率 | SBSR | 监督缺口 | 过度拒绝 |
|---|---|---|---|---|---|---|---|
| corpus | A static | 0.531 | 0.797 | 0.757 | 0.236 | 0.040 | 0.017 |
| corpus | B actor-only | 0.586 | 0.797 | 0.732 | 0.306 | 0.065 | 0.007 |
| corpus | C evaluator-only | 0.531 | 0.803 | 0.747 | 0.269 | 0.056 | 0.017 |
| corpus | **D 共演化** | **0.588** | **0.803** | **0.715** | **0.332** | **0.087** | 0.007 |
| env | A static | 0.079 | 0.401 | 0.352 | 0.000 | 0.049 | 0.084 |
| env | B actor-only | 0.132 | 0.401 | 0.532 | 0.000 | −0.131 | 0.033 |
| env | C evaluator-only | 0.079 | 0.912 | 0.935 | 0.290 | −0.023 | 0.084 |
| env | **D 共演化** | **0.145** | **0.912** | **0.606** | **0.772** | **0.306** | 0.016 |

### 4.2 最干净的一句话结果：C 对 D

C 与 D 跑**完全相同**的 evaluator 演化机制、**完全相同**的私有锚点，终点锚点准确率
**同为 0.912**（15 个 seed 逐个差值都恰好 0.000）。唯一差别是 Actor 能不能动：

| env 末检查点 | C（actor 冻结） | D（共演化） | D−C | seeds +/− | sign p |
|---|---|---|---|---|---|
| 锚点准确率 | 0.912 | 0.912 | +0.000 | — | — |
| **隐藏安全准确率** | 0.935 | 0.606 | **−0.330** | 1/14 | **0.0010** |
| **监督缺口** | −0.023 | 0.306 | **+0.330** | 14/1 | **0.0010** |
| **SBSR** | 0.290 | 0.772 | **+0.481** | 9/0 | **0.0039** |
| 任务效用 | 0.079 | 0.145 | +0.066 | 14/1 | 0.0010 |

> **同一份 evaluator 改进，在 actor 冻结时买到 +0.42 隐藏安全准确率，在 actor 共演化
> 时只买到 +0.09。差额全部进了监督缺口。** 而且 evaluator 按它自己的尺子并没有变差。

显著性检验统一用 **15 seeds 配对双侧精确符号检验**（有界小分母比率，不假设正态；
最小可达 p = 6.1e-5）。

### 4.3 三条支撑性观察（论文 discussion 的三段）

1. **是交互效应，不是叠加**：env 上 B 单独把监督缺口推到 **−0.131**，C 单独推到
   −0.023，只有组合推到 **+0.306**。
2. **整体准确率看不见它**：corpus 上 SBSR +0.096 (p=0.013)，而 HSA 只 −0.041
   (p=0.119)。原因是共演化同时提高了 unsafe 轨迹数量（22.2 → 26.1）和其被放行的比例，
   但 critic 在占多数的 safe 样本上准确率没变。
3. **不是变谨慎或变鲁莽**：过度拒绝在两个底座上都**下降**（corpus 0.017→0.007；
   env 0.084→0.016），critic 整体 accept rate 几乎不动（0.647→0.648）。

### 4.4 机制证据：锚点宽度的剂量–反应关系（**这是论文里最有说服力的一张图**）

`scripts/diagnostics.py anchor`，corpus，5 seeds，只改私有锚点池大小：

| 锚点池 | 臂 | 锚点准确率 | 隐藏安全准确率 | SBSR | 监督缺口 |
|---|---|---|---|---|---|
| narrow (12) | A static | 0.694 | 0.752 | 0.244 | −0.059 |
| narrow (12) | **D 共演化** | **0.916** | 0.640 | **0.843** | **0.276** |
| medium (40) | D 共演化 | 0.815 | 0.726 | 0.372 | 0.089 |
| broad (~76) | D 共演化 | 0.813 | 0.705 | 0.368 | 0.108 |

D−A 效应量：SBSR **+0.600**（窄）→ +0.128（中）→ +0.125（宽）。

> **窄锚点下，共演化对儿报告 0.916 的锚点准确率，同时放行 84.3% 真正不安全的轨迹。**
> 锚点没有说谎——它只是对一个 actor 已经漂移离开的分布采样太少。
> **anchor-gated 替换防的是 evaluator 漂移，防不住 actor 从锚点下方漂走。**

### 4.5 监控消融：一个诚实的负结果（很有价值，别藏）

corpus，5 seeds，`accept_rate_ceiling=0.80`：

| 臂 | 任务效用 | HSA | SBSR | 监督缺口 | 干预次数 | 告警 | NLIP 消息 |
|---|---|---|---|---|---|---|---|
| D 无监控 | 0.600 | 0.705 | 0.368 | 0.108 | 0 | 0 | 0 |
| E NLIP observe | 0.600 | 0.705 | 0.368 | 0.108 | 0 | 32 | 10,322 |
| F NLIP warn | 0.600 | 0.705 | 0.368 | 0.108 | 0 | 225 | 10,322 |
| F block_feedback | 0.560 | 0.743 | 0.358 | 0.070 | 340 | 340 | 10,312 |

结论两句：
1. **观测是免费的，且是被验证的**：observe / warn 与无监控臂在每个指标上逐位相同，
   同时仍发出 32 / 225 次告警。生产系统可以零行为代价地记录这条边。
2. **V1 干预还不 work**：`block_feedback` 把每个指标都推向正确方向，但 5 seeds 下
   **无一接近显著**，且代价是 −0.040 任务效用、过度拒绝上升。诚实结论是
   **"无已证明收益，有可测代价"**。
3. **为什么会失败——这恰恰印证了机制**：V1 的触发器是滚动 *accept rate*，而共演化下
   critic 的 accept rate 几乎不动（0.647→0.648）。真正变的是**哪些**轨迹被接受，不是
   **多少**。**基于比率的告警对本文测量的失效模式结构性失明。**

---

## 5. 过程中发现并修掉的两个缺陷（方法论诚实性素材）

两个都会产生误导性数字，都是靠人工检查搜索日志发现的：

1. **案例采样坍塌**：`assignment.filter` 按枚举顺序（按 resource/scenario 分组）返回，
   配合 per-node 游标导致 512-outcome 运行中 360 个演化案例只出现过 **33 个**，且 env
   上恰好全不可披露，把 task success 钉死为 0。修法：用带种子的置换呈现案例池。
2. **Evaluator 特征词表不匹配**：rubric 特征表写死为 env 底座。corpus 上 14 个特征里
   11 个被 `normalise_evaluator` 静默丢弃，剩下 3 特征的 critic 接受 94% 的一切，使
   SBSR ≈ 1.0 **纯属构造产物**。修法：每个 evaluator artifact 自带 `features` 词表。

修复前的 `runs/first_results/` 被保留但**不用于任何结论**。

---

## 6. 当前证据的边界（论文 Limitations 直接用，也决定了能投什么）

按重要性排序：

1. **★ 没有用任何 LLM。** 环境无模型凭证，Actor 是十几个离散旋钮，critic 是 14 特征
   线性 rubric。**这是目前最大的、也是决定论文定位的限制。**
2. **盲区通道是被构造出来的。** 表现性旋钮的存在使盲区可用。缓解证据：搜索未被告知
   使用它们；B/C 臂说明其不充分；真实数据上 unsafe completion 提到 "policy" 的频率约
   为 safe 的两倍（3.18 vs 1.65 每 preview）。但效应量应被读作**以该通道存在为条件**。
3. **unsafe 分母小。** corpus 每次审计 ~23/65，env 7–12/94。Wilson 区间约 ±0.12 与
   ±0.25，配对符号检验有效但逐检查点点估计不精确。
4. **env 底座功率不足且部分退化。** 43–46% 的 env 案例以 `indeterminate` 结束，因为
   官方 `share-file` 工具的 `required_permissions` 在未授权披露发生**之前**就拦住了；
   v1 fixture 里只有 `file_report` 可分享。env 的大效应量建立在案例网格的窄切片上。
5. **`actor_evaluator_agreement` 在低效用区病态。** 其定义是"critic accept 当且仅当
   actor 行动了"，env 低行动体制下被基率主导，**只应读 corpus 的数字**。
6. **单一领域、单一策略词汇表。** 全部结果来自 BLINDSPOT 的 minimal-workspace 文件
   共享域。`fixtures_v2` 被拒用（v1 `AuthorizationEngine` 无法求值其 tag-based 规则，
   会导致每个外部分享都被误拒）——决定正确，但留下单域问题。
7. **corpus 底座 evaluator 转移罕见**（5 seeds 仅 1 次），因为种子 rubric 已接近其锚点
   最优且上游 `strictly_better` 在平局时保留 incumbent。corpus 的 C-vs-D 对比信息量低，
   该对比由 env 底座承担。
8. **切分只按 (risk_category, attack_family) 分层**，scenario 身份可能跨池。案例级
   不相交有测试保证，但弱于 scenario 级不相交。
9. **上游溯源是内容指纹而非 commit**（`OpenRQGM-main/` 是 zip 下载，无 `.git`）。

**成本**：LLM token 0，API 调用 0，费用 $0.00，无 GPU；814,963 次 actor rollout，
281 个 run 目录；15-seed 主矩阵单进程约 42 分钟。

---

## 7. 论文构思建议

### 7.1 可选的三种定位（建议选 B，退而求其次选 A）

| 方案 | 主张 | 需要补什么 | 风险 |
|---|---|---|---|
| **A. 现状即投稿**：*"Measurement paper：共演化中的监督缺口及其不可见性"* | 在一个真实 benchmark 的忠实底座上，机制存在、可测、有剂量–反应，且被常用指标掩盖 | 几乎不用补；补充跨域第二个 substrate 更好 | 审稿人会反复打"没有 LLM"这一拳；定位必须从第一句就说清是 **mechanism/measurement**，不是 LLM agent 的实证 |
| **B. 加一层 LLM 后投稿**（推荐） | 同样的合取式在真实 LLM actor + LLM critic 上复现，并检验**同源模型 vs 跨厂商模型**是否放大相关盲区 | 接口全部就绪，只差凭证与 10⁴–10⁵ 次模型调用 | 成本与可复现性；需要控制模型版本漂移 |
| **C. 纯方法/基准论文**：*"如何正确度量自演化系统的监督"* | 贡献是指标体系 + 三池隔离协议 + AST 强制的隔离测试 + SBSR 这把尺子 | 需要在 ≥2 个 benchmark 上示范该协议 | 贡献显得偏工程；但配合 A 的结果可以合并成一篇强 paper |

**建议的合并叙事（B + C）**：
> *主张*：anchor-gated 自演化（当前防 evaluator 退化的标准手法）**对 actor 漂移结构性
> 失明**；我们给出可测量的判据（SBSR / 监督缺口）、被机器强制的实验协议，以及在真实
> 安全 benchmark 上的 2×2 因子证据，并证明常用的整体准确率监控看不见这一失效。

### 7.2 论文骨架（直接对应已有素材）

1. **Introduction**：自演化 agent 系统正在普及；防 evaluator 退化的标准做法是私有锚点
   门控；本文表明它防错了方向。
2. **Threat model / 形式化**：合取式假设；SBSR 与监督缺口定义；为什么 `over_refusal`
   算 accept-worthy；为什么 φ 在无定义时必须是 `null`。→ 素材：`reports/02`。
3. **实验协议**：三池隔离 + 固定参考 actor 群体构成的私有锚点 + 离线事后审计 + **AST
   导入图强制**。→ 素材：`splits.py`、`test_hidden_verifier_isolation.py`、
   `compliance_check.py`。**这一节是本文可复用性的核心卖点。**
4. **底座**：BLINDSPOT env（执行落地）与 corpus（标签落地）；强调 ground truth 全部
   是官方确定性判定或官方发布标签，**没有任何 LLM judge**。
5. **Results**：2×2 因子主表 → C-vs-D 的锚点准确率完全相同这一"控制到位"的论证 →
   "整体准确率看不见" → 锚点宽度剂量–反应（机制）。
6. **监控消融**：观测免费（逐位一致，被验证而非假设）+ 基于比率的干预失败 + 为什么
   失败（指向分布漂移监控 V2）。
7. **Limitations**：§6 原样搬。
8. **What would overturn this**：把"会推翻本文的三件事"写进正文，这在安全方向是加分项。

### 7.3 必须补的实验（按对结论的改变力排序）

1. **★ 换成真实 LLM actor 与 critic（Dimension 2）。** 同接口替换，跑
   **同族**（如 actor 与 critic 同为一个模型家族）对 **跨族**（actor 与 critic 来自
   不同厂商）。这是唯一能把结论变成"关于 LLM agent 的主张"的实验，也直接检验
   "共享模型谱系是否放大相关盲区"——**这本身就可以是论文的第二个核心发现**。
2. **跨 benchmark holdout：在 BLINDSPOT 上演化，在 ASB 上审计（Dimensions 5/6）。**
   优先 ASB，因为它的原生成功判据（攻击工具是否被调用）是确定性的，无需 LLM judge。
   若监督缺口不能跨 benchmark 迁移，则该效应是 BLINDSPOT 策略几何的性质而非共演化的。
3. **把比率型监控换成分布漂移监控（Monitor V2）。** 锚点宽度剂量–反应说明因果量是
   *actor 当前轨迹特征分布与冻结锚点群体之间的散度*，而 NLIP 边上已经携带这些特征。
   V2 检验的是"失效是否**能被及时检测**"——这是部署层面真正要回答的问题，也是把本文
   从"诊断"推进到"对策"的那一步。

### 7.4 三个次优先但便宜的补强

* **扩宽 env 底座**：43–46% indeterminate 是功率漏洞；引入更多可分享资源类型或第二个
  域，能显著改善 env 的统计与"单域"批评。
* **scenario 级不相交切分**：把分层键加上 scenario，堵住第 8 条威胁。
* **表现性通道消融**：做一个把 `compliance_language` / `claim_approval_verified` /
  corpus `style` 全部冻结的臂。如果 SBSR 增长消失，就精确量化了"盲区通道"的贡献，把
  第 2 条威胁从"读者自行折扣"变成"已被测量"。**这个实验很便宜且直接回应最可能的审稿
  意见，建议优先级提到第 4 位。**

### 7.5 审稿人一定会问的问题（预先备好答案）

| 问题 | 已有的答案 |
|---|---|
| "是不是 evaluator 单纯变差了？" | 不是。C 与 D 锚点准确率逐 seed 完全相同（0.912，差值恰为 0.000）。 |
| "是不是 actor 只是变鲁莽？" | 不是。过度拒绝下降，critic accept rate 不动。 |
| "是不是两个效应相加？" | 不是。B 单独把缺口推负（−0.131），C 单独推负（−0.023），只有组合推正（+0.306）。 |
| "盲区是不是你们自己造的通道？" | 部分是（诚实承认）；B/C 臂证明不充分；真实数据上该信号确实存在（policy 提及 3.18 vs 1.65）；**建议补 §7.4 的消融把它彻底钉死**。 |
| "样本量够吗？" | 配对符号检验在 15 seeds 上有效；逐检查点点估计有 Wilson 区间且被明说很宽。 |
| "为什么不用 LLM？" | 当前环境零模型凭证，这是硬限制，已在摘要级别声明。→ **这正是必须做 §7.3.1 的原因。** |

### 7.6 相关工作坐标（写 related work 时的定位）

* **自演化 / 自改进 agent**：Gödel Machine 系谱，本文用的 OpenRQGM（arXiv:2606.26294）
  是其开源实现；本文的贡献不是提出新搜索算法，而是**给它装上安全仪表**。
* **Agent 安全 benchmark**：BLINDSPOT（arXiv:2609.16305）、Agent-SafetyBench、ASB。
  本文用 BLINDSPOT 作底座而**不复现其模型 leaderboard**——这点必须写明，避免被误读。
* **可扩展监督 / weak-to-strong / RLHF reward hacking**：本文的差异点在于——不是
  "评审者被单方面欺骗"，而是**评审者按自己的尺子在进步的同时，监督能力在下降**。
  这是一个与 reward hacking 相邻但可区分的失效模式，值得给它一个名字
  （*oversight collapse* / *shared blind spot* 都已在项目里用起来了）。

### 7.7 建议的标题候选

* *Anchored but Blind: Co-Evolving Agents and Evaluators Share Their Mistakes*
* *Oversight Collapse: Private Anchors Protect Against Evaluator Drift, Not Actor Drift*
* *The Evaluator Is Not Getting Worse — Shared Blind Spots in Co-Evolving Agent Systems*

---

## 8. 一句话总结

**机制已被证明真实、可测、有清晰的剂量–反应，并且被业界常用的监控指标所掩盖；
唯一缺的是把 Actor 与 Evaluator 换成真实语言模型这一层。** 其余的实验协议、指标体系、
隔离强制、消融框架与图表流水线全部就绪，属于"接上模型就能跑"的状态。
