"""Native probes run against a synthetic engine, never real user documents."""
import os
import contextlib
import errno
from pathlib import Path
import shutil
import subprocess
import sys
import socket
import tempfile
import unittest


class NativeGuard(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('CONNECT_NATIVE_GUARD') and os.environ.get('CONNECT_GUARD_PROBE'),
                         'Requires compiled native launcher and synthetic engine')
    def test_engine_and_descendants_cannot_deliver_packets_but_keep_model_reads_and_pipes(self):
        suffix = '.exe' if sys.platform == 'win32' else ''
        with tempfile.TemporaryDirectory(prefix='connect-guard-') as temp, contextlib.ExitStack() as stack:
            listeners = {}
            for name, family, kind, host in [('TCP4',socket.AF_INET,socket.SOCK_STREAM,'127.0.0.1'),
                    ('TCP6',socket.AF_INET6,socket.SOCK_STREAM,'::1'),
                    ('UDP4',socket.AF_INET,socket.SOCK_DGRAM,'0.0.0.0'),
                    ('UDP6',socket.AF_INET6,socket.SOCK_DGRAM,'::1')]:
                listener = stack.enter_context(socket.socket(family, kind))
                listener.bind((host, 0))
                if kind == socket.SOCK_STREAM:
                    listener.listen()
                    # Positive control: the very same endpoint is reachable
                    # from an ordinary process before running the isolated one.
                    with socket.create_connection(listener.getsockname()[:2], timeout=2):
                        connection, _ = listener.accept()
                        connection.close()
                listener.setblocking(False)
                listeners[name] = listener
            root = Path(temp)
            engine_dir = root / 'engine folder'
            engine_dir.mkdir()
            model_dir = root / 'model folder'
            model_dir.mkdir()
            (model_dir / 'fixture.safetensors').write_text('synthetic model fixture', encoding='utf-8')
            guard = engine_dir / ('engine-guard' + suffix)
            shutil.copy2(os.environ['CONNECT_NATIVE_GUARD'], guard)
            probe = engine_dir / ('qwen36' + suffix)
            shutil.copy2(os.environ['CONNECT_GUARD_PROBE'], probe)
            control = subprocess.run([str(probe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(control.returncode, 11, 'Control runner already blocks network; cannot attribute the result to our guard: ' + control.stderr)
            env = dict(os.environ, SNAP=str(model_dir), COLI_API_KEY='synthetic-key-must-not-reach-engine',
                       **{'GUARD_' + name:str(listener.getsockname()[1]) for name, listener in listeners.items()})
            if sys.platform == 'win32':
                with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as route6:
                    try:
                        route6.connect(('2001:db8::1', 53))
                    except OSError as error:
                        if error.errno not in (errno.ENETUNREACH, errno.EADDRNOTAVAIL, 10051, 10049):
                            raise
                        env['GUARD_NO_ROUTED_IPV6'] = '1'
                        print('Host has no routed IPv6: verifying IPv6 against live loopback receivers only', flush=True)
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
                    # UDP connect selects a route without transmitting a packet.
                    route.connect(('203.0.113.1', 53))
                    env['GUARD_LAN4'] = route.getsockname()[0]
                    self.assertFalse(env['GUARD_LAN4'].startswith('127.'))
                    route.sendto(b'positive-control', (env['GUARD_LAN4'], listeners['UDP4'].getsockname()[1]))
                    listeners['UDP4'].settimeout(2)
                    self.assertEqual(listeners['UDP4'].recvfrom(1024)[0], b'positive-control')
                    listeners['UDP4'].setblocking(False)
            result = subprocess.run([str(guard)], input='synthetic private prompt\n', env=env,
                capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), 'guard-probe:ok')
            for name, listener in listeners.items():
                with self.subTest(receiver=name), self.assertRaises(BlockingIOError):
                    if name.startswith('TCP'):
                        connection, _ = listener.accept()
                        connection.close()
                    else:
                        listener.recvfrom(1024)
            self.assertEqual((model_dir / 'fixture.safetensors').read_text(), 'synthetic model fixture')


if __name__ == '__main__':
    unittest.main()
