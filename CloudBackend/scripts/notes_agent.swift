// 選択した原本だけを読むMac用bridge。Pythonへは検証済みのsnapshotを渡す。
import AppKit
import Foundation

struct AgentFailure: Error {}
let application = NSApplication.shared
application.setActivationPolicy(.accessory)
let args = CommandLine.arguments
let executable = URL(fileURLWithPath: args[0])
let local = executable.deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
let configURL = args.count >= 3 ? URL(fileURLWithPath: args[2]) : local.appendingPathComponent("notes-config.json")
let bookmarkURL = configURL.deletingLastPathComponent().appendingPathComponent("notes-folder.bookmark")
let mode = args.count >= 2 ? args[1] : "--select-folder"
func report(_ message: String) {
    FileHandle.standardOutput.write(Data((message + "\n").utf8))
}
func writePrivate(_ data: Data, to url: URL) throws {
    try data.write(to: url, options: [.atomic])
    try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: url.path)
}

do {
    guard let config = try JSONSerialization.jsonObject(with: Data(contentsOf: configURL)) as? [String: String],
          let expectedFolder = config["folder"] else { throw AgentFailure() }
    if mode == "--select-folder" {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true; panel.canChooseFiles = false; panel.allowsMultipleSelection = false
        panel.directoryURL = URL(fileURLWithPath: expectedFolder)
        panel.message = "SecondBrainが定期同期する「開発メモ」フォルダを選択してください。原本には書き込みません。"
        panel.prompt = "このフォルダを同期"
        application.activate(ignoringOtherApps: true)
        guard panel.runModal() == .OK, let folder = panel.url,
              folder.standardizedFileURL.path == URL(fileURLWithPath: expectedFolder).standardizedFileURL.path else { throw AgentFailure() }
        let data = try folder.bookmarkData(options: [.withSecurityScope, .securityScopeAllowOnlyReadAccess], includingResourceValuesForKeys: nil, relativeTo: nil)
        try writePrivate(data, to: bookmarkURL)
        report("資料フォルダの読み取り許可を保存しました。")
    } else if mode == "--run" {
        DispatchQueue.global().asyncAfter(deadline: .now() + 120) {
            report("資料フォルダが応答しないため、今回の同期を終了しました。")
            exit(1)
        }
        var stale = false
        let folder = try URL(resolvingBookmarkData: Data(contentsOf: bookmarkURL), options: [.withSecurityScope, .withoutUI], relativeTo: nil, bookmarkDataIsStale: &stale)
        guard folder.standardizedFileURL.path == URL(fileURLWithPath: expectedFolder).standardizedFileURL.path,
              folder.startAccessingSecurityScopedResource() else { throw AgentFailure() }
        defer { folder.stopAccessingSecurityScopedResource() }
        if stale {
            try writePrivate(folder.bookmarkData(options: [.withSecurityScope, .securityScopeAllowOnlyReadAccess], includingResourceValuesForKeys: nil, relativeTo: nil), to: bookmarkURL)
        }
        let keys: Set<URLResourceKey> = [.isSymbolicLinkKey, .isRegularFileKey, .isDirectoryKey, .fileSizeKey, .contentModificationDateKey, .ubiquitousItemDownloadingStatusKey]
        var readFailure = false
        guard let enumerator = FileManager.default.enumerator(at: folder, includingPropertiesForKeys: Array(keys), options: [], errorHandler: { _, _ in readFailure = true; return false }) else { throw AgentFailure() }
        var files: [String: String] = [:]
        for case let url as URL in enumerator {
            let values = try url.resourceValues(forKeys: keys)
            let relative = String(url.path.dropFirst(folder.path.count + 1))
            if url.lastPathComponent.hasSuffix(".icloud") { throw AgentFailure() }
            if values.isSymbolicLink == true || url.lastPathComponent.hasPrefix(".") { enumerator.skipDescendants(); continue }
            guard values.isRegularFile == true, ["md", "markdown", "txt"].contains(url.pathExtension.lowercased()) else { continue }
            guard let size = values.fileSize, size > 0, size <= 150_000,
                  values.ubiquitousItemDownloadingStatus == nil || values.ubiquitousItemDownloadingStatus == .current else { throw AgentFailure() }
            let data = try Data(contentsOf: url)
            let after = try url.resourceValues(forKeys: keys)
            guard after.fileSize == values.fileSize, after.contentModificationDate == values.contentModificationDate,
                  let text = String(data: data, encoding: .utf8) else { throw AgentFailure() }
            files[relative] = text
            guard files.count <= 200 else { throw AgentFailure() }
        }
        guard !readFailure, !files.isEmpty, let inventory = config["inventoryPath"], let python = config["python"], let runner = config["runner"] else { throw AgentFailure() }
        let snapshot = try JSONSerialization.data(withJSONObject: ["root": expectedFolder, "files": files])
        try writePrivate(snapshot, to: URL(fileURLWithPath: inventory))
        let process = Process()
        process.executableURL = URL(fileURLWithPath: python)
        process.arguments = [runner, "--config", configURL.path, "--apply"]
        process.standardOutput = FileHandle.standardOutput; process.standardError = FileHandle.standardError
        try process.run(); process.waitUntilExit()
        exit(process.terminationStatus)
    } else { throw AgentFailure() }
} catch {
    report("資料フォルダを読み取れませんでした。専用ヘルパーでフォルダを選び直してください。原本・AWS資料は保持しています。")
    exit(1)
}
