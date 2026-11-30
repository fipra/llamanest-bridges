import Foundation

@main struct SessionTests {
    static func main() {
        let key = String(repeating: "b", count: 64)
        for port in [48180, 52345] {
            let event: [String: Any] = ["state":"ready", "port":port,
                "url":"https://llamanest.vercel.app/colibri-web/#colibri-key=\(key)&colibri-port=\(port)"]
            let data = try! JSONSerialization.data(withJSONObject: event)
            let decoded = try! JSONSerialization.jsonObject(with: data) as! [String: Any]
            guard let url = localSessionURL(from: decoded) else { fatalError("Valid worker event rejected") }
            precondition(url.absoluteString == event["url"] as! String)
        }
        let invalid = [
            "https://llamanest.vercel.app/colibri-web/#colibri-key=\(key)&colibri-port=52345",
            "https://llamanest.vercel.app.evil.example/colibri-web/#colibri-key=\(key)&colibri-port=48180",
            "https://evil.example/colibri-web/#colibri-key=\(key)&colibri-port=48180",
            "https://user@llamanest.vercel.app/colibri-web/#colibri-key=\(key)&colibri-port=48180",
            "https://llamanest.vercel.app:444/colibri-web/#colibri-key=\(key)&colibri-port=48180",
            "http://127.0.0.1:48180/colibri-web/#colibri-key=\(key)&colibri-port=48180",
            "https://llamanest.vercel.app/colibri-web/?redirect=evil#colibri-key=\(key)&colibri-port=48180",
            "https://llamanest.vercel.app/colibri-web/#colibri-key=short&colibri-port=48180"
        ]
        for raw in invalid { precondition(localSessionURL(from:["state":"ready","port":48180,"url":raw]) == nil) }
        print("Native local-session URL regression checks passed")
    }
}
