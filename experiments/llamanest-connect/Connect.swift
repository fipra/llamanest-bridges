import SwiftUI
import AppKit

// Five UI languages, matching LlamaNest Web. English is the fallback.
let translations: [String: [String]] = [
    "sessionCode": ["Session code", "Codice della sessione", "Code de session", "Sitzungscode", "Código de sesión"],
    "copyCode": ["Copy code", "Copia codice", "Copier le code", "Code kopieren", "Copiar código"],
    "sessionHelp": ["Paste in another browser on this computer. Valid until the bridge stops.", "Incollalo in un altro browser su questo computer. Valido finché il ponte resta avviato.", "À coller dans un autre navigateur sur cet ordinateur. Valide tant que le pont reste actif.", "In einem anderen Browser auf diesem Computer einfügen. Gültig, solange die Bridge läuft.", "Pégalo en otro navegador de este equipo. Válido mientras el puente siga activo."],
    "subtitle": ["Your local engine. Your chat on LlamaNest Web.", "Il motore sul Mac. La chat su LlamaNest Web.", "Le moteur sur votre Mac. Le chat sur LlamaNest Web.", "Die Engine auf dem Mac. Der Chat auf LlamaNest Web.", "El motor en tu Mac. El chat en LlamaNest Web."],
    "choose": ["Use existing Qwen folder", "Usa una cartella Qwen esistente", "Utiliser un dossier Qwen existant", "Vorhandenen Qwen-Ordner verwenden", "Usar una carpeta Qwen existente"],
    "download": ["Download Qwen · 23 GB…", "Scarica Qwen · 23 GB…", "Télécharger Qwen · 23 Go…", "Qwen herunterladen · 23 GB…", "Descargar Qwen · 23 GB…"],
    "start": ["Start and open LlamaNest", "Avvia e apri LlamaNest", "Démarrer et ouvrir LlamaNest", "Starten und LlamaNest öffnen", "Iniciar y abrir LlamaNest"],
    "stop": ["Stop", "Ferma", "Arrêter", "Stoppen", "Detener"],
    "open": ["Open LlamaNest Web", "Apri LlamaNest Web", "Ouvrir LlamaNest Web", "LlamaNest Web öffnen", "Abrir LlamaNest Web"],
    "idle": ["Choose a model folder to begin.", "Scegli la cartella del modello per iniziare.", "Choisissez le dossier du modèle.", "Wählen Sie den Modellordner.", "Elige la carpeta del modelo."],
    "verifying": ["Verifying model integrity…", "Verifica integrità del modello…", "Vérification du modèle…", "Modellintegrität wird geprüft…", "Verificando integridad del modelo…"],
    "downloading": ["Downloading Qwen…", "Download di Qwen…", "Téléchargement de Qwen…", "Qwen wird heruntergeladen…", "Descargando Qwen…"],
    "verified": ["Model verified", "Modello verificato", "Modèle vérifié", "Modell geprüft", "Modelo verificado"],
    "downloaded": ["Qwen is ready. Click Start.", "Qwen è pronto. Premi Avvia.", "Qwen est prêt. Cliquez sur Démarrer.", "Qwen ist bereit. Klicken Sie auf Starten.", "Qwen está listo. Pulsa Iniciar."],
    "starting": ["Starting the local bridge…", "Avvio del ponte locale…", "Démarrage du pont local…", "Lokale Bridge wird gestartet…", "Iniciando el puente local…"],
    "ready": ["Connected. Chat in your browser.", "Collegato. Usa la chat nel browser.", "Connecté. Utilisez le chat du navigateur.", "Verbunden. Chatten Sie im Browser.", "Conectado. Usa el chat del navegador."],
    "error": ["Unable to continue", "Impossibile continuare", "Impossible de continuer", "Fortfahren nicht möglich", "No se puede continuar"],
    "stopped": ["Stopped. Downloads can be resumed.", "Fermato. I download possono essere ripresi.", "Arrêté. Les téléchargements peuvent reprendre.", "Gestoppt. Downloads können fortgesetzt werden.", "Detenido. Las descargas pueden reanudarse."],
    "note": ["Beta for Apple Silicon. Keep this app open while chatting. First replies may take time to load. This prototype uses an installed Python 3.10+.", "Beta per Apple Silicon. Lascia questa app aperta mentre chatti. La prima risposta può richiedere tempo per il caricamento. Questo prototipo usa Python 3.10+ già installato.", "Bêta pour Apple Silicon. Gardez cette app ouverte pendant le chat. La première réponse peut prendre du temps. Ce prototype utilise Python 3.10+ déjà installé.", "Beta für Apple Silicon. Beim Chatten geöffnet lassen. Die erste Antwort kann länger dauern. Dieser Prototyp nutzt installiertes Python 3.10+.", "Beta para Apple Silicon. Mantén esta app abierta durante el chat. La primera respuesta puede tardar. Este prototipo usa Python 3.10+ instalado."],
    "destination": ["Choose where to save Qwen (external SSD supported)", "Scegli dove salvare Qwen (anche SSD esterno)", "Choisissez où enregistrer Qwen (SSD externe accepté)", "Speicherort für Qwen wählen (auch externe SSD)", "Elige dónde guardar Qwen (también SSD externo)"],
    "confirm": ["Download the verified Qwen model into this folder? About 23 GB of data. Existing downloads will resume.", "Scaricare il modello Qwen verificato in questa cartella? Circa 23 GB di dati. I download già iniziati verranno ripresi.", "Télécharger Qwen vérifié dans ce dossier ? Environ 23 Go. Les téléchargements existants reprendront.", "Geprüftes Qwen-Modell hier herunterladen? Etwa 23 GB. Vorhandene Downloads werden fortgesetzt.", "¿Descargar Qwen verificado en esta carpeta? Unos 23 GB. Se reanudarán las descargas existentes."],
    "cancel": ["Cancel", "Annulla", "Annuler", "Abbrechen", "Cancelar"],
    "python": ["Python 3.10+ is required for this prototype.", "Questo prototipo richiede Python 3.10+.", "Ce prototype nécessite Python 3.10+.", "Dieser Prototyp benötigt Python 3.10+.", "Este prototipo requiere Python 3.10+."],
]
func tr(_ key: String) -> String {
    let language = Locale.preferredLanguages.first?.prefix(2) ?? "en"
    let index = ["en", "it", "fr", "de", "es"].firstIndex(of: String(language)) ?? 0
    return translations[key]?[index] ?? key
}

final class Connect: ObservableObject {
    @Published var folder = UserDefaults.standard.string(forKey: "modelFolder") ?? ""
    @Published var state = "idle"
    @Published var detail = ""
    @Published var progress: Double = 0
    @Published var busy = false
    var process: Process?
    var pipe: Pipe?
    var pending = Data()
    @Published var webURL: URL?
    var sessionCode: String? {
        guard state == "ready", let fragment = webURL?.fragment, fragment.hasPrefix("colibri-key=") else { return nil }
        let fields = URLComponents(string: "?" + fragment)?.queryItems ?? []
        guard let key = fields.first(where: { $0.name == "colibri-key" })?.value else { return nil }
        let port = fields.first(where: { $0.name == "colibri-port" })?.value
        if let port = port, (Int(port) ?? 0) < 1 || (Int(port) ?? 0) > 65535 { return nil }
        return key.range(of: "^[a-f0-9]{64}$", options: .regularExpression) != nil ? key + (port.map { ":" + $0 } ?? "") : nil
    }
    var runID = UUID()

    func select(download: Bool) {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.canCreateDirectories = true
        panel.allowsMultipleSelection = false
        panel.message = tr(download ? "destination" : "choose")
        guard panel.runModal() == .OK, let url = panel.url else { return }
        let dest = download ? url.appendingPathComponent("LlamaNest-models/qwen36-35b") : url
        if download {
            let alert = NSAlert()
            alert.messageText = tr("download")
            alert.informativeText = tr("confirm") + "\n\n" + dest.path
            alert.addButton(withTitle: tr("download"))
            alert.addButton(withTitle: tr("cancel"))
            guard alert.runModal() == .alertFirstButtonReturn else { return }
        }
        folder = dest.path
        UserDefaults.standard.set(folder, forKey: "modelFolder")
        state = "idle"; detail = ""
        if download { run("download") }
    }

    func python() -> String? {
        let candidates = [Bundle.main.resourcePath! + "/python/bin/python3", "/opt/homebrew/bin/python3", "/usr/local/bin/python3", NSHomeDirectory() + "/anaconda3/bin/python3", "/usr/bin/python3"]
        for path in candidates where FileManager.default.isExecutableFile(atPath: path) {
            let check = Process()
            check.executableURL = URL(fileURLWithPath: path)
            check.arguments = ["-c", "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"]
            check.standardOutput = FileHandle.nullDevice; check.standardError = FileHandle.nullDevice
            do { try check.run(); check.waitUntilExit(); if check.terminationStatus == 0 { return path } } catch {}
        }
        return nil
    }

    func run(_ action: String) {
        guard !busy else { return }
        guard let executable = python() else { state = "error"; detail = tr("python"); return }
        let p = Process(), output = Pipe()
        let id = UUID(); runID = id
        pending = Data(); progress = 0; webURL = nil
        state = "verifying"; detail = ""; busy = true
        p.executableURL = URL(fileURLWithPath: executable)
        p.arguments = [Bundle.main.resourcePath! + "/worker.py", action, folder]
        p.standardOutput = output
        p.standardError = FileHandle.nullDevice
        var env = ProcessInfo.processInfo.environment
        env["PYTHONUNBUFFERED"] = "1"; env["PYTHONDONTWRITEBYTECODE"] = "1"
        p.environment = env
        output.fileHandleForReading.readabilityHandler = { handle in
            let data = handle.availableData
            if data.isEmpty { handle.readabilityHandler = nil; return }
            DispatchQueue.main.async { [weak self] in
                guard let self = self, self.runID == id else { return }
                self.pending.append(data)
                while let newline = self.pending.firstIndex(of: 10) {
                    let line = self.pending.prefix(upTo: newline)
                    self.pending.removeSubrange(...newline)
                    if let event = try? JSONSerialization.jsonObject(with: line) as? [String: Any] {
                        self.state = event["state"] as? String ?? "error"
                        self.detail = event["detail"] as? String ?? ""
                        if let value = event["progress"] as? Double { self.progress = value }
                        if self.state == "ready", let raw = event["url"] as? String, let url = URL(string: raw), url.host == "llamanest.vercel.app", url.scheme == "https" {
                            self.webURL = url; NSWorkspace.shared.open(url)
                        }
                    }
                }
            }
        }
        p.terminationHandler = { _ in
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) { [weak self] in
                guard let self = self, self.runID == id else { return }
                self.busy = false; self.webURL = nil
                if self.state != "error" && self.state != "downloaded" { self.state = "stopped" }
            }
        }
        process = p; pipe = output
        do { try p.run() } catch { busy = false; state = "error"; detail = error.localizedDescription }
    }
    func stop() {
        if process?.isRunning == true { process?.terminate() }
        webURL = nil
    }
}

final class Delegate: NSObject, NSApplicationDelegate {
    var connect: Connect?
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ notification: Notification) {
        connect?.stop()
        connect?.process?.waitUntilExit()
    }
}

@main struct ConnectApp: App {
    @NSApplicationDelegateAdaptor(Delegate.self) var delegate
    @StateObject var connect = Connect()
    var body: some Scene {
        WindowGroup("LlamaNest Connect · Beta") {
            VStack(alignment: .leading, spacing: 18) {
                HStack { Image(systemName: "bird.fill").font(.system(size: 36)).foregroundColor(.accentColor)
                    VStack(alignment: .leading) { Text("LlamaNest Connect").font(.title.bold()); Text(tr("subtitle")).foregroundColor(.secondary) }
                    Spacer(); Text("BETA").font(.caption.bold()).foregroundColor(.orange)
                }
                Divider()
                Text("Qwen3.6 35B A3B · Colibrì").font(.headline)
                HStack {
                    Button(tr("choose")) { connect.select(download: false) }
                    Button(tr("download")) { connect.select(download: true) }
                }.disabled(connect.busy)
                if !connect.folder.isEmpty { Text(connect.folder).font(.caption).textSelection(.enabled).foregroundColor(.secondary).lineLimit(3) }
                VStack(alignment: .leading, spacing: 8) {
                    Text(tr(connect.state)).font(.headline).foregroundColor(connect.state == "error" ? .red : .primary)
                    if connect.busy && connect.state != "ready" { ProgressView(value: connect.progress); Text("\(Int(connect.progress * 100))%").font(.caption.monospacedDigit()) }
                    if !connect.detail.isEmpty { Text(connect.detail).font(.caption).textSelection(.enabled).lineLimit(5) }
                }.frame(maxWidth: .infinity, alignment: .leading).padding().background(Color.primary.opacity(0.04)).cornerRadius(12)
                HStack {
                    Button(tr("start")) { connect.run("start") }.keyboardShortcut(.defaultAction).disabled(connect.busy || connect.folder.isEmpty)
                    if connect.busy { Button(tr("stop")) { connect.stop() } }
                    if let url = connect.webURL { Button(tr("open")) { NSWorkspace.shared.open(url) } }
                }
                if let code = connect.sessionCode {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(tr("sessionCode")).font(.headline)
                        Text(code).font(.system(.caption, design: .monospaced)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                        Button(tr("copyCode")) {
                            NSPasteboard.general.clearContents()
                            NSPasteboard.general.setString(code, forType: .string)
                        }
                        Text(tr("sessionHelp")).font(.caption).foregroundColor(.secondary)
                    }.padding().background(Color.primary.opacity(0.04)).cornerRadius(12)
                }
                Text(tr("note")).font(.caption).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
            }.padding(26).frame(width: 630).onAppear { delegate.connect = connect; NSApp.activate(ignoringOtherApps: true) }
        }.windowStyle(.hiddenTitleBar)
    }
}
