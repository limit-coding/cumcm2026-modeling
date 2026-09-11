# 已配置的 3090 服务器

2026-09-11 通过已有别名 `ssh 3090` 实测。新版本与可选依赖放在独立目录：

```bash
ssh 3090
cd /mnt/sdg/lc/home/b3-simulator-v2-cDGIOb/simulator_v2
python3 -m jammer_sim parallel --seeds 100 --workers 16 --checkpoint-mode atomic --out runs/my_experiment
```

这台机器有 56 个逻辑 CPU、7 张 24 GiB RTX 3090。CPU 仿真使用系统 Python 3.10.12 即可；可选 CUDA 库仅安装于上一级 `.venv`，没有修改系统 Python。其他用户任务可能与实验共享资源，进程数可以调低。

```bash
../.venv/bin/python -m jammer_sim gpu-bench --devices 0 1 2 3 4 5 6 --points 1000000 --repeats 7 --out runs/my_gpu_bench
```

`runs/benchmark_linux_atomic/` 留有完整性能测试检查点；`runs/benchmark_linux/` 是发现逐条刷盘瓶颈后主动中止的早期测试，不能当作已完成实验。不要用交付新版的代码恢复代码指纹不同的早期实验；需新建输出目录，或恢复当时的对应源代码。

4090 按用户要求留待以后验证，未继续连接。未来复制相同源码后，可先运行 `hardware`、60 项测试和 `benchmark`，再在相应 CUDA 环境运行 `gpu-bench --devices 0 1`。不同主机的完整仿真任务可按 README 中的静态分片方法分配；不需要将 2+7 张显卡视为一个共享显存池。
