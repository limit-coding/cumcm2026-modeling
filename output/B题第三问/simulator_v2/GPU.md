# GPU 模块的用途与边界

`jammer_sim/gpu.py` 筛选某一个尚未清除目标的假设坐标。输入为 N×2 个候选点和该目标的公开历史观测；没有目标真值入口。不同频道应分别维护观测历史。它是未来定位策略的计算组件，当前完整基线仍使用原来的 CPU 算法。

约束包括：目标在原点半径 1800 m 内；测向时距离 >5 m、在某个固定接收半径 R∈[1000,1500] 内且角度偏差不超过量化后的保守边界；near 距离 ≤5 m；no_signal 距离 >R；确认清除失败时距离 >20 m。同一目标的全部观测共同约束同一个 R。角度使用约 1.005° 容差，float64，关闭 FMA 合并，不启用 fast-math。

```python
import numpy as np
from jammer_sim.gpu import CudaCandidateFilter

observations = [
    {"kind": "direction", "station": [0, 0], "bearing_deg": 30},
    {"kind": "no_signal", "station": [-1800, 0]},
]
points = np.array([[500., 288.675], [100., 900.]])
mask = CudaCandidateFilter(observations, device=0).host(points)
print(points[mask])
```

策略需自行将接口响应整理成上述格式。`no_target_in_range` 只用于相应频道尚未清除、且得到明确失败响应的那次清除观测；不可把网络异常当成失败观测。已清除目标应移出筛选流程。

需要反复筛选大量点时，可把连续 `float64` 的 CuPy N×2 数组留在相应设备上，调用 `resident(points)`；返回设备上的 uint8 掩码，后续 GPU 计算可直接使用。此入口要求调用者提供有限坐标，避免每次为验证输入引入设备同步。`host(points)` 会校验有限坐标并完成主机到设备、设备到主机的传输。观测改变后重建筛选器。

有限候选集为空不能证明连续平面没有可行点；浮点临界点也不构成形式化几何证书。不得将它直接替代基线的连续覆盖停止依据。后续接入粒子/网格策略后，还需验证搜全率、定位质量、虚拟耗时和完整策略实际耗时。

`gpu-bench` 用固定随机点和 6 条观测比较全部 NumPy 与 CUDA 掩码，并对最多 2000 点使用独立标量角度实现核验；另检查 5/20/1000/1500/1800 m 规则边界。七卡对相同数据并行测试，验证设备可用和掩码一致，没有把七卡倍率相加，也未测出端到端集群仿真加速比。CPU NumPy 是单进程向量化参考，同机并发测试会共享 CPU、内存与 PCIe 带宽。

GPU 依赖使用独立虚拟环境。`requirements-gpu.txt` 为这台服务器已验证的最小运行时组合，不要求更换系统 Python，也不下载完整 CUDA 工具包。驱动与平台兼容性须在其他机器重新检查。[CuPy 安装说明](https://docs.cupy.dev/en/stable/install.html)；[NVIDIA CUDA 性能指南](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html) 对减少主机/设备传输、先测量热点有进一步说明。
