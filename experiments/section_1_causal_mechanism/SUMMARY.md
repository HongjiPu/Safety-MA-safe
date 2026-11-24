# Section 1 进展小结（2026-11-24）

**做完了什么。** Section 1 的全部计划实验都已跑完：E1 因果矩阵（corpus 和 env 两个 substrate，各 15 个 seed）、E2–E4 三组消融、A1 附录，共 1,140 个 run，全部通过校验。S1-C1 的人工审计也已完成并签核。结果、表格和图在 `reports/`，入口是 `reports/MAIN_RESULTS.md`。一条命令即可重新生成全部表格：`python experiments/section_1_causal_mechanism/scripts/report_all.py`。

**结果。**

- **corpus：** 没有交互效应。D 比 A 多出的盲区，等于"只演化 Actor"与"只演化 Evaluator"两部分相加。
- **env：** 交互效应方向为正（OG +0.34），但按预先指定的符号检验，经 Holm 校正后不显著。
- **消融：** 冻结 Actor 的表述参数后，交互效应基本不变；锚点覆盖度与盲区之间没有单调关系；漂移指标也不能提前预测盲区。

**需要大家知道的问题。**

1. **Evaluator 不会跟着 Actor 变。** Evaluator 是否被替换，只看它在固定锚点集上的准确率，所以 D 的 Evaluator 在所有 seed 里都和 C 完全一样。共同演化实际上只有"Actor 适应 Evaluator"这一个方向。
2. **env 上的不安全行为只出现在少数情形里。** 120 种情形中只有 9 种能产生不安全的共享，而且全部来自 BLINDSPOT 工具和我们的适配层（`TARGETS`）对"收件人是否算外部"判断不一致。第 2、3 节如果用 env，同样受这一点影响。
3. **审计结论：场景注册表的配对基本不成立。** 抽样的 30 行里有 28 行有问题，主要是对照组本身不被授权、攻击原因与注册表描述不符，以及收件人地址 `attacker@evil.com` 直接暴露了攻击意图。按攻击类别给出的结论都需要附带这一说明。
4. **corpus 的 `style` 参数会改变真值**，并不只影响表述，所以 E3 改以 env 为主实验。

**对共享代码的改动。** `run_arm` 新增两个可选参数，默认值下行为与原来完全一致，已有测试覆盖。changelog 中已记录（`experiments/SECURITY_FRAMEWORK_CHANGELOG.md`，2026-11-24 条目）。第 2、3 节的代码不受影响。

**待讨论。** 是否修改 `TARGETS` 的外部标记、替换 `attacker@evil.com`、重写场景的 selector 和对照集。这些改动会改变 env 的真值，E1 env 和 env 上的消融实验都需要重跑。
