# MathBranch

### 面向数学探索的证据驱动智能体 · Galois 反问题案例

MathBranch 将模型规划、精确代数计算、反例检验与研究记录组织为可回放的探索过程。项目以 **Q 上的 Galois 群实现**为案例，从具体实例推进到四次群判别、一般参数分类和无限扩张构造。

**[项目报告 PDF](output/pdf/MathBranch_Final_Report.pdf)** · **[数学证明](docs/advanced-results.md)** · **[研究记录](runs/galois-advanced)** · **[安装与运行](docs/usage.md)**

## 研究目标与完成范围

一般 Galois 反问题询问：每个有限群能否成为 Q 上某个有限 Galois 扩张的 Galois 群？本项目完成若干明确子问题的经典构造、算法实现与实验核查，不主张解决一般问题或发现新的数学定理。

| 研究层次 | 结果 | 证据 |
|---|---|---|
| 基础构造 | S3 实例与多二次群族 (C2)^r | [基础记录](runs/galois-initial) |
| 四次群实现 | C4、V4、D4、A4、S4 五类传递群的见证 | [四次群记录](runs/galois-final) |
| 独立判别 | 不调用 galois_group 区分 C4/D4 | [判别器](src/mathbranch/quartic.py) |
| 参数分类 | 非平方 n≥2 时 f_n=x^4−2nx^2+n 的不可约性与群分类 | [证明](docs/advanced-results.md) |
| 无限扩张 | 无限 C4 多项式族及分裂域两两不同的递归子族 | [模型第11轮](runs/galois-advanced/proposals/011/answer.json) |

## 核心数学结果

对非平方整数 $n\ge2$，$f_n(x)=x^4-2nx^2+n$ 在 Q 上不可约，而且

$$
\operatorname{Gal}(f_n/\mathbb Q)\cong
\begin{cases}
C_4,&n-1\text{ 为平方数},\\
D_4,&n-1\text{ 非平方数}.
\end{cases}
$$

取 $n=m^2+1$、$m\ge1$，得到无限多个不可约 C4 多项式。进一步令 $n_1=2$、$n_{k+1}=(\prod_{i=1}^k n_i)^2+1$，则各 $n_i$ 两两互素且非平方；对应 C4 扩张的唯一二次子域 $\mathbb Q(\sqrt{n_i})$ 两两不同，从而分裂域两两不同。

一般论证使用经典域论，已作人工数学核查，尚未由形式证明器认证。n=4 的可约反例及 n=9 的 V4 实例显示，非平方条件不能直接删除。完整前提与推导见 [数学结果](docs/advanced-results.md)。

## Agent 的探索与反馈

```mermaid
flowchart LR
    Q[数学问题与预算] --> P[模型选择分支与行动]
    P --> V[结构与前提校验]
    V --> T[精确数学工具]
    T --> E[实际结果与证据标记]
    E --> P
    E --> J[封存日志与哈希清单]
    J --> R[工作台与报告]
```

- **搜索调整**：A4 小范围搜索检查49个候选无见证；扩大范围后第90个候选得到 x^4−8x+12。
- **反例修正**：检验并否定“非平方判别式就必为S4”“所有n≥2都使f_n不可约”等输入候选。
- **判别补全**：从预解式给出的 C4/D4 二选一，推进到判别式二次域上的精确分解与乘积重构。
- **一般论证**：最新运行第11轮提出不同分裂域的递归子族，原始论证保留为证明草稿。

模型依据真实反馈选择后续行动；工具、预算与日志由实现层提供。输入见证、确定性宿主审计与人工核查分别标注。详见 [来源与贡献](docs/provenance.md)。

## 验证结果

| 核验项目 | 实际结果 | 数据 |
|---|---|---|
| 小系数盒 | 343个候选：122个可约、221个不可约 | [完整数据](output/independent-audit.json) |
| 分类路线比较 | 221个不可约实例无差异：S4 182、D4 36、V4 3 | [审计脚本](scripts/audit_independent.py) |
| 盒外代表 | 另核验五类代表及一个非双二次C4实例 | [证书](output/independent-audit.json) |
| 参数实例 | n=2..50中的43个非平方参数均符合分类 | [参数核验](output/independent-audit.json) |
| 递归子族 | 前6个参数的非平方性及两两互素性通过 | [递归核验](output/independent-audit.json) |
| 测试基线 | 37项本地测试通过 | [测试](tests) |

该系数盒未出现 C4/A4，因此五类覆盖不能由盒内统计单独推出。两条分类路线共用 SymPy 底层算术，不是独立 CAS；有限实验不替代一般证明。未对巨大递归系数逐个求 Galois 群。

## 研究记录与复现

| 记录 | 模型调用 / 工具执行 | 状态 |
|---|---:|---|
| [galois-initial](runs/galois-initial) | 8 / 7 | 基础构造总结 |
| [galois-final](runs/galois-final) | 12 / 11 | 完成计算；最终分支字段被拒绝，原错误保留 |
| [galois-final-synthesis](runs/galois-final-synthesis) | 1 / 0 | 根据封存证据独立综合 |
| [galois-advanced](runs/galois-advanced) | 11 / 10 | 独立判别与参数族总结 |

发布记录使用 Codex CLI。DeepSeek 是可配置的新研究后端，适配器通过本地模拟服务测试。额外的 [求和](runs/general-sums) 与 [矩阵](runs/general-linear) 记录展示跨主题入口；不据此声称可解决任意数学问题。

```powershell
.\.venv\Scripts\python.exe -m mathbranch serve --backend api
.\.venv\Scripts\python.exe -m mathbranch verify runs/galois-advanced
.\.venv\Scripts\python.exe scripts/audit_independent.py
```

访问 http://127.0.0.1:8848 。环境与API配置见 [运行文档](docs/usage.md)。新研究与保存记录回放明确区分。

## 材料索引

- [项目报告](output/pdf/MathBranch_Final_Report.pdf)：研究目标、方法、成果、验证及边界。
- [逐轮证据报告](output/pdf/Galois_Advanced_Progress.pdf)：完整公开动作和工具返回。
- [数学证明](docs/advanced-results.md) · [四次群实现](docs/final-progress.md) · [系统设计](docs/architecture.md)
- [实验与界面](docs/classroom.md) · [来源与贡献](docs/provenance.md)

## 参考资料

- [Keith Conrad, Galois Groups of Cubics and Quartics](https://kconrad.math.uconn.edu/blurbs/galoistheory/cubicquartic.pdf)：四次群分类与判别式二次域准则。
- [J. S. Milne, Fields and Galois Theory](https://www.jmilne.org/math/CourseNotes/FT.pdf)：分裂域、分圆扩张与Galois理论。
- [SymPy Number Fields](https://docs.sympy.org/latest/modules/polys/numberfields.html)：计算代数例程和适用范围。
