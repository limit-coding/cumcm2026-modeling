"""Run a single policy by name; see 第三问Policy体验/README.md."""
import sys
sys.dont_write_bytecode = True

if __name__ == '__main__':
    try:
        from b3_policy_lab.run import main
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print('\n已中断。结果目录保留已收到的日志。')
        raise SystemExit(130)
    except Exception as exc:
        print(f'运行失败：{type(exc).__name__}: {exc}', file=sys.stderr)
        print('请保留报错；首次使用按 第三问Policy体验/README.md 安装依赖。', file=sys.stderr)
        raise SystemExit(1)
