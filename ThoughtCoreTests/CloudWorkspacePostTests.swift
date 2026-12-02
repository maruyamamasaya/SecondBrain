import Foundation
import Testing
import CSQLite
@testable import ThoughtCore

struct CloudWorkspacePostTests {
    private func record(id: UUID = UUID(), thread: UUID? = nil, parent: UUID? = nil, author: UUID = Persona.defaultHumanID,
                        body: String = "Webからの投稿", sequence: Int = 1) throws -> CloudWorkspacePost {
        var object: [String: Any] = ["id": id.uuidString, "threadId": (thread ?? id).uuidString,
            "personaId": author.uuidString, "role": author == Persona.defaultHumanID ? "human" : "ai", "body": body,
            "createdAt": "2026-11-20T04:00:00.123456+00:00", "model": author == Persona.defaultHumanID ? "" : "test-model",
            "sequence": String(format: "%020d", sequence)]
        if let parent { object["parentId"] = parent.uuidString }
        return try JSONDecoder().decode(CloudWorkspacePost.self, from: JSONSerialization.data(withJSONObject: object))
    }

    @Test func sharedConversationImportsAtomicallyReplaysAndKeepsLocalDataAndDeletion() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("db.sqlite3")
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        let local = Thought(body: "既存の端末内データ")
        try repository.create(local)
        let persona = Persona(displayName: "会話のAI", kind: .ai)
        try repository.createAIPersona(persona, configuration: .init(personaID: persona.id, role: "会話", instructions: "自然に"))
        #expect(try repository.cloudWorkspaceCursor() == "0")
        let human = try record()
        let reply = try record(thread: human.id, parent: human.id, author: persona.id, body: "AIの返信", sequence: 2)
        #expect(try repository.importCloudWorkspacePost(human))
        #expect(try repository.importCloudWorkspacePost(reply))
        #expect(try repository.fetchPersona(for: human.id)?.kind == .human)
        #expect(try repository.fetchReplyTargets(for: [reply.id])[reply.id] == human.id)
        #expect(try repository.fetchAIPostGeneration(for: reply.id)?.kind == .reply)
        #expect(try !repository.importCloudWorkspacePost(reply))
        #expect(try repository.softDelete(id: human.id, at: Date()))
        #expect(try !repository.importCloudWorkspacePost(human))
        let follow = try record(thread: human.id, parent: reply.id, body: "会話の続き", sequence: 3)
        #expect(try repository.importCloudWorkspacePost(follow))
        #expect(try repository.fetchByID(local.id)?.body == local.body)
        let reopened = try SQLiteThoughtRepository(databaseURL: url)
        #expect(try reopened.cloudWorkspaceCursor() == "00000000000000000003")
        #expect(try !reopened.importCloudWorkspacePost(reply))
        #expect(try reopened.fetchByID(local.id)?.body == local.body)
        #expect(try reopened.fetchTimeline().allSatisfy { $0.id != human.id })
    }

    @Test func conflictMissingParentAndInvalidRecordsNeverReplaceOriginalData() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let repository = try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("db.sqlite3"))
        let local = Thought(body: "端末で作成")
        try repository.create(local)
        let collision = try record(id: local.id, body: "別の本文")
        #expect(throws: (any Error).self) { try repository.importCloudWorkspacePost(collision) }
        #expect(try repository.fetchByID(local.id)?.body == local.body)
        let orphan = try record(thread: UUID(), parent: UUID())
        #expect(throws: (any Error).self) { try repository.importCloudWorkspacePost(orphan) }
        #expect(try repository.fetchByID(orphan.id) == nil)
        let human = try record(); _ = try repository.importCloudWorkspacePost(human)
        let changed = try record(id: human.id, body: "変更された原文")
        #expect(throws: (any Error).self) { try repository.importCloudWorkspacePost(changed) }
        let oversized = try record(body: String(repeating: "あ", count: 141))
        #expect(throws: (any Error).self) { try oversized.thought() }
        let wrongRoot = try record(thread: UUID())
        #expect(throws: (any Error).self) { try wrongRoot.thought() }
    }

    @Test func schema30MigrationAddsOnlyOriginTableAndPreservesExistingPosts() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("db.sqlite3")
        let local = Thought(body: "移行前の投稿")
        do { let repository = try SQLiteThoughtRepository(databaseURL: url); try repository.create(local) }
        var db: OpaquePointer?
        #expect(sqlite3_open(url.path, &db) == SQLITE_OK)
        #expect(sqlite3_exec(db, "DROP TABLE cloud_workspace_posts; DROP TABLE IF EXISTS cloud_persona_sync; PRAGMA user_version=30", nil, nil, nil) == SQLITE_OK)
        sqlite3_close(db)
        let migrated = try SQLiteThoughtRepository(databaseURL: url)
        #expect(try migrated.fetchByID(local.id)?.body == local.body)
        #expect(try migrated.importCloudWorkspacePost(record()))
    }
}
