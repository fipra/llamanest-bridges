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

## Engine isolation candidate (not yet distributed)

The security branch routes inference through a native `engine-guard` launcher.
On macOS the engine and descendants run under the system's NoInternet sandbox
profile. On Windows they run in an AppContainer with no network capabilities,
receiving only their input/output pipes and read access to the model and runtime
files. Windows also blocks creation of child processes to prevent escaping
through system executables with special firewall permissions. Windows requires
a filesystem supporting the necessary file permissions;
protection failures stop inference rather than launching an unprotected engine.
The Windows container and its temporary read permissions are normally removed
on exit; abrupt termination may leave an obsolete container SID/read entry.
This mechanism does not request administrative privileges or change global
firewall settings. macOS uses a deprecated sandbox API and must be verified on
each supported OS release; unavailable isolation is a fatal startup error.

The HTTP broker remains outside the engine sandbox so the browser can reach
its authenticated loopback listener. An additional Python policy refuses
outbound connections, external name resolution, shell execution and arbitrary
subprocesses in the broker. This policy is defence in depth, not a replacement
for the OS sandbox. The inference environment does not inherit cloud access
keys, proxy settings or dynamic-loader injection settings. Downloading weights
is a separate action that needs Internet and never receives chat contents.

Scope: this protects the native inference path, not all browser features or all
other launchers in the repository. Chat history is stored in browser IndexedDB;
ordinary Colibri messages go to the local bridge, not to Vercel. Loading the
hosted UI still contacts Vercel. Online speech services can receive spoken/read
content; enabled web search and explicit sharing have their own data flows.
Generated code exported and run by the user is outside this isolation.
No claim of complete offline operation applies to those online features.

Before distribution, native tests must pass on both target platforms, including
IPv4/IPv6 TCP/UDP attempts, inherited Mac restrictions, blocked Windows children,
model reads and input/output pipes. Windows UDP tests observe delivery at live
loopback and host-interface IPv4 receivers; they do not treat a successful
`sendto` return as proof that a datagram escaped or was blocked.
The tests use synthetic data and live local receivers. They do not substitute
for a complete real-model inference test or a browser traffic review.
