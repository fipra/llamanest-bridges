import SwiftUI
import AppKit

// Five UI languages, matching LlamaNest Web. English is the fallback.
let translations: [String: [String]] = [
    "sessionCode": ["Session code", "Codice della sessione", "Code de session", "Sitzungscode", "Código de sesión"],
    "copyCode": ["Copy code", "Copia codice", "Copier le code", "Code kopieren", "Copiar código"],
    "sessionHelp": ["Paste in another browser on this computer. Valid until the bridge stops.", "Incollalo in un altro browser su questo computer. Valido finché il ponte resta avviato.", "À coller dans un autre navigateur sur cet ordinateur. Valide tant que le pont reste actif.", "In einem anderen Browser auf diesem Computer einfügen. Gültig, solange die Bridge läuft.", "Pégalo en otro navegador de este equipo. Válido mientras el puente siga activo."],
    "subtitle": ["Your local model. Your chat on LlamaNest.", "Il modello sul tuo computer. La chat su LlamaNest.", "Votre modèle local. Votre chat sur LlamaNest.", "Ihr lokales Modell. Ihr Chat auf LlamaNest.", "Tu modelo local. Tu chat en LlamaNest."],
    "choose": ["Use existing Qwen folder", "Usa una cartella Qwen esistente", "Utiliser un dossier Qwen existant", "Vorhandenen Qwen-Ordner verwenden", "Usar una carpeta Qwen existente"],
    "download": ["Download Qwen · 23 GB…", "Scarica Qwen · 23 GB…", "Télécharger Qwen · 23 Go…", "Qwen herunterladen · 23 GB…", "Descargar Qwen · 23 GB…"],
    "start": ["Start and open LlamaNest", "Avvia e apri LlamaNest", "Démarrer et ouvrir LlamaNest", "Starten und LlamaNest öffnen", "Iniciar y abrir LlamaNest"],
    "stop": ["Stop", "Ferma", "Arrêter", "Stoppen", "Detener"],
    "open": ["Open LlamaNest", "Apri LlamaNest", "Ouvrir LlamaNest", "LlamaNest öffnen", "Abrir LlamaNest"],
    "idle": ["Choose a model folder to begin.", "Scegli la cartella del modello per iniziare.", "Choisissez le dossier du modèle.", "Wählen Sie den Modellordner.", "Elige la carpeta del modelo."],
    "verifying": ["Verifying model integrity…", "Verifica integrità del modello…", "Vérification du modèle…", "Modellintegrität wird geprüft…", "Verificando integridad del modelo…"],
    "downloading": ["Downloading Qwen…", "Download di Qwen…", "Téléchargement de Qwen…", "Qwen wird heruntergeladen…", "Descargando Qwen…"],
    "verified": ["Model verified", "Modello verificato", "Modèle vérifié", "Modell geprüft", "Modelo verificado"],
    "downloaded": ["Qwen is ready. Click Start.", "Qwen è pronto. Premi Avvia.", "Qwen est prêt. Cliquez sur Démarrer.", "Qwen ist bereit. Klicken Sie auf Starten.", "Qwen está listo. Pulsa Iniciar."],
    "starting": ["Starting the local bridge…", "Avvio del ponte locale…", "Démarrage du pont local…", "Lokale Bridge wird gestartet…", "Iniciando el puente local…"],
    "ready": ["Connected. Chat on LlamaNest.", "Collegato. Usa la chat su LlamaNest.", "Connecté. Discutez sur LlamaNest.", "Verbunden. Chatten Sie auf LlamaNest.", "Conectado. Usa el chat en LlamaNest."],
    "error": ["Unable to continue", "Impossibile continuare", "Impossible de continuer", "Fortfahren nicht möglich", "No se puede continuar"],
    "stopped": ["Stopped. Downloads can be resumed.", "Fermato. I download possono essere ripresi.", "Arrêté. Les téléchargements peuvent reprendre.", "Gestoppt. Downloads können fortgesetzt werden.", "Detenido. Las descargas pueden reanudarse."],
    "note": ["Keep Connect open. The chat opens on the LlamaNest website; the model runs on this computer. An already loaded chat can continue if Internet drops. Reloading offline needs the site to be saved in this browser.", "Lascia Connect aperto. La chat si apre sul sito LlamaNest; il modello lavora su questo computer. Una chat già caricata può continuare se Internet cade. La ricarica offline richiede il sito salvato in questo browser.", "Gardez Connect ouvert. Le chat s’ouvre sur le site LlamaNest ; le modèle tourne sur cet ordinateur. Un chat chargé peut continuer sans Internet. Recharger hors ligne nécessite le site enregistré dans ce navigateur.", "Connect geöffnet lassen. Der Chat öffnet sich auf der LlamaNest-Website; das Modell läuft auf diesem Computer. Ein geladener Chat kann bei Internetausfall fortfahren. Offline-Neuladen benötigt eine gespeicherte Website in diesem Browser.", "Mantén Connect abierto. El chat se abre en el sitio LlamaNest; el modelo funciona en este equipo. Un chat cargado puede continuar si se corta Internet. Recargar sin conexión requiere el sitio guardado en este navegador."],
    "destination": ["Choose where to save Qwen (external SSD supported)", "Scegli dove salvare Qwen (anche SSD esterno)", "Choisissez où enregistrer Qwen (SSD externe accepté)", "Speicherort für Qwen wählen (auch externe SSD)", "Elige dónde guardar Qwen (también SSD externo)"],
    "confirm": ["Download the verified Qwen model into this folder? About 23 GB of data. Existing downloads will resume.", "Scaricare il modello Qwen verificato in questa cartella? Circa 23 GB di dati. I download già iniziati verranno ripresi.", "Télécharger Qwen vérifié dans ce dossier ? Environ 23 Go. Les téléchargements existants reprendront.", "Geprüftes Qwen-Modell hier herunterladen? Etwa 23 GB. Vorhandene Downloads werden fortgesetzt.", "¿Descargar Qwen verificado en esta carpeta? Unos 23 GB. Se reanudarán las descargas existentes."],
    "cancel": ["Cancel", "Annulla", "Annuler", "Abbrechen", "Cancelar"],
    "python": ["Python 3.10+ is required for this prototype.", "Questo prototipo richiede Python 3.10+.", "Ce prototype nécessite Python 3.10+.", "Dieser Prototyp benötigt Python 3.10+.", "Este prototipo requiere Python 3.10+."],
]
let modelTranslations: [String: [String]] = ["modelChoice": ["Model", "Modello", "Modèle", "Modell", "Modelo"], "generalModel": ["Qwen3.6 35B · General · 23 GB", "Qwen3.6 35B · Generale · 23 GB", "Qwen3.6 35B · Général · 23 Go", "Qwen3.6 35B · Allgemein · 23 GB", "Qwen3.6 35B · General · 23 GB"], "codingModel": ["Qwen3-Coder 30B · Programming · 19 GB", "Qwen3-Coder 30B · Programmazione · 19 GB", "Qwen3-Coder 30B · Programmation · 19 Go", "Qwen3-Coder 30B · Programmierung · 19 GB", "Qwen3-Coder 30B · Programación · 19 GB"], "download": ["Download selected model…", "Scarica il modello scelto…", "Télécharger le modèle choisi…", "Gewähltes Modell herunterladen…", "Descargar el modelo elegido…"], "confirm": ["Download and verify the selected model in this folder? Existing downloads will resume.", "Scaricare e verificare il modello scelto in questa cartella? I download già iniziati verranno ripresi.", "Télécharger et vérifier le modèle choisi dans ce dossier ? Les téléchargements existants reprendront.", "Gewähltes Modell hier herunterladen und prüfen? Vorhandene Downloads werden fortgesetzt.", "¿Descargar y verificar el modelo elegido en esta carpeta? Se reanudarán las descargas existentes."]]

let engineTranslations: [String: [String]] = [
    "engines": [
        "Local engines",
        "Motori locali",
        "Moteurs locaux",
        "Lokale Engines",
        "Motores locales"
    ],
    "engineHelp": [
        "Other engines can slow LlamaNest down. Close only those you no longer need.",
        "Altri motori possono rallentare LlamaNest. Chiudi solo quelli che non ti servono.",
        "D’autres moteurs peuvent ralentir LlamaNest. Fermez ceux dont vous n’avez plus besoin.",
        "Andere Engines können LlamaNest verlangsamen. Schließen Sie nur nicht benötigte Engines.",
        "Otros motores pueden ralentizar LlamaNest. Cierra solo los que ya no necesites."
    ],
    "engineCurrent": [
        "Current session · protected",
        "Sessione corrente · protetto",
        "Session actuelle · protégé",
        "Aktuelle Sitzung · geschützt",
        "Sesión actual · protegido"
    ],
    "engineClose": [
        "Close engine",
        "Chiudi motore",
        "Fermer le moteur",
        "Engine schließen",
        "Cerrar motor"
    ],
    "engineConfirm": [
        "Close this engine? A response in another application may be interrupted.",
        "Chiudere questo motore? Una risposta in un’altra applicazione potrebbe interrompersi.",
        "Fermer ce moteur ? Une réponse dans une autre application peut être interrompue.",
        "Diese Engine schließen? Eine Antwort in einer anderen Anwendung kann unterbrochen werden.",
        "¿Cerrar este motor? Puede interrumpirse una respuesta en otra aplicación."
    ],
    "engineEmpty": [
        "No other recognized engines found.",
        "Nessun altro motore riconosciuto aperto.",
        "Aucun autre moteur reconnu trouvé.",
        "Keine weiteren erkannten Engines gefunden.",
        "No se encontraron otros motores reconocidos."
    ],
    "engineRefresh": [
        "Refresh",
        "Aggiorna",
        "Actualiser",
        "Aktualisieren",
        "Actualizar"
    ],
    "engineContinue": [
        "Continue startup",
        "Continua avvio",
        "Continuer le démarrage",
        "Start fortsetzen",
        "Continuar inicio"
    ],
    "engineDone": [
        "Done",
        "Fine",
        "Terminé",
        "Fertig",
        "Listo"
    ],
    "engineChecking": [
        "Checking local engines…",
        "Controllo dei motori locali…",
        "Vérification des moteurs locaux…",
        "Lokale Engines werden geprüft…",
        "Comprobando motores locales…"
    ],
    "engineError": [
        "Unable to check engines. Refresh or continue at your choice.",
        "Impossibile controllare i motori. Aggiorna oppure scegli se continuare.",
        "Impossible de vérifier les moteurs. Actualisez ou choisissez de continuer.",
        "Engines konnten nicht geprüft werden. Aktualisieren oder nach Wahl fortfahren.",
        "No se pudieron comprobar los motores. Actualiza o decide si continuar."
    ],
    "engineMemory": [
        "Resident RAM (estimate; excludes compressed and GPU memory). Only engines owned by your user are listed.",
        "RAM residente (stima; esclude memoria compressa e GPU). Sono elencati solo i motori del tuo utente.",
        "RAM résidente (estimation ; hors mémoire compressée et GPU). Seuls vos moteurs sont affichés.",
        "Residente RAM (Schätzung; ohne komprimierten und GPU-Speicher). Nur Engines Ihres Benutzers werden angezeigt.",
        "RAM residente (estimación; excluye memoria comprimida y GPU). Solo se muestran motores de tu usuario."
    ],
    "engineStopping": [
        "Stop requested; refreshing…",
        "Chiusura richiesta; aggiornamento…",
        "Arrêt demandé ; actualisation…",
        "Stopp angefordert; wird aktualisiert…",
        "Cierre solicitado; actualizando…"
    ],
    "enginePath": [
        "Path",
        "Percorso",
        "Chemin",
        "Pfad",
        "Ruta"
    ],
    "engineStopped": [
        "Engine closed.",
        "Motore chiuso.",
        "Moteur fermé.",
        "Engine geschlossen.",
        "Motor cerrado."
    ],
    "engineStillOpen": [
        "The engine is still open. Refresh to check again.",
        "Il motore è ancora aperto. Aggiorna per ricontrollare.",
        "Le moteur est encore ouvert. Actualisez pour vérifier.",
        "Die Engine läuft noch. Zum Prüfen aktualisieren.",
        "El motor sigue abierto. Actualiza para comprobarlo."
    ],
    "autoStart": ["Start automatically when Connect opens", "Avvia automaticamente all’apertura di Connect", "Démarrer automatiquement à l’ouverture de Connect", "Beim Öffnen von Connect automatisch starten", "Iniciar automáticamente al abrir Connect"],
    "invalidSession": ["The LlamaNest session address is invalid. Restart Connect.", "L’indirizzo della sessione LlamaNest non è valido. Riavvia Connect.", "L’adresse de session LlamaNest est invalide. Redémarrez Connect.", "Die LlamaNest-Sitzungsadresse ist ungültig. Starten Sie Connect neu.", "La dirección de sesión LlamaNest no es válida. Reinicia Connect."],
]
func tr(_ key: String) -> String {
    let language = Locale.preferredLanguages.first?.prefix(2) ?? "en"
    let index = ["en", "it", "fr", "de", "es"].firstIndex(of: String(language)) ?? 0
    return modelTranslations[key]?[index] ?? translations[key]?[index] ?? engineTranslations[key]?[index] ?? key
}

struct EngineRow: Decodable, Identifiable {
    let pid: Int
    let identity: String
    let name: String
    let command: String
    let memory_mb: Double
    let current: Bool
    var id: Int { pid }
}
struct EngineReply: Decodable { let engines: [EngineRow]?; let error: String? }

final class Connect: ObservableObject {
    @Published var autoStart = UserDefaults.standard.object(forKey: "autoStart") == nil ? true : UserDefaults.standard.bool(forKey: "autoStart") {
        didSet { UserDefaults.standard.set(autoStart, forKey: "autoStart") }
    }
    private var launchHandled = false
    func startOnLaunch() {
        guard !launchHandled else { return }
        launchHandled = true
        if autoStart && !folder.isEmpty { inspectEngines(start: true) }
    }

    @Published var engines: [EngineRow] = []
    @Published var enginesOpen = false
    @Published var enginesChecking = false
    @Published var enginesMessage = ""
    @Published var pendingStart = false
    func engineCommand(_ arguments: [String], completion: @escaping (EngineReply?, Bool) -> Void) {
        guard let executable = python() else { completion(nil, false); return }
        let owner = process?.isRunning == true ? process?.processIdentifier : nil
        enginesChecking = true
        DispatchQueue.global(qos: .userInitiated).async {
            let p = Process(), output = Pipe()
            p.executableURL = URL(fileURLWithPath: executable)
            p.arguments = [Bundle.main.resourcePath! + "/engine_control.py"] + arguments + (owner.map { ["--protect", String($0)] } ?? [])
            p.standardOutput = output; p.standardError = FileHandle.nullDevice
            var reply: EngineReply?; var ok = false
            do {
                try p.run()
                let data = output.fileHandleForReading.readDataToEndOfFile()
                p.waitUntilExit()
                reply = try? JSONDecoder().decode(EngineReply.self, from: data)
                ok = p.terminationStatus == 0
            } catch {}
            DispatchQueue.main.async { self.enginesChecking = false; completion(reply, ok) }
        }
    }
    func inspectEngines(start: Bool = false) {
        pendingStart = start; enginesMessage = ""
        engineCommand(["list"]) { reply, ok in
            self.engines = reply?.engines ?? []
            if !ok { self.enginesMessage = tr("engineError") }
            if start && ok && self.engines.isEmpty { self.run("start") }
            else { self.enginesOpen = true }
        }
    }
    func closeEngine(_ row: EngineRow) {
        guard !row.current else { return }
        let alert = NSAlert()
        alert.messageText = tr("engineConfirm")
        alert.informativeText = row.name + " · PID " + String(row.pid) + "\n" + row.command
        alert.addButton(withTitle: tr("engineClose")); alert.addButton(withTitle: tr("cancel"))
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        engineCommand(["stop", "--pid", String(row.pid), "--identity", row.identity]) { reply, ok in
            self.enginesMessage = ok ? tr("engineStopping") : (reply?.error ?? tr("engineError"))
            DispatchQueue.main.asyncAfter(deadline: .now() + 1) {
                self.engineCommand(["list"]) { reply, ok in
                    if ok {
                        self.engines = reply?.engines ?? []
                        self.enginesMessage = tr(self.engines.contains(where: { $0.pid == row.pid }) ? "engineStillOpen" : "engineStopped")
                    }
                    else { self.enginesMessage = tr("engineError") }
                }
            }
        }
    }

    @Published var modelKey = UserDefaults.standard.string(forKey: "selectedModel") == "qwen-coder" ? "qwen-coder" : "qwen36" {
        didSet {
            guard modelKey != oldValue else { return }
            UserDefaults.standard.set(folder, forKey: "modelFolder-" + oldValue)
            folder = UserDefaults.standard.string(forKey: "modelFolder-" + modelKey) ?? ""
            UserDefaults.standard.set(modelKey, forKey: "selectedModel")
            state = "idle"; detail = ""; webURL = nil
        }
    }
    @Published var folder: String = {
        let defaults = UserDefaults.standard
        let key = defaults.string(forKey: "selectedModel") == "qwen-coder" ? "qwen-coder" : "qwen36"
        return defaults.string(forKey: "modelFolder-" + key) ?? (key == "qwen36" ? defaults.string(forKey: "modelFolder") ?? "" : "")
    }()
    var modelFolderName: String { modelKey == "qwen-coder" ? "qwen3-coder-30b" : "qwen36-35b" }
    var modelLabel: String { tr(modelKey == "qwen-coder" ? "codingModel" : "generalModel") }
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
        let dest = download ? url.appendingPathComponent("LlamaNest-models/" + modelFolderName) : url
        if download {
            let alert = NSAlert()
            alert.messageText = tr("download")
            alert.informativeText = modelLabel + "\n\n" + tr("confirm") + "\n\n" + dest.path
            alert.addButton(withTitle: tr("download"))
            alert.addButton(withTitle: tr("cancel"))
            guard alert.runModal() == .alertFirstButtonReturn else { return }
        }
        folder = dest.path
        UserDefaults.standard.set(folder, forKey: "modelFolder-" + modelKey)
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
        p.arguments = [Bundle.main.resourcePath! + "/worker.py", action, folder, "--model", modelKey]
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
                        if self.state == "ready" {
                            if let url = localSessionURL(from: event) {
                                self.webURL = url; NSWorkspace.shared.open(url)
                            } else {
                                self.webURL = nil; self.state = "error"; self.detail = tr("invalidSession")
                            }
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
                Picker(tr("modelChoice"), selection: $connect.modelKey) {
                    Text(tr("generalModel")).tag("qwen36")
                    Text(tr("codingModel")).tag("qwen-coder")
                }.disabled(connect.busy)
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
                    Button(tr("start")) { connect.inspectEngines(start: true) }.keyboardShortcut(.defaultAction).disabled(connect.busy || connect.enginesChecking || connect.folder.isEmpty)
                    if connect.busy { Button(tr("stop")) { connect.stop() } }
                    Button(tr("open")) { if let url = connect.webURL { NSWorkspace.shared.open(url) } }.disabled(connect.webURL == nil)
                }
                Toggle(tr("autoStart"), isOn: $connect.autoStart)
                Button(tr("engines")) { connect.inspectEngines() }.disabled(connect.enginesChecking)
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
            }.padding(26).frame(width: 630).onAppear { delegate.connect = connect; NSApp.activate(ignoringOtherApps: true); connect.startOnLaunch() }
            .sheet(isPresented: $connect.enginesOpen) {
                VStack(alignment: .leading, spacing: 14) {
                    Text(tr("engines")).font(.title2.bold())
                    Text(tr("engineHelp"))
                    Text(tr("engineMemory")).font(.caption).foregroundColor(.secondary)
                    if connect.enginesChecking { ProgressView(tr("engineChecking")) }
                    if !connect.enginesMessage.isEmpty { Text(connect.enginesMessage).font(.caption).textSelection(.enabled) }
                    ScrollView {
                        VStack(alignment: .leading, spacing: 16) {
                            if connect.engines.isEmpty && !connect.enginesChecking && connect.enginesMessage.isEmpty { Text(tr("engineEmpty")) }
                            ForEach(connect.engines) { row in
                                VStack(alignment: .leading, spacing: 5) {
                                    Text("\(row.name) · PID \(row.pid) · \(Int(row.memory_mb)) MB").bold()
                                    Text(row.command).font(.caption).textSelection(.enabled)
                                    if row.current { Text(tr("engineCurrent")).foregroundColor(.secondary) }
                                    else { Button(tr("engineClose")) { connect.closeEngine(row) }.disabled(connect.enginesChecking) }
                                }
                                Divider()
                            }
                        }.frame(maxWidth: .infinity, alignment: .leading)
                    }.frame(minHeight: 150, maxHeight: 350)
                    HStack {
                        Button(tr("engineRefresh")) {
                            connect.engineCommand(["list"]) { reply, ok in
                                connect.engines = reply?.engines ?? []
                                connect.enginesMessage = ok ? "" : tr("engineError")
                            }
                        }.disabled(connect.enginesChecking)
                        Spacer()
                        Button(tr("cancel")) { connect.pendingStart = false; connect.enginesOpen = false }.disabled(connect.enginesChecking)
                        Button(tr(connect.pendingStart ? "engineContinue" : "engineDone")) {
                            let start = connect.pendingStart
                            connect.pendingStart = false; connect.enginesOpen = false
                            if start { connect.run("start") }
                        }.disabled(connect.enginesChecking)
                    }
                }.padding(24).frame(width: 650)
            }
        }.windowStyle(.hiddenTitleBar)

    }
}
