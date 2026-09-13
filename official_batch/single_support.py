"""Read-only session guards shared by the formal launcher and policy worker."""
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run_official_batch as batch


def session(state, question, mode, phase='等待机器狗进入', case=None, team=None):
    word = {'formal': '正式', 'practice': '演练'}[mode]
    texts = batch.names(state)
    headings = [re.sub(r'\s+', ' ', t).strip() for t in texts
                if re.fullmatch(r'问题[34]\s+(?:正式|演练)\s+测试', t.strip())]
    if headings != [f'问题{question} {word} 测试'] or phase not in texts:
        raise RuntimeError(f'当前不是问题{question}{word}的“{phase}”页面；未发送算法动作。')
    if phase == '等待机器狗进入' and '测试已结束' in texts:
        raise RuntimeError('测试已经结束，不能进入。')
    codes = set(t for t in texts if batch.CASE.fullmatch(t))
    teams = set(t[3:].strip() for t in texts if t.startswith('队号 '))
    if len(codes) != 1 or len(teams) != 1:
        raise RuntimeError('不能唯一读取当前案例编码或登录队号。')
    actual_case, actual_team = codes.pop(), teams.pop()
    if (case is not None and case != actual_case) or (team is not None and team != actual_team):
        raise RuntimeError('案例或登录账号发生变化，停止执行。')
    return actual_case, actual_team


def guarded_send(spec, robot):
    entered = False
    def send(path, fields):
        nonlocal entered
        if path == '/enter':
            if entered:
                raise RuntimeError('本入口不允许重复进入案例。')
            session(batch.ui(), spec['question'], spec['test_mode'], case=spec['case'], team=spec['team'])
            entered = True
        elif not entered:
            raise RuntimeError('策略尚未进入测试。')
        return robot.action(path, **fields)
    return send
