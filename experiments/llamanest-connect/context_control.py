"""Authenticated Qwen context changes, reusing Colibri's idle-engine watchdog."""
import inspect
import os
from pathlib import Path
import threading
from urllib.parse import urlsplit

DEFAULT = 32000
CHOICES = (4096, 8192, 16384, 32000, 32768, 65536, 131072, 262144)
ORIGIN = 'https://llamanest.vercel.app'


def read_context(path):
    try:
        value = int(path.read_text(encoding='ascii'))
        return value if value in CHOICES else DEFAULT
    except (OSError, ValueError):
        return DEFAULT


def write_context(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(str(value), encoding='ascii')
    temp.replace(path)


def install(api, settings_path):
    path = Path(settings_path)
    state = {'requested': read_context(path), 'error': False}
    lock = threading.RLock()
    original_init = api.Engine.__init__
    signature = inspect.signature(original_init)

    def init(engine, *args, **kwargs):
        bound = signature.bind(engine, *args, **kwargs)
        with lock:
            requested = state['requested']
        env = dict(bound.arguments.get('env') or {})
        env['Q36_MAXT'] = str(requested)
        bound.arguments['env'] = env
        try:
            original_init(*bound.args, **bound.kwargs)
        except Exception:
            # A failed large allocation must not permanently prevent startup.
            with lock:
                if state['requested'] == requested and requested != DEFAULT:
                    write_context(path, DEFAULT)
                    state.update(requested=DEFAULT, error=True)
            raise

    api.Engine.__init__ = init
    original_get, original_post = api.APIHandler.do_GET, api.APIHandler.do_POST

    def handle(handler, change):
        try:
            handler._check_host()
            handler.require_auth()
            if handler.headers.get('Origin') not in (None, ORIGIN):
                raise api.APIError(403, 'Origin not allowed')
            if api.ARCH != 'qwen36':
                raise api.APIError(409, 'Only the Qwen Connect engine supports context changes')
            server = handler.server
            with lock:
                if change:
                    body = handler.read_json()
                    if not isinstance(body, dict) or set(body) != {'context_tokens'}:
                        raise api.APIError(400, 'Expected only context_tokens')
                    value = body['context_tokens']
                    if type(value) is not int or value not in CHOICES:
                        raise api.APIError(400, 'Unsupported context size')
                    with server.scheduler.condition:
                        if server.scheduler.active or server.scheduler.queue or server.scheduler.paused:
                            raise api.APIError(409, 'Engine busy; wait for the current operation to finish')
                        if value != getattr(server, 'context_limit', None):
                            write_context(path, value)
                            state.update(requested=value, error=False)
                            server.scheduler.paused = True
                            # Keep the API port and session key. Colibri's watchdog closes
                            # the old engine, clears prefix caches and reloads it serially.
                            threading.Thread(target=server.engine.close, daemon=True).start()
                actual = getattr(server, 'context_limit', None)
                restarting = server.scheduler.paused or not api.engine_alive(server.engine)
                payload = {'context_tokens': actual, 'requested_context_tokens': state['requested'],
                           'choices': list(CHOICES), 'max_context_tokens': max(CHOICES),
                           'restarting': restarting, 'recovered_default': state['error']}
            handler.send_json(202 if change and restarting else 200, payload)
        except api.APIError as error:
            handler.close_connection = True
            handler.send_json(error.status, {'error': {'message': str(error)}})
        except (OSError, ValueError, TypeError):
            handler.close_connection = True
            handler.send_json(500, {'error': {'message': 'Unable to change context settings'}})

    def get(handler):
        if urlsplit(handler.path).path == '/llamanest/context':
            return handle(handler, False)
        return original_get(handler)

    def post(handler):
        if urlsplit(handler.path).path == '/llamanest/context':
            return handle(handler, True)
        return original_post(handler)

    api.APIHandler.do_GET, api.APIHandler.do_POST = get, post
