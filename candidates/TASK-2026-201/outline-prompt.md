为课程《成功定律（完整版）》设计大纲。

## 教师约束
- 授课对象：本科低年级学生
- 课节数：6（必须恰好输出 S01—S06）
- 每课时长：45 分钟
- 本课程计划选择约 30 个知识点；这是规划目标而非硬凑数量，可在合理范围内浮动。
- 课程目标：能解释成功定律的核心机制，并用它分析真实案例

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
  id: SUC
  title: 成功定律（完整版）
  version: 0.1.0
  audience: 本科低年级学生
  objectives: [课程目标...]
sessions:
  - id: S01
    title: ...
    duration_minutes: 45
    objectives: [本课可衡量目标...]
    knowledge_points: [KP-...]
unassigned_knowledge_points: [KP-...]

## 完整知识点库

- id: KP-SUC-001
  title: 网络研究从随机网络假设转向无标度网络模型
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说出教材所述的复杂网络研究中常见的随机网络假设。
  - 说明巴拉巴西1999年提出的无标度网络模型对后续研究的意义。
  assessment: 简述教材所述的随机网络旧论，以及无标度网络模型为何成为后续研究的理论基础。
- id: KP-SUC-002
  title: 互联网链接数分布的不均衡
  difficulty: 入门
  prerequisites:
  - KP-SUC-001
  objectives:
  - 描述教材所举互联网页面链接数分布的两个数量特征。
  - 根据教材所举数据解释互联网并非简单的随机网络。
  assessment: 利用“80%以上页面的链接数不到4个”和“不到万分之一的节点拥有1000个以上链接”说明链接分布的特征。
- id: KP-SUC-003
  title: 用大量数据分解研究成功
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明教材作者如何利用人类成功的大量数据研究成功。
  - 说出教材声称从研究中揭示了五大普适定律。
  assessment: 描述教材作者研究成功的基本思路，并说出其研究所概括的定律数量。
- id: KP-SUC-004
  title: 科学定律的可总结性与应用边界
  difficulty: 入门
  prerequisites: []
  objectives:
  - 解释译者为何将本书比作教科书。
  - 区分理解一条定律与凭此直接做出实际成果。
  assessment: 用教材中的中学物理课本类比，解释为什么理解成功定律不等于立即获得成功。
- id: KP-SUC-005
  title: 第五定律对持续努力者的启示
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说出译者对第五定律给予埋头苦干者的启示。
  assessment: 按译者序的表述，说明第五定律给持续努力者带来什么启示。
- id: KP-SUC-006
  title: 第四定律对团队功劳归属的警示
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明团队中工作量与功劳荣誉归属可能不一致。
  - 说出译者对团队成员独立创新的提醒。
  assessment: 某团队成员完成了最多工作，却没有获得主要荣誉。依据译者对第四定律的解读，解释这一情况并说出给成员的提醒。
- id: KP-SUC-007
  title: 第三定律中的关系网络与社会适应度
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 说明关系网络可能带来初始成功红利。
  - 说明缺少社会适应度支撑可能限制后续成功。
  assessment: 某IP借助关系网络获得初始关注，之后发展停滞。依据译者对第三定律的解读，说明一种可能原因。
- id: KP-SUC-008
  title: 第二定律对竞争差距的启示
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明译者如何描述竞争对手之间可能很小的差距。
  - 解释细微差距下竞争结果仍可能未定。
  assessment: 按译者对第二定律的解读，说明为什么与对手存在细微差距时仍可保持冷静和乐观。
- id: KP-SUC-009
  title: 修正面试排名体系以促进公平
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说出译者提出的修正面试排名体系的目的。
  assessment: 译者认为修正面试排名体系可以改善什么问题？
- id: KP-SUC-010
  title: 优秀者之间难以区分与扩大资助奖励范围
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 说明教材将优秀者之间难以区分与更广泛资助奖励联系起来的理由。
  assessment: 当多个候选人都很优秀且难以区分时，教材提出怎样的资助奖励方向？其理由是什么？
- id: KP-SUC-011
  title: 区分产品流行度与适应度
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 说明流行度不能直接代表适应度。
  - 说明教材为何主张推崇适应度。
  assessment: 某产品很流行，能否仅凭这一点认定其适应度高？依据教材说明理由及其对产品评价的启示。
- id: KP-SUC-012
  title: 本书对成功的操作性定义
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说出教材将成功定义为外界对成果或成绩的反馈总和。
  - 说明这一成功概念强调成果对外界的影响力以及结果的可测量性。
  assessment: 按译者序二的定义解释“成功”，并指出该定义关注的对象。
- id: KP-SUC-013
  title: 区分外部成功与个人心路历程
  difficulty: 入门
  prerequisites:
  - KP-SUC-012
  objectives:
  - 区分外界反馈构成的成功与个人克服困难的心路历程。
  assessment: 一个孩子克服恐惧首次站上讲台。按译者序二的区分，指出其内心经历与本书所定义的成功分别关注什么。
- id: KP-SUC-014
  title: 众筹实验中的随机分组与干预
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 描述众筹实验的研究对象、随机分组和两组处理方式。
  - 指出实验中试验组与控制组的关键差异。
  assessment: 复述200个众筹项目实验的分组方式，并说明试验组与控制组分别接受了什么处理。
- id: KP-SUC-015
  title: 众筹实验中的早期支持效应
  difficulty: 进阶
  prerequisites:
  - KP-SUC-014
  objectives:
  - 说出试验组获得20多美元初始支持后，完成众筹目标的概率相对于控制组的变化。
  - 用该实验说明极早期的微小差异可能与后续结果的巨大差异相关。
  assessment: 众筹实验中试验组的完成目标概率与控制组相比如何？这一结果体现了什么早期差异效应？
- id: KP-SUC-016
  title: 难以客观衡量表现的领域中的成功因素
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 说明教材以艺术为代表讨论的领域中，能力表现可能难以客观衡量。
  - 列举教材所说除作品质量外可能影响成功的因素。
  assessment: 在教材所述艺术领域，除作品质量外，还有哪些因素可能影响成功？列举两项。
- id: KP-SUC-017
  title: 利用社交网络建立关系
  difficulty: 入门
  prerequisites:
  - KP-SUC-016
  objectives:
  - 说出教材针对成功中的“缘”提出的关系建立方法。
  assessment: 按译者序二，个人可以怎样利用社交网络为自己的工作建立关系？
- id: KP-SUC-018
  title: 以数据和可重复分析研究成功
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明教材所强调的海量数据与可重复分析方法在研究成功中的作用。
  - 区分依靠故事灌输主观臆断与使用数据和分析方法支持结论。
  assessment: 比较“用故事支持主观判断”和“用数据与可重复分析研究成功”这两种做法。
- id: KP-SUC-019
  title: 葡萄酒重复品评揭示评分波动
  difficulty: 入门
  prerequisites: []
  objectives:
  - 描述霍奇森让评委重复品评同一种酒的做法。
  - 说出评委对同一种酒的评分出现较大差异这一观察结果。
  assessment: 霍奇森如何安排葡萄酒品评？评委对同一种酒的评分出现了什么现象？
- id: KP-SUC-020
  title: 从优秀者中选拔杰出的困难
  difficulty: 进阶
  prerequisites:
  - KP-SUC-019
  objectives:
  - 利用品评评分波动解释从优秀中选拔杰出的困难。
  - 说明高水平群体中的名次可能发生波动。
  assessment: 结合葡萄酒品评和译者的求学经历，说明为什么从优秀者中精确选拔杰出者可能很困难。
- id: KP-SUC-021
  title: 面对高水平选拔中的随机性与过度付出风险
  difficulty: 进阶
  prerequisites:
  - KP-SUC-020
  objectives:
  - 识别教材所说从优秀到杰出的选拔中存在的随机性。
  - 说明译者对面对名次波动和过度付出风险的心态建议。
  assessment: 某学生在优秀群体中名次小幅波动，为提高一两名不断增加投入。依据教材，说明应如何认识这一处境。
- id: KP-SUC-022
  title: 成功机会与年龄
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说出教材关于成功可以出现在任何年龄的观点。
  - 说明译者如何转述巴拉巴西对其今后各项工作成功可能性的研究启示。
  assessment: 按译者序二，年龄增长是否意味着以后工作的成功机会必然消失？说明教材给出的研究启示。
- id: KP-SUC-023
  title: 成功中的偶然性和不确定性
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明教材认为数据和案例同时呈现了成功的偶然性与不确定性。
  - 说出译者据此提出的努力与释然并存的态度。
  assessment: 如果一项认真完成的工作没有获得成功，依据教材对偶然性与不确定性的讨论，可以怎样理解和面对这一结果？
- id: KP-SUC-024
  title: 将每项工作作为作品完成
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说出译者提出的对待每一项工作的方式。
  - 描述这种方式与坚持不懈之间的联系。
  assessment: 按译者序结语，面对日常工作应如何看待和完成每一项工作？
- id: KP-SUC-025
  title: 内心圆满与本书所定义的外部成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-012
  - KP-SUC-024
  objectives:
  - 区分译者结语中的内心圆满与本书所定义的外部成功。
  - 说明译者认为坚持完成作品可能带来的内在收获。
  assessment: 某人认真完成一项作品，外界反馈有限，但个人感到充实。依据译者序，分别说明外部成功与内心圆满在此例中的含义。
- id: KP-SUC-026
  title: 通过拆解研究对象理解其运作机制
  difficulty: 入门
  prerequisites: []
  objectives:
  - 用教材中的拆解经历说明如何从组成部分及其运作方式理解整体。
  assessment: 说明教材中“把东西安全拆散”与“研究它们如何精确运作”之间的联系。
- id: KP-SUC-027
  title: 网络与数据可以作为复杂系统的研究入口
  difficulty: 入门
  prerequisites: []
  objectives:
  - 列举教材中至少两个借助网络视角研究复杂系统的对象。
  assessment: 从万维网、基因、大脑和食物分子的研究实例中任选两个，指出其研究对象和问题。
- id: KP-SUC-028
  title: 将成功分解为可定量分析的组成部分
  difficulty: 进阶
  prerequisites:
  - KP-SUC-026
  objectives:
  - 说明教材如何把对成功的讨论转化为数学和定量科学问题。
  assessment: 解释研究成功为何需要先分解研究对象，而不是停留在整体印象上。
- id: KP-SUC-029
  title: 从数据模式追问塑造成功的机制
  difficulty: 进阶
  prerequisites:
  - KP-SUC-028
  objectives:
  - 区分发现数据中的模式与甄别塑造成功的机制这两项研究任务。
  assessment: 针对“职业网络对成功有何助益”，分别写出需要寻找的模式和需要追问的机制，注明教材尚未给出具体答案。
- id: KP-SUC-030
  title: 用数据与模型研究成功的可预测性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-028
  objectives:
  - 用飓风预测的类比说明数据与模型在成功预测中的共同作用。
  assessment: 说明教材为何同时强调大量数据和巧妙设计的模型，而不是只强调其中一项。
- id: KP-SUC-031
  title: 利用长期活动记录研究成功的形成过程
  difficulty: 入门
  prerequisites:
  - KP-SUC-028
  objectives:
  - 说明跨越一个多世纪的论文记录为何能成为研究学术成功的数据基础。
  assessment: 教材为什么强调论文记录可以追溯一个多世纪？回答其与观察学术生涯的关系。
- id: KP-SUC-032
  title: 成果的重要性与受到关注的程度可能不一致
  difficulty: 入门
  prerequisites: []
  objectives:
  - 区分成果的重要性、新颖性与其获得的社会关注。
  assessment: 用教材提出的“重大发现不受关注”和“普通工作明星般闪耀”说明为何不能把关注度直接等同于贡献。
- id: KP-SUC-033
  title: 学术生涯预测包含影响力和重大成果出现概率
  difficulty: 进阶
  prerequisites:
  - KP-SUC-030
  objectives:
  - 指出教材所述学术生涯预测的两类输出。
  - 区分重大影响力工作的出现概率与必然出现的承诺。
  assessment: 教材中的公式能够预测什么？“做出重大影响力工作的概率”是否等于保证该工作出现？
- id: KP-SUC-034
  title: 合作中的贡献份额与声望回报可能不匹配
  difficulty: 入门
  prerequisites:
  - KP-SUC-032
  objectives:
  - 区分合作成果中的实际贡献与最终获得的声望。
  assessment: 教材所述算法为什么要预测数百位贡献者中谁获得最高声望，而不能直接选择贡献最大的人？
- id: KP-SUC-035
  title: 通过跨领域比较检验成功模式的普适性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-029
  objectives:
  - 说明为什么需要在学术之外比较体育、艺术、销售和商业等领域。
  assessment: 发现学术成功的一种模式后，为什么还要研究体育成绩、艺术成就或销售记录？
- id: KP-SUC-036
  title: 成功的科学与鸡汤式成功学的证据差别
  difficulty: 入门
  prerequisites: []
  objectives:
  - 根据证据形式区分实证研究与主要依靠励志话语、奇闻逸事的成功叙述。
  assessment: 比较“一个成功者的传奇故事”和“跨领域数据中反复出现的模式”，指出教材采用哪一种研究取向。
- id: KP-SUC-037
  title: 从成功故事中捕捉可研究的数据痕迹
  difficulty: 进阶
  prerequisites:
  - KP-SUC-029
  objectives:
  - 将教材中的成功经历对应到可以收集的数据记录。
  assessment: 分别为学者、图书和艺术家的成功研究指出教材使用的一种数据痕迹。
- id: KP-SUC-038
  title: 用论文数据库重建学者的学术生涯
  difficulty: 进阶
  prerequisites:
  - KP-SUC-031
  - KP-SUC-037
  objectives:
  - 说明收集长期论文记录与重建学者学术生涯之间的关系。
  assessment: 教材购买论文数据库的研究目的是什么？它与仅查看某篇著名论文有何不同？
- id: KP-SUC-039
  title: 用逐周销量记录观察图书的市场回报
  difficulty: 入门
  prerequisites:
  - KP-SUC-037
  objectives:
  - 指出教材收集图书销售数据的对象和时间粒度。
  assessment: 教材获取的是美国图书的何种记录？说明它与只知道某本书是否畅销有何区别。
- id: KP-SUC-040
  title: 用展览记录重建艺术家的生涯及其关联网络
  difficulty: 进阶
  prerequisites:
  - KP-SUC-037
  objectives:
  - 说明全球画廊和博物馆的展出信息如何服务于艺术家生涯与成功网络的研究。
  assessment: 为什么教材既关注艺术家的作品，又收集画廊和博物馆的展出信息？
- id: KP-SUC-041
  title: 定量分析工具可以跨研究领域使用
  difficulty: 入门
  prerequisites:
  - KP-SUC-028
  objectives:
  - 解释“量化显微镜”的比喻，并列举教材所述的两类工具应用场景。
  assessment: “量化显微镜”是否指实体显微镜？用教材中的应用例子说明其含义。
- id: KP-SUC-042
  title: 汇集不同学科的发现以识别共同模式
  difficulty: 进阶
  prerequisites:
  - KP-SUC-035
  objectives:
  - 说明跨学科研究交流如何帮助识别不同领域中反复出现的成功模式。
  assessment: 教材中的研讨会将社会心理学家、商学院教授等研究者聚集起来，在研究上起到了什么作用？
- id: KP-SUC-043
  title: 教材以模式的普适性作为命名成功定律的依据
  difficulty: 进阶
  prerequisites:
  - KP-SUC-035
  - KP-SUC-042
  objectives:
  - 说明教材为何将反复出现的成功模式称为“定律”。
  assessment: 教材称这些模式为“成功的定律”，依据是个别故事的感染力，还是跨领域的普适性？说明理由。
- id: KP-SUC-044
  title: 主观意愿不能任意改写成功规律
  difficulty: 入门
  prerequisites:
  - KP-SUC-043
  objectives:
  - 用教材中的自然规律类比说明坚定意愿与改变规律的区别。
  assessment: 教材为什么把单凭意愿抵抗成功规律比作上下扇动手臂试图飞行？
- id: KP-SUC-045
  title: 理解规律是利用规律采取行动的基础
  difficulty: 入门
  prerequisites:
  - KP-SUC-044
  objectives:
  - 区分尊重规律与消极接受结果。
  assessment: 用工程师理解流体力学以改进飞机的类比，说明研究成功规律为何不等于听天由命。
- id: KP-SUC-046
  title: 成功的研究定义是从所属社团中争取来的回报
  difficulty: 入门
  prerequisites: []
  objectives:
  - 准确复述教材对成功的定义。
  - 在案例中识别提供回报的社团和回报形式。
  assessment: 按教材定义分析爱因斯坦被誉为“世纪人物”的案例，指出其中的成功回报。
- id: KP-SUC-047
  title: 不同活动领域具有不同的成功回报形式
  difficulty: 入门
  prerequisites:
  - KP-SUC-046
  objectives:
  - 将教材列出的职业或活动与相应的成功回报配对。
  assessment: 为科学家、剧作家、银行家、运动员和品牌分别匹配教材中的回报形式。
- id: KP-SUC-048
  title: 成功回报可以表现为认可、声望或能见度
  difficulty: 入门
  prerequisites:
  - KP-SUC-046
  objectives:
  - 识别教材中不直接表现为金钱的成功回报。
  assessment: 合作者的认可、艺术家的声望和品牌的能见度为何都符合教材的成功定义？
- id: KP-SUC-049
  title: 教材所定义的成功基于外界的集体评价
  difficulty: 入门
  prerequisites:
  - KP-SUC-046
  objectives:
  - 区分集体评价、个人自评与单一个体的评价。
  assessment: 为什么仅凭“我觉得自己很成功”不能确认教材研究意义上的成功？
- id: KP-SUC-050
  title: 个人成长与深刻体验不在本书的大数据测量范围内
  difficulty: 进阶
  prerequisites:
  - KP-SUC-046
  objectives:
  - 说明教材排除个体满足感的测量理由。
  - 区分测量范围的限制与对个人体验价值的否定。
  assessment: 教材认为个人幸福感对其大数据方法不可见，是否意味着个人成长没有意义？说明理由。
- id: KP-SUC-051
  title: 外界认可与个人满足感可以相互分离
  difficulty: 入门
  prerequisites:
  - KP-SUC-049
  - KP-SUC-050
  objectives:
  - 分别举出外界认可高但个人不满意、外界认可低但个人满意的教材实例。
  assessment: 比较完美主义者面对广受赞扬的成就与作者完成未发表小说的体验，说明两种评价为何不能互相替代。
- id: KP-SUC-052
  title: 能力表现与成功是不同的分析对象
  difficulty: 入门
  prerequisites:
  - KP-SUC-046
  - KP-SUC-050
  objectives:
  - 按教材口径区分能力改善与来自社团的成功回报。
  assessment: 滑冰运动员术后丢开拐杖并重回赛场，为什么在所述情境中被归为“能力表现”而非“成功”？
- id: KP-SUC-053
  title: 天赋和科学贡献不自动保证相应的社会声望
  difficulty: 入门
  prerequisites:
  - KP-SUC-032
  - KP-SUC-046
  objectives:
  - 用教材对爱因斯坦的讨论说明天赋、贡献与社会声望不能直接画等号。
  assessment: “有卓越天赋和重大贡献，因此必然获得同等程度的公众声望”是否符合教材？说明理由。
- id: KP-SUC-054
  title: 成就需要被群体感知才能形成相应的社会回报
  difficulty: 进阶
  prerequisites:
  - KP-SUC-049
  - KP-SUC-052
  objectives:
  - 从成功定义解释“无人听见的倒树”类比。
  assessment: 教材从成功角度回答倒树“没有声音”，是在否定物理声响，还是强调群体感知？说明理由。
- id: KP-SUC-055
  title: 通过能力表现引发的群体反馈描绘成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-049
  - KP-SUC-052
  objectives:
  - 指出大数据研究成功时关注的是哪些外部行为记录。
  assessment: 比较“当事人觉得自己表现出色”和“其表现引发的群体反馈”，说明教材用哪一类信息描绘成功。
- id: KP-SUC-056
  title: 网络传播使成功的影响超越直接接触的群体
  difficulty: 入门
  prerequisites:
  - KP-SUC-054
  objectives:
  - 说明网络传播如何扩大成就影响的空间范围。
  assessment: 为什么教材认为成功能够影响远在世界另一边的群体？
- id: KP-SUC-057
  title: 竞争规则的缺陷可能使结果取决于运气
  difficulty: 进阶
  prerequisites:
  - KP-SUC-052
  objectives:
  - 识别教材提出的竞争协议缺陷与运气主导结果之间的关系。
  assessment: 教材提出，有缺陷的竞争协议可能造成什么后果？这一说法是否等于所有竞争都完全依赖运气？
- id: KP-SUC-058
  title: 专家身份不保证品质辨别远优于常人
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 复述教材对所列专家品质辨别能力的判断，并限定其涉及的实例范围。
  assessment: 教材列举品酒师、古典音乐剧鉴赏师和花样滑冰裁判，意在质疑什么直觉？能否据此推出所有专家毫无价值？
- id: KP-SUC-059
  title: 组织地位回报与准备程度等表现可能不一致
  difficulty: 入门
  prerequisites:
  - KP-SUC-052
  objectives:
  - 从教材列出的会议行为与晋升现象中识别表现和回报的不一致。
  assessment: 教材提及常主导会议、迟到且准备不足的人最后成为老板，这一现象挑战了什么关于回报的直觉？
- id: KP-SUC-060
  title: 在失败者身上下注可能产生非直觉效果
  difficulty: 入门
  prerequisites: []
  objectives:
  - 识别教材提出的反直觉研究现象，并区分现象提示与确定性策略。
  assessment: 教材说在失败者身上下注会有意想不到的效果，是否足以推出“押失败者必胜”？指出本批材料没有提供的内容。
- id: KP-SUC-061
  title: 极小的初始捐赠可能对筹款成败产生关键影响
  difficulty: 入门
  prerequisites: []
  objectives:
  - 识别教材提出的初始捐赠与最终筹款结果之间的非直觉关系。
  assessment: 为什么不能仅凭初始捐赠金额很小，就断定它对筹款成败无足轻重？
- id: KP-SUC-062
  title: 歌曲的流行程度不等同于演唱技巧水平
  difficulty: 入门
  prerequisites:
  - KP-SUC-052
  objectives:
  - 用教材所述歌曲流行现象区分技巧表现与群体接受程度。
  assessment: “毫无歌唱技巧的歌风靡一时”说明了能力表现与社会成功之间的什么区别？
- id: KP-SUC-063
  title: 运气、努力和天赋的笼统混合说不能替代规律研究
  difficulty: 进阶
  prerequisites:
  - KP-SUC-029
  objectives:
  - 对比教材描述的旧直觉与基于群体数据寻找规律的研究取向。
  assessment: “成功就是运气、努力和天赋按未知比例混合”与教材的新研究取向有什么差别？
- id: KP-SUC-064
  title: 个体层面的随机表象与群体层面的规律可以并存
  difficulty: 进阶
  prerequisites:
  - KP-SUC-029
  objectives:
  - 区分个体观察尺度与群体观察尺度下的成功模式。
  assessment: 为什么个别人的成功看似随机，并不意味着群体数据中没有可识别的规律？
- id: KP-SUC-065
  title: 成功定律的使用需要匹配活动情境
  difficulty: 进阶
  prerequisites:
  - KP-SUC-043
  objectives:
  - 用飞行、驾驶和驾船的类比说明规律的适用边界。
  assessment: 教材为何同时用空气动力学、摩擦力和流体力学作类比，而不是用一个规律解释所有活动？
- id: KP-SUC-066
  title: 团队成功的分析不能直接解释独立个体的成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-065
  objectives:
  - 判断团队成功分析能否直接用于独自创作的艺术家。
  assessment: 有人用团队成功的分析解释一位孤身作战艺术家的巨大成功，依据教材指出其适用性问题。
- id: KP-SUC-067
  title: 早期成就体验可能影响自信和后续人生方向
  difficulty: 入门
  prerequisites: []
  objectives:
  - 从作者高中物理测试的经历中指出成绩、自信与后续人生变化的叙事联系。
  assessment: 在作者的回忆中，首次物理测试取得突出成绩之后发生了哪些心理和人生方向上的变化？
- id: KP-SUC-068
  title: 个人成就背后可能存在容易被忽略的他人支持
  difficulty: 入门
  prerequisites:
  - KP-SUC-052
  objectives:
  - 识别作者物理测试成绩背后的外部帮助。
  - 区分表面上的个人表现与促成表现的社会支持。
  assessment: 如果只用作者个人能力解释其物理测试成绩，会遗漏教材披露的什么因素？
- id: KP-SUC-069
  title: 红色男爵的转岗：个人意愿与身份资源共同作用
  difficulty: 入门
  prerequisites: []
  objectives:
  - 依据教材指出里希特霍芬从后勤转入空军所涉及的个人意愿和身份条件。
  assessment: 里希特霍芬的转岗能否仅归因于热情？结合投诉信与贵族出身说明。
- id: KP-SUC-070
  title: 用作战记录描述红色男爵的能力表现
  difficulty: 入门
  prerequisites: []
  objectives:
  - 列举教材用于呈现红色男爵作战表现的数量指标。
  - 区分作战成绩与后世知名度的证据。
  assessment: 将1917年4月击落22架、三年击落80架及后世电影形象分别归入能力表现或社会认知证据。
- id: KP-SUC-071
  title: 红色飞机与战绩奖杯的象征作用
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明红色男爵绰号的由来。
  - 识别红色涂装与定制奖杯如何将人物和战绩转化为可辨认的符号。
  assessment: 红色涂装和每次战绩对应的奖杯分别使什么信息变得可辨认？
- id: KP-SUC-072
  title: 跨媒介传播是长期社会记忆的可观察证据
  difficulty: 入门
  prerequisites: []
  objectives:
  - 从教材中列举至少三种延续红色男爵社会记忆的媒介或商品。
  - 判断人物影响是否已经超出原有专业领域。
  assessment: 书籍、电影、史努比动画、游戏和冷冻比萨共同说明了红色男爵社会认知的什么特征？
- id: KP-SUC-073
  title: 将飞行员能力表现操作化为记录在案的胜利次数
  difficulty: 入门
  prerequisites: []
  objectives:
  - 复述2003年研究对能力表现采用的测量指标。
  - 根据胜利次数对研究对象的能力表现进行排序。
  assessment: 按教材研究采用的指标，80次胜利与5次胜利应如何排序？该指标测量的是什么？
- id: KP-SUC-074
  title: 飞行员研究的样本界定
  difficulty: 入门
  prerequisites:
  - KP-SUC-073
  objectives:
  - 说明教材研究所采用的德国王牌飞行员样本范围。
  - 指出样本并非涵盖所有参战飞行员。
  assessment: 教材研究为什么不能直接被表述为对一战所有飞行员的研究？
- id: KP-SUC-075
  title: 用谷歌点击率估算人物的长期认知度
  difficulty: 进阶
  prerequisites:
  - KP-SUC-073
  objectives:
  - 说明谷歌点击率在教材研究中所代理的概念。
  - 区分近一个世纪后的认知度与战时表现。
  assessment: 为什么教材同时收集胜利次数和谷歌点击率，而不只收集其中一项？
- id: KP-SUC-076
  title: 测量指标选择需考虑对象的生存经历
  difficulty: 进阶
  prerequisites:
  - KP-SUC-075
  objectives:
  - 解释教材为何没有用军衔或奖章给飞行员的认知度排序。
  assessment: 多数飞行员没有活到战后这一事实，为什么影响军衔或奖章作为排序指标的适用性？
- id: KP-SUC-077
  title: 网络认知度测量中的重名干扰
  difficulty: 进阶
  prerequisites:
  - KP-SUC-075
  objectives:
  - 说明常见姓名如何干扰人物网络认知度的估算。
  - 解释研究选取姓名较独特的德国飞行员的理由。
  assessment: 检索罗伯特·哈尔时，为什么难以把所有结果归于同一位飞行员？教材采用了什么规避办法？
- id: KP-SUC-078
  title: 用份额比较揭示表现与认知的不成比例
  difficulty: 进阶
  prerequisites:
  - KP-SUC-073
  - KP-SUC-075
  objectives:
  - 计算80次胜利占5050次总胜利的近似比例。
  - 比较1.6%的胜利份额与27%的谷歌点击率份额。
  assessment: 392名德国王牌共获5050次胜利，红色男爵获80次；结合其27%的点击率份额，说明两类份额是否相称。
- id: KP-SUC-079
  title: 识别把能力表现等同于成功的惯常假设
  difficulty: 入门
  prerequisites:
  - KP-SUC-078
  objectives:
  - 从教材列举的教育和社会观念中提炼表现即成功的假设。
  - 区分表现有助于成功与表现必然带来成功。
  assessment: “只要任务完成得最好，就一定最受认可”包含了什么未经充分检验的假设？
- id: KP-SUC-080
  title: 比较战绩时区分宣称、证实与可信但未证实的数据
  difficulty: 进阶
  prerequisites:
  - KP-SUC-073
  objectives:
  - 区分方克宣称的127次胜利、逐个证实的75次胜利及计入可信未证实战绩后的数量。
  - 在比较方克和红色男爵时标明所用数据口径。
  assessment: 能否将方克的127次与红色男爵官方统计的80次直接作为同口径数据？说明理由。
- id: KP-SUC-081
  title: 单一战绩数量不能穷尽飞行员的技术表现
  difficulty: 进阶
  prerequisites:
  - KP-SUC-073
  - KP-SUC-080
  objectives:
  - 从弹药效率、躲避能力和生存记录中识别胜利次数以外的表现证据。
  - 依据教材说明方克的技术优势体现在哪里。
  assessment: 方克击落飞机很少超过5发炮弹且从未被敌方炮火伤及，这些事实补充了胜利次数未直接呈现的哪些信息？
- id: KP-SUC-082
  title: 用相近表现、悬殊名望的对照检验成功假设
  difficulty: 进阶
  prerequisites:
  - KP-SUC-079
  - KP-SUC-081
  objectives:
  - 对照红色男爵与方克的表现和后世认知。
  - 说明该对照为何挑战表现与成功等同的观点。
  assessment: 方克技术出色却鲜为人知，与红色男爵的长期声名形成对照。这否定的是哪一种成功假设？
- id: KP-SUC-083
  title: 行动发生的先后不保证历史认知的先后
  difficulty: 入门
  prerequisites:
  - KP-SUC-082
  objectives:
  - 根据科尔文与帕克斯的案例说明率先行动和被广泛记住之间的区别。
  assessment: 科尔文比帕克斯早9个月在公交车上拒绝让座，却较少出现在课本中。这个案例能说明什么，不能说明什么？
- id: KP-SUC-084
  title: 发明的公众归功与率先完成可能分离
  difficulty: 入门
  prerequisites:
  - KP-SUC-082
  objectives:
  - 依据教材的爱迪生和皮尔斯案例区分公众归功与率先完成。
  - 避免把最后被广泛认可者必然成功当作普遍规则。
  assessment: 教材关于爱迪生及莱特兄弟、皮尔斯的叙述，如何支持“被归功者未必是率先完成者”？是否足以推出后来者必然成功？
- id: KP-SUC-085
  title: 用运气解释未获成功的局限
  difficulty: 进阶
  prerequisites:
  - KP-SUC-082
  objectives:
  - 说明为什么仅以运气不好解释优秀者未获成功不足以揭示过程。
  - 将解释问题转向社会如何发现和回应表现。
  assessment: 面对优秀原型无人问津或餐馆倒闭，仅说“运气不好”遗漏了本章要求考察的什么因素？
- id: KP-SUC-086
  title: 能力表现是个人做了什么
  difficulty: 入门
  prerequisites: []
  objectives:
  - 复述教材对能力表现的定义。
  - 将比赛纪录、汽车销量和考试分数识别为表现指标。
  assessment: 从考试分数、获赞数量、汽车销量和社会声望中，选出教材意义上的能力表现指标并说明依据。
- id: KP-SUC-087
  title: 通过技能、练习、准备和策略改善表现
  difficulty: 入门
  prerequisites:
  - KP-SUC-086
  objectives:
  - 列出教材提出的四类表现改进途径。
  - 将一项具体改进行动归入相应途径。
  assessment: 为一项考试或比赛分别给出练习、准备和策略层面的改进行动，并指出它们直接作用于什么。
- id: KP-SUC-088
  title: 通过表现比较定位个人水平
  difficulty: 入门
  prerequisites:
  - KP-SUC-086
  objectives:
  - 利用同类表现指标比较个人与他人的水平。
  - 区分表现排名与社会认可排名。
  assessment: 两人汽车销量分别为30辆和20辆，可以直接得出哪种排名？为什么不能据此直接断定谁更有名？
- id: KP-SUC-089
  title: 成功是社会对个人表现的集体反应
  difficulty: 入门
  prerequisites:
  - KP-SUC-086
  objectives:
  - 复述教材对成功的集体性定义。
  - 区分个人完成的工作与社会对工作的回应。
  assessment: 用“做了什么”和“他人如何回应”分别描述同一个人的能力表现与成功。
- id: KP-SUC-090
  title: 工作质量影响认可但不是唯一因素
  difficulty: 进阶
  prerequisites:
  - KP-SUC-089
  objectives:
  - 说明工作质量与社会认可之间不是一一对应关系。
  - 用教材中的优秀者被忽视或较差者获赞现象反驳质量唯一论。
  assessment: 为什么“能力表现影响成功”与“表现较差者也可能获赞”并不矛盾？
- id: KP-SUC-091
  title: 成就被知晓是获得社会认可的前提
  difficulty: 入门
  prerequisites:
  - KP-SUC-089
  objectives:
  - 解释未知晓的成就为什么难以获得认可。
  - 区分成就已经存在与成就已被他人发现。
  assessment: 一项优秀成果尚无人知晓，能否仅凭成果质量推断它已获得成功？依据教材说明。
- id: KP-SUC-092
  title: 他人对贡献价值的判断影响成功
  difficulty: 入门
  prerequisites:
  - KP-SUC-089
  objectives:
  - 区分成果被看见与成果被认为有价值。
  - 说明项目缺乏社会价值认可时可能面临的成功障碍。
  assessment: 一个项目已经被很多人知道，但无人认为有价值。它跨过了什么环节，又缺少什么环节？
- id: KP-SUC-093
  title: 以社会和职业网络作为成功分析单位
  difficulty: 进阶
  prerequisites:
  - KP-SUC-089
  objectives:
  - 说明为什么分析成功需要超出个人属性。
  - 识别对个人表现作出回应的社会网络与职业网络。
  assessment: 如果只研究一个人的技能与努力，会遗漏成功形成过程中的哪些对象？
- id: KP-SUC-094
  title: 个人影响力通常从局部关系圈开始
  difficulty: 入门
  prerequisites:
  - KP-SUC-093
  objectives:
  - 列举教材所说的初始影响对象。
  - 为一个人物画出包含家人、同事、朋友或客户的局部关系圈。
  assessment: 按教材观点，一项个人表现最初可能引发哪些人的回应？列出至少四类。
- id: KP-SUC-095
  title: 局部回应可能扩散为更广泛的集体反应
  difficulty: 进阶
  prerequisites:
  - KP-SUC-094
  objectives:
  - 描述影响从局部圈子向外扩散的过程。
  - 指出教材并未把广泛扩散视为每次表现的必然结果。
  assessment: 用局部关系圈和圈外人群描述影响力扩散，并解释教材使用“偶尔”的含义。
- id: KP-SUC-096
  title: 个体是相互联结网络中的节点
  difficulty: 入门
  prerequisites:
  - KP-SUC-093
  objectives:
  - 用节点与联系描述个人所处的社会网络。
  - 解释教材为何用神经网络类比集体现象。
  assessment: 在教材的大脑类比中，为什么不能只研究单个神经元来解释整体体验？这一点对应成功研究的什么要求？
- id: KP-SUC-097
  title: 社交平台不能代表完整的社会网络
  difficulty: 进阶
  prerequisites:
  - KP-SUC-096
  objectives:
  - 区分现实中的密集社会联系与社交平台呈现的联系。
  - 说明只观察平台关系可能遗漏什么。
  assessment: 为什么教材提醒，即便脸书等平台也不能渗透密集的社会网络？
- id: KP-SUC-098
  title: 观察所属网络以制定未来行动策略
  difficulty: 进阶
  prerequisites:
  - KP-SUC-093
  - KP-SUC-096
  objectives:
  - 列出个人所处网络中的相关人物及其联系。
  - 根据网络观察指出一个值得关注的机会或限制。
  assessment: 依据教材建议，为自己列出一个职业或学习网络，并指出仅观察个人表现时不易发现的一项机会或限制。
- id: KP-SUC-099
  title: 环境限制会阻碍接入职业网络
  difficulty: 进阶
  prerequisites:
  - KP-SUC-093
  objectives:
  - 从作者在罗马尼亚的经历中识别旅行、会议和期刊接触方面的限制。
  - 说明这些限制与职业机会之间的联系。
  assessment: 禁止参加国际会议、旅行受限及期刊接触有限，分别怎样限制一个研究者与职业网络的联系？
- id: KP-SUC-100
  title: 转换环境可能改变能够进入的职业网络
  difficulty: 进阶
  prerequisites:
  - KP-SUC-099
  objectives:
  - 说明作者成为政治难民后职业网络发生的变化。
  - 区分迁移带来的个人损失与新网络机会。
  assessment: 为什么作者将被迫离开罗马尼亚描述为痛苦经历，同时又认为它改变了自己的职业前途？
- id: KP-SUC-101
  title: 人际引荐能够连接原本难以到达的职业机会
  difficulty: 进阶
  prerequisites:
  - KP-SUC-100
  objectives:
  - 重建维切克、斯坦利与作者赴波士顿读博之间的联系链。
  - 指出引荐和支持在该链条中的具体作用。
  assessment: 从师从维切克到斯坦利帮助录取，画出作者进入新职业网络的事件链，并标出关键人物的作用。
- id: KP-SUC-102
  title: 相近或更强的能力未必带来相同职业机会
  difficulty: 进阶
  prerequisites:
  - KP-SUC-101
  objectives:
  - 比较作者与丹、克里斯蒂安的能力描述和机会差异。
  - 说明缺乏进入网络的道路如何影响优秀者的前途。
  assessment: 作者为什么介绍能力出色的布加勒斯特同学？他们与作者的差别支持了什么解释？
- id: KP-SUC-103
  title: 网络通过发现、认可和传播连接表现与成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-091
  - KP-SUC-092
  - KP-SUC-093
  objectives:
  - 区分网络发现、认可和传播表现的三个作用。
  - 将教材案例中的事件归入相应作用。
  assessment: 对红色男爵的表现被注意、被视为有价值以及被媒体扩散分别标注发现、认可或传播。
- id: KP-SUC-104
  title: 对集体的用途能够推动网络放大个人成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-103
  objectives:
  - 解释红色男爵的勇敢和形象如何满足鼓舞士气的集体需要。
  - 区分对网络有价值与作战能力最强。
  assessment: 德国公众与宣传体系为什么愿意放大红色男爵的形象？回答中区分作战成绩与集体用途。
- id: KP-SUC-105
  title: 宣传载体把个人事迹转化为共享英雄形象
  difficulty: 进阶
  prerequisites:
  - KP-SUC-071
  - KP-SUC-104
  objectives:
  - 识别红色飞机、集换卡和报纸报道在英雄形象传播中的作用。
  - 区分媒体报道的内容与已经独立证实的事实。
  assessment: 教材中的集换卡和关于英国特别中队的报纸报道怎样强化红色男爵的象征地位？后者应如何准确表述来源？
- id: KP-SUC-106
  title: 个人讨喜程度与网络象征价值可以分离
  difficulty: 进阶
  prerequisites:
  - KP-SUC-104
  objectives:
  - 对照红色男爵令人不快的个人形象与鼓舞同僚的作用。
  - 说明个人性格评价不能单独解释社会声名。
  assessment: 教材一面描述红色男爵冷酷自负，一面描述其鼓舞士气。这两种叙述为什么可以同时成立？
- id: KP-SUC-107
  title: 后续人生事件可能改变英雄叙事的延续
  difficulty: 进阶
  prerequisites:
  - KP-SUC-104
  objectives:
  - 比较红色男爵早逝与方克后续政治、飞行经历对声誉叙事的不同影响。
  - 避免把教材关于没有阵亡的说法理解为行动建议。
  assessment: 教材为何认为红色男爵早逝有助于维持神话，而方克继续生活后的事件使形象更复杂？
- id: KP-SUC-108
  title: 曾经获得高度认可不保证长期被记住
  difficulty: 进阶
  prerequisites:
  - KP-SUC-082
  - KP-SUC-107
  objectives:
  - 用方克战时荣誉和当选议员的经历说明其并非从未成功。
  - 区分当时认可与后世记忆。
  assessment: “方克后来被遗忘，所以他在世时从未得到社会认可”错在哪里？列举教材证据。
- id: KP-SUC-109
  title: 公众参与创造英雄神话而非只是被动记录表现
  difficulty: 进阶
  prerequisites:
  - KP-SUC-104
  - KP-SUC-105
  objectives:
  - 说明公众如何借回应人物表现实现自身的集体目的。
  - 将英雄声名解释为人物表现与社会需求共同参与的结果。
  assessment: “红色男爵的神话完全由他个人创造”遗漏了谁的作用？这些参与者希望实现什么目的？
- id: KP-SUC-110
  title: 专业成功不要求被普通公众辨认
  difficulty: 入门
  prerequisites:
  - KP-SUC-089
  objectives:
  - 用诺贝尔奖得主画像的案例说明专业认可与公众辨认的区别。
  - 判断一个不被圈外人认识的人是否仍可获得高度成功。
  assessment: 作者无法认出诺贝尔奖得主画像，为什么不妨碍这些人被判定为成功者？
- id: KP-SUC-111
  title: 名气是认可越出职业网络后的现象
  difficulty: 入门
  prerequisites:
  - KP-SUC-110
  objectives:
  - 依据教材说明名气与职业领域内成功的界限。
  - 判断红色男爵进入美国动画是否构成跨领域知名的证据。
  assessment: 为什么红色男爵死后几十年仍出现于美国卡通片，不只说明其在军事史领域获得认可？
- id: KP-SUC-112
  title: 知道一个人物不等于理解其专业贡献
  difficulty: 入门
  prerequisites:
  - KP-SUC-111
  objectives:
  - 用纳博科夫和爱因斯坦的例子区分人物辨认与贡献理解。
  - 识别圈外认知对复杂成就的简化。
  assessment: 能认出爱因斯坦却说不清其贡献，或只知道纳博科夫写过《洛丽塔》，分别揭示了名气的什么特征？
- id: KP-SUC-113
  title: 名气形成后关注对象可能从表现转向人物本人
  difficulty: 进阶
  prerequisites:
  - KP-SUC-111
  objectives:
  - 说明教材所述对人物本人的欣赏超过对未来表现关注的变化。
  - 区分关注作品表现与关注人物身份。
  assessment: 按教材解释，当公众对一个人本身的欣赏比其未来能力表现更重要时，社会认可发生了什么变化？
- id: KP-SUC-114
  title: 名气是杰出成功的罕见附加品而非必需条件
  difficulty: 入门
  prerequisites:
  - KP-SUC-110
  - KP-SUC-111
  objectives:
  - 说明成功与名气为何不能互换使用。
  - 举出教材中成功而不为圈外人熟知的人物类型。
  assessment: 用诺贝尔奖得主与红色男爵比较，解释为什么判断成功时不应要求人人知晓。
- id: KP-SUC-115
  title: 万神殿项目用维基百科语言种类数操作化名气
  difficulty: 进阶
  prerequisites:
  - KP-SUC-111
  objectives:
  - 说明项目以跨领域、跨语言知名为依据的测量思路。
  - 指出维基百科语言种类数测量的是名气而非专业能力。
  assessment: 为什么万神殿项目使用人物维基百科页面的语言种类数，而不是击落飞机数量或获奖数量？
- id: KP-SUC-116
  title: 名气数据库的入选门槛界定了可见样本
  difficulty: 进阶
  prerequisites:
  - KP-SUC-115
  objectives:
  - 复述万神殿项目至少25种语言的入选条件。
  - 区分未达到数据库门槛与没有专业成就。
  assessment: 按教材所述规则，只有24种语言页面的人是否入选？未入选是否足以证明其没有成功？
- id: KP-SUC-117
  title: 解释名气排名必须注明筛选群体
  difficulty: 进阶
  prerequisites:
  - KP-SUC-115
  objectives:
  - 区分按出生年份、出生地点、职业和其他群体条件得到的排名。
  - 将教材检索结果改写为带有明确范围的陈述。
  assessment: “松尾芭蕉最著名”与“松尾芭蕉是教材所述1644年出生者中最著名的人”有何区别？用红色男爵的多项排名再作说明。
- id: KP-SUC-118
  title: 不同网络指标呈现人物认知差异的不同方面
  difficulty: 进阶
  prerequisites:
  - KP-SUC-075
  - KP-SUC-115
  - KP-SUC-116
  objectives:
  - 区分谷歌点击率、维基百科语言种类数和浏览量。
  - 用红色男爵与方克的万神殿记录补充此前的认知差异比较。
  assessment: 红色男爵拥有43种语言页面、超过800万浏览量且进入排名，方克未入选。这些证据说明什么？为什么不能将三类指标当成同一个数值？
- id: KP-SUC-119
  title: 声誉的授予者决定声誉能否成立
  difficulty: 进阶
  prerequisites:
  - KP-SUC-089
  objectives:
  - 解释亚里士多德关于声誉取决于授予者而非接受者的观点。
  - 将该观点与成功的集体性定义对应起来。
  assessment: 把“声誉取决于授予者而不是接受者”改写成关于个人表现与社会回应的表述。
- id: KP-SUC-120
  title: 依赖他人授予使声誉成为不可靠的幸福来源
  difficulty: 进阶
  prerequisites:
  - KP-SUC-119
  objectives:
  - 根据教材说明声誉为什么被视为不可靠的幸福。
  - 指出声誉接受者无法完全控制的环节。
  assessment: 亚里士多德为什么把获得声誉视为不可靠的幸福？回答须联系声誉由谁授予。
- id: KP-SUC-121
  title: 成功具有集体性并不取消表现对持久成功的重要性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-090
  - KP-SUC-119
  objectives:
  - 解释能力表现对不朽成功至关重要与成功由集体回应形成并不矛盾。
  - 纠正网络作用意味着无须表现的推论。
  assessment: 教材既强调网络又强调能力表现对不朽成功至关重要，应如何同时保留这两个判断？
- id: KP-SUC-122
  title: 名气可能脱离成就、内涵和正面评价
  difficulty: 进阶
  prerequisites:
  - KP-SUC-111
  - KP-SUC-115
  objectives:
  - 用万神殿中的特别名人和罪犯类别说明知名不等于有卓越贡献。
  - 区分认知广度、成就水平与道德赞许。
  assessment: 万神殿包含罪犯，以及教材所列部分选美冠军、社会名流和女继承人，这为什么提醒读者不能把知名度排名当作贡献或品德排名？
- id: KP-SUC-123
  title: 杰出成就未获回报时应分别检验表现与社会回应
  difficulty: 挑战
  prerequisites:
  - KP-SUC-086
  - KP-SUC-089
  - KP-SUC-103
  - KP-SUC-121
  objectives:
  - 将成就、发现、认可和传播分别列为案例分析对象。
  - 解释为什么既不能用未成功否定成就，也不能用集体性否定努力。
  assessment: 面对一位表现出色却未获回报的人，分别列出需要核查的表现证据与社会回应证据，并指出两种应避免的极端归因。
- id: KP-SUC-124
  title: 罗马尼亚式精英教育以考试分数作为主要筛选标准
  difficulty: 入门
  prerequisites: []
  objectives:
  - 能说明罗马尼亚式精英教育中入学筛选主要依据哪些成绩。
  - 能判断课外活动、平时成绩和论文在该类录取中的相对重要性。
  assessment: 给出一个包含考试分数、课外活动和论文经历的申请案例，判断哪些信息会直接决定录取，并说明理由。
- id: KP-SUC-125
  title: 高选择性学校通过入学考试形成学生梯队
  difficulty: 入门
  prerequisites: []
  objectives:
  - 能解释通过率较低的入学考试如何形成学校之间的学生层级。
  - 能根据录取线判断学生进入不同学校梯队的可能结果。
  assessment: 给出三所学校及其录取条件，要求学生按筛选严格程度排列学校梯队。
- id: KP-SUC-126
  title: 美国大学录取同时考察多种申请材料
  difficulty: 入门
  prerequisites: []
  objectives:
  - 能列举美国大学录取中涉及的生活经历文章、教师推荐信、面试和课外活动。
  - 能区分申请必需材料与用于展示个人特长的材料。
  assessment: 将给定申请材料分类为生活经历、他人评价、面试表现和课外活动四类。
- id: KP-SUC-127
  title: 美国大学录取规则具有主观性和不可预测性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-126
  objectives:
  - 能指出美国大学录取规则中存在模糊、主观和难以预测的特点。
  - 能解释为什么仅凭平时成绩和SAT难以准确预测录取结果。
  assessment: 给出两名成绩相近但经历不同的申请人，要求学生说明为什么不能仅依据成绩预测结果。
- id: KP-SUC-128
  title: 研究成功问题应先从能力表现可单独测量的领域入手
  difficulty: 入门
  prerequisites: []
  objectives:
  - 能说明选择竞技体育作为研究对象的原因。
  - 能区分“能力表现可测量”和“成功结果可解释”两个研究问题。
  assessment: 给出体育、艺术和团队管理三个领域，要求学生判断哪个更适合作为精确研究能力表现的起点，并说明依据。
- id: KP-SUC-129
  title: 网球比赛结果提供了标准化的能力表现数据
  difficulty: 入门
  prerequisites:
  - KP-SUC-128
  objectives:
  - 能说明职业网球比赛如何记录选手表现。
  - 能解释比赛结果为什么能够转化为可比较的数据。
  assessment: 根据给出的比赛胜负和积分记录，判断哪些数据可以用于比较选手表现。
- id: KP-SUC-130
  title: 网球排名由比赛积分的相对高低决定
  difficulty: 入门
  prerequisites:
  - KP-SUC-129
  objectives:
  - 能说明大满贯冠军和早期出局者获得积分不同。
  - 能根据积分高低判断选手的相对排名变化。
  assessment: 给出两名选手的比赛积分，要求学生判断谁的排名更高以及原因。
- id: KP-SUC-131
  title: 网球积分会按周更新并反映近期相对表现
  difficulty: 入门
  prerequisites:
  - KP-SUC-130
  objectives:
  - 能说明职业网球积分的更新周期。
  - 能解释持续比赛结果如何影响选手的相对排名。
  assessment: 给出连续两周的积分变化，要求学生计算或判断排名变化。
- id: KP-SUC-132
  title: 能力表现指标与成功指标是两个不同概念
  difficulty: 进阶
  prerequisites:
  - KP-SUC-129
  objectives:
  - 能区分“比赛中表现多好”和“在社会上取得多大成功”。
  - 能分别为能力表现和成功提出一个可观察指标。
  assessment: 将比赛积分、赞助收入、维基百科浏览量和排名分别归入能力表现指标或成功指标。
- id: KP-SUC-133
  title: 成功涉及他人的认可和认知
  difficulty: 进阶
  prerequisites:
  - KP-SUC-132
  objectives:
  - 能复述成功与“我们”的认知和认可相关的观点。
  - 能用一个案例说明同样的能力表现可能因他人认知不同而产生不同成功结果。
  assessment: 给出两名表现相近但公众关注度不同的选手，要求学生指出成功差异涉及的社会认知因素。
- id: KP-SUC-134
  title: 顶尖运动员的主要收入来源是赞助
  difficulty: 入门
  prerequisites:
  - KP-SUC-133
  objectives:
  - 能说明顶尖运动员收入中赞助所占的重要地位。
  - 能区分比赛奖金或球场表现与品牌赞助收入。
  assessment: 给出运动员收入构成表，要求学生判断哪一项属于赞助收入及其商业意义。
- id: KP-SUC-135
  title: 粉丝基础会影响运动员的赞助价值
  difficulty: 进阶
  prerequisites:
  - KP-SUC-134
  objectives:
  - 能说明广告商为什么关注运动员的粉丝基础。
  - 能解释粉丝群如何成为赞助规模的决定性因素。
  assessment: 比较两名比赛表现相近但粉丝数量不同的选手，预测谁更可能获得大额赞助并说明理由。
- id: KP-SUC-136
  title: 可见度是能力表现转化为社会成功的中间因素
  difficulty: 进阶
  prerequisites:
  - KP-SUC-133
  - KP-SUC-135
  objectives:
  - 能解释“可见度”在比赛表现、公众认知和赞助之间的作用。
  - 能根据案例判断一次胜利可能如何提高选手的社会关注度。
  assessment: 绘制“比赛胜利—公众关注—粉丝基础—赞助收入”的因果链。
- id: KP-SUC-137
  title: 维基百科点击量可以作为运动员可见度的代理指标
  difficulty: 进阶
  prerequisites:
  - KP-SUC-136
  objectives:
  - 能说明使用维基百科页面访问量测量公众关注度的方法。
  - 能解释为什么需要排除婚姻、离婚等与研究问题无关的信息。
  assessment: 给出一个运动员页面访问量数据集，要求学生识别可用于测量可见度的变量并排除无关变量。
- id: KP-SUC-138
  title: 研究可见度时需要限定观察时期和访问类型
  difficulty: 进阶
  prerequisites:
  - KP-SUC-137
  objectives:
  - 能说明统计特定时期页面点击量的必要性。
  - 能按研究目的筛选读者访问类型数据。
  assessment: 给出跨越多个赛季的访问量数据，要求学生选择与某次比赛相关的观察窗口。
- id: KP-SUC-139
  title: 胜负记录可以用于建立可见度预测公式
  difficulty: 挑战
  prerequisites:
  - KP-SUC-129
  - KP-SUC-137
  objectives:
  - 能说明建立可见度预测公式所需的比赛记录和访问量数据。
  - 能概述从胜负场次到可见度预测结果的建模步骤。
  assessment: 根据给出的比赛胜负、积分和访问量数据，设计一个预测可见度的变量表和基本计算流程。
- id: KP-SUC-140
  title: 预测模型必须用真实数据检验准确性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-139
  objectives:
  - 能解释将预测可见度与真实可见度比较的目的。
  - 能根据预测值和真实值的接近程度判断模型是否具有解释力。
  assessment: 给出模型预测值和实际访问量，要求学生判断模型预测是否一致并指出偏差。
- id: KP-SUC-141
  title: 网球表现模型可以预测低流量周期和伤病低谷
  difficulty: 挑战
  prerequisites:
  - KP-SUC-140
  objectives:
  - 能根据比赛表现数据识别可见度下降的低谷时期。
  - 能解释伤病等导致比赛减少的情况如何反映在关注度数据中。
  assessment: 给出一名选手的比赛和访问量时间序列，要求学生标出低流量周期并提出与伤病相关的解释。
- id: KP-SUC-142
  title: 爆冷击败名将会造成关注度峰值
  difficulty: 进阶
  prerequisites:
  - KP-SUC-140
  objectives:
  - 能识别黑马击败名将这一事件的关注度特征。
  - 能解释突发比赛结果为什么可能带来短期可见度峰值。
  assessment: 比较常规胜利和爆冷胜利的访问量变化，判断哪种更可能产生峰值。
- id: KP-SUC-143
  title: 在网球领域，强大的运动能力是成功可见度的重要解释因素
  difficulty: 进阶
  prerequisites:
  - KP-SUC-141
  - KP-SUC-142
  objectives:
  - 能说明研究如何从表现预测可见度的结果推断运动能力与成功之间的关系。
  - 能用网球案例解释“苦练才有回报”的适用范围。
  assessment: 根据研究结果判断“强运动能力是否能解释网球成功”，并指出结论适用的领域。
- id: KP-SUC-144
  title: 能力表现是律师获得委托的重要基础
  difficulty: 入门
  prerequisites: []
  objectives:
  - 能说明律师需要以扎实的专业知识支撑职业表现。
  - 能判断缺乏坚实知识是否会削弱律师吸引委托人的能力。
  assessment: 给出两名律师的专业知识和宣传材料，要求学生判断哪一项是获得委托的基础。
- id: KP-SUC-145
  title: 建筑师的能力表现同时依赖结构基础和设计洞察力
  difficulty: 入门
  prerequisites: []
  objectives:
  - 能列举建筑师能力表现所需的结构工程基础和设计洞察力。
  - 能解释单一能力不足会如何限制建筑项目质量。
  assessment: 分析一个建筑方案，指出其中属于结构基础或设计洞察力的表现。
- id: KP-SUC-146
  title: 科技产品的市场轰动需要较少明显瑕疵
  difficulty: 入门
  prerequisites: []
  objectives:
  - 能说明产品缺陷数量会影响产品的市场表现。
  - 能判断一个产品是否具备形成市场轰动的基本表现条件。
  assessment: 比较两个功能相近但瑕疵数量不同的产品，预测其市场反响并说明理由。
- id: KP-SUC-147
  title: 精英大学的高毕业收入不等于大学造成了全部收入差异
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 能描述精英大学毕业生与其他大学毕业生的平均收入差异。
  - 能提出“入学前能力差异”对收入差异解释的可能性。
  assessment: 给出不同大学毕业生收入数据，要求学生区分相关关系和因果关系。
- id: KP-SUC-148
  title: 精英大学毕业生收入分布的顶端差异更明显
  difficulty: 进阶
  prerequisites:
  - KP-SUC-147
  objectives:
  - 能比较平均收入和收入顶端10%的收入差异。
  - 能说明观察收入分布不同位置对判断教育回报的意义。
  assessment: 根据平均收入和顶端10%收入数据，判断哪一组差异更大。
- id: KP-SUC-149
  title: 大学排名差异不能单独预测学生未来收入
  difficulty: 进阶
  prerequisites:
  - KP-SUC-147
  objectives:
  - 能根据学校排名和收入研究结果判断排名的预测边界。
  - 能说明学生个人能力、抱负和协作能力对未来收入的作用。
  assessment: 给出两所排名不同的学校及学生个人特征，要求学生判断能否仅凭排名预测收入。
- id: KP-SUC-150
  title: 波士顿拉丁高中通过考试筛选学生
  difficulty: 入门
  prerequisites:
  - KP-SUC-125
  objectives:
  - 能说明波士顿拉丁高中属于公立但需要考试入学的学校。
  - 能解释考试筛选与学校学生整体成绩之间的关系。
  assessment: 根据学校是否考试招生和学生成绩数据，判断学校是否具有筛选机制。
- id: KP-SUC-151
  title: 波士顿地区学校梯队对应不同的入学门槛
  difficulty: 入门
  prerequisites:
  - KP-SUC-150
  objectives:
  - 能按入学考试要求排列波士顿拉丁高中、拉丁学院、奥布莱特数理高级中学和免试公立学校。
  - 能说明入学门槛不同会形成学生成绩梯度。
  assessment: 给出四所学校的入学条件，要求学生排序并预测学生平均SAT差异。
- id: KP-SUC-152
  title: 不同学校梯队呈现对应的SAT成绩梯度
  difficulty: 入门
  prerequisites:
  - KP-SUC-151
  objectives:
  - 能比较不同学校梯队的SAT平均成绩位置。
  - 能从成绩梯度推断学校在招生时筛选了不同水平的学生。
  assessment: 根据各校SAT分位位置，判断哪所学校的学生入学筛选最严格。
- id: KP-SUC-153
  title: 断点研究通过比较录取线两侧学生识别学校因果作用
  difficulty: 挑战
  prerequisites:
  - KP-SUC-150
  objectives:
  - 能说明断点研究比较刚过录取线和刚好落榜学生的基本逻辑。
  - 能解释录取线两侧学生为什么具有较强可比性。
  assessment: 给出录取分数线及两侧学生数据，要求学生指出研究中的处理组、对照组和断点。
- id: KP-SUC-154
  title: 录取线附近学生的成绩和潜能通常难以区分
  difficulty: 进阶
  prerequisites:
  - KP-SUC-153
  objectives:
  - 能说明刚过线与差几分落榜学生在成绩和潜能上的相似性。
  - 能解释这种相似性为什么有助于比较学校录取的影响。
  assessment: 对两组录取线附近学生的先前成绩进行比较，判断是否适合进行因果比较。
- id: KP-SUC-155
  title: 录取与落榜学生的后续表现可以检验学校培养效应
  difficulty: 挑战
  prerequisites:
  - KP-SUC-153
  - KP-SUC-154
  objectives:
  - 能列举用于比较后续表现的PSAT、SAT、预修课程分数和毕业表现。
  - 能根据后续结果判断录取学校是否产生明显培养差异。
  assessment: 给出录取生和落榜生的后续成绩，要求学生判断是否存在学校造成的成绩差异。
- id: KP-SUC-156
  title: 高选择性学校的高平均成绩主要来自学生筛选
  difficulty: 进阶
  prerequisites:
  - KP-SUC-150
  - KP-SUC-152
  - KP-SUC-155
  objectives:
  - 能解释高选择性学校为什么整体成绩更高。
  - 能区分“筛选优秀学生”和“把普通学生培养优秀”两种机制。
  assessment: 给出一所学校的招生数据和毕业数据，要求学生判断高成绩更符合筛选机制还是培养机制。
- id: KP-SUC-157
  title: 学生可以把学校造就成名校
  difficulty: 进阶
  prerequisites:
  - KP-SUC-156
  objectives:
  - 能说明学生先有的能力如何形成学校的高成绩和高声誉。
  - 能解释学校声誉可能是学生群体特征的结果。
  assessment: 根据招生选择性和学生成绩数据，判断“学校造就学生”还是“学生造就学校”更符合证据。
- id: KP-SUC-158
  title: 不同国家和城市可能重复出现学校筛选效应
  difficulty: 进阶
  prerequisites:
  - KP-SUC-156
  objectives:
  - 能指出纽约、罗马尼亚和匈牙利等地也观察到类似结果。
  - 能解释跨地区重复结果对学校筛选结论的支持作用。
  assessment: 给出多个地区的学校数据，要求学生判断是否存在共同的筛选模式。
- id: KP-SUC-159
  title: 大学版比较研究可以检验精英大学的长期收益
  difficulty: 挑战
  prerequisites:
  - KP-SUC-156
  objectives:
  - 能说明比较被精英大学录取但就读较低档大学学生的研究设计。
  - 能判断这种比较如何减少学生原有能力差异的影响。
  assessment: 设计一个比较精英大学和普通大学长期收入的研究分组方案。
- id: KP-SUC-160
  title: 被精英大学录取但选择普通大学的学生也可能取得相近收入
  difficulty: 进阶
  prerequisites:
  - KP-SUC-159
  objectives:
  - 能复述研究中精英大学录取者在较低档大学就读后的收入结果。
  - 能据此判断大学名称对长期收入的影响边界。
  assessment: 给出精英大学录取者的不同就读选择及收入数据，要求学生判断是否存在显著收入差异。
- id: KP-SUC-161
  title: 抱负是解释大学选择与长期成功关系的隐藏变量
  difficulty: 挑战
  prerequisites:
  - KP-SUC-160
  objectives:
  - 能说明抱负如何影响申请学校、个人努力和未来收入。
  - 能解释为什么分析大学效应时需要考虑学生申请过的最好大学。
  assessment: 根据学生申请学校、SAT、班级排名和收入数据，指出可能被遗漏的抱负变量。
- id: KP-SUC-162
  title: 申请过的最好大学可以作为抱负的观察线索
  difficulty: 进阶
  prerequisites:
  - KP-SUC-161
  objectives:
  - 能说明申请过的最好大学与学生抱负之间的关系。
  - 能解释即使未被录取，申请行为仍可能包含关于抱负的信息。
  assessment: 比较申请哈佛但被拒和未申请哈佛的学生，判断申请行为可提供什么信息。
- id: KP-SUC-163
  title: 抱负可以定义为个人认为自己能够达到的目标
  difficulty: 入门
  prerequisites:
  - KP-SUC-161
  objectives:
  - 能用自己的话定义抱负。
  - 能根据案例判断一个目标是否体现申请人的抱负水平。
  assessment: 给出多个学生目标和行为，要求学生判断哪些内容体现了较高抱负。
- id: KP-SUC-164
  title: 能力表现与抱负共同影响子女的成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-163
  objectives:
  - 能说明能力表现和抱负在成功中的共同作用。
  - 能根据案例判断只有能力或只有抱负时可能出现的限制。
  assessment: 比较高能力低抱负、高抱负低能力和二者都高的三类案例，预测其成功可能性并说明依据。
- id: KP-SUC-165
  title: 信心和自信需要与杰出的能力表现匹配
  difficulty: 进阶
  prerequisites:
  - KP-SUC-164
  objectives:
  - 能说明信心和自信对成功选择的作用。
  - 能判断脱离能力表现的过度自信为什么可能不利。
  assessment: 分析两名能力相近但自信程度不同的学生申请案例，判断其抱负是否与能力匹配。
- id: KP-SUC-166
  title: 鼓励弱势族群申请精英大学可能带来较大收益
  difficulty: 进阶
  prerequisites:
  - KP-SUC-164
  objectives:
  - 能指出非裔、拉美裔和第一代移民学生进入精英大学可能获得的显著益处。
  - 能解释抱负如何影响弱势学生接触高回报教育机会。
  assessment: 给出不同背景学生的申请选择，要求学生判断哪类学生可能因申请精英大学而获得更大机会收益。
- id: KP-SUC-167
  title: 大学排名会随时间变化
  difficulty: 入门
  prerequisites: []
  objectives:
  - 能说明大学排名不是永久固定的属性。
  - 能根据不同时期排名判断学校相对位置的变化。
  assessment: 给出一所大学两个时期的排名，要求学生计算或描述其排名变化。
- id: KP-SUC-168
  title: 大学排名变化相对于学生自身能力的影响较小
  difficulty: 进阶
  prerequisites:
  - KP-SUC-149
  - KP-SUC-167
  objectives:
  - 能说明排名变化与学生能力表现相比为何影响较小。
  - 能在大学选择案例中优先识别学生能力和抱负因素。
  assessment: 给出学校排名变化和学生个人表现数据，要求学生判断哪类因素更可能影响长期结果。
- id: KP-SUC-169
  title: 抱负和成就可以扩大教育竞争的公平性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-164
  - KP-SUC-166
  objectives:
  - 能解释抱负和个人成就如何削弱学校名称对成功的限制。
  - 能用案例说明不同学校背景的学生仍可能取得相近结果。
  assessment: 比较不同大学毕业生的能力、抱负和收入，判断哪些因素支持更公平的竞争。
- id: KP-SUC-170
  title: 网球和学校成绩属于能力表现较易测量的领域
  difficulty: 入门
  prerequisites:
  - KP-SUC-130
  - KP-SUC-155
  objectives:
  - 能列举网球和学校成绩中可用于比较表现的明确指标。
  - 能说明这两个领域为什么较少存在个人表现评价争议。
  assessment: 将网球积分、学校成绩和模糊的社会声誉指标进行比较，判断哪些属于较精确的表现指标。
- id: KP-SUC-171
  title: 只有在能力表现可测量时才能检验表现与成功的关系
  difficulty: 进阶
  prerequisites:
  - KP-SUC-132
  - KP-SUC-170
  objectives:
  - 能说明测量能力表现是研究其与长期成功关系的前提。
  - 能判断一个领域是否具备进行定量比较的基本条件。
  assessment: 给出多个职业领域的评价方式，要求学生判断哪些领域适合建立表现与成功的定量关系。
- id: KP-SUC-172
  title: 多数领域缺乏像网球积分一样精准的评价指标
  difficulty: 入门
  prerequisites:
  - KP-SUC-171
  objectives:
  - 能说明能力表现测量在多数领域面临的普遍限制。
  - 能区分精确记录的客观结果与不完整的综合评价。
  assessment: 给出几个职业的评价数据，要求学生指出哪些领域缺少统一、精确和可重复的表现指标。
- id: KP-SUC-173
  title: 足球中的射门和助攻容易统计
  difficulty: 入门
  prerequisites: []
  objectives:
  - 能列举足球中容易直接记录的个人数据。
  - 能区分可直接计数的动作和难以单独归因的团队贡献。
  assessment: 将足球行为分为可直接统计和难以直接统计两类。
- id: KP-SUC-174
  title: 集体运动中的个人贡献难以科学比较
  difficulty: 进阶
  prerequisites:
  - KP-SUC-173
  objectives:
  - 能说明足球个人表现受到队友、对手和比赛结果影响的原因。
  - 能识别团队运动中个人贡献测量的主要困难。
  assessment: 分析一场足球比赛，指出哪些个人贡献无法仅凭进球和助攻判断。
- id: KP-SUC-175
  title: 足球赛后评分者之间可能出现严重分歧
  difficulty: 进阶
  prerequisites:
  - KP-SUC-174
  objectives:
  - 能说明足球赛后评分中存在评价者之间的分歧。
  - 能解释评分分歧反映出个人表现测量的不稳定性。
  assessment: 给出多名评委对同一球员的评分，要求学生计算分歧并判断评分可靠性。
- id: KP-SUC-176
  title: 足球防守球员的评分会受到球队整体结果影响
  difficulty: 进阶
  prerequisites:
  - KP-SUC-174
  objectives:
  - 能说明防守球员评分可能依赖球队整体表现、进球数和净胜球。
  - 能判断这种依赖为什么会削弱个人表现评分的独立性。
  assessment: 比较同样完成多次防守动作但球队胜负不同的球员评分，识别团队结果的影响。
- id: KP-SUC-177
  title: 防守球员的大量有效动作容易被评价者忽略
  difficulty: 进阶
  prerequisites:
  - KP-SUC-174
  objectives:
  - 能列举阻截、成功防守过人、协防和头球争顶等防守动作。
  - 能解释90分钟内大量动作为什么难以全部进入赛后印象。
  assessment: 根据比赛记录判断哪些防守贡献可能被传统赛后评分遗漏。
- id: KP-SUC-178
  title: 输球球队中的优秀球员也可能取得个人进球
  difficulty: 入门
  prerequisites:
  - KP-SUC-174
  objectives:
  - 能说明球队输球与个人进球可以同时发生。
  - 能判断球队最终结果是否足以评价进球球员的个人能力。
  assessment: 给出输球但进球的球员案例，要求学生判断球队结果和个人表现是否完全一致。
- id: KP-SUC-179
  title: 队友创造机会的差异会影响球员进球数
  difficulty: 进阶
  prerequisites:
  - KP-SUC-174
  objectives:
  - 能解释队友是否创造助攻机会会影响球员进球数量。
  - 能判断进球数较少是否一定说明射手能力较弱。
  assessment: 比较两名前锋获得的助攻机会和进球数，判断进球差异是否可完全归因于个人能力。
- id: KP-SUC-180
  title: 明星球员的突出表现难以区分个人作用与团队作用
  difficulty: 进阶
  prerequisites:
  - KP-SUC-174
  objectives:
  - 能说明明星球员表现中存在个人独力发挥和团队协作两种可能解释。
  - 能指出仅凭比赛结果无法区分这两种解释。
  assessment: 分析一名明星球员带队获胜的案例，列出需要补充哪些数据才能区分个人和团队作用。
- id: KP-SUC-181
  title: 球员转入弱队后表现变弱可能源于团队环境
  difficulty: 挑战
  prerequisites:
  - KP-SUC-174
  objectives:
  - 能解释球队实力变化如何影响球员获得机会和完成表现。
  - 能判断转队后表现下降是否足以证明球员个人能力下降。
  assessment: 给出球员转入弱队前后的比赛数据，要求学生区分个人能力变化和团队环境影响。
- id: KP-SUC-182
  title: 团体中测量并奖励每位成员比一对一运动复杂
  difficulty: 进阶
  prerequisites:
  - KP-SUC-129
  - KP-SUC-174
  objectives:
  - 能比较一对一运动和团体运动在个人表现测量上的复杂程度。
  - 能说明团队互动、机会分配和共同结果为什么增加评价难度。
  assessment: 对比网球和足球的表现评价方案，指出足球需要处理的额外变量。
- id: KP-SUC-183
  title: 胜负清楚不代表个人表现容易测评
  difficulty: 进阶
  prerequisites:
  - KP-SUC-182
  objectives:
  - 能区分团队比赛结果的清晰性与个人贡献测量的清晰性。
  - 能说明足球中胜负明确但个人高低分仍可能难以界定。
  assessment: 给出一场胜负明确但个人评分分歧很大的比赛，要求学生解释两种结论为何可以同时成立。
- id: KP-SUC-184
  title: 缺乏精确个人表现指标时需要研究决定胜负的其他因素
  difficulty: 挑战
  prerequisites:
  - KP-SUC-183
  objectives:
  - 能提出“个人高分低分难界定时，什么决定胜负”这一研究问题。
  - 能说明该问题与能力表现不可度量领域的研究方向相连。
  assessment: 针对一个缺乏个人表现指标的团队领域，提出一个可检验的胜负决定因素问题。
- id: KP-SUC-185
  title: 网络数据可以帮助研究难以直接测量的成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-137
  - KP-SUC-184
  objectives:
  - 能说明网络访问数据如何补充传统表现评价。
  - 能举例说明网络可见度在研究公众认知中的作用。
  assessment: 为一个个人表现难以直接评分的领域设计一个基于网络访问量的成功代理指标。
- id: KP-SUC-186
  title: 用相近起点的对照案例识别成功差异
  difficulty: 入门
  prerequisites: []
  objectives:
  - 列出SAMO两位创作者在起步时间、地点和早期作品上的相似条件。
  - 区分案例中的艺术造诣差异与社会网络差异。
  assessment: 根据迪亚兹与巴斯奎特的经历，指出教材用哪些相似条件构成对照，以及用什么因素解释两人的成功分化。
- id: KP-SUC-187
  title: 将已有作品转化为建立关系的接触点
  difficulty: 入门
  prerequisites: []
  objectives:
  - 解释巴斯奎特兜售手绘明信片如何成为接触沃霍尔的机会。
  - 为给定创作情境设计一个以作品开启交往的行动。
  assessment: 说明手绘明信片交易在案例中除了带来销售收入，还发挥了什么作用，并提出一个同类行动。
- id: KP-SUC-188
  title: 持续维护关系使初次接触形成长期联系
  difficulty: 入门
  prerequisites:
  - KP-SUC-187
  objectives:
  - 区分初次接触与持续关系。
  - 指出巴斯奎特与沃霍尔的案例中关系延续的教学意义。
  assessment: 比较“完成一次交易后不再联系”与“交易后持续保持联系”，说明两者在网络建设上的区别。
- id: KP-SUC-189
  title: 进入相关活动场域以拓展关系
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明巴斯奎特如何在并非艺术学校学生的情况下结识艺术圈人物。
  - 从给定情境中识别能够增加相关接触的活动场域。
  assessment: 根据巴斯奎特在艺术学校周边活动并结识凯斯·哈林的经历，提出一种不依赖正式成员身份的接触途径。
- id: KP-SUC-190
  title: 媒体曝光可以由人际关系引入
  difficulty: 入门
  prerequisites: []
  objectives:
  - 复述巴斯奎特通过电视制作人获得露面机会的过程。
  - 解释关系如何把作品带给更广泛的受众。
  assessment: 画出“结识制作人—获得电视露面—提升知名度”的过程，并说明其中关系发挥的作用。
- id: KP-SUC-191
  title: 人脉广泛的中介可以连接高价值展示机会
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 识别科尔特斯在巴斯奎特成功过程中的连接作用。
  - 解释中介如何把艺术家带入原本难以进入的展示场合。
  assessment: 根据科尔特斯帮助巴斯奎特上电视、与沃霍尔同展的经历，指出他连接了哪些参与者和机会。
- id: KP-SUC-192
  title: 艺术价值由多类参与者组成的网络共同形成
  difficulty: 入门
  prerequisites: []
  objectives:
  - 列出教材所述艺术价值网络中的主要参与者。
  - 说明这些参与者如何共同影响作品的认可。
  assessment: 将馆长、艺术史学家、馆主、交易商、拍卖行和收藏家放入一张关系图，说明作品价值为何不能只从作者与买家之间理解。
- id: KP-SUC-193
  title: 艺术网络同时影响收藏准入、价格与公众注意
  difficulty: 入门
  prerequisites:
  - KP-SUC-192
  objectives:
  - 区分进入博物馆、获得价格与吸引观众三类结果。
  - 说明同一艺术网络如何影响这些结果。
  assessment: 对“进入馆藏”“愿意支付的金额”“排队观看的对象”分别说明其与艺术网络的关系。
- id: KP-SUC-194
  title: 成功是需要观察集体反应的现象
  difficulty: 进阶
  prerequisites:
  - KP-SUC-192
  objectives:
  - 区分个人能力表现与他人对表现作出的反应。
  - 在成功分析中补充个人所处的网络条件。
  assessment: 对“只分析巴斯奎特的绘画技巧就足以解释其成功”的说法作出判断，并依据教材补充必要的分析对象。
- id: KP-SUC-195
  title: 现成物可以通过观念性处理成为艺术表达
  difficulty: 入门
  prerequisites: []
  objectives:
  - 描述杜尚对小便斗实施的倒置、签名和命名处理。
  - 解释教材为何将《喷泉》的价值与其表达的思想联系起来。
  assessment: 根据《喷泉》的制作过程，说明它的艺术主张为何不能仅用手工制作难度解释。
- id: KP-SUC-196
  title: 标签、署名与展示环境改变物品的意义
  difficulty: 入门
  prerequisites:
  - KP-SUC-195
  objectives:
  - 指出《喷泉》案例中改变物品意义的背景条件。
  - 比较同一物品在日常环境与美术馆环境中的解释差异。
  assessment: 将同一件普通物品分别置于日常使用场景和署名展陈场景，说明教材认为哪些条件会改变人们对它的理解。
- id: KP-SUC-197
  title: 初次遭到机构拒绝不等于永久缺乏认可
  difficulty: 入门
  prerequisites: []
  objectives:
  - 对照《喷泉》最初遭拒展与后来受到推崇的结果。
  - 区分一次准入判断与长期历史评价。
  assessment: 用《喷泉》的经历评析“一次被展览机构拒绝就足以证明作品没有长期价值”的说法。
- id: KP-SUC-198
  title: 复制品的高价可以体现对思想与历史意义的认可
  difficulty: 进阶
  prerequisites:
  - KP-SUC-195
  objectives:
  - 识别约200万美元成交的《喷泉》是复制品这一事实。
  - 解释该成交为何不能仅归因于原件的物质独特性。
  assessment: 结合《喷泉》原件遗失、复制品成交及收藏家的解释，说明交易认可的价值对象是什么。
- id: KP-SUC-199
  title: 艺术缺少可客观计量价值的统一尺度
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明教材所说艺术价值难以客观衡量的含义。
  - 区分缺少统一计量尺度与没有市场价格。
  assessment: 解释为什么艺术品能够有明确成交价，同时仍被教材归入价值难以客观衡量的领域。
- id: KP-SUC-200
  title: 作者归属改变可以在作品不变时改变价值
  difficulty: 入门
  prerequisites:
  - KP-SUC-199
  objectives:
  - 比较《戴金盔的男子》归属变化前后的认可差异。
  - 用达·芬奇耶稣像案例说明作者归属作为背景线索的作用。
  assessment: 对照两幅画的归属变化，指出保持不变的对象与发生变化的信息，并解释价值变化与哪一项相关。
- id: KP-SUC-201
  title: 事件引发的公众关注可以改变作品地位
  difficulty: 入门
  prerequisites:
  - KP-SUC-199
  objectives:
  - 描述《蒙娜丽莎》失窃前后公众关注的变化。
  - 解释事件传播如何成为作品价值的背景条件。
  assessment: 根据1911年失窃及两年追寻的案例，说明画作本身不变时，哪些社会过程改变了它的地位。
- id: KP-SUC-202
  title: 成功第一定律的条件性表述
  difficulty: 进阶
  prerequisites:
  - KP-SUC-194
  - KP-SUC-199
  objectives:
  - 表述能力表现可衡量与难以衡量时成功驱动因素的差异。
  - 根据是否存在明确指标判断应重点考察哪类因素。
  assessment: 分别分析网球成绩与艺术作品认可，说明教材第一定律在两种情境下如何应用。
- id: KP-SUC-203
  title: 背景线索塑造感知并参与价格形成
  difficulty: 进阶
  prerequisites:
  - KP-SUC-196
  - KP-SUC-199
  objectives:
  - 识别展示地点、机构声望和标价等背景线索。
  - 解释这些线索为何会影响对同一作品的感知。
  assessment: 比较冰箱与美术馆、小镇馆与纽约现代艺术博物馆、50美元与500万美元三组线索，说明它们可能如何影响判断。
- id: KP-SUC-204
  title: 背景线索本身也由社会网络塑造
  difficulty: 进阶
  prerequisites:
  - KP-SUC-192
  - KP-SUC-203
  objectives:
  - 解释作品进入何种机构并非脱离网络的独立事件。
  - 将背景线索追溯到相关参与者的选择。
  assessment: 对一件在知名美术馆标高价展出的作品，说明哪些网络参与者的行动可能构成这些背景线索。
- id: KP-SUC-205
  title: 展览履历数据可以支持艺术职业轨迹研究
  difficulty: 入门
  prerequisites: []
  objectives:
  - 识别研究所用展览数据的时间跨度和主要覆盖对象。
  - 说明连续展览记录可以用于观察什么变化。
  assessment: 根据1980至2016年约50万名艺术家、14000多家美术馆和近8000家博物馆的数据，提出一个可由展览履历回答的问题。
- id: KP-SUC-206
  title: 拍卖交易数据提供艺术市场结果的观察入口
  difficulty: 入门
  prerequisites: []
  objectives:
  - 指出研究还使用了同期近300万件艺术品的拍卖信息。
  - 区分展览记录与拍卖记录所呈现的信息。
  assessment: 将“某艺术家在哪些机构展出”与“某件作品以何价成交”分别匹配到相应数据类型。
- id: KP-SUC-207
  title: 从隐蔽交易研究转向利用可获得的大规模记录
  difficulty: 进阶
  prerequisites:
  - KP-SUC-205
  - KP-SUC-206
  objectives:
  - 说明艺术市场信息不透明给研究带来的限制。
  - 解释Magnus所提供的数据为何使大规模网络分析成为可能。
  assessment: 对照依赖零散见闻与使用长期展览、拍卖记录两种研究方式，说明数据开放增加了什么分析可能。
- id: KP-SUC-208
  title: 艺术家与展览机构相互提供声望
  difficulty: 入门
  prerequisites:
  - KP-SUC-192
  objectives:
  - 分别说明艺术家和机构从展览合作中获得什么。
  - 指出相互信任在合作中的作用。
  assessment: 分别从艺术家与美术馆角度解释同一次展览的声望收益，并说明合作为何需要信任。
- id: KP-SUC-209
  title: 用艺术家流动关系构建机构网络
  difficulty: 进阶
  prerequisites:
  - KP-SUC-205
  objectives:
  - 将展览机构识别为网络中的节点。
  - 按艺术家从馆A到馆B的经历建立机构之间的连边。
  assessment: 给出三位艺术家的展览顺序，要求据此画出机构关系图，并解释每条连边的记录依据。
- id: KP-SUC-210
  title: 既往展览机构记录是后续接纳的判断线索
  difficulty: 进阶
  prerequisites:
  - KP-SUC-203
  - KP-SUC-209
  objectives:
  - 说明交易商如何使用既往收展记录评估艺术家。
  - 解释展览履历如何影响下一次展示机会。
  assessment: 根据两位艺术家的不同机构履历，说明交易商可能比较哪些信息，以及这种比较如何连接前后两次机会。
- id: KP-SUC-211
  title: 网络枢纽是艺术流动中的关键连接位置
  difficulty: 入门
  prerequisites:
  - KP-SUC-209
  objectives:
  - 识别教材列举的主要枢纽机构。
  - 根据连接关系区分枢纽与边缘机构。
  assessment: 在包含纽约现代艺术博物馆、古根海姆、高古轩及若干边缘馆所的示意图中，按连接结构识别枢纽并说明理由。
- id: KP-SUC-212
  title: 核心艺术机构通过跨地区连接形成网络
  difficulty: 入门
  prerequisites:
  - KP-SUC-211
  objectives:
  - 指出教材中美国与欧洲重要艺术机构的连接。
  - 说明艺术核心圈并非单一城市内部的结构。
  assessment: 用泰特、蓬皮杜、索菲亚王后艺术馆与美国机构的联系，说明艺术网络如何跨越地区边界。
- id: KP-SUC-213
  title: 进入枢纽可以打开后续重要展示通道
  difficulty: 进阶
  prerequisites:
  - KP-SUC-210
  - KP-SUC-211
  objectives:
  - 解释一次枢纽展示如何连接后续名馆展览。
  - 将展示通道扩大与作品价格上升联系起来。
  assessment: 根据教材的“成功旋转木马”描述，画出进入枢纽后机会扩展的过程，并指出其中的网络作用。
- id: KP-SUC-214
  title: 内部紧密而对外稀疏的机构群构成网络孤岛
  difficulty: 进阶
  prerequisites:
  - KP-SUC-209
  objectives:
  - 描述网络孤岛的内部与外部联系特征。
  - 解释内部往来频繁为何仍可能缺少向外发展的通道。
  assessment: 在两个内部同样紧密、但外部连边数量不同的机构群中，判断哪一个更符合教材所说的孤岛并说明原因。
- id: KP-SUC-215
  title: 边缘圈内循环可能限制职业发展范围
  difficulty: 进阶
  prerequisites:
  - KP-SUC-214
  objectives:
  - 识别在同一边缘机构群反复展出的轨迹。
  - 解释这种循环为何未必能带来向核心网络的迁移。
  assessment: 对一份多年在少数地方馆之间循环的展览履历，指出其网络限制，并区分展览次数增加与路径扩展。
- id: KP-SUC-216
  title: 地理邻近不等于网络接近
  difficulty: 入门
  prerequisites:
  - KP-SUC-211
  - KP-SUC-214
  objectives:
  - 区分物理距离与机构连接关系。
  - 用毗邻纽约现代艺术博物馆的小馆案例解释二者差异。
  assessment: 比较“距离名馆很近但没有往来”与“距离较远但有稳定流动联系”两种情况，指出哪一项更能反映教材中的网络接近。
- id: KP-SUC-217
  title: 展示渠道本身传递作品定位
  difficulty: 入门
  prerequisites:
  - KP-SUC-203
  - KP-SUC-211
  objectives:
  - 解释沃霍尔以迪奥销售渠道作比喻的含义。
  - 说明选择展示机构如何成为作品地位的信号。
  assessment: 根据“迪奥从不在伍尔沃斯卖正品”的比喻，解释艺术家为何需要关注作品进入什么展示渠道。
- id: KP-SUC-218
  title: 名家与名馆之间存在相互增强的声望回馈环
  difficulty: 进阶
  prerequisites:
  - KP-SUC-208
  objectives:
  - 分别指出名家提高名馆声望与名馆提高名家声望的方向。
  - 将两种作用连接成回馈环。
  assessment: 画出“名家作品—机构声望—艺术家名望”的循环，并解释为什么它能支持既有成功延续。
- id: KP-SUC-219
  title: 既有利益使市场参与者有动力维护成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-192
  - KP-SUC-218
  objectives:
  - 识别高价购入作品后持有者的保值动机。
  - 解释个人作品的持续成功如何与多方利益绑定。
  assessment: 以100万美元购入一件作品为情境，分别说明持有者及相关机构为何希望该艺术家的地位持续上升。
- id: KP-SUC-220
  title: 收藏与机构治理角色重叠可能影响市场行为
  difficulty: 进阶
  prerequisites:
  - KP-SUC-219
  objectives:
  - 识别收藏家同时担任机构董事的角色重叠。
  - 说明教材所述买回作品或参与竞价的保价动机。
  assessment: 分析一名收藏家兼董事在作品可能流拍时参与竞价的情境，指出其行动可能维护哪些既有利益。
- id: KP-SUC-221
  title: 缺少品质计量工具时价格可以被用来维持价值判断
  difficulty: 进阶
  prerequisites:
  - KP-SUC-199
  - KP-SUC-203
  - KP-SUC-219
  objectives:
  - 解释教材所述艺术市场坚持高标价的动机。
  - 区分标价、成交与客观品质证明。
  assessment: 对一件长期未售出却不降价的作品，依据教材解释保持标价的理由，并说明该标价能否单独证明品质。
- id: KP-SUC-222
  title: 艺术市场价值依赖作品所嵌入的网络背景
  difficulty: 进阶
  prerequisites:
  - KP-SUC-192
  - KP-SUC-204
  objectives:
  - 解释教材把名作脱离网络后比作旧货的用意。
  - 区分物质对象仍然存在与社会价值背景仍然存在。
  assessment: 说明“离开网络，名作如旧货售卖品”这一表述强调了什么依赖关系，并避免将其解释为画面或材料实际发生改变。
- id: KP-SUC-223
  title: 缺少客观价值尺度不等于市场没有秩序
  difficulty: 进阶
  prerequisites:
  - KP-SUC-199
  - KP-SUC-209
  objectives:
  - 区分品质不可客观计量与职业轨迹不可研究。
  - 解释网络结构如何提供可观察的规律。
  assessment: 评析“艺术没有统一品质指标，所以艺术家的职业轨迹必然完全随机”这一说法。
- id: KP-SUC-224
  title: 早期展览履历可以用于预测长期职业轨迹
  difficulty: 进阶
  prerequisites:
  - KP-SUC-205
  - KP-SUC-210
  objectives:
  - 指出教材研究使用最早五件展品相关记录作为预测输入。
  - 区分输入的早期履历与预测的长期展览轨迹。
  assessment: 为教材所述预测任务分别填写输入信息和输出对象，并说明为什么不能把它描述为仅凭五幅画的画面评定未来。
- id: KP-SUC-225
  title: 网络起点与后续展览层级存在持续关联
  difficulty: 进阶
  prerequisites:
  - KP-SUC-213
  - KP-SUC-215
  - KP-SUC-224
  objectives:
  - 对照显赫机构起步与边缘机构起步的典型轨迹。
  - 区分研究中的常见模式与没有例外的命运断言。
  assessment: 根据两份不同起点的履历描述教材发现的典型后续路径，并说明为何仍需保留边缘突破的可能。
- id: KP-SUC-226
  title: 价值由网络确立有助于解释轨迹的可预测性
  difficulty: 挑战
  prerequisites:
  - KP-SUC-204
  - KP-SUC-223
  - KP-SUC-224
  objectives:
  - 连接价值形成机制与职业轨迹预测。
  - 解释教材为何认为价值难测反而凸显网络信息的预测作用。
  assessment: 用“缺少客观价值尺度—依赖网络认可—早期网络位置影响后续机会”的链条解释研究结果。
- id: KP-SUC-227
  title: 网络是传递集体反应的载体
  difficulty: 进阶
  prerequisites:
  - KP-SUC-194
  - KP-SUC-209
  objectives:
  - 解释认可如何通过展览、交易和机构选择传递。
  - 将“我们”的集体反应与个人表现区分开。
  assessment: 以一位艺术家从首次展出到被其他机构接纳为例，指出哪些行动体现集体反应，以及网络如何传递这些反应。
- id: KP-SUC-228
  title: 识别稀少突破案例时需要同时观察总体规模
  difficulty: 进阶
  prerequisites:
  - KP-SUC-225
  objectives:
  - 同时陈述约50万名艺术家与227位边缘突破者两个数量。
  - 区分存在突破案例与突破普遍容易。
  assessment: 根据教材给出的总体和突破人数，解释为什么既不能断言边缘者绝无机会，也不能把少数突破视为普遍路径。
- id: KP-SUC-229
  title: 边缘突破者的上升可能集中在职业早期
  difficulty: 入门
  prerequisites:
  - KP-SUC-228
  objectives:
  - 指出教材所述突破者在头十年迅速上位的时间特征。
  - 说明教材用网球选手早期巡回赛作比较的共同点。
  assessment: 比较艺术突破者的头十年与网球高手的前20场巡回赛，指出教材强调的共同时间特征，而不把两者成功机制视为完全相同。
- id: KP-SUC-230
  title: 广泛送展可以增加接触不同机会的路径
  difficulty: 进阶
  prerequisites:
  - KP-SUC-215
  - KP-SUC-228
  objectives:
  - 描述教材所说“遍地撒网”送展的行动特征。
  - 区分扩大送展范围与在少数熟悉机构内重复尝试。
  assessment: 比较只向两家熟悉馆所反复投稿与向多个不同关系圈的机构送展，说明哪种方式更符合教材总结的突破策略。
- id: KP-SUC-231
  title: 改变舒适路径以避免固守局部网络
  difficulty: 进阶
  prerequisites:
  - KP-SUC-214
  - KP-SUC-230
  objectives:
  - 识别只在少数熟悉馆所活动的路径依赖。
  - 提出一个扩大外部联系的具体调整。
  assessment: 给出一位只与固定地方馆合作的艺术家情境，要求指出其舒适路径，并提出符合教材的替代行动。
- id: KP-SUC-232
  title: 自建非营利艺术平台可以创造交往机会
  difficulty: 进阶
  prerequisites:
  - KP-SUC-191
  objectives:
  - 说明里斯泽开办非营利美术馆与结交名家、馆长之间的联系。
  - 识别由组织活动创造的关系机会。
  assessment: 根据里斯泽案例，解释经营非营利美术馆如何成为拓展艺术网络的行动，而不只是一项展示自己作品的安排。
- id: KP-SUC-233
  title: 主动接触掌握机会入口的看门人
  difficulty: 进阶
  prerequisites:
  - KP-SUC-191
  - KP-SUC-211
  objectives:
  - 识别名家、馆长等人物所掌握的机会入口。
  - 根据里斯泽的旅行和拜访行动提出可观察的接触计划。
  assessment: 从一份艺术圈人物名单中选出与展示机会入口相关的对象，并说明主动拜访这些人的网络意义。
- id: KP-SUC-234
  title: 创作地点与作品所处的展示网络可以不同
  difficulty: 入门
  prerequisites:
  - KP-SUC-216
  - KP-SUC-233
  objectives:
  - 对照里斯泽在村庄创作与在纽约展出的情况。
  - 区分居住地点偏远与网络联系封闭。
  assessment: 用里斯泽的经历评析“必须把创作地点迁到艺术中心，作品才可能进入重要展示网络”的说法。
- id: KP-SUC-235
  title: 作品是敲门砖而网络交往是机会通道
  difficulty: 进阶
  prerequisites:
  - KP-SUC-202
  - KP-SUC-230
  - KP-SUC-233
  objectives:
  - 区分创作作品与使作品进入认可网络的功能。
  - 为给定艺术发展计划同时识别作品准备与交往行动。
  assessment: 评估一个只安排创作、不安排展示和交往的计划，说明依据教材还缺少哪类行动。
- id: KP-SUC-236
  title: 与善于建立关系的人联系可以扩大机会接触
  difficulty: 入门
  prerequisites:
  - KP-SUC-191
  - KP-SUC-211
  objectives:
  - 识别善于发现机会和连接他人的人物。
  - 解释与这类人物建立联系的教材依据。
  assessment: 在若干联系人描述中选择更符合教材建议的对象，并以其连接和发现机会的能力说明理由。
- id: KP-SUC-237
  title: 能力表现需要通过机会被看见和激活
  difficulty: 进阶
  prerequisites:
  - KP-SUC-235
  objectives:
  - 解释教材中“能力表现要靠机遇激活”的含义。
  - 区分具备能力与获得展示能力的机会。
  assessment: 分析两位能力相近但展示机会不同的创作者，指出为什么仅比较能力不足以解释其认可差异。
- id: KP-SUC-238
  title: 不可测领域未必存在逐级晋升的稳定阶梯
  difficulty: 进阶
  prerequisites:
  - KP-SUC-202
  - KP-SUC-215
  objectives:
  - 解释教材为何质疑在不可测领域从山脚逐步攀登的策略。
  - 区分局部级别上升与进入关键机会网络。
  assessment: 对“先在边缘圈逐年增加展览，最终自然进入顶级馆”的计划作出评析，并指出教材提出的路径问题。
- id: KP-SUC-239
  title: 用社会连接建立通向目标机会的桥梁
  difficulty: 进阶
  prerequisites:
  - KP-SUC-216
  - KP-SUC-233
  - KP-SUC-238
  objectives:
  - 将“社交之桥”解释为通往目标人物或机构的关系路径。
  - 为给定目标设计一条可执行的接触路径。
  assessment: 以进入知名美术馆或获得期盼中的面试为目标，提出一个通过联系相关人物接近机会的方案，并说明其区别于单纯等待晋级之处。
- id: KP-SUC-240
  title: 能力表现越难测量其对成功的相对解释力越低
  difficulty: 进阶
  prerequisites:
  - KP-SUC-202
  objectives:
  - 复述教材关于测量难度与能力表现重要性的方向关系。
  - 区分对成功的相对影响降低与能力完全无用。
  assessment: 将若干情境按能力表现的测量难度排序，并依据教材判断何种情境更需要考察网络和社会评价。
- id: KP-SUC-241
  title: 多数职业同时依赖能力表现与社会网络
  difficulty: 入门
  prerequisites:
  - KP-SUC-202
  - KP-SUC-240
  objectives:
  - 将体育与艺术识别为教材用于比较的两端。
  - 说明律师、推销员、教师和投资银行家为何被放在中间地带。
  assessment: 用“表现可衡量程度”的连续范围解释教材为何没有把所有职业简单分成只靠能力或只靠网络两类。
- id: KP-SUC-242
  title: 中间地带的评价需要结合定量与定性信息
  difficulty: 入门
  prerequisites:
  - KP-SUC-241
  objectives:
  - 区分定量信息与定性信息。
  - 说明教材所说“最佳判断”为何需要综合多种信息。
  assessment: 给出一份包含数字记录与文字评价的职业评估材料，要求分类这些信息并说明为何不能只保留其中一类。
- id: KP-SUC-243
  title: 最佳判断仍然可能出错
  difficulty: 入门
  prerequisites:
  - KP-SUC-242
  objectives:
  - 区分经过综合判断与保证判断正确。
  - 指出教材对职业评价可靠性的限制。
  assessment: 评析“评估者已综合所有可得的定量与定性信息，因此结果不可能出错”的结论。
- id: KP-SUC-244
  title: 区分能力表现的边界与成功的边界
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 表述本批片段列出的第二定律：能力表现有界，成功无界。
  - 区分个人表现水平与获得的成功规模。
  assessment: 解释第二定律中的两个比较对象，并判断“成功规模的巨大差距必然等于能力表现的巨大差距”是否符合该定律。
- id: KP-SUC-245
  title: 顶尖能力表现之间的差距可能细微难辨
  difficulty: 进阶
  prerequisites:
  - KP-SUC-244
  objectives:
  - 描述片段以钟形曲线和能力上界说明表现差异的方式。
  - 解释为何顶尖者之间的表现差距未必足以对应成功差距。
  assessment: 依据片段关于能力上界与顶尖者差距的表述，说明为什么不能仅按成功规模反推顶尖者能力的悬殊程度。
- id: KP-SUC-246
  title: 既有成功可以促进后续成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-244
  objectives:
  - 解释片段所说成功能够自我繁殖的含义。
  - 区分连续成功的促进关系与每次成功彼此完全独立。
  assessment: 用“第一次获胜后又出现第二次、第三次成功”的表述说明本批提出的累积现象，并指出它不等于每位初次成功者都必然一直成功。
- id: KP-SUC-247
  title: 竞赛奖励能够改变产品的市场机会
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明葡萄酒金奖如何通过提价机会影响酒厂的市场竞争与生存。
  assessment: 根据教材案例，写出“获得金奖”影响酒厂经营的两个环节。
- id: KP-SUC-248
  title: 同一对象的跨比赛结果差异
  difficulty: 入门
  prerequisites: []
  objectives:
  - 根据同款仙粉黛在不同比赛中的遭遇，指出获奖结果可能随评审情境变化。
  assessment: 同款酒在一场比赛获金奖，在另一场被淘汰；这一现象对“奖项完全由酒质决定”的判断提出了什么问题？
- id: KP-SUC-249
  title: 葡萄酒感官评价的主要维度
  difficulty: 入门
  prerequisites: []
  objectives:
  - 列出教材所述的甜度、酸度、丹宁、果香和酒体五个评价维度。
  assessment: 写出教材中品酒师常规评价葡萄酒的五个方面。
- id: KP-SUC-250
  title: 用随机重复呈送检验评分一致性
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 描述将同一款酒随机安排在三个呈送位置的实验设计。
  - 指出该设计可以检验同一评委对同一对象的评分是否稳定。
  assessment: 若要检验一位品酒师的评分稳定性，如何依据霍奇森的实验安排样品？
- id: KP-SUC-251
  title: 同一评委的评分波动能够改变获奖结果
  difficulty: 入门
  prerequisites:
  - KP-SUC-250
  objectives:
  - 用同一款酒获得80分、90分和96分的例子，说明评分波动可能跨越金奖门槛。
  assessment: 同一款酒被同一人打出80分、90分和96分，且96分足以获金奖；说明这种波动为什么具有实际后果。
- id: KP-SUC-252
  title: 获奖结果中的运气成分
  difficulty: 进阶
  prerequisites:
  - KP-SUC-248
  - KP-SUC-251
  objectives:
  - 根据重复品酒结果，解释教材为何认为葡萄酒奖励很大程度上与运气有关。
  assessment: 使用重复品酒实验的一项证据，说明为什么不能把金奖完全归因于酒质。
- id: KP-SUC-253
  title: 能力表现具有上界
  difficulty: 入门
  prerequisites: []
  objectives:
  - 解释能力表现“有界”的含义。
  - 用短跑表现说明人类能力不能无限增长。
  assessment: 教材为什么认为一个人不可能比普通人跑得快100倍？这一例子说明了什么概念？
- id: KP-SUC-254
  title: 顶尖竞争者的表现差距可能极小
  difficulty: 入门
  prerequisites:
  - KP-SUC-253
  objectives:
  - 用博尔特与竞争者相差约0.11秒的例子，说明顶尖选手之间的相对差距。
  assessment: 博尔特以约1%的差距取胜，这与“冠军远远强于所有对手”的说法有什么不同？
- id: KP-SUC-255
  title: 区分优秀与普通比区分顶尖与顶尖容易
  difficulty: 入门
  prerequisites:
  - KP-SUC-253
  - KP-SUC-254
  objectives:
  - 比较能力差距较大与能力差距极小时的判别难度。
  assessment: 为什么辨别快与慢容易，而辨别两个顶尖跑者或两款顶级酒更难？
- id: KP-SUC-256
  title: 教材用钟形曲线描述能力表现的分布
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明教材所述的多数表现集中、极端表现较少的分布特征。
  assessment: 根据教材对身高和智商的说明，描述钟形曲线所表达的集中与稀少关系。
- id: KP-SUC-257
  title: 接近能力上界会使顶尖表现趋于密集
  difficulty: 进阶
  prerequisites:
  - KP-SUC-253
  - KP-SUC-256
  objectives:
  - 解释顶尖竞争者为何会反复碰到相近的表现界限。
  assessment: 当一批选手都接近能力上界时，为什么再进一步与拉开差距都很困难？
- id: KP-SUC-258
  title: 利用历史成绩趋势预测未来纪录
  difficulty: 进阶
  prerequisites:
  - KP-SUC-256
  objectives:
  - 描述拉迪奇利用历届奥运纪录变化预测未来成绩的方法。
  - 对照教材中的预测值与实际成绩说明预测结果。
  assessment: 分别比较男子9.63±0.13秒、女子10.73±0.2秒的预测与9.63秒、10.75秒的实际成绩。
- id: KP-SUC-259
  title: 带有范围的预测不要求实际值恰好等于中心值
  difficulty: 进阶
  prerequisites:
  - KP-SUC-258
  objectives:
  - 判断实际成绩是否落在教材给出的预测范围内。
  assessment: 女子百米预测为10.73±0.2秒，实际为10.75秒；实际成绩是否符合预测范围？写出判断依据。
- id: KP-SUC-260
  title: 用纪录变化讨论能力上界
  difficulty: 进阶
  prerequisites:
  - KP-SUC-253
  - KP-SUC-258
  objectives:
  - 复述教材给出的百米极限估计8.28秒。
  - 说明教材如何以纪录并未不断被轻易打破来支持能力有界的判断。
  assessment: 结合8.28秒的极限估计和纪录突破的实际情况，说明教材关于能力上界的论证。
- id: KP-SUC-261
  title: 顶峰竞争中勤奋与资历可能不再形成明显区分
  difficulty: 进阶
  prerequisites:
  - KP-SUC-257
  objectives:
  - 说明当竞争者同样非凡、勤奋且学历相当时，这些条件为何不足以单独解释胜负。
  assessment: 一组选手都很勤奋、学历相当且表现接近上界，能否仅凭这些共同条件确定冠军？说明理由。
- id: KP-SUC-262
  title: 专家难以区分顶尖对象不等于缺乏专长
  difficulty: 进阶
  prerequisites:
  - KP-SUC-255
  objectives:
  - 区分专家能力不足与评价对象差距过小这两种解释。
  assessment: 教材为什么没有把品酒师难以稳定排序顶级酒直接归因于他们不懂酒？
- id: KP-SUC-263
  title: 价格标签可能成为难以辨别质量时的选择依据
  difficulty: 入门
  prerequisites:
  - KP-SUC-255
  objectives:
  - 根据作者挑选香槟的例子，识别价格标签在选择中的替代作用。
  assessment: 作者无法区分两瓶优质香槟时依靠价格标签，这一行为说明他实际依据的是什么？
- id: KP-SUC-264
  title: 接近完美并不保证获得回报
  difficulty: 入门
  prerequisites:
  - KP-SUC-257
  - KP-SUC-261
  objectives:
  - 说明“练习造就完美”为什么不足以保证近乎完美者获得奖励。
  assessment: 多名竞争者都已接近完美时，为什么进一步练习不能单独保证获奖？
- id: KP-SUC-265
  title: 缺少客观量尺使顶尖表现的排序更困难
  difficulty: 进阶
  prerequisites:
  - KP-SUC-255
  objectives:
  - 区分有秒表的竞赛与缺少类似客观量尺的评选。
  - 列举教材中的两个相关领域。
  assessment: 小提琴比赛、文学奖与短跑比赛在比较顶尖表现时，有什么评价条件差异？
- id: KP-SUC-266
  title: 接近上界时能力表现不再单独决定成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-257
  - KP-SUC-265
  objectives:
  - 指出这一判断适用于竞争者表现已经接近上界的情境。
  - 区分“能力不是决定性因素”与“能力没有作用”。
  assessment: 如何准确解释教材“当我们接近上界，能力表现并不是成功的决定性因素”这句话？
- id: KP-SUC-267
  title: 用多年重复试验检验单次实验发现
  difficulty: 进阶
  prerequisites:
  - KP-SUC-250
  objectives:
  - 说明霍奇森连续四年重复试验所检验的是评分不稳定现象是否持续存在。
  assessment: 与只进行一次重复品酒实验相比，连续四年开展试验能够进一步检验什么？
- id: KP-SUC-268
  title: 重复评分一致性可能随质量区间变化
  difficulty: 进阶
  prerequisites:
  - KP-SUC-250
  objectives:
  - 复述教材报告的18%一致与82%波动结果。
  - 指出一致评分主要出现在低分对象，而优质酒评分更不稳定。
  assessment: 教材中的18%和82%分别描述什么？为什么不能据此说所有质量区间的评分都同样不稳定？
- id: KP-SUC-269
  title: 当年表现可靠不代表跨年持续可靠
  difficulty: 进阶
  prerequisites:
  - KP-SUC-267
  objectives:
  - 区分品酒师当年的评分一致性与跨年的一致性。
  - 说明教材中约10%的“金牌品酒师”为何不能据此认定具有稳定优势。
  assessment: 某品酒师当年评分特别一致，能否依据教材认定其下一年仍然可靠？使用跨年比较结果回答。
- id: KP-SUC-270
  title: 声称存在可传授的鉴别技巧需要稳定表现支持
  difficulty: 挑战
  prerequisites:
  - KP-SUC-269
  objectives:
  - 解释教材为何以跨年可靠性缺失质疑顶级酒评奖中的可打磨鉴别技巧。
  - 将该质疑限定在教材讨论的顶级酒稳定评奖情境。
  assessment: 教材用什么证据质疑品酒师能依靠稳定技巧辨别顶级酒高下？这一结论讨论的具体情境是什么？
- id: KP-SUC-271
  title: 获奖者都是优质对象仍不代表奖项能够稳定排序
  difficulty: 进阶
  prerequisites:
  - KP-SUC-252
  - KP-SUC-268
  objectives:
  - 区分获奖酒品质良好与获奖酒必然优于其他优质酒。
  assessment: “获奖酒都是优质酒”为什么不能直接推出“获奖酒必然是优质酒中最好的一款”？
- id: KP-SUC-272
  title: 分离声音与影像以检验冠军判断依据
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 描述只听录音、同时听看、只看无声视频三种实验条件。
  - 说明这些条件用于比较不同信息对冠军判断的作用。
  assessment: 若要检验观众判断音乐比赛冠军时依赖声音还是视觉，应如何依据蔡的实验设置对照条件？
- id: KP-SUC-273
  title: 对判断依据的自信可能与实际判断表现不符
  difficulty: 进阶
  prerequisites:
  - KP-SUC-272
  objectives:
  - 对照专家和新手对录音的信心与录音组的实际准确率。
  assessment: 实验参与者相信只听录音最准确，但录音组准确率仅25%；这一对照说明什么？
- id: KP-SUC-274
  title: 用随机猜测作为判断表现的比较基准
  difficulty: 入门
  prerequisites:
  - KP-SUC-272
  objectives:
  - 将录音组25%的准确率与三选一随机猜测约三分之一的准确率进行比较。
  assessment: 在三名候选人中选冠军，25%的准确率是否超过随机猜测水平？说明依据。
- id: KP-SUC-275
  title: 无声视觉信息能够预测音乐比赛的实际冠军
  difficulty: 进阶
  prerequisites:
  - KP-SUC-272
  objectives:
  - 比较无声视频组50%与录音组25%的准确率。
  - 区分预测评奖结果与证明演奏质量更高。
  assessment: 无声视频组准确率是录音组的两倍，这支持了什么结论？它能否直接证明获胜者的音乐演奏质量更高？
- id: KP-SUC-276
  title: 专业身份不保证在顶尖对象排序中优于新手
  difficulty: 进阶
  prerequisites:
  - KP-SUC-272
  - KP-SUC-262
  objectives:
  - 复述实验中专家并未比新手判断得更好的结果。
  - 将结论限定在教材所述的冠军预测任务。
  assessment: 蔡的实验对“专家预测冠军一定比新手准确”的看法提供了什么反证？
- id: KP-SUC-277
  title: 舞台表演方式能够影响对音乐家的评价
  difficulty: 入门
  prerequisites:
  - KP-SUC-275
  objectives:
  - 识别身体动作、演奏风格、服装和面部表情等视觉线索。
  - 说明教材如何用这些线索解释郎朗的舞台表现。
  assessment: 依据教材，列举三种可能影响评委判断的视觉线索，并解释夸张动作可能具有的作用。
- id: KP-SUC-278
  title: 个人细节能够成为候选人的记忆线索
  difficulty: 入门
  prerequisites: []
  objectives:
  - 用粉色袜子、玩笑或独特笑声说明候选人如何被记住。
  assessment: 招聘者在合格候选人中记住某人的粉色袜子，这一细节在选择中发挥了什么作用？
- id: KP-SUC-279
  title: 候选人同样合格时细微差异可能影响取舍
  difficulty: 进阶
  prerequisites:
  - KP-SUC-278
  - KP-SUC-261
  objectives:
  - 指出细节影响选择的教材前提是候选人的基本条件都已合格。
  assessment: 粉色袜子案例为什么不能被解释为“只要穿得特别，就不需要满足岗位要求”？
- id: KP-SUC-280
  title: 面试中展示真实自我以形成可辨识印象
  difficulty: 入门
  prerequisites:
  - KP-SUC-278
  objectives:
  - 根据教材建议，选择能够真实体现个人特点的回答或表达。
  assessment: 为一位已经满足岗位要求的候选人写出一种真实展示个人特点的做法，并说明它如何帮助形成印象。
- id: KP-SUC-281
  title: 刻意求异存在弄巧成拙的风险
  difficulty: 进阶
  prerequisites:
  - KP-SUC-280
  objectives:
  - 区分自然呈现个人特点与虚情假意地制造亮点。
  assessment: 某候选人为模仿粉色袜子案例而编造怪技能，如何依据教材评价这种做法？
- id: KP-SUC-282
  title: 缺少硬数据时细微且无意识的线索可能影响决策
  difficulty: 进阶
  prerequisites:
  - KP-SUC-265
  - KP-SUC-277
  - KP-SUC-279
  objectives:
  - 说明缺少清晰客观差异时，决策者为何可能依靠细节作出取舍。
  assessment: 比较招聘与音乐评选，说明两者在什么条件下都可能受到细微线索影响。
- id: KP-SUC-283
  title: 高回报竞赛使排名具有职业后果
  difficulty: 入门
  prerequisites: []
  objectives:
  - 根据伊丽莎白女王国际音乐大赛的奖项，说明获奖如何带来后续职业机会。
  assessment: 从奖金、名琴使用权、音乐厅机会和录音合同中，区分直接奖励与后续发展机会。
- id: KP-SUC-284
  title: 用相同曲目控制比赛任务差异
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明决赛演奏同一首专门创作的协奏曲所控制的比较条件。
  assessment: 决赛要求所有人演奏同一首协奏曲，有助于减少哪一类选手间差异？
- id: KP-SUC-285
  title: 用错开发谱保证相同准备时间
  difficulty: 入门
  prerequisites: []
  objectives:
  - 解释交错发放乐谱如何使每位选手恰有一星期练习时间。
  assessment: 选手在不同日期演出时，为什么不能简单地在同一天向所有人发谱？
- id: KP-SUC-286
  title: 抽签分配顺序与消除顺序影响是不同问题
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 说明随机抽签可以分配出场位置，但不能证明不同位置没有评价差异。
  assessment: 某比赛以抽签决定出场顺序，是否足以证明出场顺序不会影响结果？说明理由。
- id: KP-SUC-287
  title: 独立评分与禁止改分仍可能留下系统偏差
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 描述评委不得商量、交表后不得改分的规则。
  - 说明这些规则不足以单独保证结果不受顺序影响。
  assessment: 伊丽莎白女王国际音乐大赛的独立评分与不可改分规则，为什么没有使后续顺序研究失去必要性？
- id: KP-SUC-288
  title: 在相同规则的多届比赛中检查获奖分布
  difficulty: 进阶
  prerequisites:
  - KP-SUC-286
  objectives:
  - 描述研究者如何利用1952至1991年的11场钢琴比赛比较不同日期的获奖情况。
  - 指出第1天无人获奖与第5天集中获奖的分布现象。
  assessment: 为什么教材把同规则举办的11场比赛放在一起观察，而不只列举一场比赛的冠军？
- id: KP-SUC-289
  title: 直觉上特殊的随机序列不一定更不可能
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 说明教材中连续六个6与任一事先指定的六次骰子结果序列具有相同概率的类比。
  - 区分一个指定序列与一类序列。
  assessment: 比较“连续六次都是6”与“事先指定的1、2、3、4、5、6序列”的概率；为什么不能把后者偷换成“任何不是连续六个6的结果”？
- id: KP-SUC-290
  title: 不能只凭获奖分布显眼就排除巧合
  difficulty: 挑战
  prerequisites:
  - KP-SUC-288
  - KP-SUC-289
  objectives:
  - 区分观察到显眼分布与进一步统计比较这两个步骤。
  assessment: 看到第5天获奖者较多后，为什么还需要比较出场日期与名次的统计关系？
- id: KP-SUC-291
  title: 比赛日期与平均名次存在系统差异
  difficulty: 进阶
  prerequisites:
  - KP-SUC-288
  objectives:
  - 复述第1天选手平均排名比第5天低3个名次的研究结果。
  - 区分平均差异与对每位选手的必然预测。
  assessment: “第1天平均比第5天低3名”是否意味着任意第1天选手都必然输给第5天选手？解释这一统计结果。
- id: KP-SUC-292
  title: 同晚出场位置也可能影响平均名次
  difficulty: 入门
  prerequisites:
  - KP-SUC-291
  objectives:
  - 复述同晚第2位选手平均比开场者高1个名次的结果。
  assessment: 即使两人同一天比赛，教材中的研究是否发现他们的出场位置仍与名次有关？写出结果。
- id: KP-SUC-293
  title: 性别可能成为与表现无关的排名影响因素
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 复述教材中男性平均比女性高2个名次的结果。
  - 指出该结果不能直接当作男性演奏能力更强的证明。
  assessment: 教材为何把男性平均高2名作为评选问题讨论，而不是直接解释为男性更有天赋？
- id: KP-SUC-294
  title: 多个评价劣势可能叠加
  difficulty: 进阶
  prerequisites:
  - KP-SUC-291
  - KP-SUC-292
  - KP-SUC-293
  objectives:
  - 根据日期、同晚位置和性别的平均差异，解释教材中6个名次的比较。
  assessment: 按教材提供的差异，说明为什么“第1天第1位女性”与同天赋的“第5天第2位男性”可能相差6个名次。
- id: KP-SUC-295
  title: 对新作品的熟悉程度可能随评审进程提高
  difficulty: 进阶
  prerequisites:
  - KP-SUC-284
  objectives:
  - 说明评委初听新协奏曲时可能难以理解精妙之处。
  - 解释反复聆听为何可能使后出场者受益。
  assessment: 所有人演奏同一首新曲，为什么仍可能出现先出场者吃亏的情况？
- id: KP-SUC-296
  title: 不可修改评分可能促使评委保留早期高分
  difficulty: 进阶
  prerequisites:
  - KP-SUC-287
  objectives:
  - 解释评委担心后面出现更好选手时，为何可能不愿给首演者最高分。
  assessment: 交表后不能改分的规则，如何可能对最早出场者产生不利影响？
- id: KP-SUC-297
  title: 评分宽严可能随评审过程发生变化
  difficulty: 进阶
  prerequisites:
  - KP-SUC-295
  - KP-SUC-296
  objectives:
  - 说明教材所述评委越听越熟、越放松并越慷慨的变化。
  assessment: 为什么不能假定同一组评委从比赛开始到结束始终使用完全相同的宽严尺度？
- id: KP-SUC-298
  title: 即时偏差使较晚出场者更容易脱颖而出
  difficulty: 入门
  prerequisites:
  - KP-SUC-291
  - KP-SUC-292
  objectives:
  - 按教材定义解释“即时偏差”与较晚出场的关系。
  assessment: 用一句话定义本章的“即时偏差”，并指出它通常使哪一类出场位置受益。
- id: KP-SUC-299
  title: 顺序相关的评价差异可能跨领域出现
  difficulty: 进阶
  prerequisites:
  - KP-SUC-298
  objectives:
  - 用欧歌赛和花样滑冰说明较晚出场与较高得分或获奖概率的关系。
  assessment: 除古典音乐比赛外，教材还在哪两个领域报告了较晚出场者更有利的现象？
- id: KP-SUC-300
  title: 领域深奥可能促使人们盲从专家
  difficulty: 进阶
  prerequisites:
  - KP-SUC-262
  objectives:
  - 根据教材中的复杂品酒评语，识别以专业化表达替代可靠性证据的风险。
  assessment: 面对自己不熟悉的“融化的焦油味”等评语，为什么不能仅凭表达专业就认定评奖可靠？
- id: KP-SUC-301
  title: 随机安排考试日期仍可能产生通过率差异
  difficulty: 进阶
  prerequisites:
  - KP-SUC-286
  - KP-SUC-298
  objectives:
  - 对照西班牙法官口试星期一约50%与星期五约75%的通过率。
  - 指出教材认为这种差异与知识、准备和专业特长无关。
  assessment: 法官口试日期由抽签决定，但星期一与星期五通过率不同；这说明公平分配日期与什么问题仍需区分？
- id: KP-SUC-302
  title: 较早发言者能够设定讨论框架
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 根据FDA审批会议案例，解释最先发言者如何为讨论定调并锁定问题框架。
  assessment: 在依次发言的审批会上，最先发言的几人为什么可能影响最终是否批准器械入市？
- id: KP-SUC-303
  title: 已形成的一致意见会增加提出异议的阻力
  difficulty: 入门
  prerequisites:
  - KP-SUC-302
  objectives:
  - 解释作者以“迎浪游泳”描述委员会中唱反调的含义。
  assessment: 当委员会已形成一致方向时，后续成员为什么可能更难提出不同意见？
- id: KP-SUC-304
  title: 顺序优势的方向取决于决策过程
  difficulty: 挑战
  prerequisites:
  - KP-SUC-298
  - KP-SUC-302
  objectives:
  - 区分较晚出场的评价优势与较早发言的定调优势。
  - 根据任务是接受评判还是组织讨论，说明可能有利的顺序位置。
  assessment: 为什么音乐比赛中靠后出场可能有利，而委员会中最先发言也可能有影响力？分别说明作用机制。
- id: KP-SUC-305
  title: 为公平设计的程序可能产生相反效果
  difficulty: 挑战
  prerequisites:
  - KP-SUC-286
  - KP-SUC-296
  - KP-SUC-301
  objectives:
  - 用抽签或禁止改分的例子，区分程序的公平意图与实际评价效果。
  assessment: 选择本章一项旨在保证公平的规则，说明它为什么仍可能留下偏差或带来不利后果。
- id: KP-SUC-306
  title: 无法可靠区分顶尖对象时可以减少强制排序
  difficulty: 挑战
  prerequisites:
  - KP-SUC-266
  - KP-SUC-305
  objectives:
  - 解释教材提出将最优秀的10人都授予大奖的理由。
  - 将这一建议与顶尖差异难以可靠识别的条件联系起来。
  assessment: 当评委无法可靠区分十位顶尖选手时，与强行排出唯一冠军相比，共同授奖可能改善什么问题？
- id: KP-SUC-307
  title: 精确名次可能反映与目标能力无关的变量
  difficulty: 进阶
  prerequisites:
  - KP-SUC-291
  - KP-SUC-293
  - KP-SUC-305
  objectives:
  - 识别出场时间与性别等可能进入排名的无关变量。
  - 说明不能仅凭名次倒推出精确的能力差距。
  assessment: 一位选手比另一位高数个名次，为什么还需要检查出场时间和性别等因素，才能解释这一差异？
- id: KP-SUC-308
  title: 求职安排应关注面试的时间位置
  difficulty: 入门
  prerequisites:
  - KP-SUC-298
  - KP-SUC-301
  objectives:
  - 根据教材建议，在求职安排中主动询问面试时间及其所处阶段。
  assessment: 按照作者给学生的建议，获知面试机会后应优先追问什么时间信息？为什么？
- id: KP-SUC-309
  title: 尽可能争取靠近最终决策期限的面试
  difficulty: 进阶
  prerequisites:
  - KP-SUC-308
  - KP-SUC-297
  objectives:
  - 复述教材关于尽可能推迟面试、靠近最后决定期限的建议。
  - 解释教材以决策者临尾更宽松支持这一建议的理由。
  assessment: 在教材所述情境下，若可选择较早或靠近最终决定期限的面试，应如何选择？说明教材给出的依据。
- id: KP-SUC-310
  title: 个人失败不一定来自能力短处
  difficulty: 入门
  prerequisites:
  - KP-SUC-252
  - KP-SUC-301
  objectives:
  - 在失败分析中识别时间安排等偶然因素。
  - 区分可能的个人原因与情境原因。
  assessment: 一位准备充分的求职者落选后认定自己毫无能力；依据本章，指出至少一种需要同时检查的情境因素。
- id: KP-SUC-311
  title: 成功案例不能只按资历优势解释
  difficulty: 进阶
  prerequisites:
  - KP-SUC-308
  objectives:
  - 根据作者资历最浅却在最后面试后获聘的经历，识别资历之外的可能影响因素。
  assessment: 作者在圣母大学求职时经验最少却获得职位，这个案例为什么提示不能只用资历解释录用结果？
- id: KP-SUC-312
  title: 用增加尝试次数扩大成功机会
  difficulty: 入门
  prerequisites:
  - KP-SUC-252
  - KP-SUC-310
  objectives:
  - 把教材的数字游戏思路转化为多参赛、多投简历或多试演的行动。
  - 区分增加机会与保证每次成功。
  assessment: 根据本章，为一次试演失败者提出一项后续行动，并解释为什么增加尝试有意义。
- id: KP-SUC-313
  title: 首次成功可能带来后续成功
  difficulty: 入门
  prerequisites: []
  objectives:
  - 复述教材“成功才是成功之母”所表达的前次成功与后续成功之间的关系。
  assessment: 本章为何用“成功才是成功之母”替代“失败是成功之母”？它强调的是怎样的连续关系？
- id: KP-SUC-314
  title: 成功具有自我强化特征
  difficulty: 进阶
  prerequisites:
  - KP-SUC-313
  objectives:
  - 根据教材描述，说明成功能够自我繁殖并随已有成功次数增长的含义。
  assessment: 画出“已有成功—更多后续成功”的关系，并解释它为何属于自我强化。
- id: KP-SUC-315
  title: 区分成功累积的机制提示与已展开的证据
  difficulty: 挑战
  prerequisites:
  - KP-SUC-313
  - KP-SUC-314
  objectives:
  - 指出教材将后续成功的秘诀归于“奖励的无意识转移”。
  - 识别本批尚未展开该机制的数据与具体过程。
  assessment: 本批对连续成功提出了什么机制提示？哪些具体解释仍被留给后文，不能据本批自行补出？
- id: KP-SUC-316
  title: 用多项指标刻画高尔夫能力表现
  difficulty: 入门
  prerequisites: []
  objectives:
  - 列举击球距离、球道击球率、上果岭率和平均推杆数四项指标。
  - 区分单项能力指标与总体比赛结果。
  assessment: 写出教材列举的四项PGA统计指标，并说明为何不能只凭击球距离判断总体实力。
- id: KP-SUC-317
  title: 能力表现的钟形分布
  difficulty: 入门
  prerequisites:
  - KP-SUC-316
  objectives:
  - 描述教材中PGA能力指标的钟形分布特征。
  - 指出多数选手接近平均水平、少数选手略为突出的分布格局。
  assessment: 用文字描述PGA四项能力统计的分布，并指出优秀选手与普通选手的差异特点。
- id: KP-SUC-318
  title: 综合取胜不要求所有单项能力领先
  difficulty: 入门
  prerequisites:
  - KP-SUC-316
  objectives:
  - 用伍兹的推杆和击球距离数据说明冠军不必每项领先。
  - 解释技能组合与细微优势如何共同支撑取胜。
  assessment: 伍兹2013年击球距离为293码、在50人中列第30，而李斯特达到305码。这为何不与伍兹的总体成就矛盾？
- id: KP-SUC-319
  title: 运动员收入可以主要来自赛场外回报
  difficulty: 入门
  prerequisites: []
  objectives:
  - 区分比赛能力表现与代言等商业收入。
  - 识别伍兹收入中的代言合同与销售额分成。
  assessment: 根据伍兹与耐克的合同案例，列出两种不同的商业回报形式。
- id: KP-SUC-320
  title: 经济学意义上的超级明星
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明超级明星是获得罕见回报并支配所属领域的少数人。
  - 区分能力优秀与获得超级明星式回报。
  assessment: 一个能力出众但回报普通的人，是否仅凭能力就符合教材中的经济学超级明星概念？说明理由。
- id: KP-SUC-321
  title: 能力差异与回报差异不成比例
  difficulty: 入门
  prerequisites:
  - KP-SUC-320
  objectives:
  - 说明微小能力优势可能对应百倍或千倍回报。
  - 拒绝由收入倍数直接推断能力倍数。
  assessment: 某明星收入为同行的100倍，能否据此判断其能力也是100倍？用教材观点解释。
- id: KP-SUC-322
  title: 顶尖人才的不完全可替代性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-320
  objectives:
  - 解释罗森所说的稍逊人才是更优人才的糟糕替代者。
  - 说明这一偏好如何使市场需求向顶尖人才集中。
  assessment: 用听歌或读书的例子解释，为什么消费者不一定把稍逊的作品视为顶尖作品的等价替代。
- id: KP-SUC-323
  title: 共同消费选择造成市场集中
  difficulty: 进阶
  prerequisites:
  - KP-SUC-322
  objectives:
  - 解释大量消费者选择同一首歌或同一本书如何集中市场回报。
  assessment: 当许多人都能选择同一本书时，为什么特殊才能者可能获得远超同行的市场份额？
- id: KP-SUC-324
  title: 排名差距不等于销量差距
  difficulty: 入门
  prerequisites:
  - KP-SUC-321
  objectives:
  - 根据120万册与12万册计算十倍销量差距。
  - 区分名次距离、销量距离与作品质量差异。
  assessment: 两本书仅相差一个榜单名次，周销量却为120万册和12万册。分别说明能从中判断和不能判断什么。
- id: KP-SUC-325
  title: 成功样本之外的大量低销量作品
  difficulty: 入门
  prerequisites: []
  objectives:
  - 比较普通畅销书每周3000至5000册与头部作品销量。
  - 指出教材所述99%的书销量更低这一背景。
  assessment: 为什么不能用榜单前两名的销量代表一般图书的销量水平？
- id: KP-SUC-326
  title: 成功第二定律
  difficulty: 入门
  prerequisites:
  - KP-SUC-321
  objectives:
  - 准确表述能力表现有界、成功无界。
  - 在案例中分别识别能力指标与成功指标。
  assessment: 用伍兹案例分别指出一个能力表现指标与一个成功指标，并说明第二定律如何连接二者。
- id: KP-SUC-327
  title: 钟形分布与幂律分布的尾部差异
  difficulty: 进阶
  prerequisites:
  - KP-SUC-317
  - KP-SUC-326
  objectives:
  - 比较两类分布尾部衰减的快慢。
  - 说明幂律分布为何更能容纳超乎寻常的极端成功。
  assessment: 两张分布图分别表现为尾部快速衰减和缓慢衰减，哪张更符合教材中的成功分布？说明理由。
- id: KP-SUC-328
  title: 用反事实身高类比理解幂律极端值
  difficulty: 入门
  prerequisites:
  - KP-SUC-327
  objectives:
  - 解释精灵、巨人和超高魔鬼的类比所表达的分布特点。
  - 区分类比假设与真实身高分布。
  assessment: 教材假设身高服从幂律时出现30多米或2000多米高的人，意在说明什么，而非说明什么？
- id: KP-SUC-329
  title: 财富幂律分布与极端集中
  difficulty: 入门
  prerequisites:
  - KP-SUC-327
  objectives:
  - 用最富8人与后50%人口财富的比较说明财富集中。
  - 将少数极富者识别为分布尾部的极端值。
  assessment: 教材中最富8人的财富超过后50%人口总和，这体现了怎样的分布特点？
- id: KP-SUC-330
  title: 非金钱成功指标也可呈幂律分布
  difficulty: 入门
  prerequisites:
  - KP-SUC-327
  objectives:
  - 列举影响力、出镜率、观众数量和崇拜度等成功指标。
  - 区分这些指标与个人能力表现。
  assessment: 从教材中列举三项非收入的成功指标，并说明为何不能把它们直接当作能力倍数。
- id: KP-SUC-331
  title: 卓越学术成就不必对应超级明星式工资
  difficulty: 进阶
  prerequisites:
  - KP-SUC-320
  - KP-SUC-321
  objectives:
  - 用温伯格的学术成就与薪酬比较说明成就和工资不是同一指标。
  - 区分高薪教授与经济意义上的超级明星回报。
  assessment: 温伯格1991年薪酬约为物理教授平均值的5倍，为何教材仍质疑其工资是否属于超级明星式回报？
- id: KP-SUC-332
  title: 超级明星回报所需的规模效应
  difficulty: 进阶
  prerequisites:
  - KP-SUC-320
  objectives:
  - 说明才能必须能以简单、廉价的方式传播，才可能获得规模化回报。
  - 用演员面对10人或1000人的例子解释受众扩张与付出之间的关系。
  assessment: 为什么面对1000名观众的演员不必付出面对10名观众时100倍的表演努力？
- id: KP-SUC-333
  title: 传播渠道决定才能的受众规模
  difficulty: 进阶
  prerequisites:
  - KP-SUC-332
  objectives:
  - 对比电视转播与面向几百名学生授课的受众范围。
  - 解释橄榄球教练和教授薪酬增长差异中的规模因素。
  assessment: 根据教材，为什么橄榄球教练的收入增长幅度可以远高于温伯格的教学工资增长幅度？
- id: KP-SUC-334
  title: 引用次数作为科学成功的计量货币
  difficulty: 入门
  prerequisites:
  - KP-SUC-330
  objectives:
  - 说明论文引用次数可以表征科学影响力。
  - 区分科学影响力与科学家的工资。
  assessment: 评价温伯格的成功时，为什么除工资外还应考察论文引用次数？
- id: KP-SUC-335
  title: 论文引用次数的幂律分布
  difficulty: 入门
  prerequisites:
  - KP-SUC-327
  - KP-SUC-334
  objectives:
  - 描述多数论文很少被引用、少数论文被大量引用的格局。
  - 用该格局解释学术成功同样可以无界。
  assessment: 多数论文很少或无人引用，少数论文却被引用上万次，这与教材中的哪种分布相符？
- id: KP-SUC-336
  title: 单次引用成本的估算方法
  difficulty: 进阶
  prerequisites:
  - KP-SUC-334
  objectives:
  - 使用科研总资金除以引用总数计算单次引用成本。
  - 区分平均成本估算与研究者实际获得的收入。
  assessment: 某统计范围内科研总资金为20亿美元、引用总数为2万次，按教材算法估算单次引用成本，并说明结果是否等于作者收入。
- id: KP-SUC-337
  title: 科学影响力的货币化折算
  difficulty: 进阶
  prerequisites:
  - KP-SUC-336
  objectives:
  - 根据引用量与单位引用估值计算影响力折算金额。
  - 指出折算金额不等于论文市场售价或作者财富。
  assessment: 按14000次引用、每次10万美元计算温伯格论文的影响力折算金额，并说明这一金额的含义。
- id: KP-SUC-338
  title: 不同领域使用不同的成功货币
  difficulty: 入门
  prerequisites:
  - KP-SUC-334
  objectives:
  - 对比歌曲下载量、论文引用量与收入等成功货币。
  - 为给定领域选择教材支持的成功指标。
  assessment: 比较科学家与歌手的成功时，可分别使用什么指标？为什么不能只使用工资？
- id: KP-SUC-339
  title: 艺术展出次数呈现的成功差距
  difficulty: 入门
  prerequisites:
  - KP-SUC-338
  objectives:
  - 用多数艺术家不足10次与少数艺术家上千次展出的差距识别成功集中。
  assessment: 教材以沃霍尔上万次展出对比多数艺术家不足10次，说明的是能力差距还是成功机会差距？
- id: KP-SUC-340
  title: 易复制性是巨大回报的规模条件
  difficulty: 进阶
  prerequisites:
  - KP-SUC-332
  objectives:
  - 说明教材为何将规模效应视为幂律成功的重要条件。
  - 判断作品能否轻易复制对扩大回报的作用。
  assessment: 两项才能同样优秀，一项产出可轻易复制，另一项只能逐人现场提供。按教材观点，哪项更具扩大回报的条件？
- id: KP-SUC-341
  title: 技术发展放大超级明星现象
  difficulty: 进阶
  prerequisites:
  - KP-SUC-340
  objectives:
  - 解释MTV、DVD、MP3和网络受众如何扩展明星触达范围。
  - 说明技术扩展受众后为何可能进一步放大头部回报。
  assessment: 用教材列举的两种媒介说明技术如何扩大超级明星的观众与回报。
- id: KP-SUC-342
  title: 头部回报集中与后来者份额受挤压
  difficulty: 进阶
  prerequisites:
  - KP-SUC-341
  objectives:
  - 识别教材中少数音乐明星占有大量票房的集中现象。
  - 解释头部扩大份额对后来者意味着什么。
  assessment: 根据教材的音乐市场案例，说明受众规模扩大为什么不等于后来者获得同样比例的机会。
- id: KP-SUC-343
  title: 泰格·伍兹效应的含义
  difficulty: 入门
  prerequisites: []
  objectives:
  - 定义与超级明星同场竞争时其他选手表现下降的现象。
  - 将该发现与强敌必然激发更佳表现的直觉区分。
  assessment: 什么是泰格·伍兹效应？它反驳了哪一种关于竞争的直觉？
- id: KP-SUC-344
  title: 超级明星威慑对不同排名选手的影响不同
  difficulty: 进阶
  prerequisites:
  - KP-SUC-343
  objectives:
  - 对比排名接近伍兹的顶级选手与排名靠后选手受到的影响。
  - 识别威慑最明显的竞争群体。
  assessment: 按教材研究，哪些选手最容易受到伍兹参赛的负面影响，哪些选手几乎不受影响？
- id: KP-SUC-345
  title: 小幅表现变化也可能决定比赛结果
  difficulty: 进阶
  prerequisites:
  - KP-SUC-343
  objectives:
  - 将0.6杆及0.7至1.3杆的变化与冠亚军不足2杆的差距比较。
  - 根据实际胜负差距判断效应的意义。
  assessment: 为什么平均多打不到两杆仍可能具有决定性，而不能简单视为微不足道？
- id: KP-SUC-346
  title: 利用明星参赛与缺席对照识别表现变化
  difficulty: 进阶
  prerequisites:
  - KP-SUC-343
  objectives:
  - 说明伍兹休赛期间的成绩改善如何补充其参赛时的研究发现。
  - 区分观察到的成绩变化与选手技术能力必然改变的判断。
  assessment: 伍兹缺席期间竞争者成绩改善，为理解伍兹效应提供了什么对照证据？
- id: KP-SUC-347
  title: 用标准杆比较同一选手的表现
  difficulty: 入门
  prerequisites:
  - KP-SUC-346
  objectives:
  - 区分高于标准杆与低于标准杆的表现方向。
  - 计算辛格从高于标准杆15杆到低于标准杆10杆的成绩差。
  assessment: 辛格两段成绩分别为高于标准杆15杆和低于标准杆10杆，后者比前者改善多少杆？
- id: KP-SUC-348
  title: 崇拜可能干扰对自身能力的客观评价
  difficulty: 进阶
  prerequisites:
  - KP-SUC-343
  objectives:
  - 说明对大人物的崇拜如何削弱自信。
  - 区分能力本身的不足与受威慑后的自我低估。
  assessment: 一名选手技术未变，却在面对偶像时手足无措。用教材提出的心理机制解释。
- id: KP-SUC-349
  title: 竞争关系与合作关系具有不同的明星效应
  difficulty: 入门
  prerequisites:
  - KP-SUC-343
  objectives:
  - 区分与明星竞争的压迫效应和与明星合作的提升效应。
  - 按关系类型判断案例适用的结论。
  assessment: 为什么不能由伍兹压低对手表现，直接推断与科学明星合作也会降低产出？
- id: KP-SUC-350
  title: 聘入科学明星可提升院系整体科研产出
  difficulty: 入门
  prerequisites:
  - KP-SUC-349
  objectives:
  - 复述教材报告的院系科研产出提高54%的发现。
  - 区分个人产出变化与组织整体产出变化。
  assessment: 大学聘入科学超级明星后，全院系科研产出提高54%，这一结果考察的是哪个层面的变化？
- id: KP-SUC-351
  title: 明星本人贡献与对他人产出的带动
  difficulty: 进阶
  prerequisites:
  - KP-SUC-350
  objectives:
  - 解释明星本人仅占产出增量25%的含义。
  - 将增量中的个人贡献与其他人的贡献分开。
  assessment: 若院系新增产出为100个单位，按教材比例明星本人和其他人分别贡献多少？为什么不能把25%理解为总产出占比？
- id: KP-SUC-352
  title: 科学明星的人才吸引作用及持续性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-350
  objectives:
  - 指出明星能够吸引新雇员这一组织效应。
  - 说明教材报告的效果可持续8年，而非仅发生于聘入当年。
  assessment: 聘入科学明星为何可能带来超出其个人论文数量的长期收益？
- id: KP-SUC-353
  title: 明星突然离世对合作者产出率的影响
  difficulty: 进阶
  prerequisites:
  - KP-SUC-349
  objectives:
  - 说明阿祖莱研究发现合作者产出率降低5%至8%。
  - 识别该研究所观察的对象是明星的合作者。
  assessment: 明星突然离世后，教材报告哪一群体的产出率下降，下降幅度是多少？
- id: KP-SUC-354
  title: 合作网络损失可能贯穿职业生涯
  difficulty: 进阶
  prerequisites:
  - KP-SUC-353
  objectives:
  - 区分短暂冲击与教材报告的长期产出损失。
  - 说明明星离世的影响并非合作者短期调整后必然消失。
  assessment: 教材如何描述明星离世对合作者产出影响的持续时间？
- id: KP-SUC-355
  title: 明星合作关系对工作价值与声誉的作用
  difficulty: 进阶
  prerequisites:
  - KP-SUC-353
  objectives:
  - 说明明星离去可能降低其余人员工作的价值与声誉。
  - 指出大树遮挡阳光的类比为何不适合概括合作者处境。
  assessment: 为什么教材认为明星离开后，合作者未必像失去遮蔽的花朵一样更繁荣？
- id: KP-SUC-356
  title: 明星与同行同样受到能力上界约束
  difficulty: 入门
  prerequisites:
  - KP-SUC-326
  - KP-SUC-348
  objectives:
  - 用能力有界解释明星并非不可战胜。
  - 区分成功差距与实际竞技能力差距。
  assessment: 面对回报远超自己的明星，为什么仍不能据此断定自己在能力上毫无竞争可能？
- id: KP-SUC-357
  title: 明星竞技状态会调节威慑效应
  difficulty: 进阶
  prerequisites:
  - KP-SUC-343
  objectives:
  - 对比伍兹手热时威慑扩大与手冷时负面效应消失。
  - 说明明星效应并非固定不变。
  assessment: 根据教材，伍兹状态好与状态差时，对前排竞争者的影响有何不同？
- id: KP-SUC-358
  title: 预先认输通过退出行动削弱成功机会
  difficulty: 进阶
  prerequisites:
  - KP-SUC-348
  - KP-SUC-356
  objectives:
  - 识别认定必输导致不投票、不申请或不发言的行为链条。
  - 区分实际竞争失败与因放弃参与而失去机会。
  assessment: 一个人因为认为大人物必胜而不申请职位，教材会如何解释其失去机会的直接机制？
- id: KP-SUC-359
  title: 以可竞争的起点看待超级明星
  difficulty: 入门
  prerequisites:
  - KP-SUC-356
  - KP-SUC-358
  objectives:
  - 将明星不可战胜的判断改写为保留参与机会的判断。
  - 说明假定同一起跑线旨在避免自我放弃，而非保证获胜。
  assessment: 将“对方是明星，所以我不申请”改写为符合教材建议的行动判断，并说明它是否保证成功。
- id: KP-SUC-360
  title: 明星离世对非合作者可能产生相反影响
  difficulty: 进阶
  prerequisites:
  - KP-SUC-353
  objectives:
  - 复述非合作者发表率平均增加8%的发现。
  - 对比合作者与非合作者受到的不同影响。
  assessment: 明星离世后，合作者与非合作者的产出变化方向分别是什么？为何不能用一个平均结论替代？
- id: KP-SUC-361
  title: 权威退出为年轻局外人挑战既有教义提供空间
  difficulty: 进阶
  prerequisites:
  - KP-SUC-360
  objectives:
  - 指出明星离世后新晋高产者多为年轻局外人。
  - 说明他们获得质疑领域现存教义的机会。
  assessment: 教材为何将明星离世后部分非合作者的增产，与年轻局外人挑战既有教义联系起来？
- id: KP-SUC-362
  title: 明星身份可能放大学术失范的惩罚
  difficulty: 进阶
  prerequisites:
  - KP-SUC-320
  objectives:
  - 指出行为不端、造假或剽窃的明星受到的惩罚可能重于普通研究者。
  - 区分明星身份带来的高回报与更重失范代价。
  assessment: 根据教材，为什么不能认为超级明星的声誉一定能保护其免受学术丑闻惩罚？
- id: KP-SUC-363
  title: 丑闻可能损害明星整体作品的影响力
  difficulty: 进阶
  prerequisites:
  - KP-SUC-334
  - KP-SUC-362
  objectives:
  - 说明教材报告的一则丑闻使总体引用量减少20%的现象。
  - 区分整体声誉损失与单篇问题论文的损失。
  assessment: “总体引用量减少20%”为什么不能简单理解为只有涉事论文被少引用？
- id: KP-SUC-364
  title: 公共羞耻可能破坏超级明星的自信
  difficulty: 进阶
  prerequisites:
  - KP-SUC-348
  - KP-SUC-362
  objectives:
  - 用伍兹案例说明场外失检引发的公共惩罚可能影响心理状态。
  - 区分商业或声誉损失与自信受损。
  assessment: 教材借伍兹与西普纳克的评论指出，公共羞耻还可能对明星造成哪种非金钱损害？
- id: KP-SUC-365
  title: 描述成功不均衡与解释其生成机制的区别
  difficulty: 进阶
  prerequisites:
  - KP-SUC-326
  - KP-SUC-327
  objectives:
  - 区分第二定律描述的成功分布与第三定律要解释的产生机制。
  - 指出展示幂律图表不等于揭示不均衡根源。
  assessment: 观察到成功呈幂律分布后，是否已经解释了超级明星为何产生？按教材的章节过渡说明。
- id: KP-SUC-366
  title: 成功第三定律的乘积表达
  difficulty: 入门
  prerequisites:
  - KP-SUC-365
  objectives:
  - 准确写出初始的成功乘以社会适应度等于未来的成功。
  - 识别公式中的两个因素与结果项。
  assessment: 写出教材的成功第三定律，并标出此前成功、适应度和未来成功分别位于公式何处。
- id: KP-SUC-367
  title: 优先连接放大初始成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-366
  objectives:
  - 指出优先连接在教材第三定律引介中承担放大初始成功的作用。
  - 区分已有成功的放大与未来成功完全独立于过去的判断。
  assessment: 按教材的第三定律引介，初始成功通过什么机制得到放大？
- id: KP-SUC-368
  title: 社会适应度影响成功的长期发展
  difficulty: 进阶
  prerequisites:
  - KP-SUC-366
  - KP-SUC-367
  objectives:
  - 指出适应度是第三定律中影响长期成功的因素。
  - 区分拥有初始成功与能够保持长期成功。
  assessment: 为什么按教材引介，不能只凭初始成功就断定未来会一直成功？
- id: KP-SUC-369
  title: 众筹目标达成与后续超额筹资是不同结果
  difficulty: 入门
  prerequisites: []
  objectives:
  - 区分达到众筹目标与达到目标后的资金持续累积。
  - 用爆炸猫的筹资过程说明两者的差异。
  assessment: 根据爆炸猫目标1万美元、8分钟达标、最终筹得880万美元的资料，指出哪些事实说明达标，哪些事实需要解释后续增长。
- id: KP-SUC-370
  title: 众筹成功案例不能代表众筹项目的总体处境
  difficulty: 入门
  prerequisites: []
  objectives:
  - 根据教材中多达70%的项目失败这一信息，识别以爆款代表总体的判断错误。
  - 区分开展社交推广与获得筹资成功。
  assessment: 解释为什么不能从爆炸猫的成功推断，只要同样求赞和求分享，众筹项目就能成功。
- id: KP-SUC-371
  title: 用随机对照实验识别首笔捐款的作用
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 描述里特从200个零资金新项目中随机给予一半少量捐款的实验设计。
  - 指出实验组、对照组和后续观察结果。
  assessment: 复述该实验，并解释为什么不能只比较自然获得首笔捐款与未获捐款的项目。
- id: KP-SUC-372
  title: 首笔随机捐款能提高后续获捐概率
  difficulty: 入门
  prerequisites:
  - KP-SUC-371
  objectives:
  - 陈述教材中获得首笔捐款的项目再获捐概率增加两倍多的结果。
  - 区分后续获捐概率上升与最终筹资成功得到保证。
  assessment: 判断“随机首捐使再获捐概率提高，因此每个受助项目都会成功”是否成立，并说明理由。
- id: KP-SUC-373
  title: 优先连接的定义
  difficulty: 入门
  prerequisites: []
  objectives:
  - 将优先连接解释为已有成功吸引更多成功的过程。
  - 从案例中识别被视为成功者因此获得更多机会的现象。
  assessment: 分别举出一个资金累积和一个荣誉累积的教材案例，指出其中“已有成功”与“后续成功”的对应关系。
- id: KP-SUC-374
  title: 马太效应与优先连接的概念联系
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  objectives:
  - 说明教材如何用马太效应表达已有优势继续累积的现象。
  - 区分巴拉巴西提出的优先连接术语与默顿命名的马太效应。
  assessment: 将“富者越富”和“成功带来成功”与两个概念对应，并说明它们在本章讨论中的共同含义。
- id: KP-SUC-375
  title: 网络开放不等于注意力分配均等
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  objectives:
  - 区分网站能够加入互联网与网站能够被大量用户看见。
  - 描述多数网站少人问津、少数网站成为链接核心的分布。
  assessment: 用教材中的互联网观察反驳“所有网站都能发布内容，所以都拥有相同可见度”。
- id: KP-SUC-376
  title: 链接、可见度与新增链接形成正反馈
  difficulty: 进阶
  prerequisites:
  - KP-SUC-373
  - KP-SUC-375
  objectives:
  - 绘出链接增多、搜索可见度提高、获得更多链接的反馈链。
  - 指出按链接数排序如何参与优势放大。
  assessment: 补全“已有链接较多→______→______→已有链接进一步增多”，并解释各环节。
- id: KP-SUC-377
  title: 客户推荐构成业务增长的累积机制
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  objectives:
  - 说明已有委托人如何带来新的委托人推荐。
  - 用缺少初始委托人解释业务起步困难。
  assessment: 比较两位能力相近、但已有客户数量不同的房产经纪人，说明教材预期的推荐机会差异。
- id: KP-SUC-378
  title: 角色机会与曝光形成演艺事业的累积链
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  objectives:
  - 解释喝彩、角色机会、曝光和新片约之间的连续关系。
  - 在该链条中区分已有认可与新增机会。
  assessment: 用“喝彩、曝光、角色、新片约”组织一条体现优先连接的因果链。
- id: KP-SUC-379
  title: 优先连接解释成功规模为何不受能力表现同样的上限约束
  difficulty: 进阶
  prerequisites:
  - KP-SUC-373
  objectives:
  - 区分能力表现的边界与粉丝、链接、捐款等社会性成功的累积规模。
  - 说明优先连接如何推动超级明星成为网络枢纽。
  assessment: 解释为什么爆炸猫的筹资规模不能简单理解为其产品能力按同等倍数超过其他项目。
- id: KP-SUC-380
  title: 阅读接触不足会形成学习困难的反馈环
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明少读书、词语接触少、语言理解力低与读写基础薄弱的联系。
  - 指出学习挫折如何使原有劣势延续。
  assessment: 根据教材补全一个从阅读接触不足开始、以阅读学习更加困难结束的反馈环。
- id: KP-SUC-381
  title: 知识、技能与专长具有自我增强作用
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  objectives:
  - 解释“知识生成知识，技能孕育技能，专长增强专长”的累积含义。
  - 用已有学习基础促进进一步学习说明这一机制。
  assessment: 说明为什么相同的新增学习机会，不一定使基础不同的学习者消除原有差距。
- id: KP-SUC-382
  title: 早期学习认可可以带来后续认可
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  objectives:
  - 从伊莎贝拉的阅读经历中识别早期表扬与后续认可的累积关系。
  - 区分阅读能力本身与围绕阅读形成的社会认可。
  assessment: 指出教材中一年级起获得表扬的经历体现了哪一种反馈，并说明它与阅读量事实的区别。
- id: KP-SUC-383
  title: 教育中的优先连接可能扩大初始差距
  difficulty: 进阶
  prerequisites:
  - KP-SUC-380
  - KP-SUC-381
  objectives:
  - 解释早期阅读资源差异如何通过长期累积扩大教育差距。
  - 区分可能长期落后与注定永远无法追赶。
  assessment: 对比有早期阅读支持与缺少阅读支持的两条发展路径，指出差距被放大的环节。
- id: KP-SUC-384
  title: 通过早期资源与初始成功支持学习发展
  difficulty: 进阶
  prerequisites:
  - KP-SUC-383
  objectives:
  - 说明医生赠书和建议每日共读如何介入早期阅读资源不足。
  - 提出符合教材原则的初始学习支持措施。
  assessment: 为缺少童书的家庭设计一项基于本章的支持措施，并指出它要改变反馈链中的哪个环节。
- id: KP-SUC-385
  title: 经验要求与经验获取之间的起步悖论
  difficulty: 入门
  prerequisites: []
  objectives:
  - 用“工作要求经验，而经验需要工作机会”表述经验悖论。
  - 识别同类的首位客户或首个机会困境。
  assessment: 说明无经验学生应聘服务员的故事为何属于循环性门槛，而不只是一次普通拒聘。
- id: KP-SUC-386
  title: 区分成功累积与能力、资源差异的解释
  difficulty: 进阶
  prerequisites:
  - KP-SUC-373
  objectives:
  - 列出成功者继续成功可能涉及的能力、资源和先前成功三种解释。
  - 说明仅观察连续成功不足以区分这些解释。
  assessment: 对“获奖者后来又获奖，所以一定存在优先连接”的推断提出教材所讨论的替代解释。
- id: KP-SUC-387
  title: 用随机公开奖励检验认可本身的影响
  difficulty: 进阶
  prerequisites:
  - KP-SUC-386
  objectives:
  - 描述从活跃维基百科编者中抽取200人并分为两组的设计。
  - 说明只有一组获得谷穗五星如何用于检验公开认可的作用。
  assessment: 指出维基百科实验中的样本来源、分组方式、处理条件，以及为何要比较能力和贡献相近的人。
- id: KP-SUC-388
  title: 公开奖励可以促进后续贡献
  difficulty: 入门
  prerequisites:
  - KP-SUC-387
  objectives:
  - 陈述获奖组产出较对照组增加60%的实验结果。
  - 区分产出增加这一结果与后续获奖增加这一结果。
  assessment: 说明“获奖后更加积极”在维基百科实验中对应哪个观察指标。
- id: KP-SUC-389
  title: 初次获奖提高再次获奖的机会
  difficulty: 入门
  prerequisites:
  - KP-SUC-387
  objectives:
  - 对比三个月内获奖组12人再获奖与对照组2人获奖的结果。
  - 解释首次奖励如何使一个人被视为可再次奖励者。
  assessment: 用维基百科实验数据说明“奖励带来奖励”，并指出比较的两组各有什么初始条件。
- id: KP-SUC-390
  title: 检验更多奖励是否仅由更多努力造成
  difficulty: 挑战
  prerequisites:
  - KP-SUC-388
  - KP-SUC-389
  objectives:
  - 提出“奖励促进努力，努力再带来奖励”的替代解释。
  - 用多次获奖者并未产出更多的观察说明教材如何检验该解释。
  assessment: 为什么已经观察到获奖组产出增加，仍需检查多次获奖者的产出？请说明这一检查针对的解释。
- id: KP-SUC-391
  title: 荣誉史通过信心与信任降低评价疑虑
  difficulty: 进阶
  prerequisites:
  - KP-SUC-389
  objectives:
  - 区分荣誉史对获奖者自身信心与对他人信任的作用。
  - 说明已有奖励如何被当作实力的信号。
  assessment: 分析“他已经获过奖，所以这次选他更可靠”包含的判断机制。
- id: KP-SUC-392
  title: 难分伯仲者的竞赛排名可能受到偶然性与偏向性影响
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 区分进入高水平决赛的能力筛选与决赛内部名次的形成。
  - 说明排名差异为何不必代表同等幅度的才华差异。
  assessment: 根据伊丽莎白女王国际音乐大赛的讨论，解释为什么不能把第一名与其他决赛选手的名次差直接换算为才华差。
- id: KP-SUC-393
  title: 用多种赛后指标观察职业成功
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 列出教材使用的唱片录制数量、唱片目录或榜单资料及评论家评分。
  - 区分比赛名次与赛后职业成就的测量。
  assessment: 如果研究比赛名次的长期影响，应记录哪些教材中使用的赛后资料，而不是只重复记录比赛结果？
- id: KP-SUC-394
  title: 竞赛排名借由可见度产生长期累积优势
  difficulty: 进阶
  prerequisites:
  - KP-SUC-373
  - KP-SUC-392
  - KP-SUC-393
  objectives:
  - 说明高排名如何经由可见度带来录音、入榜与赞誉机会。
  - 解释初始排名中的偶然差异为何可能留下持久影响。
  assessment: 绘出“较高比赛排名”通向“数年后更多职业成就”的教材机制链。
- id: KP-SUC-395
  title: 他人的聚集可以改变关注与价值判断
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  objectives:
  - 用农贸市场例子说明已有围观者如何吸引更多人。
  - 区分产品实际品质与人群引发的品质印象。
  assessment: 为什么同样的胡萝卜，在摊前有人聚集时可能显得更值得购买？指出教材描述的两个影响环节。
- id: KP-SUC-396
  title: 社交分享与反复出现影响请愿支持判断
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明多人分享和签名如何提示一项请愿值得支持。
  - 识别同一请愿反复出现对价值判断的影响。
  assessment: 分析“看见朋友们多次分享后才认为请愿重要”与单独评估议题内容有何不同。
- id: KP-SUC-397
  title: 随机初始签名能够助推后续请愿支持
  difficulty: 进阶
  prerequisites:
  - KP-SUC-371
  - KP-SUC-396
  objectives:
  - 描述200个早期请愿中随机100个获得十来个签名的实验。
  - 说明后续签名增长为何不能仅归因于议题的道德紧迫性。
  assessment: 指出请愿实验操控了什么，并解释其结果对“签名多完全因为议题更重要”的判断有何影响。
- id: KP-SUC-398
  title: 缺少早期助推可能使项目无法进入潜在支持者视野
  difficulty: 进阶
  prerequisites:
  - KP-SUC-376
  - KP-SUC-397
  objectives:
  - 区分支持者看见后拒绝支持与项目根本未被看见。
  - 说明初始支持如何影响后续被考虑的机会。
  assessment: 对“这项请愿签名少，所以大家看过后都不认同它”提出教材支持的另一种解释。
- id: KP-SUC-399
  title: 马甲是以虚假身份操纵评价的做法
  difficulty: 入门
  prerequisites: []
  objectives:
  - 定义教材中的马甲，并识别假身份自赞与贬低竞争者两种行为。
  - 区分普通笔名使用与伪装成独立评价者。
  assessment: 为什么埃洛里以另一身份评论自己的小说属于教材所说的马甲，而不仅是使用笔名？
- id: KP-SUC-400
  title: 初始书评可以成为作品成功的启动信号
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  objectives:
  - 说明读者参考他人评价时，早期好评如何影响后续选择。
  - 区分早期认可的助推作用与作品销量的唯一原因。
  assessment: 用埃洛里小说的案例说明初始书评可能发挥的作用，并指出为什么不能据此把百万销量全部归因于一条评论。
- id: KP-SUC-401
  title: 随机初始赞成票影响后续评价方向
  difficulty: 进阶
  prerequisites:
  - KP-SUC-373
  objectives:
  - 描述阿拉尔通过操控新闻网站评论的初始投票来观察后续投票的方法。
  - 陈述初始上行票提高后续获得上行票可能性的结果。
  assessment: 说明该实验怎样把“评论内容本身受欢迎”与“已有赞成票带来更多赞成票”加以区分。
- id: KP-SUC-402
  title: 初始正面与负面评价的效应不必对称
  difficulty: 进阶
  prerequisites:
  - KP-SUC-401
  objectives:
  - 对比教材实验中的正面累积与负面评价被后续上行票纠正的结果。
  - 说明为什么不能从优先连接直接推出同样强的负面连锁反应。
  assessment: 判断“一个初始差评必然像初始好评那样不断自我放大”是否符合阿拉尔实验，并说明观察到的纠正过程。
- id: KP-SUC-403
  title: 把已有赞许转化为公开初始支持
  difficulty: 进阶
  prerequisites:
  - KP-SUC-373
  objectives:
  - 将鼓励已赞扬者公开点赞转化为具体启动措施。
  - 区分私下认可与后来者能够看见的支持。
  assessment: 一个项目已获得数位熟人的私下称赞，依据教材提出一项不使用虚假身份的启动行动，并说明作用。
- id: KP-SUC-404
  title: 初始支持不必来自特殊身份者才能起作用
  difficulty: 入门
  prerequisites:
  - KP-SUC-372
  - KP-SUC-403
  objectives:
  - 说明教材为何强调有人提供初始支持比支持者身份更关键。
  - 用随机捐助案例反驳只有名人支持才能启动累积的说法。
  assessment: 没有名人愿意支持的项目是否就无法获得初始推力？结合教材实验作答。
- id: KP-SUC-405
  title: 增加初始支持次数可以进一步降低失败比例
  difficulty: 进阶
  prerequisites:
  - KP-SUC-372
  objectives:
  - 对比未获捐、获一次捐助与获四次捐助时68%、26%、13%的失败或受挫比例。
  - 区分成功可能性显著提高与绝对保证成功。
  assessment: 按教材数据说明增加初始捐助的效果，并解释为什么“多次支持保证每个项目成功”仍不是准确表述。
- id: KP-SUC-406
  title: 初始支持对新增支持者的回馈递减
  difficulty: 进阶
  prerequisites:
  - KP-SUC-405
  objectives:
  - 比较首位捐助者吸引4.3位额外捐助者与随后三位各吸引1.7位的差异。
  - 区分总支持继续增加与每次支持的边际效果下降。
  assessment: 利用4.3与1.7两个数字说明，为什么更多初始支持有用却不意味着每次效果一样大。
- id: KP-SUC-407
  title: 初始捐资对追加金额的回馈也会递减
  difficulty: 进阶
  prerequisites:
  - KP-SUC-406
  objectives:
  - 解释24.52美元初始捐资平均带来191美元追加的结果。
  - 对比后续每次干预平均带来89.57美元追加的较低回馈。
  assessment: 用教材金额数据判断，是否可以把首次助捐效果直接乘以干预次数来预测追加筹资。
- id: KP-SUC-408
  title: 第一笔交易的意义超出当笔收入
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  - KP-SUC-406
  objectives:
  - 说明首位顾客或首次注资如何启动后续认可。
  - 用商店装框保存首张钞票的例子解释第一笔交易的象征与累积意义。
  assessment: 为什么教材把初始顾客的一笔付款称为对商店未来的投资，而不只是当日收入？
- id: KP-SUC-409
  title: 通过早期识别和支持人才改善成功机会
  difficulty: 进阶
  prerequisites:
  - KP-SUC-373
  - KP-SUC-408
  objectives:
  - 说明尽早识别、承认和支持有才华者的公平意义。
  - 区分支持尚未被看见的人与只追加奖励给已有成功者。
  assessment: 在只能提供一次初始支持的情境中，提出符合教材公平原则的选择思路，并解释其针对的累积机制。
- id: KP-SUC-410
  title: 规避风险会推动人们选择已有成功者
  difficulty: 进阶
  prerequisites:
  - KP-SUC-391
  objectives:
  - 解释对冒险的疑虑如何使人依附已有成功范例。
  - 用继续支持已足额筹资项目说明被感知的风险降低。
  assessment: 为什么一个已经筹足资金的项目仍可能比尚未起步的项目更容易获得捐助？
- id: KP-SUC-411
  title: 成功是由群体选择共同形成的集合现象
  difficulty: 进阶
  prerequisites:
  - KP-SUC-373
  - KP-SUC-410
  objectives:
  - 说明捐助、购买、投票和授奖等个体行为如何共同塑造成功。
  - 指出支持者并非成功分布之外的被动旁观者。
  assessment: 选择本章一个案例，列出至少两类参与者的行为，并解释它们如何共同形成成功结果。
- id: KP-SUC-412
  title: 群体判断可能放大而非消除既有不公平
  difficulty: 进阶
  prerequisites:
  - KP-SUC-411
  objectives:
  - 解释许多人依赖已有认可时，为什么会放大原有优势。
  - 区分参与人数多与评价结果必然公平。
  assessment: 反驳“只要投票、捐助或评价的人足够多，初始偶然优势就必然被纠正”的说法。
- id: KP-SUC-413
  title: 既有粉丝群可以成为新项目的初始支持来源
  difficulty: 入门
  prerequisites:
  - KP-SUC-373
  - KP-SUC-403
  objectives:
  - 指出爆炸猫首批快速付款者来自因曼的既有粉丝。
  - 解释项目上线前已经形成的受众如何帮助项目启动。
  assessment: 爆炸猫的网页虽然刚上线，为什么不能把它看成完全没有初始社会资源的新起点？
- id: KP-SUC-414
  title: 与拥有大量追随者的枢纽节点合作
  difficulty: 进阶
  prerequisites:
  - KP-SUC-379
  - KP-SUC-413
  objectives:
  - 说明艾伦与因曼合作如何将既有追随者引向爆炸猫。
  - 区分借助真实社群合作与利用马甲伪造支持。
  assessment: 根据本章提出一种为新项目获得初始支持的合作方式，并说明它为什么不需要操纵捐助者身份。
- id: KP-SUC-415
  title: 未经体验的早期支持不能等同于产品价值验证
  difficulty: 进阶
  prerequisites:
  - KP-SUC-413
  objectives:
  - 区分基于实际试玩的评价与基于创作者粉丝关系的捐助。
  - 指出爆炸猫首批支持不能直接证明支持者已验证游戏体验。
  assessment: 对“上线数秒就有人付款，说明这些人已经证实游戏极其好玩”的推断指出事实缺口。
- id: KP-SUC-416
  title: 解释成功时需要区分作品优秀与社会累积机制
  difficulty: 进阶
  prerequisites:
  - KP-SUC-373
  - KP-SUC-415
  objectives:
  - 用《哈利·波特》的讨论说明作品优秀与广泛流行可以同时存在。
  - 指出本批只提出优先连接与优秀作品结合的问题，尚未展开适应度机制。
  assessment: 面对“作品成功不是因为优秀，就是因为优先连接”的二选一说法，依据章末讨论指出其问题，并说明本批证据的边界。
- id: KP-SUC-417
  title: 作者身份与声誉对作品市场表现的影响
  difficulty: 入门
  prerequisites: []
  objectives:
  - 对比《布谷鸟的呼唤》作者身份公开前后的销量表现。
  - 说明作品的市场表现为何不能直接等同于作品本身的品质。
  assessment: 《布谷鸟的呼唤》署名身份改变后成为畅销书，这能否证明作品品质突然提高？用教材案例说明。
- id: KP-SUC-418
  title: 匿名写作作为检验作品独立吸引力的方法
  difficulty: 进阶
  prerequisites:
  - KP-SUC-417
  objectives:
  - 说明罗琳使用笔名所要排除的炒作与预期因素。
  - 用史蒂芬·金的笔名实验说明作者声誉与作品吸引力需要区分。
  assessment: 罗琳和史蒂芬·金为什么要用笔名出版？指出这种做法试图隔离的影响因素。
- id: KP-SUC-419
  title: 作品筛选中专家直觉的局限
  difficulty: 入门
  prerequisites: []
  objectives:
  - 从编辑判断与作品后续命运的差异中识别筛选误判。
  - 说明海量作品中判断潜在成功者的困难。
  assessment: 结合米尔斯的评价和罗琳曾被多家出版商拒绝的经历，说明为何不能把专家初评视为市场命运的定论。
- id: KP-SUC-420
  title: 选择过剩条件下的从众判断
  difficulty: 入门
  prerequisites: []
  objectives:
  - 识别根据朋友推荐、差评或畅销榜进行选择的从众行为。
  - 解释选择过多时人们为何借助他人意见。
  assessment: 一位读者面对上万本书，只购买朋友推荐的畅销书。指出其判断依据，并解释这种依据为何会被采用。
- id: KP-SUC-421
  title: 群体认可作为安全选择信号
  difficulty: 入门
  prerequisites:
  - KP-SUC-420
  objectives:
  - 说明畅销标签为何会被视为群体检验的结果。
  - 区分感知上的安全选择与已经证实的最佳品质。
  assessment: “畅销书经过很多人选择，所以一定是最好的一本。”这句话把哪两种判断混为一谈？
- id: KP-SUC-422
  title: 音乐实验室中社会影响的对照设计
  difficulty: 进阶
  prerequisites:
  - KP-SUC-420
  objectives:
  - 描述音乐实验室的对照组与八个实验组的区别。
  - 指出实时下载榜是实验中引入社会影响的方式。
  assessment: 设计一个与教材同构的歌曲选择实验，交代哪些参与者能看到他人的下载信息，哪些不能。
- id: KP-SUC-423
  title: 用下载次数测量歌曲选择结果
  difficulty: 进阶
  prerequisites:
  - KP-SUC-422
  objectives:
  - 指出音乐实验室以下载次数作为歌曲受欢迎程度的观察指标。
  - 区分下载结果指标与独立于社会影响的品质判断。
  assessment: 为什么看到一首歌下载量最高，还不能断言它具有最高的独立吸引力？
- id: KP-SUC-424
  title: 社会影响造成组内趋同与组间分化
  difficulty: 进阶
  prerequisites:
  - KP-SUC-422
  objectives:
  - 描述音乐实验室中同一房间与不同房间的排名差异。
  - 用同一歌曲在不同房间的表现说明集体选择的分化。
  assessment: 为什么八个房间内部都能形成热门歌曲，却不一定选出同一首冠军歌曲？
- id: KP-SUC-425
  title: 社会影响强度与成功结果的不可预测性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-424
  objectives:
  - 陈述教材中社会影响越强、结果越不可预测的关系。
  - 区分形成明确排名与能够事先预测排名。
  assessment: 有人认为“大家越参考排行榜，最终冠军就越容易预测”。依据音乐实验室结果评析这一判断。
- id: KP-SUC-426
  title: 自我应验预言的含义
  difficulty: 入门
  prerequisites: []
  objectives:
  - 解释自我应验预言中预期促成结果的含义。
  - 区分自我应验预言与单纯准确预测。
  assessment: “老师事先预测学生进步”和“老师的预期促使学生进步”有何区别？哪一种体现自我应验预言？
- id: KP-SUC-427
  title: 随机聪慧标签实验对预期效应的检验
  difficulty: 进阶
  prerequisites:
  - KP-SUC-426
  objectives:
  - 描述奥克学校实验中随机名单与虚构测验的作用。
  - 说明被标记学生的进步为何不能归因于名单预先识别了高能力者。
  assessment: 如果“聪慧学生”名单完全随机，实验结果为何仍能用于讨论教师预期的影响？
- id: KP-SUC-428
  title: 预期通过鼓励转化为表现的机制
  difficulty: 进阶
  prerequisites:
  - KP-SUC-426
  - KP-SUC-427
  objectives:
  - 按顺序复述假期待、鼓励与结果改善的关系。
  - 在教学情境中识别连接预期与结果的行为环节。
  assessment: 用“教师获得标签—教师行为变化—学生表现变化”补全教材所述的自我应验链条。
- id: KP-SUC-429
  title: 颠倒排行榜实验对声誉信号的检验
  difficulty: 进阶
  prerequisites:
  - KP-SUC-422
  objectives:
  - 描述把冷门歌曲置顶的实验操纵。
  - 说明这种操纵如何检验排行榜对选择的影响。
  assessment: 为什么故意把冷门歌曲放在榜首，比仅观察现有榜单更能揭示榜单信息的影响？
- id: KP-SUC-430
  title: 声誉信号对注意与自我判断的影响
  difficulty: 入门
  prerequisites:
  - KP-SUC-429
  objectives:
  - 说明知名度如何影响人们是否认真关注一个对象。
  - 识别榜单信息使个人怀疑自身判断的情形。
  assessment: 听众不喜欢一首榜首歌曲，却认为可能是自己没听懂。指出其中发挥作用的信号及其影响。
- id: KP-SUC-431
  title: 地位信号对定价与机会分配的影响
  difficulty: 入门
  prerequisites:
  - KP-SUC-430
  objectives:
  - 分别举出地位影响收费、邀请或审核结果的教材案例。
  - 区分地位信号与对象当下的实际表现。
  assessment: 从酒庄、投行、橄榄球队和学者署名中任选两例，说明地位信号影响了何种结果。
- id: KP-SUC-432
  title: 社会影响的信息利用与避险价值
  difficulty: 入门
  prerequisites:
  - KP-SUC-420
  objectives:
  - 用毒蘑菇或老虎的例子说明借助他人经验的价值。
  - 区分社会影响的适应价值与其可能造成的判断偏差。
  assessment: 为什么教材没有把依赖他人意见一概视为错误？用一个教材中的生存情境解释。
- id: KP-SUC-433
  title: 声望与成功的自我强化循环
  difficulty: 进阶
  prerequisites:
  - KP-SUC-421
  - KP-SUC-430
  objectives:
  - 解释已有声望如何引来更多关注并强化声望。
  - 在案例中标出已有成功与新增成功之间的反馈关系。
  assessment: 将“受到关注、被认为优质、已有较高人气、获得更多选择”排列成一个自我强化循环。
- id: KP-SUC-434
  title: 能力表现对不利初始排名的逆转
  difficulty: 进阶
  prerequisites:
  - KP-SUC-429
  - KP-SUC-433
  objectives:
  - 描述《她说》从颠倒榜单底部重新上升的过程。
  - 用该案例反驳初始排名完全决定最终结果的判断。
  assessment: 《她说》的逆转说明了初始排名影响的什么边界？为什么不能据此说排行榜毫无作用？
- id: KP-SUC-435
  title: 成功第三定律的乘法关系
  difficulty: 入门
  prerequisites: []
  objectives:
  - 准确写出初始成功乘以社会适应度等于未来成功的关系式。
  - 区分关系式中的初始成功、社会适应度与未来成功。
  assessment: 写出教材的第三定律，并分别指出起点条件、放大因素和结果对应哪一项。
- id: KP-SUC-436
  title: 能力与优先连接的协同放大
  difficulty: 进阶
  prerequisites:
  - KP-SUC-433
  - KP-SUC-434
  - KP-SUC-435
  objectives:
  - 解释作品吸引力与优先连接如何共同推动成功。
  - 区分能力促成选择与既有选择吸引更多选择的作用。
  assessment: 用《她说》的上升过程分别标出作品自身表现和优先连接发挥作用的环节。
- id: KP-SUC-437
  title: 优先连接带来的先发优势及其解释边界
  difficulty: 进阶
  prerequisites:
  - KP-SUC-433
  objectives:
  - 说明优先连接为何使较早进入者看似更有积累优势。
  - 用谷歌超越先行者的案例指出单靠先发优势解释成功的不足。
  assessment: 如果网页链接只按既有链接数量积累，老网站应有何优势？谷歌的经历提出了什么需要进一步解释的问题？
- id: KP-SUC-438
  title: 社会适应度与品质的区别
  difficulty: 进阶
  prerequisites:
  - KP-SUC-435
  objectives:
  - 陈述社会适应度不等同于品质但依靠品质的关系。
  - 解释为何不能只凭对品质的评价推断受欢迎程度。
  assessment: 教材借《五十度灰》提示了社会适应度与品质的什么区别？避免把两者解释成同义词。
- id: KP-SUC-439
  title: 同等可视度下适应度差异的竞争作用
  difficulty: 进阶
  prerequisites:
  - KP-SUC-438
  objectives:
  - 指出比较适应度作用时同等可视度这一条件。
  - 说明微小适应度差异在该条件下可能决定竞争结果。
  assessment: 两首歌获得相同展示机会但被下载的倾向不同。依据教材，应关注哪个因素？为什么必须交代展示条件？
- id: KP-SUC-440
  title: 流行度排行榜不等于适应度排行榜
  difficulty: 进阶
  prerequisites:
  - KP-SUC-423
  - KP-SUC-438
  objectives:
  - 区分已经积累的流行度与作品自身的社会适应度。
  - 说明品质差异受限时从众为何使排行榜难以直接反映适应度。
  assessment: 《与伯爵同行》在不同排名口径下位置不同，这说明读取排行榜时应区分哪两种指标？
- id: KP-SUC-441
  title: 根据不同排名位置的选择行为估计适应度
  difficulty: 挑战
  prerequisites:
  - KP-SUC-439
  - KP-SUC-440
  objectives:
  - 描述监控歌曲在不同排名位置的下载行为这一估计思路。
  - 解释为何需要分离展示位置影响与作品吸引力。
  assessment: 仅收集歌曲总下载数是否足以实现教材所述的适应度估计？说明还需要观察什么。
- id: KP-SUC-442
  title: 适应度数值的比较解读
  difficulty: 进阶
  prerequisites:
  - KP-SUC-441
  objectives:
  - 根据0.33、0.43和0.54比较教材中三类歌曲的估计适应度。
  - 区分适应度数值与现有榜单名次。
  assessment: 最差歌曲、《与伯爵同行》和《她说》的适应度分别为0.33、0.43和0.54。按适应度排序，并说明这一顺序为何不必等于原下载榜。
- id: KP-SUC-443
  title: 用适应度排序改善推荐结果
  difficulty: 进阶
  prerequisites:
  - KP-SUC-441
  objectives:
  - 对比按适应度与按流行度排序的实验下载结果。
  - 说明适应度算法在歌曲推荐和潜力预测中的用途。
  assessment: 教材报告按适应度排序获得约7000次下载、比按流行度多40%。这一结果支持怎样的排序改进方向？
- id: KP-SUC-444
  title: 在线评价中的集群效应
  difficulty: 入门
  prerequisites:
  - KP-SUC-420
  objectives:
  - 识别评价者参照已有评分而调整自身评分的行为。
  - 解释前人五星评价如何使原本三星的判断变成四星。
  assessment: 一位用户本想给三星，看到此前全是五星后改给四星。指出其评分中混入了哪种影响。
- id: KP-SUC-445
  title: 评价累积数量与判断偏差的关系
  difficulty: 进阶
  prerequisites:
  - KP-SUC-444
  objectives:
  - 陈述教材研究中评价越多、偏差越大的发现。
  - 说明最初评价为何较少受到已有评分的影响。
  assessment: “评论越多，平均星级就一定越接近独立判断。”根据教材研究指出该推论忽略了什么。
- id: KP-SUC-446
  title: 从在线评价中分离社会影响
  difficulty: 挑战
  prerequisites:
  - KP-SUC-444
  - KP-SUC-445
  objectives:
  - 说明王大顺研究试图从评价中分离的集群效应。
  - 区分还原评分与直接采用现有平均星级。
  assessment: 王大顺研究亚马逊17年、2800万条评价时，为何不直接把观察到的星级当作真实评分？
- id: KP-SUC-447
  title: 去除集群效应方法的应用方向
  difficulty: 进阶
  prerequisites:
  - KP-SUC-446
  objectives:
  - 指出教材提出的优质产品识别、筹款和选举应用方向。
  - 说明这些应用共同需要区分自身吸引力与他人选择带来的影响。
  assessment: 将评价分析的方法迁移到筹款情境时，需要区分哪两类因素？只依据教材给出方法目标，不补造算法。
- id: KP-SUC-448
  title: 用独立匿名表达减少决策从众
  difficulty: 进阶
  prerequisites:
  - KP-SUC-444
  objectives:
  - 将公开举手表决改写为匿名邮件投票方案。
  - 解释独立表达如何减少对先前表态的依赖。
  assessment: 一个小组要作重大选择，后发言者不断跟随前人。依据教材提出一种表决方式改进，并说明目的。
- id: KP-SUC-449
  title: 偶然成功论与长期适应度论的分歧
  difficulty: 挑战
  prerequisites:
  - KP-SUC-425
  - KP-SUC-438
  objectives:
  - 分别复述瓦茨关于平行世界销量的判断与作者的反驳。
  - 区分社会影响实验的不可预测性结论与作者关于长期结果的主张。
  assessment: 瓦茨与作者如何看待哈利·波特在另一种市场历程中的命运？说明双方分歧，不能将其中一方观点写成另一方观点。
- id: KP-SUC-450
  title: 能力可见时对成功的驱动作用
  difficulty: 进阶
  prerequisites:
  - KP-SUC-435
  - KP-SUC-438
  objectives:
  - 指出教材将能力驱动成功与能力可见这一条件联系起来。
  - 说明第三定律与第一定律在这一条件下的关联。
  assessment: “只要有能力，就会立即成功”遗漏了教材强调的什么条件？说明其与适应度作用的联系。
- id: KP-SUC-451
  title: 适应度发挥作用的现实时间窗口
  difficulty: 进阶
  prerequisites:
  - KP-SUC-449
  - KP-SUC-450
  objectives:
  - 列出教材中新书与新公司的时间窗口例子。
  - 解释长期适应度优势为何不等于现实中可以无限等待。
  assessment: 作者主张适应度决定长期成功，却又强调新书最初几周和新公司约半年的窗口。这两种表述为何不能被理解为可以忽略早期表现？
- id: KP-SUC-452
  title: 高适应度与低初始可见度可以并存
  difficulty: 入门
  prerequisites:
  - KP-SUC-438
  - KP-SUC-450
  objectives:
  - 用哈利·波特首印与早期媒体反应说明低可见度。
  - 区分初期受关注程度与作品适应度。
  assessment: 哈利·波特首印仅500册、美国版初期也未得到多数媒体关注，这是否足以判定其适应度低？依据教材说明。
- id: KP-SUC-453
  title: 读者逐步累积推动作品成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-433
  - KP-SUC-452
  objectives:
  - 描述哈利·波特从读者逐个累积到登顶榜单的过程。
  - 用第三定律解释高适应度作品如何在较低起点上增长。
  assessment: 用“初始成功—适应度—读者累积—未来成功”分析哈利·波特从1997年出版到1999年登顶的历程。
- id: KP-SUC-454
  title: 榜单分类规则对排名呈现的影响
  difficulty: 进阶
  prerequisites:
  - KP-SUC-440
  objectives:
  - 指出哈利·波特让出原榜单位置与儿童、成人榜单拆分的关系。
  - 区分规则变化造成的位置变化与受欢迎程度下降。
  assessment: 哈利·波特因榜单拆分而让位，能否据此断言其市场吸引力下降？说明原因。
- id: KP-SUC-455
  title: 通过差异化产品形成竞争吸引力
  difficulty: 进阶
  prerequisites:
  - KP-SUC-438
  objectives:
  - 对比Ben & Jerry与当时批量生产冰激凌的产品特征。
  - 识别优质配料、独特风味与手工定位所形成的差异。
  assessment: Ben & Jerry进入口味单调的冰激凌市场时，采用了哪些产品层面的差异化做法？说明这些做法与适应度的联系。
- id: KP-SUC-456
  title: 用推广活动启动优先连接
  difficulty: 进阶
  prerequisites:
  - KP-SUC-433
  - KP-SUC-455
  objectives:
  - 指出周年免费冰激凌活动在教材中承担的启动作用。
  - 区分改善产品吸引力与增加初始接触机会的措施。
  assessment: 将“采用优质配料”和“周年免费赠送冰激凌”分别对应到产品适应度与启动优先连接，并说明理由。
- id: KP-SUC-457
  title: 适应度与优先连接缺一不可的创业分析
  difficulty: 进阶
  prerequisites:
  - KP-SUC-436
  - KP-SUC-455
  - KP-SUC-456
  objectives:
  - 分别识别Ben & Jerry成长案例中的适应度因素与优先连接因素。
  - 说明仅用好产品或仅用宣传解释其成长为何不完整。
  assessment: 依据Ben & Jerry从加油站门店成长的案例，构建一个同时包含产品吸引力和社会传播的解释。
- id: KP-SUC-458
  title: 成功第四定律中的团队多样性
  difficulty: 入门
  prerequisites: []
  objectives:
  - 指出多样性是教材列出的成功团队条件之一。
  - 识别只强调成员同质性而遗漏多样性的团队解释。
  assessment: 复述第四定律中关于团队成员构成的要求，并指出“成员越相似越好”的判断遗漏了什么。
- id: KP-SUC-459
  title: 成功第四定律中的团队平衡性
  difficulty: 入门
  prerequisites:
  - KP-SUC-458
  objectives:
  - 指出平衡性是与多样性并列的团队条件。
  - 识别把多样性单独视为充分条件的表述。
  assessment: “只要团队成员足够多样，团队就一定成功。”这句话没有完整体现第四定律的哪项要求？
- id: KP-SUC-460
  title: 团队创造成功与个人获得功劳的区别
  difficulty: 进阶
  prerequisites:
  - KP-SUC-458
  - KP-SUC-459
  objectives:
  - 区分团队共同创造结果与功劳集中归于个人。
  - 指出英文表述强调功劳归属，而不只是超级领导者的出现。
  assessment: 为什么“功劳往往归于一个人”不能改写成“成功往往由一个人独立完成”？结合第四定律说明。
- id: KP-SUC-461
  title: 从团队行为而非单个明星解释成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-460
  objectives:
  - 说明教材为何把审视团队行为列为解释成功的关键。
  - 在个人英雄式叙述中指出被遗漏的团队贡献。
  assessment: 一篇创业报道把全部成果归于一位创始人。依据教材，分析时还应考察什么层面的行为？
- id: KP-SUC-462
  title: 人才搭配与具体任务的适配
  difficulty: 进阶
  prerequisites:
  - KP-SUC-461
  objectives:
  - 用Cherry Garcia说明产品品质与特定人才搭配的关系。
  - 区分适合具体任务的团队组合与脱离任务谈成员优秀。
  assessment: 教材为什么将Cherry Garcia的品质归于适应任务的特定人才搭配，而不只归于一个抽象的优秀团队？
- id: KP-SUC-463
  title: 简单框架与开放指示为即兴协作保留空间
  difficulty: 入门
  prerequisites: []
  objectives:
  - 依据《泛蓝调调》的录制案例，指出简单旋律草图和含糊指示在协作中的作用。
  - 区分提供协作框架与规定全部演奏细节。
  assessment: 说明戴维斯仅提供少量草图和简短指示为何不等于毫无准备，并指出教材中支持这种解释的材料。
- id: KP-SUC-464
  title: 精确性与自由即兴可以并存
  difficulty: 入门
  prerequisites:
  - KP-SUC-463
  objectives:
  - 指出《泛蓝调调》案例中精确要求与自由即兴并存的特征。
  assessment: 判断“允许狂放即兴就必须放弃精确要求”是否符合教材，并说明依据。
- id: KP-SUC-465
  title: 用商业结果与评论评价共同考察音乐剧成功
  difficulty: 入门
  prerequisites: []
  objectives:
  - 列出乌兹研究音乐剧成功时采用的两类评价维度。
  - 区分利润表现与评论评价。
  assessment: 一部音乐剧获得好评但没有盈利，应如何按教材的研究方式描述其成功表现？
- id: KP-SUC-466
  title: 音乐剧成功依赖核心创作职能而非明星招牌
  difficulty: 入门
  prerequisites: []
  objectives:
  - 列出教材所述作曲、作词、编剧、编舞、导演和制作六类核心职能。
  - 解释明星出演为何不能补救剧本、歌曲或舞蹈的缺失。
  assessment: 某制作方计划用明星阵容弥补薄弱的剧本与歌曲，请依据教材评价这一策略。
- id: KP-SUC-467
  title: 用完整样本中的失败比例校准成功预期
  difficulty: 进阶
  prerequisites:
  - KP-SUC-465
  objectives:
  - 复述百老汇研究的样本规模与盈利比例。
  - 依据试演夭折和亏损情况，说明不能只用知名成功剧目估计成功机会。
  assessment: 教材研究涉及多少参与者和剧目，约多少比例的剧目盈利？这些数据如何修正“百老汇制作通常都会成功”的判断？
- id: KP-SUC-468
  title: 创作成功需要兼具传统与创新
  difficulty: 入门
  prerequisites: []
  objectives:
  - 分别指出过度传统与过度偏离惯例的风险。
  - 解释教材为何强调传统与创新兼备。
  assessment: 比较完全照搬既有模式与完全抛开熟悉形式两种音乐剧方案，指出各自的风险。
- id: KP-SUC-469
  title: 通过改编保留既有素材并引入新表达
  difficulty: 进阶
  prerequisites:
  - KP-SUC-468
  objectives:
  - 从《天上人间》案例中区分沿用的素材与新的处理方式。
  - 指出背景迁移和爱情歌曲开场所体现的改编操作。
  assessment: 依据教材，说明《天上人间》如何在改编《利力姆》的同时引入新表达，而不是简单复制原作。
- id: KP-SUC-470
  title: 创作者风格互补可以形成作品平衡
  difficulty: 入门
  prerequisites:
  - KP-SUC-468
  objectives:
  - 说明罗杰斯与哈默斯坦的不同风格如何形成互补。
  - 区分风格差异与无法合作。
  assessment: 用教材对两位创作者风格的描述，说明差异为什么可能成为合作资源。
- id: KP-SUC-471
  title: 过密或过疏的合作关系都可能损害创作
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 指出密友小团体与过度松散团队各自的问题。
  - 根据爵士研究说明关系紧密程度并非越高或越低越好。
  assessment: 比较全部由长期密友组成与成员彼此几乎没有联系的两个创作团队，说明教材为何不推荐走向任一极端。
- id: KP-SUC-472
  title: 用再发行次数衡量爵士作品的成功
  difficulty: 入门
  prerequisites: []
  objectives:
  - 识别韦德里斯研究所使用的成功指标。
  - 指出该研究覆盖的时间范围和资料规模。
  assessment: 韦德里斯如何将爵士作品的成功转化为可统计的指标？其资料覆盖什么时期？
- id: KP-SUC-473
  title: 爵士团队人员多样性与成功相关
  difficulty: 入门
  prerequisites:
  - KP-SUC-472
  objectives:
  - 陈述教材中人员多样性与再发行表现的关系。
  - 区分研究中的相关结论与每个多样化团队都必然成功的承诺。
  assessment: “只要成员足够多样，任何爵士专辑都一定成功”是否准确概括教材研究？请改写。
- id: KP-SUC-474
  title: 用部分重叠的关系组合兼顾熟悉与新鲜
  difficulty: 进阶
  prerequisites:
  - KP-SUC-471
  - KP-SUC-473
  objectives:
  - 识别新成员、老友和泛泛之交在团队组合中的不同位置。
  - 设计一个同时包含既有联系和新联系的成员组合。
  assessment: 给出一个全部由老搭档组成的团队，说明如何依据教材调整成员关系构成，而不是将成员全部替换为陌生人。
- id: KP-SUC-475
  title: 团队重组需要兼顾人才覆盖
  difficulty: 进阶
  prerequisites:
  - KP-SUC-473
  objectives:
  - 指出教材对电子游戏团队形态变化和人才覆盖的共同强调。
  - 区分仅仅更换成员与形成全面的人才组合。
  assessment: 一个电子游戏团队频繁换人但始终缺少部分所需人才，这是否满足教材描述的团队特点？说明理由。
- id: KP-SUC-476
  title: 复杂科研任务通过专业分工组织协作
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明教材为何认为复杂科学研究难以由个人独立完成。
  - 按计算、模拟和实验划分协作任务。
  assessment: 依据作者实验室的做法，为一个同时需要计算、模拟和实验的项目列出分工结构。
- id: KP-SUC-477
  title: 科研团队将新老成员搭配与弱连接结合
  difficulty: 进阶
  prerequisites:
  - KP-SUC-474
  - KP-SUC-476
  objectives:
  - 识别作者实验室实践中的新手、老手与弱连接安排。
  - 将关系混搭原则转化为科研项目的成员配置。
  assessment: 为一个只包含资深熟人的研究团队提出成员配置调整，要求同时体现新老搭配和弱连接。
- id: KP-SUC-478
  title: 用GitHub关注者数量研究团队成功
  difficulty: 入门
  prerequisites: []
  objectives:
  - 指出GitHub研究中的团队组织特点与成功指标。
  - 区分关注者数量和代码产出数量。
  assessment: 教材如何衡量GitHub团队的成功？成员未曾见面是否妨碍这些团队成为研究对象？
- id: KP-SUC-479
  title: GitHub团队的成功表现高度不均衡
  difficulty: 入门
  prerequisites:
  - KP-SUC-478
  objectives:
  - 描述GitHub研究中成功表现的分布特点。
  - 区分团队内部贡献不均与团队之间成功不均。
  assessment: “不同项目获得的关注相差悬殊”与“一个项目中少数人完成多数代码”分别描述哪一种不均衡？
- id: KP-SUC-480
  title: 团队优于单干不等于成员贡献必须均等
  difficulty: 进阶
  prerequisites:
  - KP-SUC-478
  objectives:
  - 同时陈述团队较成功和一人完成最大部分代码这两项发现。
  - 解释两项发现为何不矛盾。
  assessment: 有人认为“多数代码由一个人完成，因此其他成员没有价值，也不需要团队”，请依据教材回应。
- id: KP-SUC-481
  title: 自发组织也会产生主导输出的领导者
  difficulty: 入门
  prerequisites:
  - KP-SUC-478
  objectives:
  - 指出GitHub团队中自然产生的领导现象。
  - 区分自发组织与不存在领导者。
  assessment: 为什么不能从GitHub团队自发组织、成员通常未谋面，推断它们不存在领导者？
- id: KP-SUC-482
  title: 团队规模扩大时个人贡献更不均衡
  difficulty: 进阶
  prerequisites:
  - KP-SUC-480
  objectives:
  - 陈述团队规模与贡献不均衡程度的关系。
  - 列出教材用于支持该现象的不同协作场景。
  assessment: 根据GitHub、维基百科和高中生合成生物团队的材料，预测扩大团队规模是否会自动使贡献更加平均，并说明依据。
- id: KP-SUC-483
  title: 单一领导者的主导程度与团队成功相关
  difficulty: 进阶
  prerequisites:
  - KP-SUC-481
  objectives:
  - 陈述教材关于单一领导者主导程度与团队成功的研究发现。
  - 区分单一领导与领导者独自完成全部任务。
  assessment: 如何准确解释“团队越由一个领导者单独主导，越成功”，同时避免将其解释为不需要其他成员？
- id: KP-SUC-484
  title: 协作产生设想与统一引导设想可以分开
  difficulty: 进阶
  prerequisites:
  - KP-SUC-483
  objectives:
  - 区分设想的产生过程与设想的打造引导过程。
  - 解释教材如何修正“恢宏设想不在会议上诞生”的说法。
  assessment: 一个设想来自集体讨论，随后由一位远见者统一推进，这是否符合教材观点？说明两个阶段的不同作用。
- id: KP-SUC-485
  title: 领导者负责整合、纠错与把关
  difficulty: 入门
  prerequisites:
  - KP-SUC-483
  objectives:
  - 列出领导者在教材中承担的三项具体职能。
  - 区分领导者的整合职责与成员提供技能、查漏补缺的职责。
  assessment: 将整合方案、纠正偏差、最终把关、提供专门技能和查漏补缺分配给教材所描述的角色。
- id: KP-SUC-486
  title: 团队协作中保留最终仲裁责任
  difficulty: 进阶
  prerequisites:
  - KP-SUC-485
  objectives:
  - 指出作者在实验室中承担的最终仲裁角色。
  - 区分多人分工与最终决定权无人负责。
  assessment: 一个研究团队分工完整，却没有人在意见冲突时承担最终仲裁，教材的实验室案例提供了什么补充？
- id: KP-SUC-487
  title: 按个人产出选拔与按群体产出选拔的区别
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 区分缪尔实验中选择每笼高产个体与选择高产笼的两种策略。
  - 指出两种策略评价对象的层级差异。
  assessment: 复述缪尔的两种选育方案，说明它们分别以什么为选择单位。
- id: KP-SUC-488
  title: 群体绩效不能由优秀个体绩效简单相加
  difficulty: 进阶
  prerequisites:
  - KP-SUC-487
  objectives:
  - 比较六代后两组鸡群的产蛋与健康结果。
  - 用实验结果反驳“最强个体组合必然最强”的推断。
  assessment: 教材中高产笼选育组产蛋量增加多少？超级母鸡后代出现了什么结果？两者共同否定了什么团队假设？
- id: KP-SUC-489
  title: 将个人凌驾于团队之上的选人方式可能引发内斗
  difficulty: 进阶
  prerequisites:
  - KP-SUC-488
  objectives:
  - 说明超级母鸡实验中内斗如何伴随群体产出受损。
  - 依据教材评价只看个人能力或地位的选人方式。
  assessment: 某团队只招募各单位最出名的人，却不考虑他们能否协作。用教材的动物实验及人类团队材料指出这种策略的风险。
- id: KP-SUC-490
  title: 能人太多效应不等于人才没有价值
  difficulty: 进阶
  prerequisites:
  - KP-SUC-489
  objectives:
  - 说明教材用学术团队、球类研究和全明星组合揭示的配置风险。
  - 区分反对唯个人能力选人与反对招募有能力的成员。
  assessment: 将“不要招募优秀人才，否则团队会失败”改写为符合教材的选人教训。
- id: KP-SUC-491
  title: 个体智力的预测价值不能直接移用于集体智慧
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 对比教材对个人智力测验预测价值与团队高智商成员优势的不同陈述。
  - 区分个体成功预测与团队表现预测。
  assessment: 为什么“智力测验能稳定预测个人学术和职业成功”不能直接推出“拥有最高智商成员的小组表现最好”？
- id: KP-SUC-492
  title: 通过小组完成多种任务考察集体智慧
  difficulty: 入门
  prerequisites:
  - KP-SUC-491
  objectives:
  - 描述伍里研究采用三人小组完成不同任务的方式。
  - 指出教材没有将个人智力或意志力视为该研究中的关键因素。
  assessment: 伍里的研究是只测成员个人智商，还是观察小组完成任务？请结合列砖、购物等任务说明。
- id: KP-SUC-493
  title: 识别他人情绪的能力与集体智慧相关
  difficulty: 入门
  prerequisites:
  - KP-SUC-492
  objectives:
  - 指出教材中高集体智慧小组成员的情绪识别特点。
  - 将情绪识别与单纯的个人智力区分。
  assessment: 在教材研究中，成员善于识别他人情绪与小组集体智慧有什么关系？
- id: KP-SUC-494
  title: 少数人垄断话语权与较低集体智慧相关
  difficulty: 入门
  prerequisites:
  - KP-SUC-492
  objectives:
  - 识别讨论中少数人垄断话语权的模式。
  - 陈述该模式与集体智慧的关系。
  assessment: 一个小组由两人包办所有发言，其余人无法参与。依据教材指出这种讨论方式的风险。
- id: KP-SUC-495
  title: 女性成员参与与较高集体智慧的研究发现
  difficulty: 入门
  prerequisites:
  - KP-SUC-492
  objectives:
  - 准确陈述教材关于女性成员参与的研究结果。
  - 避免把团队层面的发现改写为对每个个体能力的判断。
  assessment: “研究中有女性成员的团队集体智力更高”能否改写成“任何女性都比任何男性更聪明”？说明两种说法的差别。
- id: KP-SUC-496
  title: 群体思想表现为对缺陷计划求一致而不寻找替代方案
  difficulty: 入门
  prerequisites: []
  objectives:
  - 识别教材所述群体思想的两项表现。
  - 区分表面一致与充分检视方案。
  assessment: 一个小团体明知计划存在缺陷，仍以统一意见为目标并拒绝讨论替代方案。这体现了什么问题？
- id: KP-SUC-497
  title: 运作良好的团队需要有意识地设计
  difficulty: 进阶
  prerequisites:
  - KP-SUC-474
  - KP-SUC-493
  - KP-SUC-494
  - KP-SUC-496
  objectives:
  - 依据教材的团队研究提出有依据的成员与互动安排。
  - 说明为何不能把团队有效运作视为人员聚集后的自动结果。
  assessment: 一个团队已出现沉闷、求一致和少数人包办讨论的问题，请从教材已述因素中提出两项有依据的调整。
- id: KP-SUC-498
  title: 单一领导与成员充分参与并不矛盾
  difficulty: 挑战
  prerequisites:
  - KP-SUC-485
  - KP-SUC-494
  objectives:
  - 区分领导者承担统一引导责任与垄断讨论话语权。
  - 说明团队如何同时保留成员贡献和单一领导。
  assessment: 有人认为“既然少数人垄断发言有害，就应该取消单一领导者”。请结合教材的两类研究指出推论中的混淆。
- id: KP-SUC-499
  title: 正常运转与取得重大突破对领导的要求不同
  difficulty: 进阶
  prerequisites:
  - KP-SUC-483
  objectives:
  - 区分团队能够运转与团队取得重大突破。
  - 陈述教材对缺乏远见领导者的团队所作的判断。
  assessment: 一个团队没有远见型领导者，但日常工作能够完成，这是否反驳教材的领导观点？说明理由。
- id: KP-SUC-500
  title: 受众反应重要的领域尤其强调远见者引领
  difficulty: 进阶
  prerequisites:
  - KP-SUC-499
  objectives:
  - 指出教材特别强调远见型领导者的领域条件。
  - 用戴维斯等例子说明教材所指的引领角色。
  assessment: 教材为什么在讨论受众反应重要的领域时举出戴维斯、奥普拉和贝佐斯？这些例子强调哪一类团队角色？
- id: KP-SUC-501
  title: 通过行为模式而非谈话内容研究团队交流
  difficulty: 入门
  prerequisites: []
  objectives:
  - 描述彭特兰使用电子徽章观察交流的研究方法。
  - 区分交流行为模式与谈话内容。
  assessment: 在电话中心的六周研究中，电子徽章研究主要关注什么？为什么不能把教材发现表述成“某种谈话主题最有效”？
- id: KP-SUC-502
  title: 面对面非正式交流具有团队工作价值
  difficulty: 入门
  prerequisites:
  - KP-SUC-501
  objectives:
  - 说明教材为何重视面对面闲聊和饮水机旁交流。
  - 区分表面上未执行任务与没有工作价值。
  assessment: 一位管理者拟禁止员工所有工作间隙的面对面闲聊。依据电话中心研究评价这一做法。
- id: KP-SUC-503
  title: 信息传递高效不等于团队交流价值最高
  difficulty: 进阶
  prerequisites:
  - KP-SUC-502
  objectives:
  - 对比教材对电子邮件效率与交流价值的评价。
  - 解释为何不能仅凭传递效率选择所有团队沟通方式。
  assessment: “邮件比闲聊高效，因此应该用邮件替代全部面对面交流”是否符合教材？指出其评价标准上的遗漏。
- id: KP-SUC-504
  title: 用运营指标检验交流安排的改善效果
  difficulty: 进阶
  prerequisites:
  - KP-SUC-502
  objectives:
  - 列出电话中心案例中的话务时间和年收入变化。
  - 区分交流感受改善与可测量的运营改善。
  assessment: 教材报告的话务时间下降范围和年增收约数是多少？这些指标如何支持交流安排具有实际工作价值的判断？
- id: KP-SUC-505
  title: 团队交流规律不只适用于电话中心
  difficulty: 入门
  prerequisites:
  - KP-SUC-502
  objectives:
  - 列出教材提及的其他应用场景。
  - 依据跨场景材料判断不能把交流规律限定为电话工作特性。
  assessment: 除电话中心外，教材还在哪些场景提到相同的交流规律？这些材料扩展了哪一结论的适用范围？
- id: KP-SUC-506
  title: 平衡团队内部与外部交流
  difficulty: 进阶
  prerequisites:
  - KP-SUC-502
  objectives:
  - 区分团队内部交流与对外交流。
  - 指出教材强调的是两类交流的平衡而非只增加其中一类。
  assessment: 一个团队内部交流频繁，却几乎没有外部交流。依据教材指出其交流配置还缺少什么。
- id: KP-SUC-507
  title: 通过空间安排促进工作中的自然交流
  difficulty: 入门
  prerequisites:
  - KP-SUC-502
  objectives:
  - 识别加长午餐桌这一促进交流的具体措施。
  - 说明改善交流不一定需要复杂制度或正式会议。
  assessment: 若希望低成本增加成员在工作中的交流机会，教材提供了什么空间调整例子？
- id: KP-SUC-508
  title: 下班社交不能直接替代工作中的交流安排
  difficulty: 进阶
  prerequisites:
  - KP-SUC-507
  objectives:
  - 对比教材中加长午餐桌与下班喝酒的效果。
  - 区分增加社交活动与改善有效交流模式。
  assessment: 一位负责人打算取消午餐交流空间，改为定期下班喝酒。教材中的比较是否支持这种替代？
- id: KP-SUC-509
  title: 用交际可视化反馈促进交流改进
  difficulty: 进阶
  prerequisites:
  - KP-SUC-501
  objectives:
  - 指出教材提到的交际可视化改进手段。
  - 说明行为模式记录可以作为调整交流的反馈。
  assessment: 除改变空间或组织活动外，教材还提出了什么反馈方式来帮助成员改进交流？
- id: KP-SUC-510
  title: 禁三元组的关系结构
  difficulty: 进阶
  prerequisites:
  - KP-SUC-474
  objectives:
  - 准确描述两个互不相连的人分别与第三人紧密相连的结构。
  - 从三人关系图中识别禁三元组。
  assessment: 甲与乙关系紧密，甲与丙关系紧密，乙与丙没有联系。画出关系图并判断是否属于教材所称的禁三元组。
- id: KP-SUC-511
  title: 禁三元组兼顾合作熟悉感与新鲜感
  difficulty: 进阶
  prerequisites:
  - KP-SUC-510
  objectives:
  - 解释禁三元组中熟悉感与新鲜感分别来自哪些关系。
  - 结合凯里参与录制的案例说明这一结构的组队价值。
  assessment: 戴维斯邀请凯里参与《不速之客弗莱迪》的录制，教材为何将其视为善用禁三元组？请从既有合作联系和新的相遇两方面回答。
- id: KP-SUC-512
  title: 团队成功的最优配置结合自发贡献与单一引领
  difficulty: 挑战
  prerequisites:
  - KP-SUC-474
  - KP-SUC-485
  - KP-SUC-498
  - KP-SUC-511
  objectives:
  - 陈述章末提出的成员自发出力与单一领导者引领的组合。
  - 区分这种组合与无人统一引领或领导者包办一切。
  assessment: 比较领导者包办全部工作、所有决定分散且无人统领、成员自发贡献并由一人统一引领三种配置，指出哪一种符合章末结论并解释差异。
- id: KP-SUC-513
  title: 现代科学发现由个人研究转向团队协作
  difficulty: 入门
  prerequisites: []
  objectives:
  - 对比独行天才叙事与现代团队科学的组织方式。
  - 解释诺贝尔奖最多授予三人与大型科研团队之间的张力。
  assessment: 为什么一项发现有上百位作者，而最多三人的奖励规则可能无法覆盖全部贡献？
- id: KP-SUC-514
  title: 团队成员的可见度不等于实际贡献
  difficulty: 入门
  prerequisites: []
  objectives:
  - 区分团队成员获得的公众关注与其实际贡献。
  - 用伴奏乐手或巴蒂尔的案例说明低可见度贡献。
  assessment: 观众只记住歌星，能否据此判断伴奏乐手对演出不重要？说明理由。
- id: KP-SUC-515
  title: 个人统计表现可能遗漏成员对团队的作用
  difficulty: 进阶
  prerequisites:
  - KP-SUC-514
  objectives:
  - 用巴蒂尔案例说明个人数据与团队获胜表现可能不一致。
  - 指出评价成员时只看个人统计的局限。
  assessment: 巴蒂尔个人数据平庸，但有他时球队更常获胜。这对评价成员贡献有什么启示？
- id: KP-SUC-516
  title: 功劳算法的任务是从多人合作中定位荣誉获得者
  difficulty: 入门
  prerequisites:
  - KP-SUC-513
  objectives:
  - 说明沈华伟算法要解决的多人论文功劳分配问题。
  - 区分预测荣誉归属与识别实际工作量这两种任务。
  assessment: 在137位作者的W和Z粒子论文中，算法试图预测什么，而不是直接测量什么？
- id: KP-SUC-517
  title: 作者署名顺序不能直接决定荣誉归属
  difficulty: 入门
  prerequisites:
  - KP-SUC-516
  objectives:
  - 用卢比亚和范德梅尔的署名位置反驳按作者排序判断获奖者的做法。
  assessment: 两名获奖者在137人作者名单中分别排第105位和第126位。这说明署名顺序不能替代什么判断？
- id: KP-SUC-518
  title: 历史预测命中不等于功劳算法永不失效
  difficulty: 进阶
  prerequisites:
  - KP-SUC-516
  objectives:
  - 区分教材报告的历史预测表现与算法对未来的保证。
  - 指出教材同时报告了预测吻合与功劳争议中的不一致。
  assessment: 教材报告算法具有很高的历史预测准确性，又叙述了2008年化学奖预测不一致。能否据此宣称算法永远正确？
- id: KP-SUC-519
  title: 算法预测的功劳归属可以与正式获奖结果不同
  difficulty: 入门
  prerequisites:
  - KP-SUC-516
  objectives:
  - 复述算法对普拉舍的判断与2008年实际授奖之间的差异。
  - 区分算法识别的荣誉候选人与正式获奖者。
  assessment: 普拉舍被算法选中是否意味着他实际获得了2008年诺贝尔化学奖？说明两者的区别。
- id: KP-SUC-520
  title: 当前职业身份不能替代对历史科学贡献的判断
  difficulty: 入门
  prerequisites:
  - KP-SUC-519
  objectives:
  - 用普拉舍离开科研岗位后的处境说明职业身份与既有贡献可以分离。
  assessment: 普拉舍近十年未发论文、在汽车专卖店开接送车，是否足以否定他早先的科学贡献？
- id: KP-SUC-521
  title: 绿色荧光蛋白的发光性质与标记用途
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明GFP是教材所述使水母发光的蛋白质。
  - 解释将GFP比作依附于蛋白质的微小手电筒所表达的用途。
  assessment: 教材为什么把GFP称为微小手电筒和生物化学的导航星？
- id: KP-SUC-522
  title: 普拉舍在GFP研究中的开创性贡献
  difficulty: 入门
  prerequisites:
  - KP-SUC-521
  objectives:
  - 列出普拉舍识别GFP应用潜力、克隆GFP及发现其基因编码的贡献。
  - 区分这些开创性工作与后来研究者的应用开发。
  assessment: 根据教材指出两项属于普拉舍而非后来获奖者的GFP研究贡献。
- id: KP-SUC-523
  title: 引用行为为功劳分配留下群体认知痕迹
  difficulty: 进阶
  prerequisites:
  - KP-SUC-516
  objectives:
  - 解释论文引用方式为何能为分析影响力和功劳归属提供线索。
  - 说明算法测绘的是同行群体的认知。
  assessment: 功劳算法为什么分析引用痕迹，而不必直接观察每位作者的实验过程？
- id: KP-SUC-524
  title: 同行的关注与忽略塑造功劳归属
  difficulty: 进阶
  prerequisites:
  - KP-SUC-523
  objectives:
  - 区分能力表现、实际工作与他人认定的功劳。
  - 解释同行关注不同合作者如何影响荣誉分配。
  assessment: 两个人共同完成工作，为什么同行可能把主要功劳归给其中一人？
- id: KP-SUC-525
  title: 声誉对功劳归属的作用具有领域相关性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-524
  objectives:
  - 用与教皇合写论文的思想实验说明领域声誉的作用。
  - 判断同一合作者在不同研究主题下可能获得的功劳差异。
  assessment: 按教材的思想实验，与教皇合写神学论文和网络科学论文，功劳归属为什么可能相反？
- id: KP-SUC-526
  title: 持续深耕同一领域有助于建立成果归属
  difficulty: 进阶
  prerequisites:
  - KP-SUC-523
  - KP-SUC-525
  objectives:
  - 解释持续留在某领域为何有利于获得该领域成果的功劳。
  - 识别职业轨迹与成果主题一致所产生的归属优势。
  assessment: 两名合作者中，一人持续研究该主题，另一人长期离开。根据教材，前者为何更可能获得同行归功？
- id: KP-SUC-527
  title: 成功第四定律中的团队多样性要求
  difficulty: 入门
  prerequisites: []
  objectives:
  - 指出多样性是教材提出的团队成功条件之一。
  - 区分团队多样性与个人明星化。
  assessment: 根据第四定律，团队建设是否只需集中资源于一位明星？指出被这种做法忽略的条件。
- id: KP-SUC-528
  title: 成功第四定律中的团队平衡性要求
  difficulty: 入门
  prerequisites:
  - KP-SUC-527
  objectives:
  - 指出平衡性是与多样性并列的团队成功条件。
  - 识别仅强调多样性而遗漏平衡性的表述。
  assessment: “只要团队足够多样，就完整满足了第四定律的团队条件。”这句话遗漏了什么？
- id: KP-SUC-529
  title: 团队共同成功与功劳集中于一人可以并存
  difficulty: 进阶
  prerequisites:
  - KP-SUC-524
  - KP-SUC-527
  - KP-SUC-528
  objectives:
  - 完整表述第四定律中团队成功条件与功劳集中之间的反差。
  - 区分创造团队成果与分配个人荣誉两个问题。
  assessment: “团队成功需要多人协作，因此荣誉必然平均分配”为什么不符合第四定律？
- id: KP-SUC-530
  title: 具体个人形象比抽象数据更容易引发关注
  difficulty: 入门
  prerequisites: []
  objectives:
  - 用叙利亚幼童照片引发捐款增长的案例说明个人形象的动员作用。
  - 对比具体个体与抽象数据在吸引注意方面的差异。
  assessment: 教材中的幼童照片案例如何解释人们更容易注意一个具体的人，而非大量数据点？
- id: KP-SUC-531
  title: 对具体对象的注意倾向是明星聚焦的认知解释
  difficulty: 进阶
  prerequisites:
  - KP-SUC-530
  objectives:
  - 复述教材用猛兽、浆果等具体对象解释注意倾向的思路。
  - 将这一倾向与人们聚焦个别明星联系起来。
  assessment: 教材如何从人对具体对象的注意倾向，解释复杂团队容易被一个人的形象替代？
- id: KP-SUC-532
  title: 英雄崇拜文化强化个人化的功劳叙事
  difficulty: 入门
  prerequisites:
  - KP-SUC-529
  objectives:
  - 解释崇拜单独面孔或英雄的文化如何强化功劳集中。
  - 识别将集体成果完全归于著名人物的叙事方式。
  assessment: 把复杂成果全部讲成某位英雄的个人创造，会遮蔽哪一类信息？
- id: KP-SUC-533
  title: 优先连接使既有声誉继续吸引功劳
  difficulty: 进阶
  prerequisites:
  - KP-SUC-524
  objectives:
  - 解释功劳分配中的锦上添花机制。
  - 用只贷款给已有贷款者的银行比喻说明声誉的累积优势。
  assessment: 一位已有声誉的研究者为什么更容易被认定为新合作成果的主要贡献者？
- id: KP-SUC-534
  title: 与名人合作可能发生功劳虹吸
  difficulty: 进阶
  prerequisites:
  - KP-SUC-533
  objectives:
  - 说明名人名字如何使他人的贡献被误归于名人。
  - 用大顺与巴拉巴西的案例识别功劳虹吸。
  assessment: 他人把大顺投入心血的工作归给巴拉巴西，这体现了什么合作风险？
- id: KP-SUC-535
  title: 学徒制能够提供职业资源与信誉支持
  difficulty: 入门
  prerequisites: []
  objectives:
  - 列出与权威合作可获得的人脉、履历和推荐信支持。
  - 说明这些资源为何构成学徒制的吸引力。
  assessment: 根据教材，年轻研究者选择与权威合作，可能获得哪三类直接职业资源？
- id: KP-SUC-536
  title: 长期依附权威可能妨碍独立声誉形成
  difficulty: 进阶
  prerequisites:
  - KP-SUC-534
  - KP-SUC-535
  objectives:
  - 区分学徒制的近期资源收益与长期声誉风险。
  - 解释为什么长期停留在伴奏角色可能不利于成为主角。
  assessment: 一名研究者不断获得导师提供的机会，却始终不被独立识别。教材会如何解释其长期风险？
- id: KP-SUC-537
  title: 同一项成果的功劳分配会随时间改变
  difficulty: 进阶
  prerequisites:
  - KP-SUC-526
  objectives:
  - 用阿什金与朱棣文案例说明功劳归属并非发表时固定。
  - 解释初始功劳比例与最终获奖结果可能不同。
  assessment: 阿什金最初获得79%的功劳、朱棣文仅5%，为什么这些比例不能直接决定后来的获奖归属？
- id: KP-SUC-538
  title: 后续持续产出能够重塑早期成果的功劳归属
  difficulty: 进阶
  prerequisites:
  - KP-SUC-537
  objectives:
  - 描述朱棣文持续高产与功劳逐渐转移之间的关系。
  - 将后续研究轨迹与同行对早期成果的重新归功联系起来。
  assessment: 朱棣文案例如何说明后续产出不仅影响新成果的声誉，也可能影响旧成果的归属？
- id: KP-SUC-539
  title: 开拓独立研究领域有助于摆脱导师阴影
  difficulty: 进阶
  prerequisites:
  - KP-SUC-536
  - KP-SUC-526
  objectives:
  - 说明在无人涉足领域建立研究方向的声誉策略。
  - 用冈萨雷斯深耕人类流动性的案例解释独立方向与持续投入的结合。
  assessment: 根据教材，为一位长期被导师声誉遮蔽的研究者提出一项建立独立识别度的策略，并说明理由。
- id: KP-SUC-540
  title: 缺乏成果控制权可能导致贡献者与署名者分离
  difficulty: 进阶
  prerequisites:
  - KP-SUC-514
  objectives:
  - 用达琳·洛夫的录音被挪给其他乐队的案例说明成果控制权的重要性。
  - 区分实际演唱者、公众识别的表演者与成果控制者。
  assessment: 洛夫实际演唱的歌曲却被安排由其他乐队假唱，这如何造成贡献与公众归功的分离？
- id: KP-SUC-541
  title: 公开且持续地呈现本人作品有助于重建成果关联
  difficulty: 进阶
  prerequisites:
  - KP-SUC-540
  objectives:
  - 说明洛夫反复在电视节目演唱《圣诞节》如何帮助她重新获得关注。
  - 识别使本人身份与作品持续共同出现的策略。
  assessment: 与长期只在幕后演唱相比，洛夫每年公开演唱自己的代表歌曲，在声誉形成上有什么不同？
- id: KP-SUC-542
  title: 与明星共同工作不同于永远为明星伴奏
  difficulty: 进阶
  prerequisites:
  - KP-SUC-536
  - KP-SUC-541
  objectives:
  - 区分具有独立身份的合作角色与被明星身份覆盖的辅助角色。
  - 用洛夫后期合作与早期伴唱的差异说明角色转换。
  assessment: 教材提出“同明星工作，而非为其伴唱”，其重点是拒绝明星合作，还是改变合作中的身份与成果归属？
- id: KP-SUC-543
  title: 功劳与职业回报分配存在性别差异
  difficulty: 入门
  prerequisites:
  - KP-SUC-524
  objectives:
  - 复述教材给出的收入差距与经济学女教授终身教职被拒率差距。
  - 区分收入指标与终身教职结果指标。
  assessment: 教材用哪两类职业回报指标呈现性别差异？为什么不能把它们当成同一个指标？
- id: KP-SUC-544
  title: 判断性别回报差异需要排除替代解释
  difficulty: 进阶
  prerequisites:
  - KP-SUC-543
  objectives:
  - 列出教材讨论中排除的效率、质量、自信与竞争力差异。
  - 解释为什么不能直接用能力或表现差异解释所述聘任差距。
  assessment: 有人把教材中的女性终身教职劣势解释为研究质量较低，这与教材报告的哪些排除结果冲突？
- id: KP-SUC-545
  title: 独作条件下女性经济学者的成果更容易获得明确归属
  difficulty: 进阶
  prerequisites:
  - KP-SUC-543
  - KP-SUC-544
  objectives:
  - 指出教材所述独作条件下女性获聘率与男性相同。
  - 复述每篇独作对应获聘率增加8%至9%的研究结果。
  assessment: 女性独作时获聘率与男性相同，这一结果如何帮助区分性别本身与合作成果归属问题？
- id: KP-SUC-546
  title: 女性经济学者的合作成果可能得不到相应聘任回报
  difficulty: 进阶
  prerequisites:
  - KP-SUC-545
  objectives:
  - 对比教材中女性独作与合作对应的获聘结果。
  - 指出与男性合作在所述研究中几乎不带来相应获聘收益。
  assessment: 同样增加一篇论文，为什么不能根据教材假定女性的独作与男女合作论文具有相同的聘任回报？
- id: KP-SUC-547
  title: 合作形式对职业回报的影响具有性别不对称性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-546
  objectives:
  - 对比教材中男性与女性在独作、合作条件下的聘任表现。
  - 识别把女性合作惩罚视为所有人共同经历的错误。
  assessment: 教材称男性无论独作还是合作，聘用率不因该形式改变。这与女性结果形成了什么对照？
- id: KP-SUC-548
  title: 团队表现更好不保证女性成员获得相应功劳
  difficulty: 进阶
  prerequisites:
  - KP-SUC-529
  - KP-SUC-546
  objectives:
  - 解释含女性团队表现更佳与女性合作回报不足为何能够并存。
  - 区分团队绩效优势与成员奖励公平性。
  assessment: 含女性的团队表现更好，是否足以证明女性成员能获得公平的职业回报？
- id: KP-SUC-549
  title: 科研成果不会自动转化为稳定的职业地位
  difficulty: 入门
  prerequisites:
  - KP-SUC-522
  objectives:
  - 用普拉舍终身教职申请失败并离任的经历说明科研贡献与职业延续的区别。
  - 识别职业评审与研究发现之间并非自动对应的关系。
  assessment: 普拉舍已有GFP开创性工作却仍离开研究岗位，这反驳了哪一种关于科研贡献与职业保障的简单假设？
- id: KP-SUC-550
  title: 分享关键研究材料能够使他人延续研究路线
  difficulty: 入门
  prerequisites:
  - KP-SUC-522
  objectives:
  - 描述普拉舍离开前寄出克隆GFP基因与后续研究之间的联系。
  - 区分材料共享对科学进展的作用与共享者个人是否获奖。
  assessment: 普拉舍寄出克隆的GFP基因如何使其研究方向在他离开后仍得以发展？
- id: KP-SUC-551
  title: 将GFP植入线虫验证了其应用愿景
  difficulty: 入门
  prerequisites:
  - KP-SUC-521
  - KP-SUC-550
  objectives:
  - 指出查尔菲通过将GFP植入线虫验证应用愿景的贡献。
  - 区分基因克隆与应用验证两个研究环节。
  assessment: 普拉舍克隆GFP与查尔菲将其植入线虫，分别对应哪一种研究贡献？
- id: KP-SUC-552
  title: GFP基因变异扩展了荧光颜色品系
  difficulty: 入门
  prerequisites:
  - KP-SUC-521
  - KP-SUC-550
  objectives:
  - 指出钱永健通过基因变异培育多彩GFP品系的贡献。
  - 区分工具扩展与最初发现基因编码的工作。
  assessment: 教材中钱永健对GFP工具作出了什么扩展？这与普拉舍的开创性工作有何不同？
- id: KP-SUC-553
  title: 后续开发者可能成为公众认知中的发现者
  difficulty: 进阶
  prerequisites:
  - KP-SUC-526
  - KP-SUC-551
  - KP-SUC-552
  objectives:
  - 说明GFP继承者如何逐渐成为该成果的代表人物。
  - 区分科学工作的先后链条与社会认知中的发现者标签。
  assessment: 为什么不能仅凭公众最熟悉的GFP代表人物，反推出谁最先完成了全部关键工作？
- id: KP-SUC-554
  title: 轨迹一致与广受认可有利于获归功但也可能造成错判
  difficulty: 进阶
  prerequisites:
  - KP-SUC-524
  - KP-SUC-526
  - KP-SUC-553
  objectives:
  - 概括教材所述功劳偏向职业轨迹一致者或广受认可者的规律。
  - 解释这一分配方式为何可能遗漏早期贡献者。
  assessment: 根据普拉舍案例，同行依赖职业轨迹和既有认可来归功，可能出现什么误判？
- id: KP-SUC-555
  title: 功劳由无形社会网络而非单一仲裁者分配
  difficulty: 进阶
  prerequisites:
  - KP-SUC-523
  - KP-SUC-524
  objectives:
  - 区分正式授奖机构与长期塑造功劳认知的社会网络。
  - 解释为何不能把功劳归属完全归因于某个评委或仲裁人。
  assessment: 即使某个委员会负责颁奖，为什么教材仍强调功劳由无形网络分配？
- id: KP-SUC-556
  title: 成功的集体性既涉及成果创造也涉及社会认可
  difficulty: 进阶
  prerequisites:
  - KP-SUC-513
  - KP-SUC-555
  objectives:
  - 说明教材所说成功是集体行为，不仅指共同完成工作。
  - 将团队协作与社会网络认可联系起来解释成功。
  assessment: 一个人独立完成作品后仍需要他人的关注和认可，这是否与成功是集体行为相符？说明理由。
- id: KP-SUC-557
  title: 争取应得功劳需要主动建立个人声誉
  difficulty: 进阶
  prerequisites:
  - KP-SUC-539
  - KP-SUC-542
  - KP-SUC-555
  objectives:
  - 从教材案例中选择建立独立方向或公开关联本人作品的做法。
  - 说明争取应得功劳与占有他人功劳的区别。
  assessment: 为一名成果经常被归给合作者的人，提出一项教材支持的声誉行动，并解释它如何改善本人和成果的关联。
- id: KP-SUC-558
  title: 第四定律可同时指导协作增效与个人功劳保护
  difficulty: 挑战
  prerequisites:
  - KP-SUC-529
  - KP-SUC-557
  objectives:
  - 在合作方案中分别指出促进团队成功与维护个人识别度的措施。
  - 避免把团队合作和个人声誉视为只能二选一的目标。
  assessment: 设计一个简要合作方案，分别交代如何重视多样性与平衡性，以及如何避免本人贡献长期不可见。
- id: KP-SUC-559
  title: 面对挫折持续行动可能带来迟来的认可
  difficulty: 进阶
  prerequisites:
  - KP-SUC-541
  - KP-SUC-549
  objectives:
  - 对比洛夫与普拉舍面对职业挫折后的行动及其声誉结果。
  - 用洛夫晚年获得认可的经历说明当前处境并非最终结局。
  assessment: 教材以洛夫与普拉舍作对照，强调了什么行动差异？为什么这一对照不能被理解为坚持就保证获奖？
- id: KP-SUC-560
  title: 年龄决定创造力的青年特权假说
  difficulty: 入门
  prerequisites: []
  objectives:
  - 识别“创新和发现主要属于年轻人”的观点及其年龄决定论含义。
  - 区分关于创造力的名人断言与经验研究结论。
  assessment: 解释爱因斯坦“30岁前无贡献则永远不会有”的说法包含什么可被检验的预测。
- id: KP-SUC-561
  title: 早成现象的历史人物研究证据
  difficulty: 入门
  prerequisites:
  - KP-SUC-560
  objectives:
  - 复述西蒙顿研究的样本范围与主要发现。
  - 说明艺术家和作家的早成现象为何看似支持青年特权假说。
  assessment: 根据教材，指出西蒙顿分析的人物数量、所含人物类型及多数人留下历史足迹的年龄界限。
- id: KP-SUC-562
  title: 从天才样本推广到普通人的适用性问题
  difficulty: 进阶
  prerequisites:
  - KP-SUC-561
  objectives:
  - 说明为什么天才研究的结论需要在普通科学家中另行检验。
  - 将“凡人与天才是否服从同一规律”转化为可比较的研究问题。
  assessment: 如果要判断天才的早成模式是否适用于普通科学家，应补充研究哪类人及其什么生涯信息？
- id: KP-SUC-563
  title: 利用论文记录重建科学家的职业生涯
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 描述从论文数据重建个人发表历程的研究方法。
  - 指出教材研究使用的论文规模与科学家规模。
  assessment: 说明4000多万篇论文如何被组织成数万名科学家的生涯记录，以研究突破出现的时间。
- id: KP-SUC-564
  title: 按职业生涯时间观察最佳论文的早期集中现象
  difficulty: 入门
  prerequisites:
  - KP-SUC-563
  objectives:
  - 描述最佳论文在职业生涯不同阶段出现的分布趋势。
  - 区分职业生涯年数与个人生理年龄。
  assessment: 根据教材给出的前3年约13%、第25年约5%、第30年不足1%的描述，概括最佳论文出现时间的趋势，并指出横轴不是哪一种年龄。
- id: KP-SUC-565
  title: 天才与普通科学家的生涯突破模式相似
  difficulty: 入门
  prerequisites:
  - KP-SUC-562
  - KP-SUC-564
  objectives:
  - 陈述教材对天才与普通科学家突破时间模式的比较结论。
  - 区分生涯分布模式相似与成就大小相同。
  assessment: “天才与凡人的创造力模式并无二致”是否意味着两者论文影响力相同？结合研究问题说明。
- id: KP-SUC-566
  title: 以产量变化解释突破时间分布
  difficulty: 进阶
  prerequisites:
  - KP-SUC-564
  objectives:
  - 指出突破概率曲线与论文产量曲线近乎重合这一观察。
  - 提出产量而非创造力衰退解释早期突破集中的替代解释。
  assessment: 为什么发现突破曲线与产量曲线接近，会削弱“后期突破少是因为创造力衰退”的解释？
- id: KP-SUC-567
  title: 累积被引随时间变化对比较的影响
  difficulty: 进阶
  prerequisites:
  - KP-SUC-563
  objectives:
  - 说明科学家的被引记录为何不是固定不变的。
  - 指出直接比较不同观察阶段的累积被引可能造成的问题。
  assessment: 科学家的论文在其身后仍可能继续被引，这一事实为什么要求研究者谨慎比较不同人的影响力记录？
- id: KP-SUC-568
  title: 用可比生涯样本检验年龄效应
  difficulty: 进阶
  prerequisites:
  - KP-SUC-567
  objectives:
  - 解释“苹果与苹果比”在教材研究中的含义。
  - 说明转向退休科学家样本的比较目的。
  assessment: 教材为什么不直接把仍在发展的生涯与已经结束的生涯混在一起比较，而转向退休科学家？
- id: KP-SUC-569
  title: 按作品序号而非发表年份重新分析突破
  difficulty: 进阶
  prerequisites:
  - KP-SUC-566
  - KP-SUC-568
  objectives:
  - 将个人论文按第1篇、第2篇等顺序重新标记。
  - 说明从时间轴转为作品序号轴如何用于检验产量解释。
  assessment: 给出一名科学家各年发表的论文清单，按发表顺序编号，并解释这种编号与按年份分组的区别。
- id: KP-SUC-570
  title: 任一篇论文都有成为个人最佳论文的机会
  difficulty: 进阶
  prerequisites:
  - KP-SUC-569
  objectives:
  - 陈述教材关于不同论文序号成为个人最佳论文概率的发现。
  - 区分成为个人最佳论文的机会均等与论文实际影响力相同。
  assessment: 根据教材，个人第1篇和后期某一篇论文成为其最佳论文的机会有何关系？这是否意味着两篇论文的实际影响力相同？
- id: KP-SUC-571
  title: 用彩票比喻区分单次机会与尝试次数
  difficulty: 入门
  prerequisites:
  - KP-SUC-570
  objectives:
  - 用彩票比喻说明单次成功机会与一段时间内尝试次数的区别。
  - 解释为什么高产期更可能成为突破发生期。
  assessment: 在单张彩票中奖机会不变的条件下，为什么买30张的年份比只买1张的年份更可能中奖？将彩票、购票次数对应到论文研究。
- id: KP-SUC-572
  title: 生涯后期减产与突破减少的关系
  difficulty: 进阶
  prerequisites:
  - KP-SUC-571
  objectives:
  - 描述中年危机和家庭负担通过减产影响突破机会的解释链条。
  - 区分尝试减少与单次创造能力降低。
  assessment: 用“生活负担—产量—突破机会”的链条解释后期突破减少，并指出这一解释不需要假定什么。
- id: KP-SUC-573
  title: 持续尝试使突破不被限定在青年期
  difficulty: 入门
  prerequisites:
  - KP-SUC-570
  - KP-SUC-571
  objectives:
  - 概括教材由产量研究引出的持续尝试原则。
  - 区分“任何阶段仍有突破机会”与“坚持必然获得成功”。
  assessment: 一名研究者因已过40岁准备停止尝试。用本章研究结论回应，并说明结论是否保证其必定成功。
- id: KP-SUC-574
  title: 电喷雾离子化法的大分子测量思路
  difficulty: 入门
  prerequisites: []
  objectives:
  - 复述教材对电喷雾离子化法工作思路的简要描述。
  - 指出该技术在实验室中的应用地位。
  assessment: 根据教材，芬恩的方法把什么转化为什么，用来测量哪类对象？
- id: KP-SUC-575
  title: 芬恩案例对突破年龄上限的反证
  difficulty: 入门
  prerequisites:
  - KP-SUC-573
  - KP-SUC-574
  objectives:
  - 用芬恩晚年研究、重建实验室及获奖的经历反驳严格的年龄上限说。
  - 区分技术突破与获得社会奖项两个事件。
  assessment: 芬恩80多岁获诺贝尔奖并在晚年持续研究，能够反驳什么年龄断言？为什么不能把获奖年龄直接当作技术产生的年龄？
- id: KP-SUC-576
  title: 晚年职业转折可以出现在不同领域
  difficulty: 入门
  prerequisites:
  - KP-SUC-573
  objectives:
  - 列举教材中至少两种不同领域的晚年职业转折。
  - 区分首次亮相、创办事业和取得职位等不同成就事件。
  assessment: 从里克曼、克罗克、曼德拉和朱莉娅·查尔德中选两人，分别说明其较晚发生的职业事件，而不是笼统称为“晚年才有能力”。
- id: KP-SUC-577
  title: 想法价值r的含义
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明成功模型中r表示想法的价值。
  - 用教材的快餐店与瞬间传送门例子比较不同想法的r。
  assessment: 为什么教材把商场第6家快餐店的r描述为接近零，而把瞬间传送门的r描述为可能很大？
- id: KP-SUC-578
  title: Q因子是将想法转化为成功创新的能力
  difficulty: 入门
  prerequisites:
  - KP-SUC-577
  objectives:
  - 给出教材中Q因子的定义。
  - 区分想法价值与把想法落实为成功创新的能力。
  assessment: 两个人面对同一个想法却取得不同成果，教材模型用哪个变量描述其转化能力差异？
- id: KP-SUC-579
  title: 成功公式S=Qr的乘积关系
  difficulty: 进阶
  prerequisites:
  - KP-SUC-577
  - KP-SUC-578
  objectives:
  - 正确解释S、Q、r三个符号及其乘积关系。
  - 在给定Q和r的教学数值下计算S。
  assessment: 分别解释S=Qr中的三个变量；在假设Q=4、r=3时计算S，并说明这一结果同时取决于哪两个因素。
- id: KP-SUC-580
  title: 好想法不会自动转化为成功
  difficulty: 入门
  prerequisites:
  - KP-SUC-579
  objectives:
  - 解释风投格言“想法本身并不值钱”在本章中的强调重点。
  - 区分想法具有价值与想法已经实现价值。
  assessment: 教材一方面用r表示想法价值，另一方面引用“想法本身并不值钱”，两者如何在Q因子的框架内得到解释？
- id: KP-SUC-581
  title: 低Q限制高价值想法的实现
  difficulty: 进阶
  prerequisites:
  - KP-SUC-579
  objectives:
  - 解释低Q与高r组合为什么仍可能得到平庸结果。
  - 说明教材用苹果“牛顿”掌上机案例展示的组合关系。
  assessment: 按教材的案例归类，苹果“牛顿”掌上机说明了S=Qr中的哪一种限制？不要把问题简单归结为想法毫无价值。
- id: KP-SUC-582
  title: 高Q无法保证低价值想法成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-579
  objectives:
  - 解释高Q与低r组合为什么仍可能失败。
  - 用教材列举的乔布斯相关失败产品说明能力与项目结果的区别。
  assessment: 丽萨、NeXT、G4 Cube和MobileMe等案例在教材中用于解释哪种Q与r组合？为什么这些失败不必然推翻高Q判断？
- id: KP-SUC-583
  title: 高Q与高r共同促成突破
  difficulty: 入门
  prerequisites:
  - KP-SUC-579
  objectives:
  - 说明教材如何用高Q与高r的结合解释突破性成果。
  - 用iPhone案例分别指出人的转化能力与想法价值的作用。
  assessment: 教材为什么把iPhone归入高Q与高r的结合，而不是只归功于乔布斯个人或只归功于产品创意？
- id: KP-SUC-584
  title: 教材研究中Q因子的生涯稳定性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-578
  objectives:
  - 陈述教材关于Q因子在个人生涯中保持不变的研究结论。
  - 区分Q稳定与每个项目成功程度相同。
  assessment: 教材提出“22岁的我与现在的我Q相同”，这是否意味着两个年龄阶段的每一个项目都具有相同的S？用模型说明。
- id: KP-SUC-585
  title: 对反直觉研究结果进行复核
  difficulty: 进阶
  prerequisites:
  - KP-SUC-584
  objectives:
  - 描述教材中编辑和审稿人质疑Q稳定结论后的复核过程。
  - 区分对结论感到难以接受与用复核检验结论。
  assessment: 面对编辑和8位审稿人对Q稳定性的质疑，研究者采取了什么行动？约6个月复核后的结果是什么？
- id: KP-SUC-586
  title: 在Twitter用户中比较并验证Q稳定性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-568
  - KP-SUC-584
  objectives:
  - 指出Twitter验证采用粉丝量相同的用户进行比较。
  - 复述教材关于用户注册后Q稳定性的发现。
  assessment: 瓦罗尔比较Twitter用户时保持什么条件相同？教材报告的Q随注册后时间变化的结论是什么？
- id: KP-SUC-587
  title: 代表性成功可能遮蔽同一人的失败记录
  difficulty: 进阶
  prerequisites:
  - KP-SUC-582
  - KP-SUC-583
  objectives:
  - 说明乔布斯的突出成功为何可能使其失败项目被忽略。
  - 在评价高Q者时同时识别成功与失败记录。
  assessment: 只看iPhone而忽略乔布斯相关的失败产品，会对“高Q是否保证每次成功”形成什么错误判断？
- id: KP-SUC-588
  title: 反复失败可作为重新审视领域匹配的信号
  difficulty: 进阶
  prerequisites:
  - KP-SUC-578
  - KP-SUC-582
  objectives:
  - 说明教材为何建议反复失败者检查自己是否走错方向。
  - 区分“可能领域不匹配”与“失败必然证明缺乏能力”。
  assessment: 某人在一个方向反复失败，应如何按教材建议检查方向选择？为什么不能仅凭一次失败就判断领域不匹配？
- id: KP-SUC-589
  title: 通过转换方向寻找与Q因子契合的领域
  difficulty: 进阶
  prerequisites:
  - KP-SUC-588
  objectives:
  - 用作者从雕塑转向物理、从量子点转向网络科学的经历说明方向探索。
  - 区分更换领域与宣称Q因子随年龄增长。
  assessment: 作者两次转换方向在本章中用于说明什么行动原则？为什么这不同于“只要等待，Q就会随年龄提高”？
- id: KP-SUC-590
  title: 找到契合领域后的坚持
  difficulty: 入门
  prerequisites:
  - KP-SUC-573
  - KP-SUC-589
  objectives:
  - 表述“寻找契合领域—持续坚持”的行动顺序。
  - 区分有方向匹配前提的坚持与不检查方向的固守。
  assessment: 比较“无论方向是否合适都不能换”和“找到契合领域后持续投入”，哪一个更符合教材建议？说明理由。
- id: KP-SUC-591
  title: 创造能力的持续性与成功关注度的时效性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-584
  objectives:
  - 区分“创造力不会过期”与“既有成功会被淡忘”。
  - 解释成功关注度下降为何不必然表示个人Q下降。
  assessment: 某位创作者的旧作逐渐无人讨论，但仍能够创作新作。这是否与教材的Q稳定观点矛盾？区分能力与关注度作答。
- id: KP-SUC-592
  title: 注意力经济中的项目关注衰减
  difficulty: 入门
  prerequisites:
  - KP-SUC-591
  objectives:
  - 描述教材所说项目发布时达到关注高峰、随后逐渐消退的过程。
  - 说明既有成功为何不能自动维持长期关注。
  assessment: 用“发布—高峰—淡忘”描述教材中的项目关注轨迹，并指出它对依赖一次成功的策略有何提醒。
- id: KP-SUC-593
  title: 通过持续产出创造新的成功机会
  difficulty: 进阶
  prerequisites:
  - KP-SUC-571
  - KP-SUC-592
  objectives:
  - 说明教材为何把不断创造新机会视为长期成功的关键。
  - 用罗琳系列小说的例子解释持续产出如何为事业注入活力。
  assessment: 与只依赖一本已成功的小说相比，持续创作系列作品如何回应注意力衰减问题？使用教材的“新机会”观点说明。
- id: KP-SUC-594
  title: 稳定的Q需要通过新想法持续形成成果
  difficulty: 进阶
  prerequisites:
  - KP-SUC-579
  - KP-SUC-584
  - KP-SUC-593
  objectives:
  - 解释Q不衰减为何仍需要新想法与持续产出。
  - 用S=Qr说明稳定能力可以形成不同的新成果。
  assessment: 如果一个人Q保持稳定却不再提出或实施新想法，为什么不能据此期待事业自动持续产生新成功？
- id: KP-SUC-595
  title: 通过合作利用Q因子并互相激励
  difficulty: 入门
  prerequisites:
  - KP-SUC-578
  - KP-SUC-594
  objectives:
  - 指出合作是教材提出的利用Q因子的一种方式。
  - 说明合作中的相互激励与持续创造的关系。
  assessment: 除了独自持续创作，教材还提出哪一种利用Q因子的方式？其所强调的合作作用是什么？
- id: KP-SUC-596
  title: 北斋案例中的晚年代表作与持续创作取向
  difficulty: 入门
  prerequisites:
  - KP-SUC-573
  objectives:
  - 指出北斋代表作集中于生命最后20年的教材事实。
  - 区分北斋对90岁、110岁创作境界的展望与实际寿命。
  assessment: 北斋享年89岁，却曾展望90岁和110岁的创作境界。哪些是实际经历，哪些是未来愿景？其晚年代表作说明了什么？
- id: KP-SUC-597
  title: 将冲击与结束视为重新开始的信号
  difficulty: 入门
  prerequisites:
  - KP-SUC-590
  - KP-SUC-596
  objectives:
  - 解释教材借《神奈川冲浪里》的巨浪、小舟与富士山意象表达的重新开始观点。
  - 将一次挫折后的行动表述为新的尝试，而非对全部生涯的终局判断。
  assessment: 教材结尾为什么把冲击与崩塌解释为重新开始的信号？用一个“项目结束后继续尝试”的行动表述展示理解。
- id: KP-SUC-598
  title: 学术成果产生与公众成名可能存在时间差
  difficulty: 入门
  prerequisites: []
  objectives:
  - 根据教材指出爱因斯坦相对论论文发表与1919年首次见报之间的时间差。
  - 区分成果产生时间与公众认可时间。
  assessment: 用爱因斯坦相隔14年的论文发表与见报经历，说明为何不能把成果产生等同于立即成名。
- id: KP-SUC-599
  title: 研究获得验证可以成为公众关注的触发点
  difficulty: 入门
  prerequisites: []
  objectives:
  - 指出太阳附近光线弯曲的发现与相对论受到新闻关注之间的联系。
  assessment: 1919年何种发现印证了相对论？这一事件在爱因斯坦受到关注的过程中起了什么作用？
- id: KP-SUC-600
  title: 公众评价会受到身份标签与社会偏见影响
  difficulty: 入门
  prerequisites: []
  objectives:
  - 从教材识别影响爱因斯坦早期公众形象的言论传闻与身份标签。
  - 区分对学术成果的评价和受社会偏见影响的人物评价。
  assessment: 解释“最多12个人能懂”的传闻及欧洲精英、德国人、犹太人等身份为何会影响当时美国公众的接受程度。
- id: KP-SUC-601
  title: 可见的人群反应可以成为媒体判断人物重要性的线索
  difficulty: 入门
  prerequisites: []
  objectives:
  - 说明近两万人的欢迎场面对记者判断的影响。
  - 区分记者观察到的热烈场面与对人物重要性的推断。
  assessment: 重建“记者看到盛大欢迎场面—判断来访者是大人物”的推断过程，并指出推断依赖的线索。
- id: KP-SUC-602
  title: 直接接触能够改变既有公众形象
  difficulty: 入门
  prerequisites:
  - KP-SUC-600
  objectives:
  - 对照记者原先期待的傲慢精英形象与接触后看到的形象。
  - 指出支持形象转变的具体行为。
  assessment: 从腼腆、风趣、不拘礼节及拉小提琴等细节中选取两项，说明它们如何改变记者对爱因斯坦的印象。
- id: KP-SUC-603
  title: 公众声望不以公众理解专业成果为必要条件
  difficulty: 入门
  prerequisites: []
  objectives:
  - 解释卓别林关于两人受到欢呼原因的对比。
  - 区分专业理解程度与公众知名度。
  assessment: 卓别林说人们因“不懂”爱因斯坦而欢呼，这一对比说明了声望与专业理解之间怎样的关系？
- id: KP-SUC-604
  title: 分析成功事件时需要核对关注的真实对象
  difficulty: 进阶
  prerequisites:
  - KP-SUC-601
  objectives:
  - 区分欢迎复国主义代表团与专门欢迎爱因斯坦这两种解释。
  - 利用不同报刊对人物角色的描述识别报道误置。
  assessment: 对照《前进报》与《华盛顿邮报》的报道，说明为什么不能直接将欢迎人群视为爱因斯坦个人声望的证据。
- id: KP-SUC-605
  title: 偶然的媒体误置可以提供成名的初始推力
  difficulty: 进阶
  prerequisites:
  - KP-SUC-604
  objectives:
  - 说明爱因斯坦被置于头条如何成为声望增长的起点。
  - 区分获得初始曝光的偶然性与原有学术成就。
  assessment: 用“随行访美—被误置于头条—获得巨大推力”的顺序解释教材所述成名转折。
- id: KP-SUC-606
  title: 建立人脉是可以习得的技能
  difficulty: 入门
  prerequisites: []
  objectives:
  - 根据作者的学术会议经历说明人脉技能可以通过实践获得。
  - 区分最初的羞涩与建立关系的能力。
  assessment: 作者起初羞涩却在会议中建立了联系，这一经历如何反驳“人脉能力完全天生”的判断？
- id: KP-SUC-607
  title: 主动接触可以创造专业关系的机会
  difficulty: 入门
  prerequisites:
  - KP-SUC-606
  objectives:
  - 从作者邀请敬仰的科学家的经历中识别主动建立联系的行为。
  - 说明一次邀约未成功不等于关系机会彻底消失。
  assessment: 作者午餐邀约被婉拒后又受邀共进晚餐，这一过程对解释一次接触的结果有何启示？
- id: KP-SUC-608
  title: 倾听与分享是建立专业联系的具体行为
  difficulty: 入门
  prerequisites:
  - KP-SUC-606
  objectives:
  - 识别会议交往中的倾听、分享见解和交换联系方式等行为。
  - 在模拟交流中展示倾听与分享。
  assessment: 模拟一次会议交流，完成倾听对方观点、分享相关见解和提出保持联系三个动作。
- id: KP-SUC-609
  title: 获得认可需要接触作出评价的人
  difficulty: 入门
  prerequisites: []
  objectives:
  - 解释为何具备能力仍不能回避评价者与认可者。
  - 指出只做工作而完全回避专业交往的局限。
  assessment: 依据教材评价“只要能力足够，就不必接触任何会评价自己工作的人”这一说法。
- id: KP-SUC-610
  title: 公开认可他人成就与关系中的给予和接受
  difficulty: 入门
  prerequisites:
  - KP-SUC-608
  objectives:
  - 识别公开赞扬他人成就这一给予行为。
  - 区分双向交往与单向索取。
  assessment: 将一段只向他人索取帮助的交流，改写为包含对他人成就的具体认可及给予意愿的交流。
- id: KP-SUC-611
  title: 人脉不能替代长期成功所需的能力与社会适应度
  difficulty: 入门
  prerequisites:
  - KP-SUC-606
  objectives:
  - 说明教材为何认为仅靠人脉会止步。
  - 区分关系机会与长期取得成果所需的条件。
  assessment: 对“认识足够多的人就能长期获胜”作出判断，并列出教材指出的缺失条件。
- id: KP-SUC-612
  title: 成功是社会认可层面的结果
  difficulty: 入门
  prerequisites: []
  objectives:
  - 解释“成功与你无关，与我们有关”的社会认可含义。
  - 区分个人完成成果与成果获得集体认可。
  assessment: 为什么教材把成功的解释指向“我们”而不只是个人？用爱因斯坦的公众声望说明。
- id: KP-SUC-613
  title: 第一定律中的能力表现驱动
  difficulty: 入门
  prerequisites:
  - KP-SUC-612
  objectives:
  - 陈述能力表现在成功中的驱动作用。
  - 指出爱因斯坦卓越科学成就与记者采访之间的关系。
  assessment: 爱因斯坦成名含有偶然因素，为何教材仍强调卓越科学成就是记者采访他的首要原因？
- id: KP-SUC-614
  title: 第一定律中能力不可测时的网络驱动
  difficulty: 进阶
  prerequisites:
  - KP-SUC-613
  objectives:
  - 陈述能力表现不可测时社会网络驱动成功的条件。
  - 区分该条件性判断与“所有成功都只靠关系”。
  assessment: 补全并解释“能力表现驱动成功；当能力表现不可测时，____驱动成功”，指出其适用条件。
- id: KP-SUC-615
  title: 专业圈外的联系也能创造成功机会
  difficulty: 入门
  prerequisites:
  - KP-SUC-614
  objectives:
  - 指出爱因斯坦与科学圈外事业的联系如何使其获得访美机会。
  - 区分专业成果带来的资格与圈外联系提供的机会。
  assessment: 根据爱因斯坦登上访美汽船的经历，说明为什么分析其成功不能只考察科学圈内的关系。
- id: KP-SUC-616
  title: 第二定律中的能力表现有界
  difficulty: 入门
  prerequisites:
  - KP-SUC-613
  objectives:
  - 陈述能力表现有界的判断。
  - 用其他杰出物理学家的深远影响说明不能无限放大爱因斯坦的能力优势。
  assessment: 教材列举牛顿、玻尔、普朗克和海森堡，对解释爱因斯坦的超高知名度起到什么限制作用？
- id: KP-SUC-617
  title: 第二定律中的成功无界
  difficulty: 进阶
  prerequisites:
  - KP-SUC-616
  objectives:
  - 对照能力表现有界与成功无界。
  - 说明公众知名度差异为何不能直接换算为能力差异。
  assessment: 若街头公众更容易认出爱因斯坦而非其他贡献深远的物理学家，这能否证明其能力按同样比例更高？依据第二定律解释。
- id: KP-SUC-618
  title: 第三定律的乘法关系
  difficulty: 入门
  prerequisites:
  - KP-SUC-612
  objectives:
  - 写出“初始成功×社会适应度＝未来成功”的关系。
  - 分别识别关系中的两个输入因素。
  assessment: 写出第三定律，并用爱因斯坦的头条曝光和专业卓越分别说明等式中的关键因素。
- id: KP-SUC-619
  title: 乘法关系中单一因素缺失的限制
  difficulty: 进阶
  prerequisites:
  - KP-SUC-618
  objectives:
  - 用乘以零的比喻解释为何不能只依赖既有成功或社会适应度。
  - 识别只重视一个因素的策略缺陷。
  assessment: 按教材的乘法模型，分别分析“有社会适应度但缺少初始成功”和“只有初始成功但缺少社会适应度”的局限。
- id: KP-SUC-620
  title: 初始成功可以启动优先连接式的累积增长
  difficulty: 进阶
  prerequisites:
  - KP-SUC-605
  - KP-SUC-618
  objectives:
  - 说明初始头条曝光如何成为声望雪球的起点。
  - 区分初始推力与此后的累积增长。
  assessment: 用爱因斯坦的报道经历说明“首推”与“雪球”分别对应成功过程的什么阶段。
- id: KP-SUC-621
  title: 第四定律前半部分的团队多样性与平衡
  difficulty: 入门
  prerequisites: []
  objectives:
  - 指出教材回顾的团队成功要求包含多样性与平衡。
  - 识别这部分定律针对团队情境而非所有个人成果。
  assessment: 第四定律前半部分关注团队的哪两个特征？为什么不能直接用它解释独立完成的论文？
- id: KP-SUC-622
  title: 第四定律后半部分的功劳集中
  difficulty: 入门
  prerequisites:
  - KP-SUC-612
  objectives:
  - 陈述集体事件中的功劳可能集中到一人身上的判断。
  - 用代表团经历识别事件参与者与公众关注中心的差异。
  assessment: 爱因斯坦在复国主义代表团中并非中心角色，却成为报道焦点，这如何体现功劳集中？
- id: KP-SUC-623
  title: 功劳归属取决于他人看法而不总与实际贡献一致
  difficulty: 进阶
  prerequisites:
  - KP-SUC-622
  objectives:
  - 区分实际角色、已有知名度与公众功劳归属。
  - 说明错误归因如何影响成功叙事。
  assessment: 比较爱因斯坦的随行角色与媒体对他的突出呈现，解释公众功劳归属为何可能偏离实际角色。
- id: KP-SUC-624
  title: 应逐部分检验定律对案例的适用性
  difficulty: 进阶
  prerequisites:
  - KP-SUC-621
  - KP-SUC-622
  objectives:
  - 区分第四定律中适用于爱因斯坦故事与不适用的部分。
  - 为适用性判断提供案例依据。
  assessment: 为什么教材认为第四定律前半部分不适用于爱因斯坦多数论文，却认为后半部分适用于其声望故事？
- id: KP-SUC-625
  title: 第五定律中的年龄与成功机会
  difficulty: 入门
  prerequisites: []
  objectives:
  - 陈述坚持不懈条件下任何年龄都可能取得成功的判断。
  - 用芬恩85岁领奖或爱因斯坦56岁发表论文的经历反驳固定年龄截止线。
  assessment: 选择教材中的一个晚年成就案例，说明它如何挑战“超过某个年龄就不可能成功”的判断。
- id: KP-SUC-626
  title: 不能预先确定影响力何时出现或来自哪个项目
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 说明教材对影响力出现时间与最重要项目的不确定性判断。
  - 区分事后辨认代表作与事前准确预测代表作。
  assessment: 依据教材评价“只要足够了解自己，就能提前确定哪一个项目会成为最重要成果”。
- id: KP-SUC-627
  title: 认真对待当前项目是应对成果不确定性的工作态度
  difficulty: 入门
  prerequisites:
  - KP-SUC-626
  objectives:
  - 解释“手头正在进行的项目总是最重要的”的行动含义。
  - 区分认真投入当前项目与断言它必然产生最大影响。
  assessment: 将“当前项目最重要”改写为一条工作行动原则，并说明它是否意味着能够预测项目最终影响力。
- id: KP-SUC-628
  title: 运气、产量与Q因子共同影响成果影响力
  difficulty: 入门
  prerequisites:
  - KP-SUC-626
  objectives:
  - 列出教材指出的三个影响因素。
  - 识别把影响力完全归结于单一因素的解释缺陷。
  assessment: 分别指出“全靠运气”“只要高产”“有高Q因子即可”三种解释遗漏了哪些教材因素。
- id: KP-SUC-629
  title: 增加尝试次数可以增加Q因子发挥作用的机会
  difficulty: 进阶
  prerequisites:
  - KP-SUC-628
  objectives:
  - 解释持续产出如何增加取得高影响力成果的机会。
  - 区分增加成功机会与保证每次成功。
  assessment: 根据教材说明，为什么无法预测代表作并不意味着应当停止尝试？
- id: KP-SUC-630
  title: 成果价值的社会认可可能长期延迟
  difficulty: 进阶
  prerequisites:
  - KP-SUC-598
  objectives:
  - 概述爱因斯坦1935年论文从长期受质疑到后续受到重视的过程。
  - 区分成果早期评价与长期影响。
  assessment: 用1935年论文数十年间评价变化的经历，说明为什么早期冷遇不足以确定成果的最终影响。
- id: KP-SUC-631
  title: 研究成果的后续用途可能不同于作者最初意图
  difficulty: 进阶
  prerequisites: []
  objectives:
  - 对照1935年论文批评量子力学的初始意图与后续量子计算基础的用途。
  - 说明研究影响不能只按作者最初目的判断。
  assessment: 教材中的1935年论文原本意在指出什么问题，后来却产生了什么用途？这一变化说明什么？
- id: KP-SUC-632
  title: 后期成果的影响可以超过早期成名作品
  difficulty: 入门
  prerequisites:
  - KP-SUC-625
  - KP-SUC-630
  objectives:
  - 根据教材比较量子纠缠论文与早期论文的引用表现。
  - 说明早期代表作不必构成个人成果影响的上限。
  assessment: 教材为何用量子纠缠论文的引用量来支持第五定律？回答时区分后期创作与后续认可。
- id: KP-SUC-633
  title: 坚持不懈需要与高Q因子的作用结合理解
  difficulty: 进阶
  prerequisites:
  - KP-SUC-625
  - KP-SUC-628
  objectives:
  - 陈述教材强调的坚持不懈与高Q因子的组合。
  - 识别把持续行动解释为机械重复的误用。
  assessment: 为什么不能把第五定律简化为“不论成果条件如何，只要反复做就一定成功”？
- id: KP-SUC-634
  title: 五大定律被用于解释不同领域的成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-614
  - KP-SUC-617
  - KP-SUC-618
  - KP-SUC-622
  - KP-SUC-625
  objectives:
  - 说明教材为何在科学家之外列举希尔顿、贾格尔和曼德拉。
  - 区分跨领域解释主张与所有案例机制完全相同。
  assessment: 教材列举不同领域人物旨在表达什么？这是否意味着每个人的成功都由完全相同的事件推动？
- id: KP-SUC-635
  title: 运用定律是调整选择而非改写规律
  difficulty: 入门
  prerequisites:
  - KP-SUC-634
  objectives:
  - 区分规律本身与可以调整的行动选择。
  - 说明认识规律为何不等于消极接受结果。
  assessment: 教材将运用成功定律与依据运动定律造飞机类比，这一类比说明了怎样的行动态度？
- id: KP-SUC-636
  title: 判断能力表现本身是否足以获得成功
  difficulty: 进阶
  prerequisites:
  - KP-SUC-613
  - KP-SUC-614
  objectives:
  - 针对具体情境判断是否还需考虑网络与认可条件。
  - 为判断提供与能力可评价性有关的理由。
  assessment: 给定一个成果容易衡量和一个成果难以衡量的情境，分别说明应如何检查能力表现之外的成功条件。
- id: KP-SUC-637
  title: 在磨炼技能与建立网络之间分配精力
  difficulty: 进阶
  prerequisites:
  - KP-SUC-611
  - KP-SUC-636
  objectives:
  - 根据情境提出技能提升与关系建立的精力分配方案。
  - 指出完全偏向任一方面的风险。
  assessment: 为一位能力较强但缺少外部认可的行动者拟定两项行动，分别针对技能与网络，并解释分配依据。
- id: KP-SUC-638
  title: 战略性考虑合作中的功劳分配
  difficulty: 进阶
  prerequisites:
  - KP-SUC-622
  - KP-SUC-623
  objectives:
  - 在合作规划中明确识别功劳归属问题。
  - 根据贡献与外界认知可能不一致的特点提出需要讨论的分配事项。
  assessment: 为一次合作列出需要事先讨论的功劳归属问题，并说明为何不能假定公众会自动准确分配功劳。
- id: KP-SUC-639
  title: 以提升创造性为目标选择合作伙伴
  difficulty: 进阶
  prerequisites:
  - KP-SUC-621
  objectives:
  - 将提升创造性列为选择合作伙伴的明确目标。
  - 在伙伴选择中说明多样性与平衡的考虑。
  assessment: 面对两种合作伙伴组合，说明如何从创造性目标及团队多样平衡角度作出选择，而非只看个人名气。
- id: KP-SUC-640
  title: 区分成功过程中的可控与不可控因素
  difficulty: 进阶
  prerequisites:
  - KP-SUC-626
  - KP-SUC-635
  objectives:
  - 将教材中的行动选择与随机事件分别归类。
  - 针对可控部分提出行动而不承诺控制全部结果。
  assessment: 将持续尝试、建立联系、选择伙伴、偶然头条曝光和影响力出现时间分类为可主动调整或不能直接保证的因素，并说明理由。
- id: KP-SUC-641
  title: 组合使用多条定律优化行动方案
  difficulty: 挑战
  prerequisites:
  - KP-SUC-637
  - KP-SUC-638
  - KP-SUC-639
  - KP-SUC-640
  objectives:
  - 在一个成功情境中识别至少两条相关定律。
  - 将不同定律对应的行动整合为一致方案。
  assessment: 为一位持续产出但认可度不足的合作者制定方案，至少结合两条定律，并标明各项行动针对的机制。
- id: KP-SUC-642
  title: 用定律剖析成功故事以消除英雄神秘化
  difficulty: 挑战
  prerequisites:
  - KP-SUC-634
  - KP-SUC-640
  objectives:
  - 将成功叙事拆分为能力、网络、初始推力、归因和持续尝试等因素。
  - 区分案例证据与无法验证的天才化解释。
  assessment: 以爱因斯坦故事为对象，写出一段基于具体事件的成功解释，至少指出一项个人因素、一项社会因素和一项偶然因素。
- id: KP-SUC-643
  title: 区分运气启动机会与Q因子把握机会
  difficulty: 进阶
  prerequisites:
  - KP-SUC-620
  - KP-SUC-628
  objectives:
  - 按教材区分运气在初始推力中的作用与Q因子在抓住机会中的作用。
  - 说明获得偶然机会并不足以独立解释持续成功。
  assessment: 用“启动优先连接”与“抓住机遇”两个阶段解释，为什么教材既承认运气又反对只等待运气。
- id: KP-SUC-644
  title: 为值得支持但可见度低的人创造连接
  difficulty: 进阶
  prerequisites:
  - KP-SUC-614
  - KP-SUC-620
  objectives:
  - 说明帮助低可见度节点建立连接的公平意义。
  - 提出一项为值得支持者增加连接的行动。
  assessment: 面对一位能力突出但缺少关注的人，依据教材提出帮助其建立连接的具体做法，并说明所针对的障碍。
- id: KP-SUC-645
  title: 识别并援助受到成长环境限制的儿童
  difficulty: 入门
  prerequisites:
  - KP-SUC-644
  objectives:
  - 指出成长环境可能限制儿童获得机会。
  - 提出一项针对环境限制而非责备个人的援助行动。
  assessment: 为什么教材在公平社会的讨论中提出援助成长受环境限制的小朋友？说明援助应针对哪类障碍。
- id: KP-SUC-646
  title: 公平评价需要承认能力表现不是成功的唯一通路
  difficulty: 进阶
  prerequisites:
  - KP-SUC-612
  - KP-SUC-644
  objectives:
  - 区分观察到的成功程度与个人能力表现。
  - 说明网络和机会因素为何应进入公平性分析。
  assessment: 依据教材解释，为什么不能仅根据一个人当前是否成功，就断定其能力或应获支持的程度？
- id: KP-SUC-647
  title: 显性理解成功定律可以指导个人与社会行动
  difficulty: 进阶
  prerequisites:
  - KP-SUC-635
  - KP-SUC-641
  - KP-SUC-646
  objectives:
  - 区分成功者是否知道定律与其经历是否受到相关机制影响。
  - 分别提出运用定律服务个人目标与社会目标的一项行动。
  assessment: 教材说一些著名成功者并不知道荣誉背后的定律，这是否削弱学习定律的价值？分别用个人行动和助人行动作答。

