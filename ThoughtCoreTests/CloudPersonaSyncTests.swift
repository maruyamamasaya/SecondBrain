import Foundation
import Testing
@testable import ThoughtCore
#if canImport(SQLite3)
import SQLite3
#else
import CSQLite
#endif

struct CloudPersonaSyncTests {
    private func entry(_ p: Persona, instructions: String = "指示") -> AIPersonaArchive.Entry {
        .init(persona: p, configuration: .init(personaID: p.id, role: "役割", instructions: instructions),
              externalBrain: .init(personaID: p.id), automaticPostEnabled: false, automaticNewsTopics: "資料")
    }

    @Test func settingsAndRevisionSurviveRestartAndSnapshotWithExistingPosts() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("db.sqlite3"), snapshot = root.appendingPathComponent("snapshot.sqlite3")
        let p = Persona(displayName: "既存AI", kind: .ai, iconData: Data([255,216,255,1]), iconMIMEType: "image/jpeg")
        let thought = Thought(body: "既存の本人投稿")
        do {
            let repository = try SQLiteThoughtRepository(databaseURL: url)
            try repository.create(thought)
            try repository.importAIPersonas(.init(personas: [entry(p)]), cloudScope: "server", versions: [p.id: .init(revision: 3, iconSHA256: "a", syncToken: "token3")])
            try repository.createSnapshot(at: snapshot)
        }
        for path in [url, snapshot] {
            let repository = try SQLiteThoughtRepository(databaseURL: path)
            #expect(try repository.fetchByID(thought.id)?.body == thought.body)
            #expect(try repository.fetchPersonas(includeInactive: true).first { $0.id == p.id }?.iconData == p.iconData)
            #expect(try repository.cloudPersonaSyncVersions(scope: "server")[p.id] == .init(revision: 3, iconSHA256: "a", syncToken: "token3"))
            #expect(try repository.cloudPersonaSyncVersions(scope: "different-server").isEmpty)
            let preferences = try repository.cloudPersonaSyncPreferences(scope: "server")
            #expect(preferences.count == 1)
            #expect(preferences.first?.automaticNewsTopics == "資料")
            #expect(preferences.first?.externalBrain == entry(p).externalBrain)
            #expect(preferences.first?.persona.iconData == nil)
        }
    }

    @Test func batchFailureRollsBackEarlierSettingsAndAllRevisions() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let repository = try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("db.sqlite3"))
        var p = Persona(displayName: "元の名前", kind: .ai)
        try repository.importAIPersonas(.init(personas: [entry(p)]), cloudScope: "server", versions: [p.id: .init(revision: 1, iconSHA256: nil)])
        let human = try repository.fetchDefaultHumanPersona()
        let conflict = Persona(displayName: "衝突するAI", handle: human.handle, kind: .ai)
        p.displayName = "保存されてはいけない変更"
        #expect(throws: (any Error).self) {
            try repository.importAIPersonas(.init(personas: [entry(p), entry(conflict)]), cloudScope: "server", versions: [p.id: .init(revision: 2, iconSHA256: nil), conflict.id: .init(revision: 1, iconSHA256: nil)])
        }
        #expect(try repository.fetchPersonas(includeInactive: true).first { $0.id == p.id }?.displayName == "元の名前")
        #expect(try repository.cloudPersonaSyncVersions(scope: "server")[p.id]?.revision == 1)
        #expect(try repository.cloudPersonaSyncVersions(scope: "server")[conflict.id] == nil)
    }

    @Test func failedOrStaleIconKeepsOldImageAndRemainsRetryable() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let repository = try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("db.sqlite3"))
        let old = Data([255,216,255,1]), next = Data([255,216,255,2])
        let p = Persona(displayName: "画像保持", kind: .ai, iconData: old, iconMIMEType: "image/jpeg")
        let oldSHA = String(repeating: "a", count: 64), newSHA = String(repeating: "b", count: 64)
        try repository.importAIPersonas(.init(personas: [entry(p)]), cloudScope: "server", versions: [p.id: .init(revision: 2, iconSHA256: oldSHA)])
        #expect(throws: (any Error).self) { try repository.saveCloudPersonaIcon(next, id: p.id, scope: "server", revision: 1, sha256: newSHA) }
        #expect(try repository.cloudPersonaSyncVersions(scope: "server")[p.id]?.iconSHA256 == oldSHA)
        #expect(try repository.fetchPersonas(includeInactive: true).first { $0.id == p.id }?.iconData == old)
        try repository.saveCloudPersonaIcon(next, id: p.id, scope: "server", revision: 2, sha256: newSHA)
        #expect(try repository.cloudPersonaSyncVersions(scope: "server")[p.id]?.iconSHA256 == newSHA)
        #expect(try repository.fetchPersonas(includeInactive: true).first { $0.id == p.id }?.iconData == next)
    }

    @Test func schema31MigrationKeepsOriginalRecordsAndStartsWithEmptySyncState() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("db.sqlite3"), thought = Thought(body: "移行前の本文")
        do { let repository = try SQLiteThoughtRepository(databaseURL: url); try repository.create(thought) }
        var db: OpaquePointer?
        #expect(sqlite3_open(url.path, &db) == SQLITE_OK)
        #expect(sqlite3_exec(db, "DROP TABLE cloud_persona_sync; PRAGMA user_version=31", nil, nil, nil) == SQLITE_OK)
        sqlite3_close(db)
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        #expect(try repository.fetchByID(thought.id)?.body == thought.body)
        #expect(try repository.cloudPersonaSyncVersions(scope: "server").isEmpty)
    }
}
