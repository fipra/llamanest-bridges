# LlamaNest Connect — local Mac prototype

Native Apple Silicon companion for **Qwen / Colibrì only**. All chat stays at
https://llamanest.vercel.app/colibri-web/. No DeepSeek engine is bundled.

## Try it

Build with `python3 experiments/llamanest-connect/package.py '/path/to/existing/Qwen-bridge'`.
Open `release/LlamaNest Connect Beta.app`. Choose an existing complete Qwen
checkpoint matching the pinned manifest, or Download and select a destination
(an external SSD is supported). Downloads go into `LlamaNest-models/qwen36-35b`
inside that destination. Confirm the roughly 23 GB download before it starts.
Press Start. The app verifies every SHA-256 and exact size, starts the bridge on
127.0.0.1:48180 (or an OS-selected free loopback port if occupied), checks its authenticated model endpoint, and opens the website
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
