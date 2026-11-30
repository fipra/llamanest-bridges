# LlamaNest Connect — Mac and Windows

Connect is the local engine companion for the LlamaNest website. The chat opens
on https://llamanest.vercel.app/colibri-web/; only inference runs on the computer.
The packages do not contain or serve a standalone chat interface.

Choose an existing complete Qwen3.6-35B-A3B folder, or download and verify the
pinned model (about 23 GB). Mac Apple Silicon requires installed Python 3.10+;
Windows x64 includes embedded Python. No model weights are included.

With a model folder saved, Connect starts automatically on opening, reviews any
other recognized engines, then opens the website when its authenticated local
model endpoint is ready. Disable the startup checkbox for manual startup. The
Open LlamaNest button remains enabled while the worker is connected. Both
platforms validate the exact HTTPS website origin and one-session key fragment.

## Connection interruptions

Once the website is loaded, text requests go directly from the browser to the
loopback engine. An Internet interruption need not stop the ongoing local chat.
No new online-only lock or account/subscription checks are introduced by this
release. Reloading without Internet needs the website service worker and shell
assets previously saved by that browser. First visits, cleared browser caches,
downloads and explicit online features require Internet. Keep Connect open.

Website chats remain in their original browser origin. Chats created with the
older standalone local interface stay in that other origin; nothing is deleted
or silently moved. Older downloaded standalone packages are not remotely revoked.

## Engine control and lifecycle

Local engines lists recognized Colibri, llama.cpp and Ollama native processes
owned by the current user, with PID, path and resident RAM estimates. The current
worker and descendants are protected. Closing another engine is an explicit
choice, revalidating its owner/executable/start identity. Colibri's own verified
broker is stopped when needed to prevent its watchdog from restarting the model.
No arbitrary parent application or unrelated process is stopped.

The broker binds only to 127.0.0.1, preferring its remembered port and selecting
a free one if occupied. The website receives the actual port with the session
key. Each instance has isolated temporary PID files and logs. Closing Connect
stops its own process tree. Files and conversations are never deleted on Stop.

## Build and validation

Mac: `python3 experiments/llamanest-connect/package.py /path/to/verified/mac-bridge`.
Windows: `python experiments/llamanest-connect/package_windows.py engine.zip python.zip output.zip --notices /path/to/notices`.

Native Swift URL regression checks cover the real JSON worker event, both
default and fallback ports, and rejected foreign/local/malformed URLs. Windows
UI smoke checks exercise the ready event, enabled reopen button and rejection of
foreign URLs. Python tests cover model integrity, real port conflicts, process
ownership and instance cleanup. Full Windows model inference remains a hardware
test. Packages are unsigned/ad-hoc signed, not notarized. Existing model and
LlamaNest licences apply.


Beta 9: Qwen context can be selected on the LlamaNest website (Models → Generation settings), up to 262,144 tokens. The connector persists the choice locally and reloads the engine only when idle. The default remains 32,000. Larger contexts consume more memory; the selected output ceiling also shares space with input, history and reasoning. The loopback context API requires the current session key and rejects untrusted origins, unsupported values and changes while generations are active or queued.


Beta 10 adds a model selector: Qwen3.6-35B General (about 23 GB) or Qwen3-Coder-30B Programming (about 19.4 GB). Downloads go to separate folders; the selected model and both folder paths persist. Coder uses the upstream Colibri int4-gs64 conversion of Qwen3-Coder-30B-A3B-Instruct, under Apache-2.0, with a full-revision pinned manifest and every file checked against its SHA-256 and exact size. Coder supports text and code, without vision or thinking mode. Its context preference is separate because all-attention context uses more RAM. Stop the current model before switching profiles.
