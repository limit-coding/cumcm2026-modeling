# 冻结后继续核读记录

本文件补充资料甄别，不修改已冻结候选或选择门槛。

## ICRA 2023作者代码实际核查

GitHub网页子目录和web工具API访问失败后，通过公开GitHub API与raw内容完成只读核查，未安装运行。固定提交：78db40eda8ebc557ec159748b0607fad16d2776c。

- [env.py](https://github.com/JaySparrow/RL-for-active-mapping/blob/78db40eda8ebc557ec159748b0607fad16d2776c/toy_active_mapping_ppo/env.py)：实际阅读前210行，含step、reset。reset以真实地标位置加Gaussian噪声初始化估计，且预先给定地标数；这相当于已有粗位置先验，不能直接移植成本题未知源搜索。测量是带噪二维坐标，代价是信息矩阵logdet增加，未计本题换频/清除费用。环境内部使用真值产生传感器观测是正常模拟行为，不能将其误称策略作弊；真正不匹配的是初始化知识与观测模型。
- [utils.py](https://github.com/JaySparrow/RL-for-active-mapping/blob/78db40eda8ebc557ec159748b0607fad16d2776c/toy_active_mapping_ppo/utils.py)：实际阅读前125行，diff_FoV_land以估计位置、圆SDF和Gaussian CDF平滑观测信息。该软可见性用于奖励设计，不是有界误差下的必然检出判据。保留“可见性影响感知价值”的思想，不复制其坐标测量、真实位置初始化或模拟器。

## 任务动作熵线索

Greigarn与Çavuşoğlu，Active Sensing for Continuous State and Action Spaces via Task-Action Entropy Minimization，IROS 2016，4678—4684，doi:10.1109/IROS.2016.7759688。[作者稿PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC5719891/)。搜索索引返回摘要、III/IV相关段落和算法1；直接打开触发验证码，因此阅读范围仅为搜索工具返回的这些段落，不声称完整正文核读。

其方法将状态粒子通过任务策略映射到动作空间，以未来动作熵挑选观测。可启发后续把全局搜索/清除任务损失放进评分；当前task只是几何半径代理，不能称复现了任务动作熵算法。2019扩展Task-Oriented Active Sensing via Action Entropy Minimization仅检索到线索，待进一步核读，未作为本轮实现依据。

## 本轮反例提出的后续问题

所有六候选开发场景均完整清除，但历史反例存在明显退化。局部探针位置会改变下一扫描节点，继而改变未知频道发现次序，尤其16源场景原策略可能较早达到计数上界。仅给单源接近距离或位置半径评分没有显式建模这种效应。须以完整日志验证因果链，再在新独立实验中研究全局搜索代价或任务动作价值；不能在本轮确认数据上改参数后继续宣称独立确认。
