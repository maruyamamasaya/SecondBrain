import Foundation
import Testing
@testable import ThoughtCore
#if canImport(SQLite3)
import SQLite3
#else
import CSQLite
#endif

@Suite("Coalesced rolling backups")
struct RollingBackupTests {
    @Test func burstCommitsImmediatelyButWritesOneRecoverableGenerationOnFlush() throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        let url = directory.appendingPathComponent("db.sqlite3")
        let latest = url.appendingPathExtension("backup.1")
        let older = url.appendingPathExtension("backup.2")
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        let baseline = try Data(contentsOf: latest)
        let thoughts = (0..<40).map { Thought(body: "連続保存 \($0)") }
        for thought in thoughts { try repository.create(thought) }
        let jpeg = Data([0xFF, 0xD8, 0xFF, 0xD9])
        let photo = Thought(body: "写真を保全")
        try repository.create(photo, authorPersonaID: Persona.defaultHumanID, mentions: [], photoJPEG: jpeg)
        _ = try repository.softDelete(id: thoughts[0].id, at: Date())
        // A separate read-only SQLite connection sees committed data before any backup flush.
        #expect(try bodies(at: url).count == 41)
        #expect(try Data(contentsOf: latest) == baseline)
        #expect(!FileManager.default.fileExists(atPath: older.path))
        try repository.flushRollingBackup()
        #expect(try bodies(at: latest) == bodies(at: url))
        #expect(try bodies(at: older).isEmpty)
        let recovered = try SQLiteThoughtRepository(databaseURL: latest)
        #expect(try recovered.fetchThoughtPhoto(id: photo.id) == jpeg)
        #expect(try recovered.fetchByID(thoughts[0].id)?.deletedAt != nil)
        let firstSnapshot = try Data(contentsOf: latest)
        try repository.flushRollingBackup()
        #expect(try Data(contentsOf: latest) == firstSnapshot)
        #expect(try bodies(at: older).isEmpty)
        try repository.create(Thought(body: "次の世代"))
        try repository.flushRollingBackup()
        #expect(try bodies(at: older).count == 41)
        #expect(try bodies(at: latest).count == 42)
        #expect(!FileManager.default.fileExists(atPath: url.appendingPathExtension("backup.tmp").path))
        #expect(!FileManager.default.fileExists(atPath: url.appendingPathExtension("backup.older.tmp").path))
    }

    @Test func releaseFlushesPendingChangesWithoutWaitingForScheduledClosure() throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        let url = directory.appendingPathComponent("db.sqlite3")
        var repository: SQLiteThoughtRepository? = try SQLiteThoughtRepository(databaseURL: url)
        weak var weakRepository = repository
        try repository?.create(Thought(body: "終了前の保存"))
        repository = nil
        #expect(weakRepository == nil)
        #expect(try bodies(at: url.appendingPathExtension("backup.1")) == ["終了前の保存"])
    }

    @Test(arguments: [BackupFailure.snapshot, .rotation])
    func failureKeepsBothGenerationsAndCanRetry(_ failure: BackupFailure) throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        let url = directory.appendingPathComponent("db.sqlite3")
        let manager = FailingBackupFileManager()
        let repository = try SQLiteThoughtRepository(databaseURL: url, fileManager: manager)
        try repository.create(Thought(body: "既存の復旧点"))
        try repository.flushRollingBackup()
        let latest = url.appendingPathExtension("backup.1")
        let older = url.appendingPathExtension("backup.2")
        let previousLatest = try Data(contentsOf: latest)
        let previousOlder = try Data(contentsOf: older)
        try repository.create(Thought(body: "失敗しても正本に保存"))
        manager.failure = failure
        #expect(throws: (any Error).self) { try repository.flushRollingBackup() }
        #expect(try bodies(at: url).count == 2)
        #expect(try Data(contentsOf: latest) == previousLatest)
        #expect(try Data(contentsOf: older) == previousOlder)
        manager.failure = nil
        try repository.flushRollingBackup()
        #expect(try bodies(at: latest).count == 2)
        #expect(try bodies(at: older) == ["既存の復旧点"])
    }

    @Test func scheduledBackupDoesNotWaitForTheLastWrite() async throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        let url = directory.appendingPathComponent("db.sqlite3")
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        try repository.create(Thought(body: "最初の変更"))
        try await Task.sleep(for: .seconds(3))
        try repository.create(Thought(body: "追加の変更"))
        let deadline = Date().addingTimeInterval(4)
        while try bodies(at: url.appendingPathExtension("backup.1")).count < 2, Date() < deadline {
            try await Task.sleep(for: .milliseconds(25))
        }
        #expect(try bodies(at: url.appendingPathExtension("backup.1")).count == 2)
        try repository.flushRollingBackup()
    }

    @Test func flushIncludesViewOnlyChanges() throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        let url = directory.appendingPathComponent("db.sqlite3")
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        let thought = Thought(body: "閲覧だけの更新")
        try repository.create(thought)
        try repository.flushRollingBackup()
        try repository.recordThoughtViews(ids: [thought.id], kind: .human, operationID: UUID())
        try repository.flushRollingBackup()
        let recovered = try SQLiteThoughtRepository(databaseURL: url.appendingPathExtension("backup.1"))
        #expect(try recovered.thoughtViewCounts(id: thought.id).human == 1)
    }

    private func bodies(at url: URL) throws -> [String] {
        var connection: OpaquePointer?
        guard sqlite3_open_v2(url.path, &connection, SQLITE_OPEN_READONLY, nil) == SQLITE_OK, let connection else {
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
        while result == SQLITE_ROW {
            values.append(String(cString: sqlite3_column_text(statement, 0)))
            result = sqlite3_step(statement)
        }
        guard result == SQLITE_DONE else { throw CocoaError(.fileReadCorruptFile) }
        return values
    }
}

enum BackupFailure: Sendable { case snapshot, rotation }

private final class FailingBackupFileManager: FileManager, @unchecked Sendable {
    private let failureLock = NSLock()
    private var storedFailure: BackupFailure?
    var failure: BackupFailure? {
        get { failureLock.withLock { storedFailure } }
        set { failureLock.withLock { storedFailure = newValue } }
    }
    override func createDirectory(at url: URL, withIntermediateDirectories createIntermediates: Bool,
                                  attributes: [FileAttributeKey: Any]? = nil) throws {
        if failure == .snapshot { throw CocoaError(.fileWriteOutOfSpace) }
        try super.createDirectory(at: url, withIntermediateDirectories: createIntermediates, attributes: attributes)
    }
    override func copyItem(at srcURL: URL, to dstURL: URL) throws {
        if failure == .rotation { throw CocoaError(.fileWriteOutOfSpace) }
        try super.copyItem(at: srcURL, to: dstURL)
    }
}
