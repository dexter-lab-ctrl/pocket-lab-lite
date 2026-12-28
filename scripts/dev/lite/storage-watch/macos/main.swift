import Foundation
import UserNotifications
import Darwin
import SystemConfiguration

let title = "Pocket Lab Lite Storage Watch"
let bodies = [
    "critical": "Storage needs attention. Review Storage Watch alerts.",
    "warning": "New storage warning. Review Storage Watch alerts.",
    "recovery": "Storage recovery recorded. Review Storage Watch history.",
    "test": "Local notification test. No storage action."
]

func finish(_ status: String) -> Never {
    FileHandle.standardOutput.write(Data("{\"version\":1,\"status\":\"\(status)\"}".utf8))
    exit(0)
}

func readMessage() -> (String, String) {
    var data = Data()
    do {
        while data.count <= 512 {
            guard let block = try FileHandle.standardInput.read(upToCount: 513 - data.count),
                  !block.isEmpty else { break }
            data.append(block)
        }
        guard data.count <= 512,
              let input = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let id = input["id"] as? String, id.utf8.count == 64,
              id.allSatisfy({ $0.isASCII && $0.isHexDigit && !$0.isUppercase }),
              let level = input["severity"] as? String, let body = bodies[level]
        else { finish("failed") }
        let expected: [String: Any] = ["id": id, "body": body, "severity": level, "title": title, "version": 1]
        let canonical = try JSONSerialization.data(withJSONObject: expected, options: [.sortedKeys])
        guard data == canonical else { finish("failed") }
        return (id, body)
    } catch { finish("failed") }
}

guard CommandLine.arguments.count == 2 else { finish("unavailable") }
let action = CommandLine.arguments[1]
if action == "validate" { _ = readMessage(); finish("valid") }
var uid: uid_t = 0
var gid: gid_t = 0
guard ["authorize", "status", "send"].contains(action),
      Bundle.main.bundleIdentifier == "org.pocketlablite.StorageWatch",
      geteuid() != 0, SCDynamicStoreCopyConsoleUser(nil, &uid, &gid) != nil,
      uid == geteuid() else { finish("unavailable") }
let message = action == "send" ? readMessage() : nil
let center = UNUserNotificationCenter.current()
if action == "authorize" {
    center.requestAuthorization(options: [.alert]) { granted, error in
        finish(error == nil && granted ? "ready" : "denied")
    }
} else {
    center.getNotificationSettings { settings in
        if settings.authorizationStatus == .notDetermined { finish("unavailable") }
        guard settings.authorizationStatus == .authorized, settings.alertSetting == .enabled
        else { finish("denied") }
        guard let (id, body) = message else { finish("ready") }
        let content = UNMutableNotificationContent()
        content.title = title
        content.body = body
        let request = UNNotificationRequest(identifier: id, content: content, trigger: nil)
        center.add(request) { error in finish(error == nil ? "accepted_by_adapter" : "failed") }
    }
}
dispatchMain()
