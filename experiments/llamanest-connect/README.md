# LlamaNest Connect — local Mac prototype

Native Apple Silicon companion for **Qwen / Colibrì only**. The companion includes the full chat interface and opens it on
http://127.0.0.1:48180/colibri-web/ (or its remembered free local port). No DeepSeek engine is bundled.

## Try it

Build with `python3 experiments/llamanest-connect/package.py '/path/to/existing/Qwen-bridge'`.
Open `release/LlamaNest Connect Beta.app`. Choose an existing complete Qwen
checkpoint matching the pinned manifest, or Download and select a destination
(an external SSD is supported). Downloads go into `LlamaNest-models/qwen36-35b`
inside that destination. Confirm the roughly 23 GB download before it starts.
Press Start. The app verifies every SHA-256 and exact size, starts the bridge on
127.0.0.1:48180 (or an OS-selected free loopback port if occupied), checks its authenticated model endpoint, and opens the bundled local chat
with a one-session key in the URL fragment. The existing site removes the
fragment and connects automatically. No clipboard/manual key is needed.
Keep Connect open while chatting; Stop or closing the app terminates its worker
and engine process group. Interrupted downloads resume on retry. Port conflicts
are resolved automatically without stopping other bridges or applications. The selected
port travels with the session key and is remembered by the website. Manual session
codes include `:port` when needed. Each instance has its own diagnostic log. Model path selection persists in
macOS UserDefaults. Files are never deleted on Stop.

## Prototype limits

Requires installed Python 3.10+ (Homebrew, python.org or Anaconda). Apple's
/usr/bin/python3 may be too old. This build is ad-hoc signed, not notarized,
and is for local testing, not public distribution. It has no account, payment,
entitlement or anti-copy enforcement. Existing Colibri/Qwen licenses still apply.
Authenticated /v1/models readiness is not proof of a completed inference; the
first real message loads the model and must be tested on the target machine.
The current upstream bridge uses a 32000-token setting like the existing Mac
bridge; memory and performance depend on hardware and the conversation.
The first verification reads about 23 GB from disk. No model is bundled.

UI has English, Italian, French, German and Spanish strings and uses the macOS
language. Diagnostic errors from the backend remain English in this beta.
Bridge diagnostics: ~/Library/Logs/LlamaNest Connect/bridge-*.log.

Next distribution work: embedded Python, Developer ID signing/notarization,
Windows installer and real web-side account/entitlement design. A downloaded
open model cannot be made exclusive to LlamaNest by keeping the UI online.

## Windows beta

Windows 10/11 x64 package includes official embedded CPython 3.15.2 and a
PowerShell WinForms interface. Extract the entire ZIP, then open
`Start LlamaNest Connect.cmd`. No Python installation is needed. Settings live
in `%LOCALAPPDATA%/LlamaNest Connect/settings.json`; diagnostics in its Logs
folder. A Windows Job Object ensures closing Connect also terminates its
engine/download subprocesses. The launcher uses a process-scoped execution
policy only; managed PCs may disallow scripts. It does not request elevation.
The package is unsigned and full real-model inference still needs a Windows
hardware test. The release workflow runs Windows UI construction, worker
validation and embedded-runtime imports before publishing a beta.

Deploy the updated Colibri web build before distributing the updated companions;
older web builds assume port 48180. Existing default-port bridges remain compatible.

## Local engine control

Both connection packages include **Local engines**, available before startup and
while chatting. Starting Connect checks for recognized local engines (Colibri
Qwen/Inkling, llama.cpp and Ollama). If any are found, a panel lists their PID,
executable/command path and resident memory estimate. Choose individual engines
to close, cancel startup, or explicitly continue. No engine is closed automatically.
A failed inventory shows an error and lets the user decide whether to continue.

The current worker and its descendants are protected. Stop requests recheck the
process owner, executable and creation identity before acting; no broad process
group or system-wide memory cleanup is used. On Mac a stop requests SIGTERM; an
engine that ignores it remains visible after refresh. Windows stops the selected
engine using a pinned process handle. Only the current user's recognized engines
are eligible. Python model servers such as MLX are not yet included.

Resident memory excludes compressed/swapped pages and GPU allocations; it is not
a measure of the full model footprint. Stopping another engine can interrupt its
current response. The source and both package builders include the helper; the
Windows `-SmokeTest` also constructs the panel and queries the real inventory.
Mac native UI has been checked locally; Windows UI and real-model validation
remain required on a Windows machine before distribution.

## Local chat and offline reload (Beta 6)

The UI is included in both packages and served by the same loopback listener as
the authenticated model API. After the model is present, Internet is unnecessary
for text chat and page reload. Keep Connect open. No online page, DNS lookup,
CDN script or proxy is needed for the core chat. Downloads, OCR language data,
network speech services and other explicit online features still need Internet.

The successful port is remembered in `ui-port` in the platform's Connect settings
directory, so reopening normally returns to the same browser origin. If that port
is occupied, Connect chooses a free loopback port without stopping its owner.
Browser storage belongs to each origin: the website and local chat have separate
conversations, and changing the local port or browser also changes the visible
archive. The local UI explains transferring a conversation through Share → JSON
on the website and Import chat locally. No website data is deleted or silently
moved. Closing an obsolete engine before starting helps preserve the usual port.

Build the UI with the pinned website source and
`LLAMANEST_LOCAL_UI=1 LLAMANEST_WEB_OUTPUT=/output/path python3 scripts/build-colibri-web.py`,
then pass `--ui /output/path` to either package builder. The compiled UI is published as a public, versioned release asset. The native
release workflow verifies its pinned SHA-256 before including the same artifact
in both packages. It never needs access to the website source repository.

Colibri stop requests also stop the selected engine’s own verified broker when
present, preventing its watchdog from immediately reloading the model. Other
parent applications and the current session remain protected.

## Automatic startup (Beta 7)

When a model folder has been saved, opening Connect starts the usual engine
review and then the local model automatically. Disable the startup checkbox to
keep manual control; the preference persists on both platforms. The browser opens
once the authenticated local service is ready. The Open local chat button remains
available for reopening it. The Mac URL validator uses URLComponents because
Foundation URL.path removes a directory’s trailing slash; its native regression
test runs against the exact JSON event emitted by the worker. Invalid session
events show an error instead of leaving a ready status without a usable link.
