# make_sky.py 的命令列參數，含「同時開幾個程序」的算法。只用標準函式庫、不畫圖，所以快速測試可以直接測這支。
import argparse, os

WORKERS_ENV = 'KCAR_SKY_WORKERS'
DEFAULT_WORKERS = 2  # 一個程序約用 0.8 GB 記憶體，預設開少一點，免得拖垮共用的電腦


def pick_workers(option, env, cpus):
    """同時開幾個程序：--workers（option）→ 環境變數 → 預設 2，不超過 CPU 數。值不對就丟 ValueError。"""
    if option is not None:
        name, text = '--workers', option
    elif env.get(WORKERS_ENV):
        name, text = '環境變數 ' + WORKERS_ENV, env[WORKERS_ENV]
    else:
        name, text = '', str(DEFAULT_WORKERS)
    text = text.strip()
    if not text.isdecimal() or int(text) < 1:
        raise ValueError(f'{name} 要是 1 以上的整數，現在是「{text}」')
    return min(int(text), cpus or 1)


def parse_args(themes, default_out, argv=None, env=os.environ, cpus=os.cpu_count()):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=default_out)
    ap.add_argument('--workers', metavar='N', help=f'同時開幾個程序（沒給時看環境變數 {WORKERS_ENV}，都沒有就用 {DEFAULT_WORKERS}；不超過 CPU 數）')
    ap.add_argument('names', nargs='*')
    o = ap.parse_args(argv)
    bad = [n for n in o.names if n not in themes]
    if bad:
        ap.error('沒有這個主題：' + ' '.join(bad))
    try:
        o.workers = pick_workers(o.workers, env, cpus)
    except ValueError as e:
        ap.error(str(e))
    return o
