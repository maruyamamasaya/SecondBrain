import Combine
import Foundation

@MainActor
final class ExternalBackupManager: ObservableObject {
    private static let bookmarkKey = "externalBackupFolderBookmark.v1"
    private static let lastBackupKey = "externalBackupLastCreatedAt.v1"

    @Published private(set) var destinationName: String?
    @Published private(set) var destinationAvailable = false
    @Published private(set) var lastBackupAt: Date?
    @Published var restoreCandidate: RestoreCandidate?
    @Published var message: String?
    @Published private(set) var isBusy = false
    @Published private(set) var operationDescription: String?

    struct RestoreCandidate: Identifiable, Sendable {
        let id = UUID()
        let generationURL: URL
        let accessURL: URL
        let manifest: BackupManifest
    }

    private let service: ExternalBackupService
    private let applicationSupportDirectory: URL
    private let defaults: UserDefaults
    private var bookmarkData: Data?
    private var destinationReadID = UUID()

    init(repository: SQLiteThoughtRepository, fileManager: FileManager = .default, defaults: UserDefaults = .standard, supportDirectory: URL? = nil) {
        self.defaults = defaults
        let info = Bundle.main.infoDictionary ?? [:]
        service = ExternalBackupService(
            repository: repository,
            fileManager: fileManager,
            appVersion: info["CFBundleShortVersionString"] as? String ?? "unknown",
            buildVersion: info["CFBundleVersion"] as? String ?? "unknown"
        )
        applicationSupportDirectory = supportDirectory ?? fileManager.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
            ?? fileManager.temporaryDirectory
        bookmarkData = defaults.data(forKey: Self.bookmarkKey)
        lastBackupAt = defaults.object(forKey: Self.lastBackupKey) as? Date
        refreshDestinationStatus()
    }

    func selectDestination(_ url: URL) {
        guard !isBusy else { return }
        destinationReadID = UUID()
        do {
            let data = try url.bookmarkData(options: [.minimalBookmark], includingResourceValuesForKeys: nil, relativeTo: nil)
            defaults.set(data, forKey: Self.bookmarkKey)
            bookmarkData = data
            destinationName = url.lastPathComponent
            destinationAvailable = true
        } catch {
            message = "保存先を記憶できませんでした。"
        }
    }

    func createBackup() {
        let bookmark = bookmarkData
        let service = service
        perform("外部バックアップを作成中…", operation: {
            guard let bookmark else { throw ExternalBackupError.inaccessibleDestination }
            var stale = false
            let url = try URL(resolvingBookmarkData: bookmark, options: [.withoutUI], relativeTo: nil, bookmarkDataIsStale: &stale)
            guard url.startAccessingSecurityScopedResource() else { throw ExternalBackupError.inaccessibleDestination }
            defer { url.stopAccessingSecurityScopedResource() }
            let refreshed = stale ? try? url.bookmarkData(options: [.minimalBookmark], includingResourceValuesForKeys: nil, relativeTo: nil) : nil
            return (try service.createBackup(in: url), refreshed)
        }, onSuccess: { [self] result in
            lastBackupAt = result.0.createdAt
            defaults.set(result.0.createdAt, forKey: Self.lastBackupKey)
            if let data = result.1 { bookmarkData = data; defaults.set(data, forKey: Self.bookmarkKey) }
            message = "外部バックアップを作成しました。"
        })
    }

    func prepareRestoreSelection(_ selectedURL: URL) {
        guard !isBusy else { return }
        restoreCandidate = nil
        let generation = restoreGeneration(in: selectedURL)
        perform("復元するバックアップを検証中…", operation: {
            let accessing = selectedURL.startAccessingSecurityScopedResource()
            defer { if accessing { selectedURL.stopAccessingSecurityScopedResource() } }
            let manifest = try ExternalBackupService.validateBackup(at: generation, maximumSchemaVersion: SQLiteThoughtRepository.schemaVersion)
            return RestoreCandidate(generationURL: generation, accessURL: selectedURL, manifest: manifest)
        }, onSuccess: { [self] candidate in restoreCandidate = candidate })
    }

    func confirmRestore() {
        guard let candidate = restoreCandidate else { return }
        let supportDirectory = applicationSupportDirectory
        perform("次回起動時の復元を準備中…", operation: {
            let accessing = candidate.accessURL.startAccessingSecurityScopedResource()
            defer { if accessing { candidate.accessURL.stopAccessingSecurityScopedResource() } }
            return try RestoreCoordinator.stageRestore(
                from: candidate.generationURL,
                applicationSupportDirectory: supportDirectory,
                expectedManifest: candidate.manifest
            )
        }, onSuccess: { [self] _ in
            restoreCandidate = nil
            message = "復元を準備しました。アプリを終了し、もう一度起動すると適用されます。"
        })
    }

    func cancelRestore() { if !isBusy { restoreCandidate = nil } }

    private func perform<Value: Sendable>(_ description: String,
                                          operation: @escaping @Sendable () throws -> Value,
                                          onSuccess: @escaping @MainActor (Value) -> Void) {
        guard !isBusy else { return }
        isBusy = true
        operationDescription = description
        message = nil
        // 先行する保存先確認で、今回の保存後に古いbookmarkを反映しない。
        destinationReadID = UUID()
        Task {
            defer { isBusy = false; operationDescription = nil }
            do {
                let value = try await Task.detached(priority: .userInitiated, operation: operation).value
                onSuccess(value)
            } catch { message = error.localizedDescription }
        }
    }

    func refreshDestinationStatus() {
        guard !isBusy else { return }
        let requestID = UUID(); destinationReadID = requestID
        let bookmark = bookmarkData
        Task {
            let result = await Task.detached(priority: .utility) { () -> (String?, Bool, Data?) in
                guard let bookmark else { return (nil, false, nil) }
                do {
                    var stale = false
                    let url = try URL(resolvingBookmarkData: bookmark, options: [.withoutUI], relativeTo: nil, bookmarkDataIsStale: &stale)
                    let accessing = url.startAccessingSecurityScopedResource()
                    defer { if accessing { url.stopAccessingSecurityScopedResource() } }
                    let refreshed = stale ? try? url.bookmarkData(options: [.minimalBookmark], includingResourceValuesForKeys: nil, relativeTo: nil) : nil
                    return (url.lastPathComponent, accessing && FileManager.default.isWritableFile(atPath: url.path), refreshed)
                } catch { return (nil, false, nil) }
            }.value
            guard destinationReadID == requestID else { return }
            destinationName = result.0
            destinationAvailable = result.1
            if let data = result.2 { bookmarkData = data; defaults.set(data, forKey: Self.bookmarkKey) }
        }
    }

    private func restoreGeneration(in selected: URL) -> URL {
        if selected.lastPathComponent == "latest" || selected.lastPathComponent == "previous" { return selected }
        if selected.lastPathComponent == "AiText Backup" { return selected.appendingPathComponent("latest", isDirectory: true) }
        return selected.appendingPathComponent("AiText Backup/latest", isDirectory: true)
    }
}

#if DEBUG
import CryptoKit

/// 本人が指定したバックアップを、開発端末で検証・編集して戻す保守用転送。
/// 通常起動では実行せず、保存済みの選択フォルダのAiText Backupだけを扱う。
enum SelectedBackupErasureTransfer {
    private static let jobName = ".secondbrain-backup-erasure-20261123"
    static func runIfRequested() {
        let args = ProcessInfo.processInfo.arguments
        let exporting = args.contains("--export-selected-backup-erasure")
        let applying = args.contains("--apply-selected-backup-erasure")
        guard exporting || applying else { return }
        let fm = FileManager.default
        guard let documents = fm.urls(for: .documentDirectory, in: .userDomainMask).first else { return }
        let status = documents.appendingPathComponent("SecondBrainBackupErasureStatus.json")
        do {
            guard let data = UserDefaults.standard.data(forKey: "externalBackupFolderBookmark.v1") else {
                throw ExternalBackupError.inaccessibleDestination
            }
            var stale = false
            let selected = try URL(resolvingBookmarkData: data, options: [.withoutUI], relativeTo: nil, bookmarkDataIsStale: &stale)
            guard selected.startAccessingSecurityScopedResource() else { throw ExternalBackupError.inaccessibleDestination }
            defer { selected.stopAccessingSecurityScopedResource() }
            let root = selected.appendingPathComponent("AiText Backup", isDirectory: true)
            let job = documents.appendingPathComponent(jobName, isDirectory: true)
            let backup = job.appendingPathComponent("backup", isDirectory: true)
            let hashesURL = job.appendingPathComponent("source-hashes.json")
            func hash(_ url: URL) throws -> String { SHA256.hash(data: try Data(contentsOf: url)).map { String(format: "%02x", $0) }.joined() }
            func files(_ base: URL) throws -> [URL] {
                guard let iterator = fm.enumerator(at: base, includingPropertiesForKeys: [.isRegularFileKey, .isSymbolicLinkKey]) else { throw ExternalBackupError.missingDatabase }
                var output: [URL] = []
                for case let file as URL in iterator {
                    let info = try file.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey])
                    guard info.isSymbolicLink != true else { throw ExternalBackupError.symbolicLink }
                    if info.isRegularFile == true && (file.lastPathComponent.hasPrefix("thought-timeline.sqlite3") || file.lastPathComponent == "manifest.json") { output.append(file) }
                }
                return output
            }
            if exporting {
                guard !fm.fileExists(atPath: job.path) else { throw ExternalBackupError.fileOperation("保守作業フォルダが既にあります") }
                try fm.createDirectory(at: job, withIntermediateDirectories: true)
                try fm.copyItem(at: root, to: backup)
                var hashes: [String: String] = [:]
                for file in try files(root) {
                    let relative = String(file.path.dropFirst(root.path.count + 1))
                    hashes[relative] = try hash(file)
                }
                try JSONEncoder().encode(hashes).write(to: hashesURL, options: .atomic)
                try JSONSerialization.data(withJSONObject: ["state": "exported", "files": hashes.count]).write(to: status, options: .atomic)
            } else {
                let hashes = try JSONDecoder().decode([String: String].self, from: Data(contentsOf: hashesURL))
                for file in try files(backup) where file.lastPathComponent == "manifest.json" {
                    _ = try ExternalBackupService.validateBackup(at: file.deletingLastPathComponent(), maximumSchemaVersion: SQLiteThoughtRepository.schemaVersion)
                }
                // DBを先に、対応するmanifestを後に置換する。再実行時は適用済みhashも受理する。
                let paths = hashes.keys.sorted { a, b in
                    let am = a.hasSuffix("manifest.json"), bm = b.hasSuffix("manifest.json")
                    return am == bm ? a < b : !am
                }
                for relative in paths {
                    guard !relative.hasPrefix("/"), !relative.split(separator: "/").contains("..") else { throw ExternalBackupError.unsafePath }
                    let source = backup.appendingPathComponent(relative)
                    let destination = root.appendingPathComponent(relative)
                    guard try destination.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else { throw ExternalBackupError.symbolicLink }
                    let old = try hash(destination), new = try hash(source)
                    guard old == hashes[relative] || old == new else { throw ExternalBackupError.fileOperation("保存先が並行更新されています") }
                    if old != new { try Data(contentsOf: source).write(to: destination, options: .atomic) }
                    guard try hash(destination) == new else { throw ExternalBackupError.checksumMismatch }
                }
                for file in try files(root) where file.lastPathComponent == "manifest.json" {
                    _ = try ExternalBackupService.validateBackup(at: file.deletingLastPathComponent(), maximumSchemaVersion: SQLiteThoughtRepository.schemaVersion)
                }
                try JSONSerialization.data(withJSONObject: ["state": "applied", "files": hashes.count]).write(to: status, options: .atomic)
                try fm.removeItem(at: job)
            }
        } catch {
            try? JSONSerialization.data(withJSONObject: ["state": "failed", "message": error.localizedDescription]).write(to: status, options: .atomic)
        }
    }
}
#endif

#if DEBUG
extension SelectedBackupErasureTransfer {
    private struct LocalFile: Decodable {
        let relativePath: String
        let sha256: String
        let originalHashes: [String: String]
    }
    /// CoreのDBを開く前に、検証済みファイルだけを反映する。途中停止時も未完了作業を先に再開する。
    static func runLocalIfRequested() -> Bool {
        let fm = FileManager.default
        guard let documents = fm.urls(for: .documentDirectory, in: .userDomainMask).first,
              let support = fm.urls(for: .applicationSupportDirectory, in: .userDomainMask).first else { return false }
        let job = documents.appendingPathComponent(".secondbrain-local-erasure-20261123", isDirectory: true)
        let requested = ProcessInfo.processInfo.arguments.contains("--apply-local-persona-erasure")
        guard requested || fm.fileExists(atPath: job.path) else { return false }
        let status = documents.appendingPathComponent("SecondBrainLocalErasureStatus.json")
        do {
            let entries = try JSONDecoder().decode([LocalFile].self, from: Data(contentsOf: job.appendingPathComponent("files.json")))
            guard !entries.isEmpty else { throw ExternalBackupError.missingDatabase }
            func hash(_ url: URL) throws -> String { SHA256.hash(data: try Data(contentsOf: url)).map { String(format: "%02x", $0) }.joined() }
            for entry in entries {
                let parts = entry.relativePath.split(separator: "/")
                guard !entry.relativePath.hasPrefix("/"), !parts.contains(".."),
                      (parts.first == "ThoughtTimeline" || parts.first == "UserProfiles"),
                      parts.contains("ThoughtTimeline"), parts.last?.hasPrefix("thought-timeline.sqlite3") == true,
                      parts.last?.hasSuffix("-wal") != true, parts.last?.hasSuffix("-shm") != true else { throw ExternalBackupError.unsafePath }
                let destination = support.appendingPathComponent(entry.relativePath)
                let source = job.appendingPathComponent("files").appendingPathComponent(entry.relativePath)
                guard try source.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true,
                      try destination.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true,
                      try hash(source) == entry.sha256 else { throw ExternalBackupError.checksumMismatch }
                let current = try hash(destination)
                guard current == entry.originalHashes[""] || current == entry.sha256 else { throw ExternalBackupError.fileOperation("元DBが並行更新されています") }
                for suffix in ["-wal", "-shm"] {
                    let sidecar = URL(fileURLWithPath: destination.path + suffix)
                    if fm.fileExists(atPath: sidecar.path) {
                        guard try hash(sidecar) == entry.originalHashes[suffix] else { throw ExternalBackupError.fileOperation("WALが並行更新されています") }
                    } else if current != entry.sha256 && entry.originalHashes[suffix] != nil {
                        throw ExternalBackupError.fileOperation("元WALが変更されています")
                    }
                }
            }
            for entry in entries {
                let destination = support.appendingPathComponent(entry.relativePath)
                let source = job.appendingPathComponent("files").appendingPathComponent(entry.relativePath)
                if try hash(destination) != entry.sha256 { try Data(contentsOf: source).write(to: destination, options: .atomic) }
                for suffix in ["-wal", "-shm"] {
                    let sidecar = URL(fileURLWithPath: destination.path + suffix)
                    if fm.fileExists(atPath: sidecar.path) { try fm.removeItem(at: sidecar) }
                }
                guard try hash(destination) == entry.sha256 else { throw ExternalBackupError.checksumMismatch }
            }
            try JSONSerialization.data(withJSONObject: ["state": "applied", "files": entries.count]).write(to: status, options: .atomic)
            try fm.removeItem(at: job)
        } catch {
            try? JSONSerialization.data(withJSONObject: ["state": "failed", "message": error.localizedDescription]).write(to: status, options: .atomic)
        }
        return true
    }
}
#endif
