"""Problem 4 launcher: v2 engine plus the validated directional reception layer."""
from run_b3_local import main

if __name__ == '__main__':
    try:
        raise SystemExit(main(problem=4))
    except (KeyboardInterrupt, EOFError):
        print('\n已中断自建运行。')
        raise SystemExit(130)
    except (OSError, ValueError) as exc:
        print(f'运行失败：{exc}')
        raise SystemExit(1)
