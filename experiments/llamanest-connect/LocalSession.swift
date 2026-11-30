import Foundation

// URL.path drops a directory's trailing slash on macOS. Validate URLComponents
// instead, and keep all trusted-site checks shared with the native regression test.
func localSessionURL(from event: [String: Any]) -> URL? {
    guard event["state"] as? String == "ready",
          let port = event["port"] as? Int, (1...65535).contains(port),
          let raw = event["url"] as? String,
          let components = URLComponents(string: raw),
          components.scheme == "https", components.host == "llamanest.vercel.app",
          components.port == nil, components.user == nil, components.password == nil,
          components.query == nil, components.percentEncodedPath == "/colibri-web/",
          let fragment = components.percentEncodedFragment,
          fragment.range(of: "^colibri-key=[a-f0-9]{64}&colibri-port=\(port)$", options: .regularExpression) != nil
    else { return nil }
    return components.url
}
