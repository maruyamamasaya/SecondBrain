import Foundation
import Testing
@testable import ThoughtCore
#if canImport(SQLite3)
import SQLite3
#else
import CSQLite
#endif

struct ThoughtDatabaseStartupTests {
    @Test @MainActor func backgroundStartupAppliesRestoreBeforeReadingTimeline() async throws {
        let fixture = try StartupFixture(); defer { fixture.remove() }
        let result = try await Task.detached {
            try Self.openOnCurrentExecutor(fixture)
        }.value
        #expect(!result.1)
        #expect(try ThoughtTimeline(repository: result.0).thoughts.map(\.body) == ["復元する投稿"])
        #expect(try result.0.fetchAllApps().isEmpty == false)
        #expect(!FileManager.default.fileExists(atPath: fixture.marker.path))
    }

    nonisolated private static func openOnCurrentExecutor(_ fixture: StartupFixture) throws -> (SQLiteThoughtRepository, Bool) {
        let repository = try ThoughtDatabaseStartup.open(databaseURL: fixture.database, applicationSupportDirectory: fixture.target)
        return (repository, Thread.isMainThread)
    }

    @Test func freshStoreAndReopenKeepCommittedThoughts() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("ThoughtTimeline/db.sqlite3")
        do {
            let repository = try ThoughtDatabaseStartup.open(databaseURL: url, applicationSupportDirectory: root)
            #expect(try repository.fetchTimeline().isEmpty)
            #expect(try repository.fetchDefaultHumanPersona().id == Persona.defaultHumanID)
            try repository.create(Thought(body: "初回起動後の保存"))
        }
        let reopened = try ThoughtDatabaseStartup.open(databaseURL: url, applicationSupportDirectory: root)
        #expect(try reopened.fetchTimeline().map(\.body) == ["初回起動後の保存"])
    }

    @Test func legacyJSONIsMigratedBeforeFirstPage() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let directory = root.appendingPathComponent("ThoughtTimeline")
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        let encoder = JSONEncoder(); encoder.dateEncodingStrategy = .iso8601
        try encoder.encode([Thought(body: "旧JSONの投稿")]).write(to: directory.appendingPathComponent("thoughts.json"))
        let repository = try ThoughtDatabaseStartup.open(databaseURL: directory.appendingPathComponent("db.sqlite3"), applicationSupportDirectory: root)
        #expect(try ThoughtTimeline(repository: repository).thoughts.map(\.body) == ["旧JSONの投稿"])
    }

    @Test func corruptCanonicalStopsWithoutReplacingCanonicalOrExistingBackup() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        let url = root.appendingPathComponent("db.sqlite3")
        let original = Data("corrupt original to preserve".utf8)
        let backup = Data("recovery snapshot to preserve".utf8)
        try original.write(to: url)
        try backup.write(to: url.appendingPathExtension("backup.1"))
        #expect(throws: (any Error).self) { try ThoughtDatabaseStartup.open(databaseURL: url, applicationSupportDirectory: root) }
        #expect(try Data(contentsOf: url) == original)
        #expect(try Data(contentsOf: url.appendingPathExtension("backup.1")) == backup)
    }

    @Test func failureMovingJournalPreservesAllOriginalFiles() throws {
        let fixture = try StartupFixture(); defer { fixture.remove() }
        let wal = URL(fileURLWithPath: fixture.database.path + "-wal")
        let shm = URL(fileURLWithPath: fixture.database.path + "-shm")
        let walBytes = Data("original WAL".utf8), shmBytes = Data("original SHM".utf8)
        let databaseBytes = try Data(contentsOf: fixture.database)
        try walBytes.write(to: wal); try shmBytes.write(to: shm)
        let manager = StartupFailingFileManager(mode: .movingJournal, canonical: fixture.database)
        #expect(throws: (any Error).self) {
            try ThoughtDatabaseStartup.open(databaseURL: fixture.database, applicationSupportDirectory: fixture.target, fileManager: manager)
        }
        #expect(try Data(contentsOf: fixture.database) == databaseBytes)
        #expect(try Data(contentsOf: wal) == walBytes)
        #expect(try Data(contentsOf: shm) == shmBytes)
        #expect(FileManager.default.fileExists(atPath: fixture.incoming.path))
    }

    @Test func corruptPendingCandidateStopsWithoutChangingCanonicalOrBackups() throws {
        let fixture = try StartupFixture(); defer { fixture.remove() }
        let original = try Data(contentsOf: fixture.database)
        let backup = fixture.database.appendingPathExtension("backup.1")
        let originalBackup = try Data(contentsOf: backup)
        try Data("not a SQLite database".utf8).write(to: fixture.incoming)
        #expect(throws: (any Error).self) {
            try ThoughtDatabaseStartup.open(databaseURL: fixture.database, applicationSupportDirectory: fixture.target)
        }
        #expect(try Data(contentsOf: fixture.database) == original)
        #expect(try Data(contentsOf: backup) == originalBackup)
        #expect(FileManager.default.fileExists(atPath: fixture.marker.path))
    }

    @Test(arguments: [false, true])
    func interruptedRestoreFilesAreNeverDeletedOrReplacedByAnEmptyStore(hasCanonical: Bool) throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        let database = root.appendingPathComponent("db.sqlite3")
        let rollback = root.appendingPathComponent(".restore-rollback-0")
        let recovery = Data("original recovery bytes".utf8)
        try recovery.write(to: rollback)
        if hasCanonical { try Data("current bytes".utf8).write(to: database) }
        #expect(throws: (any Error).self) {
            try ThoughtDatabaseStartup.open(databaseURL: database, applicationSupportDirectory: root)
        }
        #expect(try Data(contentsOf: rollback) == recovery)
        #expect(FileManager.default.fileExists(atPath: database.path) == hasCanonical)
        if hasCanonical { #expect(try Data(contentsOf: database) == Data("current bytes".utf8)) }
    }

    @Test func unreadableRecoveryMetadataMustNotBeTreatedAsMissing() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        let database = root.appendingPathComponent("db.sqlite3")
        let manager = StartupFailingFileManager(mode: .readingRecoveryMetadata, canonical: database)
        #expect(throws: (any Error).self) {
            try ThoughtDatabaseStartup.open(databaseURL: database, applicationSupportDirectory: root, fileManager: manager)
        }
        #expect(!FileManager.default.fileExists(atPath: database.path))
    }

    @Test func failureMovingOriginalDoesNotDeleteOriginal() throws {
        let fixture = try StartupFixture(); defer { fixture.remove() }
        let original = try Data(contentsOf: fixture.database)
        let manager = StartupFailingFileManager(mode: .movingOriginal, canonical: fixture.database)
        #expect(throws: (any Error).self) {
            try ThoughtDatabaseStartup.open(databaseURL: fixture.database, applicationSupportDirectory: fixture.target, fileManager: manager)
        }
        #expect(try Data(contentsOf: fixture.database) == original)
        #expect(FileManager.default.fileExists(atPath: fixture.incoming.path))
        #expect(try fixture.bodies() == ["元の投稿"])
    }

    @Test func failureCommittingRestorePreservesOriginalAndCandidateForRetry() throws {
        let fixture = try StartupFixture(); defer { fixture.remove() }
        let manager = StartupFailingFileManager(mode: .removingMarker, canonical: fixture.database)
        #expect(throws: (any Error).self) {
            try ThoughtDatabaseStartup.open(databaseURL: fixture.database, applicationSupportDirectory: fixture.target, fileManager: manager)
        }
        #expect(try fixture.bodies() == ["元の投稿"])
        #expect(FileManager.default.fileExists(atPath: fixture.incoming.path))
        _ = try ExternalBackupService.validateBackup(at: fixture.incoming.deletingLastPathComponent(), maximumSchemaVersion: SQLiteThoughtRepository.schemaVersion)
        let recovered = try ThoughtDatabaseStartup.open(databaseURL: fixture.database, applicationSupportDirectory: fixture.target)
        #expect(try recovered.fetchTimeline().map(\.body) == ["復元する投稿"])
    }

    @Test func cleanupFailureAfterCommitDoesNotDeleteInstalledDatabase() throws {
        let fixture = try StartupFixture(); defer { fixture.remove() }
        let manager = StartupFailingFileManager(mode: .cleanup, canonical: fixture.database)
        let repository = try ThoughtDatabaseStartup.open(databaseURL: fixture.database, applicationSupportDirectory: fixture.target, fileManager: manager)
        #expect(try repository.fetchTimeline().map(\.body) == ["復元する投稿"])
        #expect(!FileManager.default.fileExists(atPath: fixture.marker.path))
        #expect(FileManager.default.fileExists(atPath: fixture.database.deletingLastPathComponent().appendingPathComponent(".restore-rollback-0").path))
        // A later launch preserves the residual recovery copy and requires inspection.
        #expect(throws: (any Error).self) {
            try ThoughtDatabaseStartup.open(databaseURL: fixture.database, applicationSupportDirectory: fixture.target)
        }
        #expect(try repository.fetchTimeline().map(\.body) == ["復元する投稿"])
    }
}

private struct StartupFixture: Sendable {
    let root: URL
    var target: URL { root.appendingPathComponent("target") }
    var database: URL { target.appendingPathComponent("ThoughtTimeline/db.sqlite3") }
    var marker: URL { target.appendingPathComponent("RestorePending/restore-pending.json") }
    var incoming: URL { target.appendingPathComponent("RestorePending/candidate/thought-timeline.sqlite3") }

    init() throws {
        root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let source = try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("source/db.sqlite3"))
        try source.create(Thought(body: "復元する投稿"))
        let files = root.appendingPathComponent("files")
        try FileManager.default.createDirectory(at: files, withIntermediateDirectories: true)
        _ = try ExternalBackupService(repository: source, appVersion: "test", buildVersion: "1").createBackup(in: files)
        do {
            let existing = try SQLiteThoughtRepository(databaseURL: database)
            try existing.create(Thought(body: "元の投稿"))
            try existing.flushRollingBackup()
        }
        _ = try RestoreCoordinator.stageRestore(from: files.appendingPathComponent("AiText Backup/latest"), applicationSupportDirectory: target)
    }
    func remove() { try? FileManager.default.removeItem(at: root) }
    func bodies() throws -> [String] {
        var connection: OpaquePointer?
        guard sqlite3_open_v2(database.path, &connection, SQLITE_OPEN_READONLY, nil) == SQLITE_OK, let connection else {
            if let connection { sqlite3_close(connection) }
            throw CocoaError(.fileReadUnknown)
        }
        defer { sqlite3_close(connection) }
        var statement: OpaquePointer?
        guard sqlite3_prepare_v2(connection, "SELECT body FROM thoughts ORDER BY body", -1, &statement, nil) == SQLITE_OK,
              let statement else { throw CocoaError(.fileReadCorruptFile) }
        defer { sqlite3_finalize(statement) }
        var values: [String] = []
        var result = sqlite3_step(statement)
        while result == SQLITE_ROW { values.append(String(cString: sqlite3_column_text(statement, 0))); result = sqlite3_step(statement) }
        guard result == SQLITE_DONE else { throw CocoaError(.fileReadCorruptFile) }
        return values
    }
}

private final class StartupFailingFileManager: FileManager, @unchecked Sendable {
    enum Mode { case movingOriginal, movingJournal, removingMarker, cleanup, readingRecoveryMetadata }
    let mode: Mode
    let canonical: URL
    init(mode: Mode, canonical: URL) { self.mode = mode; self.canonical = canonical; super.init() }
    override func attributesOfItem(atPath path: String) throws -> [FileAttributeKey: Any] {
        if mode == .readingRecoveryMetadata, URL(fileURLWithPath: path).lastPathComponent.hasPrefix(".restore-rollback-") {
            throw CocoaError(.fileReadNoPermission)
        }
        return try super.attributesOfItem(atPath: path)
    }
    override func moveItem(at srcURL: URL, to dstURL: URL) throws {
        if mode == .movingOriginal, srcURL == canonical { throw CocoaError(.fileWriteNoPermission) }
        if mode == .movingJournal, srcURL.path == canonical.path + "-wal" { throw CocoaError(.fileWriteNoPermission) }
        try super.moveItem(at: srcURL, to: dstURL)
    }
    override func removeItem(at url: URL) throws {
        if mode == .removingMarker, url.lastPathComponent == "restore-pending.json" { throw CocoaError(.fileWriteNoPermission) }
        if mode == .cleanup, url.lastPathComponent.hasPrefix(".restore-rollback-") || url.lastPathComponent == "RestorePending" { throw CocoaError(.fileWriteNoPermission) }
        try super.removeItem(at: url)
    }
}
