"""Read-only get_full_tick timing probe; records timings, never quote/account data.

Run in the strategy's environment with the same CFQUANT_* connection settings:
  python tools/diagnose_full_tick_latency.py --code 000001.SZ --count 100 --output timing.json
Use the user's actual security code, especially for futures and LOFs. The RPC
below is the same single request made by xtdata.get_full_tick(code_list).
"""
import argparse
import json
import math
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def summarize(samples):
    result = {'success': sum(row['ok'] for row in samples),
              'errors': sum(not row['ok'] for row in samples)}
    metrics = {'elapsed_ms': [row['elapsed_ms'] for row in samples]}
    for group, keys in (
        ('qmt', ('queue_ms', 'native_ms', 'execute_ms', 'encode_ms')),
        ('rpc', ('connect_send_ms', 'response_wait_ms', 'json_decode_ms', 'decode_ms')),
        ('web', ('queue_ms',)),
    ):
        for key in keys:
            metrics[group + '.' + key] = [row[group][key] for row in samples
                if isinstance(row.get(group, {}).get(key), (int, float))]
    for name, values in metrics.items():
        if values:
            ordered = sorted(values)
            result[name] = dict(count=len(values), mean=round(statistics.mean(values), 3),
                p50=round(statistics.median(values), 3),
                p95=round(ordered[math.ceil(.95 * len(ordered)) - 1], 3),
                maximum=round(max(values), 3))
    return result


def measure(client, codes):
    metadata = {}
    row = {'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'ok': False}
    start = time.perf_counter()
    try:
        value = client.request('xtdata.get_full_tick', {'code_list': codes}, response_meta=metadata)
        row['ok'] = isinstance(value, dict) and all(bool(value.get(code)) for code in codes)
        if not row['ok']:
            row['error'] = 'empty or missing requested tick'
    except Exception as error:
        # Exception messages can contain user account identifiers or connection
        # details; the shareable timing report only retains the exception type.
        row['error'] = type(error).__name__
    finally:
        row['elapsed_ms'] = round((time.perf_counter() - start) * 1000, 3)
        for group in ('qmt', 'rpc', 'web'):
            row[group] = {key: val for key, val in metadata.get(group, {}).items()
                          if key.endswith('_ms') or key in ('available', 'response_received', 'response_ok')}
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code', action='append', required=True, help='Repeat for a batch of symbols.')
    parser.add_argument('--count', type=int, default=30)
    parser.add_argument('--warmup', type=int, default=5)
    parser.add_argument('--interval', type=float, default=.1, help='Pause between samples, in seconds.')
    parser.add_argument('--timeout', type=float, default=10)
    parser.add_argument('--compare-pipe', action='store_true', help='Also query the same local QMT through its pipe.')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.count < 1 or args.warmup < 0 or args.interval < 0 or args.timeout <= 0:
        parser.error('count/timeout must be positive; warmup/interval must be nonnegative')
    from cfquant import configure, __version__
    from cfquant.client import get_client, close_client
    configure(timeout=args.timeout)
    client = get_client()
    clients = {'sdk': client}
    report = dict(sdk_version=__version__, python=sys.version.split()[0], symbols=args.code,
                  client_type=type(client).__name__, first_request={}, summary={}, samples={})
    try:
        report['first_request']['sdk'] = measure(client, args.code)
        if not report['first_request']['sdk']['ok']:
            raise RuntimeError('Initial get_full_tick failed: ' + report['first_request']['sdk']['error'])
        if args.compare_pipe:
            from cfquant.center_client import CenterRpcClient
            from cfquant.config import get_config
            from cfquant.pipe_client import PipeRpcClient
            if not isinstance(client, CenterRpcClient) or get_config()['host'] not in ('127.0.0.1', 'localhost', '::1'):
                raise RuntimeError('--compare-pipe requires a local CenterRpcClient')
            route = client.request('cfquant.center.route', {'action': 'xtdata.get_full_tick'})
            if route['mode'] not in ('ctypes', 'lite', 'lite_advanced'):
                raise RuntimeError('The selected provider does not use a named pipe')
            clients['direct_pipe'] = PipeRpcClient(request_channel=route['request_channel'], timeout=args.timeout)
            report['first_request']['direct_pipe'] = measure(clients['direct_pipe'], args.code)
        for name, connection in clients.items():
            report['samples'][name] = []
            for _ in range(args.warmup):
                measure(connection, args.code)
        for i in range(args.count):
            for name in list(clients)[::1 if i % 2 else -1]:
                report['samples'][name].append(measure(clients[name], args.code))
            if args.interval:
                time.sleep(args.interval)
        report['summary'] = {name: summarize(rows) for name, rows in report['samples'].items()}
        print(json.dumps(report['summary'], ensure_ascii=True, indent=2))
        return int(any(row['errors'] for row in report['summary'].values()))
    finally:
        for connection in clients.values():
            connection.close()
        close_client()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    raise SystemExit(main())
