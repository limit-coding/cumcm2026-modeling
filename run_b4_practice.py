"""Interactive problem 4 official practice launcher."""
from run_b3_practice import main

if __name__ == '__main__':
    try:
        raise SystemExit(main(problem=4))
    except (KeyboardInterrupt, EOFError):
        print('\n操作已中断；若模拟器仍在测试，请查看界面状态。')
        raise SystemExit(130)
