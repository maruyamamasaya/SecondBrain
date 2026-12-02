import Foundation
import Testing
#if canImport(SQLite3)
import SQLite3
#else
import CSQLite
#endif
@testable import ThoughtCore

struct ThoughtViewTests {
    @Test func migratesV28WithoutChangingThoughtsAndStartsCountsAtZero() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("db.sqlite3")
        let thought = Thought(body: "移行前の投稿", createdAt: Date(timeIntervalSince1970: 1_795_000_000))
        do {
            let repository = try SQLiteThoughtRepository(databaseURL: url)
            try repository.create(thought)
        }
        var database: OpaquePointer?
        #expect(sqlite3_open(url.path, &database) == SQLITE_OK)
        defer { sqlite3_close(database) }
        #expect(sqlite3_exec(database, "DROP TABLE thought_views; DROP TABLE thought_cloud_views; DROP TABLE IF EXISTS cloud_workspace_posts; DROP TABLE IF EXISTS cloud_persona_sync; PRAGMA user_version = 28", nil, nil, nil) == SQLITE_OK)
        let migrated = try SQLiteThoughtRepository(databaseURL: url)
        #expect(try migrated.fetchByID(thought.id) == thought)
        #expect(try migrated.thoughtViewCounts(id: thought.id).total == 0)
        try migrated.recordThoughtViews(ids: [thought.id], kind: .learning, operationID: UUID())
        #expect(try migrated.thoughtViewCounts(id: thought.id).learning == 1)
    }

    @Test func deduplicatesWithinOperationAndPersistsBreakdown() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("db.sqlite3")
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        let thought = Thought(body: "注目される投稿", createdAt: Date())
        try repository.create(thought)
        let operation = UUID()
        try repository.recordThoughtViews(ids: [thought.id, thought.id, UUID()], kind: .aiReference, operationID: operation)
        try repository.recordThoughtViews(ids: [thought.id], kind: .aiReference, operationID: operation)
        try repository.recordThoughtViews(ids: [thought.id], kind: .aiReference, operationID: UUID())
        try repository.recordThoughtViews(ids: [thought.id], kind: .human, operationID: UUID())
        try repository.recordThoughtViews(ids: [thought.id], kind: .learning, operationID: UUID())
        try repository.mergeCloudThoughtViews(id: thought.id, aiReference: 7)
        try repository.mergeCloudThoughtViews(id: thought.id, aiReference: 7)
        try repository.mergeCloudThoughtViews(id: thought.id, aiReference: 3)
        let reopened = try SQLiteThoughtRepository(databaseURL: url)
        let counts = try reopened.thoughtViewCounts(id: thought.id)
        #expect(counts == ThoughtViewCounts(human: 1, aiReference: 9, learning: 1))
        #expect(counts.total == 11)
        #expect(try reopened.thoughtViewCounts(id: UUID()).total == 0)
        #expect(try repository.softDelete(id: thought.id, at: Date()))
        try repository.recordThoughtViews(ids: [thought.id], kind: .human, operationID: UUID())
        #expect(try repository.thoughtViewCounts(id: thought.id) == counts)
    }
}
