为课程《概率》设计大纲。

## 教师约束
- 授课对象：大一
- 课节数：1（必须恰好输出 S01—S01）
- 每课时长：45 分钟
- 本课程计划选择约 30 个知识点；这是规划目标而非硬凑数量，可在合理范围内浮动。
- 课程目标：完成本课程核心知识的理解、应用与迁移

## 设计要求
1. 只从下方知识点 ID 中选择，不发明新 ID；按先修关系和难度排序。
2. 每节课应有明确主题、可完成目标和适量的知识点；零基础对象先铺概念与示例，进阶对象可减少铺垫。
3. 被选知识点必须同时选入其尚未被假定为已有基础的先修知识点；第一节不堆叠挑战级内容。
4. 未选入本课程的知识点不删除，全部列入 unassigned_knowledge_points，供其他课程或拓展使用。
5. 每个知识点只能在全课程出现一次；每个已登记知识点必须出现在 sessions 或 unassigned 中，不能凭空遗漏。
6. 提取阶段没有课节/必修属性；你在本草案中提出选择，最终由教师审核决定。

## 输出格式
version: 0.1.0
course:
  id: MATH
  title: 概率
  version: 0.1.0
  audience: 大一
  objectives: [课程目标...]
sessions:
  - id: S01
    title: ...
    duration_minutes: 45
    objectives: [本课可衡量目标...]
    knowledge_points: [KP-...]
unassigned_knowledge_points: [KP-...]

## 完整知识点库

- id: KP-MATH-001
  title: 确定性现象的识别
  difficulty: 入门
  prerequisites: []
  objectives:
  - 根据给定条件，判断现象是否具有必然发生的结果。
  assessment: 说明向上抛出的石子必然下落为何属于教材所述的确定性现象。
- id: KP-MATH-002
  title: 随机现象的单次不确定性与统计规律性
  difficulty: 入门
  prerequisites:
  - KP-MATH-001
  objectives:
  - 指出随机现象在单次试验和多次试验中的不同特点。
  - 区分确定性现象与随机现象。
  assessment: 以抛硬币为例，说明单次结果不确定与多次试验具有统计规律性并不矛盾。
- id: KP-MATH-003
  title: 随机试验的三个判定条件
  difficulty: 入门
  prerequisites:
  - KP-MATH-002
  objectives:
  - 列出随机试验的可重复性、可能结果可明确性和单次结果不确定性。
  - 依据三个条件判断给定试验是否为随机试验。
  assessment: 对投骰子观察点数的试验，逐项说明其符合随机试验定义的理由。
- id: KP-MATH-004
  title: 样本空间的定义
  difficulty: 入门
  prerequisites:
  - KP-MATH-003
  objectives:
  - 将随机试验所有可能结果组成的集合表示为样本空间S。
  - 检查候选样本空间是否遗漏或包含不可能的结果。
  assessment: 写出抛一枚硬币观察正反面的样本空间，并解释为何必须同时包含H和T。
- id: KP-MATH-005
  title: 样本点的含义
  difficulty: 入门
  prerequisites:
  - KP-MATH-004
  objectives:
  - 在给定样本空间中指出样本点。
  - 区分样本点与样本空间。
  assessment: 在投骰子的样本空间中指出一个样本点，并说明它与S的关系。
- id: KP-MATH-006
  title: 用列举法构造有限样本空间
  difficulty: 入门
  prerequisites:
  - KP-MATH-004
  - KP-MATH-005
  objectives:
  - 完整列举一次投骰子的所有可能点数。
  - 用集合形式表示有限样本空间。
  assessment: 写出投一颗骰子观察点数的样本空间，检查是否有遗漏或重复。
- id: KP-MATH-007
  title: 连续抛硬币的有序结果样本空间
  difficulty: 入门
  prerequisites:
  - KP-MATH-006
  objectives:
  - 列出抛硬币三次观察正反面次序的八个可能结果。
  - 判断正面次数相同但次序不同的记录是否为同一样本点。
  assessment: 写出三次抛硬币的有序结果样本空间，并比较HHT与HTH。
- id: KP-MATH-008
  title: 观察指标对样本空间的影响
  difficulty: 入门
  prerequisites:
  - KP-MATH-007
  objectives:
  - 分别构造三次抛硬币观察次序和观察正面次数的样本空间。
  - 根据观察指标解释两种样本空间为何不同。
  assessment: 同样抛硬币三次，为什么观察正面次数时样本空间为{0,1,2,3}，而不是八个正反面序列？
- id: KP-MATH-009
  title: 次数观测的整数型样本空间
  difficulty: 入门
  prerequisites:
  - KP-MATH-004
  objectives:
  - 按教材给出的上界N，将电话次数的样本空间写为{0,1,2,…,N}。
  - 解释零与非负整数在次数观测中的含义。
  assessment: 按教材模型写出每天9:00至10:00接到电话次数的样本空间，说明为什么包含0但不包含1.5。
- id: KP-MATH-010
  title: 寿命观测的连续样本空间
  difficulty: 入门
  prerequisites:
  - KP-MATH-004
  objectives:
  - 用集合描述法写出教材中灯泡寿命的样本空间{t | t>0}。
  - 区分连续寿命结果与整数次数结果。
  assessment: 依照教材的寿命模型，判断0、2.5和100是否属于样本空间并说明理由。
- id: KP-MATH-011
  title: 成对观测及约束样本空间
  difficulty: 进阶
  prerequisites:
  - KP-MATH-004
  - KP-MATH-005
  objectives:
  - 用有序数对表示一天的最低温度x和最高温度y。
  - 根据T₁≤x≤y≤T₂判断数对是否属于样本空间。
  assessment: 写出温度观测的样本空间，并解释为何满足x>y的数对不能成为该模型的样本点。
- id: KP-MATH-012
  title: 随机事件作为样本空间的子集
  difficulty: 入门
  prerequisites:
  - KP-MATH-004
  - KP-MATH-005
  objectives:
  - 用样本空间的子集表示随机事件A。
  - 区分事件与单个试验结果。
  assessment: 解释三次抛硬币中“第一次为正面”为何是一个包含多个样本点的事件。
- id: KP-MATH-013
  title: 将离散事件的文字条件转为样本点集合
  difficulty: 入门
  prerequisites:
  - KP-MATH-007
  - KP-MATH-012
  objectives:
  - 列出三次抛硬币中“第一次为正面”的全部样本点。
  - 列出“三次出现同一面”的全部样本点。
  assessment: 分别将“第一次为H”和“三次出现同一面”表示为集合。
- id: KP-MATH-014
  title: 基本事件与单点集
  difficulty: 入门
  prerequisites:
  - KP-MATH-005
  - KP-MATH-012
  objectives:
  - 判断给定事件是否只含一个样本点。
  - 区分样本点HHH与基本事件{HHH}。
  assessment: 判断{HHH}和{HHH,TTT}是否为基本事件，并说明依据。
- id: KP-MATH-015
  title: 连续事件的条件描述与边界检查
  difficulty: 进阶
  prerequisites:
  - KP-MATH-010
  - KP-MATH-012
  objectives:
  - 将“寿命小于500小时”写成样本空间内满足t<500的结果集合。
  - 检查事件的边界条件是否与样本空间一致。
  assessment: 已知S={t | t>0}，表示寿命小于500小时的事件，并指出教材事件写式中的0≤t与S在t=0处的不一致。
- id: KP-MATH-016
  title: 成对观测事件的联合约束表达
  difficulty: 进阶
  prerequisites:
  - KP-MATH-011
  - KP-MATH-012
  objectives:
  - 将“昼夜温差低于10度”表示为y−x<10。
  - 在事件表示中同时保留温度样本空间的约束。
  assessment: 用集合描述法表示昼夜温差低于10度的事件，要求保留T₁≤x≤y≤T₂。
- id: KP-MATH-017
  title: 事件发生的样本点判据
  difficulty: 入门
  prerequisites:
  - KP-MATH-012
  objectives:
  - 根据实际出现的样本点是否属于A判断事件A是否发生。
  assessment: 三次抛硬币结果为HTT时，判断“第一次为H”和“三次出现同一面”是否发生。
- id: KP-MATH-018
  title: 必然事件
  difficulty: 入门
  prerequisites:
  - KP-MATH-017
  objectives:
  - 将必然事件识别为整个样本空间S。
  - 用样本点归属说明必然事件每次试验都会发生。
  assessment: 在投骰子的试验中写出一个必然事件，并说明其为什么等于S。
- id: KP-MATH-019
  title: 不可能事件
  difficulty: 入门
  prerequisites:
  - KP-MATH-017
  objectives:
  - 将不可能事件表示为空集∅。
  - 判断给定事件在当前样本空间中是否包含任何样本点。
  assessment: 在点数为1至6的骰子试验中，将“出现7点”表示为事件并说明其性质。
- id: KP-MATH-020
  title: 用Venn图表示样本空间与事件
  difficulty: 入门
  prerequisites:
  - KP-MATH-012
  objectives:
  - 在表示S的区域中画出表示事件A的子区域。
  - 将图中的区域对应到事件及其样本点范围。
  assessment: 画出样本空间S及其事件A的Venn图，并标注二者的集合关系。
- id: KP-MATH-021
  title: 事件包含关系与发生蕴含
  difficulty: 入门
  prerequisites:
  - KP-MATH-012
  - KP-MATH-017
  objectives:
  - 根据样本点归属判断A是否包含于B。
  - 将A包含于B解释为A发生必导致B发生。
  assessment: 三次抛硬币中，判断“三次均为H”与“第一次为H”的包含方向，并用发生关系解释。
- id: KP-MATH-022
  title: 两事件的和事件
  difficulty: 入门
  prerequisites:
  - KP-MATH-012
  - KP-MATH-017
  objectives:
  - 用A∪B或A+B表示两个事件的和。
  - 将和事件解释为A、B至少有一个发生。
  - 根据集合或Venn图确定和事件的范围。
  assessment: 给定A和B的样本点集合，求A∪B，并判断A、B同时发生时和事件是否发生。
- id: KP-MATH-023
  title: 有限多个事件的和
  difficulty: 入门
  prerequisites:
  - KP-MATH-022
  objectives:
  - 读写有限多个事件的并集记号。
  - 将多个事件的和解释为其中至少一个发生。
  assessment: 用并集记号表示A₁至Aₙ中至少一个发生，并说明其样本点归属条件。
- id: KP-MATH-024
  title: 两事件的差事件
  difficulty: 入门
  prerequisites:
  - KP-MATH-012
  - KP-MATH-017
  objectives:
  - 求出属于A但不属于B的样本点集合A−B。
  - 将差事件解释为A发生而B不发生。
  assessment: 给定有交集的事件A、B，分别求A−B与B−A，说明二者是否相同。
- id: KP-MATH-025
  title: 两事件的积事件
  difficulty: 入门
  prerequisites:
  - KP-MATH-012
  - KP-MATH-017
  objectives:
  - 用A∩B或AB表示两个事件的积。
  - 将积事件解释为A与B同时发生。
  - 根据集合或Venn图找出公共样本点。
  assessment: 给定A、B的样本点集合，求AB并用自然语言解释所得事件。
- id: KP-MATH-026
  title: 有限多个事件的积
  difficulty: 入门
  prerequisites:
  - KP-MATH-025
  objectives:
  - 读写有限多个事件的交集记号。
  - 将多个事件的积解释为所有事件同时发生。
  assessment: 用交集记号表示A₁至Aₙ全部发生，并说明一个样本点进入该交集的条件。
- id: KP-MATH-027
  title: 两事件互斥的判定
  difficulty: 入门
  prerequisites:
  - KP-MATH-019
  - KP-MATH-025
  objectives:
  - 用A∩B=∅判定两个事件互斥或互不相容。
  - 将互斥解释为两个事件不可能同时发生。
  assessment: 在一次投骰子的试验中，分别检验“出现1点”与“出现2点”、“出现偶数点”与“出现大于3的点数”是否互斥。
- id: KP-MATH-028
  title: 多个事件两两互不相容
  difficulty: 进阶
  prerequisites:
  - KP-MATH-027
  objectives:
  - 用任意i≠j时Aᵢ∩Aⱼ=∅表述两两互不相容。
  - 逐对检查一组事件是否两两互不相容。
  assessment: 对三组给定事件逐对求交，判断其是否两两互不相容；说明只检查三者总交集为空是否充分。
- id: KP-MATH-029
  title: 对立事件的定义与补集表示
  difficulty: 入门
  prerequisites:
  - KP-MATH-018
  - KP-MATH-022
  - KP-MATH-027
  objectives:
  - 用A∩B=∅且A∪B=S判定A、B相互对立。
  - 用A的补集表示其对立事件或逆事件。
  - 将对立关系解释为每次试验恰有一个事件发生。
  assessment: 写出一次投骰子中“出现偶数点”的对立事件，并验证对立事件的两个条件。
- id: KP-MATH-030
  title: 互斥与对立的区别
  difficulty: 进阶
  prerequisites:
  - KP-MATH-027
  - KP-MATH-029
  objectives:
  - 指出对立关系比互斥关系多出并集等于S的条件。
  - 举出互斥但不对立的事件。
  assessment: 在一次投骰子中，判断“出现1点”与“出现2点”是否互斥、是否对立，分别说明理由。
- id: KP-MATH-031
  title: 互斥与独立的术语区分
  difficulty: 入门
  prerequisites:
  - KP-MATH-027
  objectives:
  - 指出教材中“互相独立”与“互斥”不是同一概念。
  - 拒绝仅凭A∩B=∅就将关系命名为独立。
  assessment: 判断“已经证明A、B不能同时发生，因此这两个事件的关系可称为互相独立”这一说法是否符合教材的术语提示。
- id: KP-MATH-032
  title: 与空集、全集作并运算
  difficulty: 入门
  prerequisites:
  - KP-MATH-018
  - KP-MATH-019
  - KP-MATH-022
  objectives:
  - 使用A∪∅=A和A∪S=S化简事件。
  - 从“至少一个发生”的含义解释两个等式。
  assessment: 化简A∪∅和A∪S，并用样本点归属验证。
- id: KP-MATH-033
  title: 与空集、全集作交运算
  difficulty: 入门
  prerequisites:
  - KP-MATH-018
  - KP-MATH-019
  - KP-MATH-025
  objectives:
  - 使用A∩∅=∅和A∩S=A化简事件。
  - 从“同时发生”的含义解释两个等式。
  assessment: 化简A∩∅和A∩S，并与相应的并运算结果比较。
- id: KP-MATH-034
  title: 事件运算的吸收律
  difficulty: 进阶
  prerequisites:
  - KP-MATH-021
  - KP-MATH-022
  - KP-MATH-025
  objectives:
  - 使用A∪(A∩B)=A化简表达式。
  - 使用A∩(A∪B)=A化简表达式。
  assessment: 化简A∪(A∩B)与A∩(A∪B)，并用包含关系说明理由。
- id: KP-MATH-035
  title: 对立运算的重余律
  difficulty: 入门
  prerequisites:
  - KP-MATH-029
  objectives:
  - 将A的对立事件的对立事件化简为A。
  - 用事件发生与不发生解释双重对立。
  assessment: 若B是A的对立事件，写出B的对立事件，并说明理由。
- id: KP-MATH-036
  title: 事件并交运算的幂等律
  difficulty: 入门
  prerequisites:
  - KP-MATH-022
  - KP-MATH-025
  objectives:
  - 使用A∪A=A与A∩A=A化简表达式。
  - 说明重复并入或交入同一事件不会改变事件。
  assessment: 化简A∪A和AA，并解释为什么不出现算术意义上的2A或A的平方。
- id: KP-MATH-037
  title: 差事件转化为交与对立运算
  difficulty: 进阶
  prerequisites:
  - KP-MATH-024
  - KP-MATH-025
  - KP-MATH-029
  objectives:
  - 使用A−B=A∩B的补集这一关系，将差运算改写为交运算。
  - 使用A−B=A−(A∩B)识别实际从A中去掉的部分。
  assessment: 用交集和对立事件表示A−B，并解释为何从A中去掉B等价于去掉A∩B。
- id: KP-MATH-038
  title: 事件运算的交换律
  difficulty: 入门
  prerequisites:
  - KP-MATH-022
  - KP-MATH-025
  objectives:
  - 使用A∪B=B∪A调整并运算的顺序。
  - 使用A∩B=B∩A调整交运算的顺序。
  assessment: 判断A∪B与B∪A、AB与BA是否相等，并说明此规则能否直接用于差运算。
- id: KP-MATH-039
  title: 事件运算的结合律
  difficulty: 入门
  prerequisites:
  - KP-MATH-023
  - KP-MATH-026
  objectives:
  - 在连续并运算中使用结合律改变分组。
  - 在连续交运算中使用结合律改变分组。
  assessment: 分别写出三个事件并运算与交运算的结合律，并指出混合并交运算是否可以不加条件地删去括号。
- id: KP-MATH-040
  title: 交运算对并运算的分配律
  difficulty: 进阶
  prerequisites:
  - KP-MATH-022
  - KP-MATH-025
  objectives:
  - 使用(A∪B)∩C=(A∩C)∪(B∩C)展开事件表达式。
  - 反向使用该分配律提取公共交事件。
  assessment: 展开(A∪B)∩C，再将(A∩C)∪(B∩C)合并，并用样本点归属说明等价性。
- id: KP-MATH-041
  title: 并运算对交运算的分配律
  difficulty: 进阶
  prerequisites:
  - KP-MATH-022
  - KP-MATH-025
  objectives:
  - 使用(A∩B)∪C=(A∪C)∩(B∪C)展开表达式。
  - 反向使用该分配律合并事件表达式。
  assessment: 将(A∩B)∪C改写成两个和事件的积，并用Venn图验证。
- id: KP-MATH-042
  title: 两事件和的对立事件：反演律
  difficulty: 进阶
  prerequisites:
  - KP-MATH-022
  - KP-MATH-025
  - KP-MATH-029
  objectives:
  - 将A∪B的对立事件写成A的对立事件与B的对立事件的交。
  - 将“至少一个发生”的否定解释为“两个都不发生”。
  assessment: 不使用整体补集记号，表示“事件A、B至少一个发生”的对立事件，并解释所用运算。
- id: KP-MATH-043
  title: 两事件积的对立事件：反演律
  difficulty: 进阶
  prerequisites:
  - KP-MATH-022
  - KP-MATH-025
  - KP-MATH-029
  objectives:
  - 将A∩B的对立事件写成A的对立事件与B的对立事件的并。
  - 将“两个都发生”的否定解释为“至少一个不发生”。
  assessment: 表示“A与B不同时发生”的事件，并判断它是否要求A、B都不发生。
- id: KP-MATH-044
  title: 有限多个事件的反演律
  difficulty: 进阶
  prerequisites:
  - KP-MATH-023
  - KP-MATH-026
  - KP-MATH-042
  - KP-MATH-043
  objectives:
  - 将有限多个事件并集的对立改写成各对立事件的交集。
  - 将有限多个事件交集的对立改写成各对立事件的并集。
  assessment: 分别用带下标的并、交记号写出A₁至Aₙ的两条反演律，并说明整体对立的作用范围。
- id: KP-MATH-045
  title: 综合运算律逐步化简事件表达式
  difficulty: 挑战
  prerequisites:
  - KP-MATH-032
  - KP-MATH-033
  - KP-MATH-034
  - KP-MATH-035
  - KP-MATH-036
  - KP-MATH-037
  - KP-MATH-038
  - KP-MATH-039
  - KP-MATH-040
  - KP-MATH-041
  - KP-MATH-042
  - KP-MATH-043
  objectives:
  - 对含并、交、对立的复合事件表达式逐步作等价变形。
  - 标明每一步使用的运算律并保持括号及对立范围明确。
  assessment: 化简(A∩C的补集)∪(B∩C的补集)∪(A∩C)，其中“C的补集”均仅作用于C；要求得到A∪(B∩C的补集)，并逐步注明依据。
- id: KP-MATH-046
  title: “三个事件都不发生”的事件表达
  difficulty: 进阶
  prerequisites:
  - KP-MATH-026
  - KP-MATH-029
  - KP-MATH-044
  objectives:
  - 将“A、B、C都不发生”写成三个对立事件的交。
  - 将该表达式等价改写为A∪B∪C的对立事件。
  assessment: 用两种等价的集合运算形式表示“A、B、C都不发生”，并说明为何连接各对立事件的是交运算。
- id: KP-MATH-047
  title: “三个事件不都发生”的事件表达
  difficulty: 进阶
  prerequisites:
  - KP-MATH-023
  - KP-MATH-029
  - KP-MATH-044
  objectives:
  - 将“A、B、C不都发生”写成三个对立事件的并。
  - 将该表达式等价改写为A∩B∩C的对立事件。
  assessment: 用两种等价形式表示“A、B、C不都发生”，并判断只有A不发生时该事件是否发生。
- id: KP-MATH-048
  title: 区分“都不发生”与“不都发生”
  difficulty: 进阶
  prerequisites:
  - KP-MATH-046
  - KP-MATH-047
  objectives:
  - 根据具体发生情况区分“都不发生”与“不都发生”。
  - 用不同的事件表达式说明两种自然语言表述不等价。
  assessment: 当A发生、B和C不发生时，分别判断“都不发生”和“不都发生”是否成立，并写出对应表达式。

