"""Build supplement Markdown and paginated PDF from measured JSON.
Existing Policy A report and its results are retained verbatim.
"""
from pathlib import Path
import json,math,html
ROOT=Path(__file__).resolve().parents[1]
r=json.loads((ROOT/'results/active_results.json').read_text());a=json.loads((ROOT/'results/final.json').read_text());bc=json.loads((ROOT/'results/active_budget_certificates.json').read_text());ex=json.loads((ROOT/'results/active_expected.json').read_text());mv=json.loads((ROOT/'results/active_distance.json').read_text());v=json.loads((ROOT/'results/active_verification.json').read_text())
q=r['refined']['q'];B=r['refined']['branches'];A=a['refined'];C=r['certificate']
pages=[]
def page(title,blocks):pages.append((title,blocks))
def para(s):return ('p',s)
def eq(s):return ('eq',s)
def table(headers,rows,widths=None):return ('table',(headers,rows,widths))
def fig(name,caption,width=460):return ('fig',(name,caption,width))
def code(s):return ('code',s)
page('第二问无信号主动探测扩展报告',[
 para('在原第二问的有界测向误差与定位区域直径模型上，保留 guaranteed-hit 的 Policy A，增加允许 informative no_signal 的 Policy B。共同假定同一全向干扰源具有固定但未知的有效接收半径 R∈[1000,1500] 米，两次检测共享这个 R。所有数值针对未被目标圆域截短的完整首次扇形，首次正常示向误差为 ±1°，目标到首点距离为 5–1500 米。'),
 para(f'实际数值搜索得到 Policy B 的近全局最优位移 q=({q[0]:.6f}, ±{q[1]:.6f}) 米。三分支最坏直径不超过 {B["worst"]:.6f} 米，全域下界为 {C["lower"]:.6f} 米。相对原约 110.96932 米，直径降低约 11.62%；移动距离由 1004.146 米增加到 1089.668 米，增加 85.522 米。'),
 table(['比较项','Policy A 保证接收','Policy B 允许信息性无信号'],[
 ['局部位移 / m','843.03475, ±545.52843','969.34772, ±497.73577'],
 ['候选点最坏直径 / m','110.96932–110.97017','98.07267–98.07290'],
 ['全域最优值数值区间 / m','110.73450–110.97017','97.92290–98.07290'],
 ['移动距离 / m','1004.14583','1089.66779'],
 ['移动与检测时间 / s','205.82917','222.93356'],
 ['no_signal 分支','模型相容输入下不可能','有效观测 后验直径约 98.07267'],
 ['推荐用途','接收保证 移动受限 简单基线','第二问精度优先主方案']],[133,163,180]),
 para('对用户五项问题的回答：允许无信号能实质降低最坏直径；收益来自多走约 8.52% 的路程。在相近精度下未发现明显节省移动距离，且 1000 米预算的全域下界已排除达到 111 米。存在可解析描述的高信息丢信号区域。新的三分支状态更新及第三问伪代码见第 7 节。'),
 para('建议第二问论文以 Policy B 为精度优先主方案，同时保留 Policy A 的推导、候选区域、基准和工程用途。这个结论不等于第三问总清除时间最短；第三问需计入后续探测与回程。原主报告文件未覆盖，本文件作为其扩展章节。计算日期 2026 年 9 月 11 日。')])
page('1 联合位置与接收半径状态及严格消元',[
 para('以首次检测点 S₁ 为原点，以首次示向方向 e 为 x 轴，n 为其逆时针垂直方向。记 g=G−S₁，q=S₂−S₁，r₁=‖g‖，r₂=‖g−q‖。世界坐标下仍需与 ‖G‖≤1800 的目标圆域求交。'),
 eq('P = {g = r(cosφ,sinφ) : 5 < r ≤ 1500, |φ| ≤ ε},  ε = 1°'),
 eq('X₁ = {(g,R) : g∈P, 1000≤R≤1500, r₁≤R}'),
 para('首次返回 direction 而非 near，因此 r₁>5；首次成功接收使每个位置假设所允许的半径下界变成 L(g)=max(1000,r₁)。不能把未知 R 当成每次可任意变化的独立参数。'),
 eq('X_no(q) = {(g,R)∈X₁ : R<r₂}'),
 eq('g∈π_G X_no(q) ⇔ [L(g),1500] ∩ (−∞,r₂) ≠ ∅'),
 eq('⇔ g∈P 且 r₂>max(1000,r₁)'),
 eq('P_no(q) = P ∩ {‖g−q‖>1000} ∩ {2q·g<‖q‖²}'),
 para('证明：必要性由 r₂>R≥L(g) 得到；充分性取 R=L(g)，它满足 R≤1500 且 R<r₂。将 r₂>r₁ 两边平方，r₁² 抵消，得到 2q·g<‖q‖²。世界坐标的等价条件是 ‖G−S₂‖>1000 且 ‖G−S₂‖>‖G−S₁‖。'),
 para('因此后验是首次区域与第二点 1000 米圆外部、两检测点垂直平分线的一侧同时相交。它通常是非凸区域，也可能分成多块。1000 米圆外部只是必要条件；1500 米圆外部只是一个充分子集，二者单独使用均不等价。'),
 table(['反例','真实联合约束','错误固定圆法'],[
 ['r₁=1400, r₂=1200','首次要求 R≥1400 无信号不可能','1000 米圆外部会错误保留'],
 ['r₁=100, r₂=1100','取 R=1000 可发生无信号','1500 米圆外部会错误删除'],
 ['r₂=max(1000,r₁)','无信号不可能 等号必须排除','闭补集会错误加入边界']],[128,175,173]),
 para('计算直径采用上确界，不要求开集上存在最远点。实现保留严格不等式；求直径时对非空后验取闭包。只有在存在严格可行点时才允许这一操作，不能把全切触、只有等号的空分支误当成真实观测。R 的区间应保存为 [L(g),1500]∩(−∞,r₂)，不能总写成半开区间 [L,min(1500,r₂))，因为 r₂>1500 时 R=1500 仍合法。')])
page('2 三种观测结果的鲁棒主动探测目标',[
 eq('P_dir(q,β) = P ∩ W(q,β,ε) ∩ {5<‖g−q‖≤1500}'),
 para('W 是第二次 ±1°误差扇区。direction 状态要求 R≥max(1000,r₁,r₂)，消去 R 后仅增加 r₂≤1500，并保留非 near 条件 r₂>5。首次与第二次扇区继续按原报告的半平面裁剪实现。允许无信号后，r₂≤1500 不能再假设自动满足。'),
 eq('P_near(q) = P ∩ B(q,5)'),
 eq('P_no(q) = P ∩ {‖g−q‖>1000} ∩ {2q·g<‖q‖²}'),
 eq('J_B(q) = max{sup_β diam(P_dir(q,β)), diam(P_near(q)), diam(P_no(q))}'),
 eq('q_B ∈ argmin_{q∈Q} J_B(q),   Q=可行行动区域 ∩ B(0,L)（若有预算）'),
 para('只对可能发生的分支取最大值；空分支不参加最大化。near 分支直径至多 10 米。报告中的两个最优点距首次扇形数百米，所以在这两个点 near 实际不可能发生；将 10 米用作通用上界不会影响约 98 米以上的最坏值。'),
 eq('C(P) = ∩_{g∈P} B(g,max(1000,‖g‖)),   q_A ∈ argmin_{q∈C(P)∩Q} J_B(q)'),
 para('Policy A 正是 Policy B 的候选域受限版本。完整首次扇形下，C(P) 等于原报告的四圆盘交集：中心为 5u₊、5u₋、1000u₊、1000u₋，半径均为 1000，u±=(cosε,±sinε)。因此扩展没有改变原先验、误差界或直径定义。'),
 para('理论假设：干扰源固定且为全向；有效接收阈值 R 在两次以及后续同源检测间不变；阈值内不存在额外随机漏检；示向总误差有确定的 ±1°上界；near 阈值为 5 米。若存在时变遮挡或随机漏检，无信号就不能直接硬切该区域，需要另一套观测模型。此处不引入这种额外模型。'),
 para('minimax 对所有相容的位置、接收半径和误差取最坏情形，不使用未知概率分布。不同位置假设允许对应不同的相容 R；所谓共享 R，是同一个假设在历次测量之间共享，而不是强迫所有备选目标使用同一个 R。'),
 para('同一地点的测向误差固定。第三问不得通过原地重复检测并假设噪声独立来制造额外信息。候选生成器应排除无新增信息的重复点；本次最优点均远离首点。')])
page('3 非凸后验的直径计算与连续数值保证',[
 para('沿任意首次方位 φ，令 u=(cosφ,sinφ)，t=q·u。无信号径向条件可分为两段：'),
 eq('5<r≤1000 : r²−2tr+‖q‖²−1000²>0'),
 eq('1000≤r≤1500 : ‖q‖²−2tr>0'),
 para('第一段若判别式 Δ=t²+1000²−‖q‖²≥0，则保留二次方程两根之外的径向区间，再与 (5,1000] 相交；Δ<0 时该段全部满足。第二段若 t>0，则保留 r<‖q‖²/(2t)；t≤0 且 q≠0 时全部满足。该分解可表示近端、远端两个分量，不能预先假设只剩一个小扇形。例如 q=(500,950) 会出现分开的径向可行段。'),
 para('本次数值算法继承原报告的先验内外多边形 P⁻⊆P⊆P⁺。先裁剪半平面 2q·g<‖q‖²，再从多边形 K 中剔除第二点 1000 米圆盘。对这个圆外集合，凸包的生成点只需：圆外原顶点，以及多边形边与圆的交点。剔除圆造成的平滑内凹弧不会产生额外凸包极点。'),
 eq('diam(E) = diam(cl E) = diam(conv(cl E))'),
 para('据此，直接枚举上述生成点对，或求凸包后使用第一问旋转卡壳即可得到多边形圆外后验的直径。即使后验不连通，也必须比较不同分量间的点对；只取各分量直径的最大值会低估。凸包只用于直径和最小覆盖圆，不可作为后续精确状态替代非凸集合。'),
 para('对首点 5 米孔洞，外包沿用原报告 x≥5cosε，内包采用 x≥5；直径分别形成保守上界和下界。若需要更复杂历次后验，可用多片凸多边形外包或矩形四叉树。保留所有可能非空单元，并以所有单元顶点凸包的直径作上界；用严格可行点对作下界，细分到上下界差达标。这种方法不依赖连通性，最坏复杂度随边界复杂度和精度增长。'),
 para('direction 分支把 P 与 B(q,1500) 的切线外多边形相交，再扫描第二读数。半角扩张 ε+h/2 覆盖网格间所有真实读数，提供连续读数上界。圆盘内外包分别用切线与内接边构造，默认第二接收圆 256 边；最终最优点的整个 P 都位于该接收圆内，因此该圆的多边形近似在最终数值处不产生误差。'),
 table(['最优点第二读数步长','总目标下界 / m','总目标上界 / m'],[[f'{x["step_deg"]}°',f'{x["lower"]:.6f}',f'{x["worst"]:.6f}'] for x in r['convergence']],[168,154,154]),
 para('最终使用 128 段首次圆弧及 0.00002°读数步长。全部为双精度浮点包含界与几何见证，没有声称机器可验证的区间算术定理。圆外运算含平方距离 10⁻⁸ 量级容差；严格等号的物理语义由状态模型独立保留。')])
page('4 实际数值搜索与近全局最优性证据',[
 para('对上半平面候选框 a∈[−1600,3100]、b∈[0,1600] 运行差分进化与 Nelder–Mead，允许越出原 guaranteed-hit 区域。三个固定种子为 42、7、20260911，种群 24，最大 130 代，目标评估采用 0.003°扩张扫描。随后对起作用的最远目标对和 no_signal 直径作约束精修，最终用全角扫描检查所有 direction 读数。'),
 table(['随机种子','搜索点 a, b / m','粗上界 / m','耗时 / s'],[[str(x['seed']),f'{x["q"][0]:.3f}, {x["q"][1]:.3f}',f'{x["worst"]:.6f}',f'{x["seconds"]:.2f}'] for x in r['runs']],[78,183,107,108]),
 eq(f'q_B = ({q[0]:.9f}, ±{q[1]:.9f}) m'),
 eq(f'D_direction ≈ {r["refined"]["direction_witness"]["distance"]:.9f},  D_no ≈ {B["no_signal"]:.9f} m'),
 para('最优点附近，两支最坏直径几乎相等。direction 的见证为 G=(1499.771542735,−26.178609656)、H=(1415.938022610,24.715290119)，两点距第二点的方位差为 2°，故存在共同合法读数。它们相距 98.072667603 米，给出候选点下界。'),
 para('no_signal 的最远点对取闭包边界 5u₊=(4.999238476,0.087262032)，及第二点 1000 米圆与首次下边界的交点 (103.053768520,−1.798810221)。两端分别受首次 r>5 和无信号严格不等式限制，不一定能实际取到，但可从严格可行内部任意逼近，给出相同直径上确界。'),
 para('为排除搜索框之外更好的点，取两个合法目标 g₀=(5.001,0)、g₁=(120,0)。若 q 同时位于 B(g₀,1000) 和 B(g₁,1000) 之外，则两目标都能产生 no_signal，直径至少 114.999 米。因此所有可能优于当前解的 q 均在这两个圆盘的并集中；利用镜像只需覆盖 [−994.999,1120]×[0,1000]。这一步使全平面优化变成可验证的有限域问题。'),
 para('分支定界在每个矩形内建立共享后验下界：对方向分支使用距整个候选单元均在 (5,1500] 内的先验内子集，并将误差半角缩小 arcsin(δ/d)；对无信号分支使用对单元内全部 q 均满足无信号的目标点或内集合。子区域包含近段、远段与内部段，避免圆边界切触导致下界退化。每次二分下界最小的单元。'),
 table(['核验','全域下界 / m','可行上界 / m','差距 / m','子单元数'],[['Policy B 全平面',f'{C["lower"]:.6f}',f'{C["upper"]:.6f}',f'{C["gap"]:.6f}',str(C['nodes'])],['Policy A 原结果',f'{a["certificate"]["lower"]:.6f}',f'{A["upper"]:.6f}',f'{a["global_gap"]:.6f}',str(a['certificate']['nodes'])]],[112,99,99,78,88]),
 para(f'Policy B 全域核验耗时 {C["seconds"]:.2f} 秒，证明所给可执行候选距全局最优至多 0.15 米，约 0.153%。候选点本身的直径夹逼宽度小于 0.00024 米；它与全域最优性差距是两个不同指标。')])
page('5 有信息价值的丢信号区域',[
 fig('active_region.png','图 1 选点热图采用粗扫描展示趋势 最终结论使用独立精细上下界',450),
 para('可给出整片区域的解析充分条件。令 s∈[5,1000]，定义 C_tail(s) 为中心 su₊、su₋、1000u₊、1000u₋、半径均为 1000 的四圆盘交集。沿用原四圆盘证明可知，这里的任一 q 都保证所有 r≥s 的目标再次有信号。'),
 eq('q∈C_tail(s) 除去 C  ⇒ no_signal 非空 且 P_no(q)⊆{5<r<s, |φ|≤ε}'),
 eq('D_no(q) ≤ max{2s sinε, √(s²+25−10s cos(2ε))}'),
 para('取 s=105 米，上界为约 100.0032 米。因此 C_tail(105) 去掉原 C 的部分，就是允许丢信号但无信号本身有强排除能力的一片候选区域。该结论只保证 no_signal 支；最终仍需与 direction 支共同评估。更精确的 100 米阈值可取 s=5cos(2ε)+√(100²−25sin²(2ε))≈104.9968。'),
 table(['第二点 q / m','direction 上界','no_signal 直径','总最坏直径'],[[f'({z["q"][0]:g},{z["q"][1]:g})',f'{z["direction"]:.3f}',f'{z["no_signal"]:.3f}',f'{z["worst"]:.3f}'] for z in r['comparisons'] if z['label'] in ['risky750','risky800','risky850','risky900','side500']],[142,111,111,112]),
 para('纯侧移 (0,500) 是反例：即使收到正常方向时的最坏直径约 249.34 米，其无信号后验直径却约 643.87 米，整体很差。不能因为某点存在 no_signal，就断言它有信息优势。对于 (500,950) 等点，后验还可能保留相距很远的多个分量，必须计算跨分量直径。')])
page('6 精度与移动距离的实际对照',[
 fig('active_pareto.png','图 2 预算较低时两策略几乎重合 Policy B 在原接收域外继续改善精度',425),
 table(['预算 / m','Policy B a, |b| / m','最坏直径上界 / m'],[[f'{z["budget"]:.3f}',f'{z["q"][0]:.3f}, {z["q"][1]:.3f}',f'{z["fine"]["worst"]:.4f}'] for z in r['budgets'] if z['budget']>=900],[100,235,141]),
 para('对相近精度反向最小化移动距离时，A 与 B 的局部精修解重合：110.97 米门槛约需 1004.139 米移动，115 米约需 979.591 米，120 米约需 950.329 米。连续扫描上界比这些解析门槛最多高约 0.0004 米，实际执行应向上预留 0.001 米精度余量。反向优化数值不单独宣称全局最优。'),
 table(['Policy B 全域预算核验','最优值下界 / m','已找到点上界 / m'],[[f'L={z["budget"]:g} m',f'{z["lower"]:.6f}',f'{z["upper"]:.6f}'] for z in bc],[174,151,151]),
 para('这些下界给出更强结论：所有移动不超过 1000 米的第二点都无法保证 111 米精度，不存在显著缩短原 1004.146 米移动、同时保留该精度的隐藏候选。若将精度放宽到约 120 米，可节约约 54 米、约 5.4% 路程，但 Policy A 已能做到，这不是 no_signal 扩展的独有收益。')])
page('7 可直接接入第三问的状态和策略逻辑',[
 para('第三问应保存全部观测及每个位置对应的半径约束，而非只保存当前位置投影。令 H 为成功接收点集（包括 direction 与 near），N 为无信号点集。几何部分另存各次方向扇区、near 圆盘、direction 的 5 米排除与目标圆域。'),
 eq('L(g)=max(1000, max_{s∈H}‖g−s‖),  U_N(g)=min_{q∈N}‖g−q‖'),
 eq('X={ (g,R): g满足全部几何约束, L(g)≤R≤1500, R<U_N(g) }'),
 eq('P=π_G X={g满足几何约束: L(g)≤1500 且 L(g)<U_N(g)}'),
 para('若没有无信号记录，令 U_N=+∞。这套更新保留严格上界，也保留历次成功接收带来的半径下界。仅保留一次 P_no 而把 R 重置为 [1000,1500]，会在下一轮引回已排除的联合状态。'),
 code('''输入 state=(目标域, 方向/near约束, 成功点H, 无信号点N)
      policy∈{A,B}, 可行行动域Q, 可选移动预算L

SelectNext(state, policy):
  P ← ProjectPosition(state)  # 保留state，不丢弃R约束
  对 q∈Q∩B(current,L) 且 q不是无信息重复点:
    若 policy=A 且存在g∈P使 ||g-q||>L_state(g): 跳过q
    对 direction 的所有合法读数β:
      Xβ ← state ∩ {5<||g-q||≤R, |bearing(g-q)-β|≤ε}
    Xnear ← state ∩ {||g-q||≤5}
    Xno   ← state ∩ {||g-q||>R}
    cost(q) ← 所有非空分支位置投影的直径上界的最大值
  返回优化cost后的q及上下界；同等精度时优先较短移动

ObserveAndContinue(q, observation):
  direction: 添加扇区与||g-q||>5；H加入q
  near:      添加||g-q||≤5；H加入q；在q光学定位清除
  no_signal: N加入q  # 正常分支，绝不伪造示向度
  检查投影非空；若为空，返回模型/数据不相容状态
  求后验最小覆盖圆(c,ρ)
  若ρ≤20: 移至c清除；否则保留完整state继续SelectNext
'''),
 para('对于一般历史状态，direction 成功还必须满足更新后 L(g)<U_N(g)，不能只与扇区和 1500 米圆相交。无信号更新等价于 ‖g−q‖>L(g)，并保留以前 U_N。near 是否可能也要与既有状态相容。'),
 para('实现 active_policy.py 的 JointState.update、constraints、contains、to_dict 保存这套严格联合约束；choose_full_sector 给出完整首次扇形的 Policy B 世界坐标接口。contains 是点的精确约束审计接口，不是以采样代替连续集合认证。实际后续选点需接入上面的集合分解/外包求解器；本报告没有声称已完成整个第三问模拟器控制器。')])
page('8 复杂度 概率对照与论文方案选择',[
 table(['项目','Policy A','Policy B'],[
 ['共同理论条件','固定未知全向 R 有界误差','与 A 相同 加入无信号观测'],
 ['第二点候选域','C(P) 与行动/预算约束相交','全部行动/预算域 本算例可有限化'],
 ['每点方向计算','K次半平面裁剪','额外接收圆裁剪后 K次方向裁剪'],
 ['每点无信号计算','空分支','半平面裁剪 圆交点 凸包直径'],
 ['简单枚举实现','O(Km²)','O(Kn² + kn + m²)'],
 ['卡壳优化后','O(Km)','O(Kn+kn+m log m)'],
 ['当前工作空间','O(m)','O(n+m²)'],
 ['执行场景','必须再次收到信号 时间受限','允许硬阈值无信号 精度优先']],[98,177,201]),
 para('m 为先验多边形顶点数，k 为第二接收圆外包边数，n=m+k，K 为第二读数网格数；kn 是圆盘逐次裁剪的上界。当前无信号直径用 NumPy 点对矩阵，空间 O(m²)；改为流式点对或旋转卡壳可将工作空间降至 O(n)。若整个先验已在接收圆内，圆裁剪可直接跳过。外层优化为目标评估成本乘候选次数，分支定界还取决于目标精度与剪枝效果；不能将总优化声称为固定多项式时间。一般历史的多分量状态需计入总顶点数及片数。'),
 para('可定义期望直径版本 E[J|q]=∫ diam(π_G X_{O(q,g,R,η)}) p(g,R,η|首次观测) d(g,R,η)。它需要位置、R 与测向误差的联合条件分布。expected-information 则还需明确熵、面积或联合状态体积及相应测度。题目未给出这些分布，所以不能将期望目标冒充鲁棒保证。'),
 table(['仅用于对照的合成分布','Policy','平均直径 / m','95%分位 / m'],[[('半径均匀' if z['synthetic_prior']=='uniform_radius' else '面积均匀'),z['policy'],f'{z["mean"]:.3f}',f'{z["p95"]:.3f}'] for z in ex['stats']],[152,60,132,132]),
 para('各组 5000 个样本。方位与第二次误差均在各自区间均匀；R|g 在 [max(1000,r),1500] 均匀。种子 20260912。比较的是固定 Policy A 与 minimax Policy B，没有另做期望目标优化。半径均匀时 B 的平均直径反而更大；面积均匀时 B 更小。该差异说明均值排序依赖人为分布。样本 no_signal 次数不能当作真实丢信号概率。'),
 para('论文建议：以 Policy B 为第二问精度优先主方案，因为它延续原模型且得到有全域差距核验的 11.62% 最坏精度改善。Policy A 保留为特殊情形、重要对照和接收保证方案。若第二问主目标改成移动时间或后续清除总时间，应按预算曲线选择，不能仅凭 98 米小于 111 米就断言 B 全任务更优。'),
 para('两方案在最坏场景下都不能保证立即在 20 米内一次清除。最坏后验的覆盖圆半径至少分别为约 55.485 米和 49.036 米；一般集合的最小覆盖圆半径不能直接取直径的一半。')])
page('9 实现验证 复算与结果使用边界',[
 fig('active_posterior.png','图 3 最优点与无信号后验 后验近端和圆弧边界按严格条件解释',465),
 para('验证一：10 万组目标与第二点，对比直接半径区间是否非空和消去 R 后的两个不等式，结果完全一致。验证二：同一目标生成相容 R，核查实际 no_signal 目标全部包含于联合后验，且包含于计算的凸包外界，最大约束违规为 0。验证三：专门检查 r₂=L(g) 等号排除，以及“首次 1400 米接收、第二次 1200 米无信号”的不相容历史。'),
 para('三组搜索种子、读数加密、全平面分支定界、950 与 1000 米预算的全域证书、多个风险点的方向/无信号拆分、两种合成概率设定均已实际运行。独立点审计为 100000 组，随机种子 20260911。没有访问模拟器隐藏目标，也没有消耗正式测试次数。'),
 table(['文件','用途'],[
 ['code/active_solver.py','三分支目标 先验裁剪 圆外凸包 数值选点'],
 ['code/active_experiments.py','多种子搜索 几何精修 加密扫描 全域分支定界'],
 ['code/active_policy.py','第三问联合状态接口与完整首次扇形选点'],
 ['code/active_verify.py','消元 严格边界 历史半径一致性和包含审计'],
 ['code/active_expected.py','公开合成分布下固定 A/B 期望直径对照'],
 ['results/active_results.json','主数值结果与全域证书'],
 ['results/active_budget_certificates.json','950 与 1000 米预算下的全域下界'],
 ['results/active_distance.json','按精度门槛反向最小化移动距离'],
 ['results/active_verification.json','独立数值审计结果']],[221,255]),
 code('''# 从第二问目录运行，需要原报告相同的 NumPy/SciPy/C++17 环境
python3 code/active_experiments.py
python3 code/active_verify.py
python3 code/active_expected.py
python3 code/active_policy.py --x 0 --y 0 --bearing 45
# 完整复现实验与图表：python3 code/active_reproduce.py
'''),
 para('世界坐标转换为 S₂=S₁+ae+bn，左右镜像在完整扇形下等价。若目标圆域截短首次扇形，须重新求交并优化两侧；现有 ActiveObjective 支持输入裁剪后的多边形，但本文全域证书不自动适用于新先验。实际运行还应按站点定位误差与舍入量重新验证或加安全余量。可执行整数点 (969,±498) 的连续扫描上界约 98.09837 米，移动约 1089.479 米。'),
 para('依据：本目录原第二问计算与算法报告、其 solver.py 和 results/final.json；第一问沿用的定位集合直径与覆盖圆定义。新增推导、搜索、分支定界及所有表中数值均由本次代码计算，未引入外部统计参数。')])

def write_md():
 lines=[]
 for title,blocks in pages:
  lines+=['# '+title,'']
  for kind,payload in blocks:
   if kind in ['p','eq']:lines +=[payload,'']
   elif kind=='code':lines +=['```text',payload,'```','']
   elif kind=='fig':
    name,caption,_=payload;lines +=[f'![{caption}](figures/{name})',caption,'']
   else:
    heads,rows,_=payload;lines+=['| '+' | '.join(heads)+' |','| '+' | '.join(['---']*len(heads))+' |']
    lines +=['| '+' | '.join(str(z).replace('\n','<br>') for z in row)+' |' for row in rows];lines+=['']
 (ROOT/'B题第二问_PolicyB无信号扩展报告.md').write_text('\n'.join(lines))

def write_pdf():
 from reportlab.pdfgen import canvas
 from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,Spacer,PageBreak,Image,KeepTogether
 from reportlab.lib.styles import ParagraphStyle
 from reportlab.lib import colors
 from reportlab.pdfbase import pdfmetrics
 from reportlab.pdfbase.ttfonts import TTFont
 pdfmetrics.registerFont(TTFont('CJK','/Library/Fonts/Arial Unicode.ttf'))
 styles={
  'p':ParagraphStyle('p',fontName='CJK',fontSize=9.6,leading=14.5,spaceAfter=7,wordWrap='CJK'),
  'eq':ParagraphStyle('eq',fontName='CJK',fontSize=9.5,leading=15,spaceBefore=2,spaceAfter=8,wordWrap='CJK'),
  'h':ParagraphStyle('h',fontName='CJK',fontSize=16,leading=23,spaceAfter=13,wordWrap='CJK'),
  'cell':ParagraphStyle('cell',fontName='CJK',fontSize=8.3,leading=12,wordWrap='CJK'),
  'cap':ParagraphStyle('cap',fontName='CJK',fontSize=8,leading=11,spaceAfter=9,wordWrap='CJK'),
  'code':ParagraphStyle('code',fontName='CJK',fontSize=8.3,leading=12.4,spaceAfter=8,wordWrap='CJK')}
 def P(s,style='p'):
  escaped=html.escape(s)
  if style=='code':escaped='<br/>'.join('&nbsp;'*(len(z)-len(z.lstrip()))+z.lstrip() for z in escaped.split('\n'))
  else:escaped=escaped.replace('\n','<br/>')
  return Paragraph(escaped,styles[style])
 flow=[]
 for i,(title,blocks) in enumerate(pages):
  if i:flow.append(PageBreak())
  flow.append(P(title,'h'))
  for kind,pl in blocks:
   if kind in ['p','eq','code']:flow.append(P(pl,kind))
   elif kind=='fig':
    name,cap,w=pl;im=Image(str(ROOT/'figures'/name));im.drawHeight=im.imageHeight*w/im.imageWidth;im.drawWidth=w;flow.extend([im,P(cap,'cap')])
   else:
    heads,rows,widths=pl;data=[[P(str(z),'cell') for z in row] for row in [heads]+rows];t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT');t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.45,colors.HexColor('#d9d9d9')),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e4edf2')),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]));flow.extend([t,Spacer(1,9)])
 def footer(c,doc):
  c.setFont('CJK',8);c.setFillColor(colors.HexColor('#555555'));c.drawString(59,29,'B题第二问  Policy A 与 Policy B');c.drawRightString(536,29,str(doc.page))
 path=ROOT/'B题第二问_PolicyB无信号扩展报告.pdf';doc=SimpleDocTemplate(str(path),pagesize=(595.28,841.89),rightMargin=59,leftMargin=59,topMargin=43,bottomMargin=43,title='第二问无信号主动探测扩展报告',author='');doc.build(flow,onFirstPage=footer,onLaterPages=footer);print(path)
if __name__=='__main__':write_md();write_pdf()
