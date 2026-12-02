import Foundation
import Testing
#if canImport(SQLite3)
import SQLite3
#else
import CSQLite
#endif
@testable import ThoughtCore

struct ThoughtMediaTests {
    @Test func fourImagesPersistAndInvalidBatchRollsBack() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("db.sqlite3")
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        let artist = Persona(displayName: "絵の人", kind: .ai)
        try repository.createAIPersona(artist, configuration: .init(personaID: artist.id, role: "画家", instructions: "風景を描く"))
        let id = UUID()
        let payload: [String: Any] = ["id": id.uuidString, "personaId": artist.id.uuidString, "body": String(repeating: "長い創作。", count: 200), "model": "test", "createdAt": "2026-11-19T03:00:00.000000+00:00", "sources": []]
        let post = try JSONDecoder().decode(CloudPost.self, from: JSONSerialization.data(withJSONObject: payload))
        #expect(try repository.importCloudPost(post))
        let jpeg = Data([0xFF,0xD8,0xFF,0x00])
        #expect(throws: (any Error).self) { try repository.attachGeneratedThoughtPhotos([jpeg, Data([0])], id: id) }
        #expect(try repository.fetchThoughtPhotos(id: id).isEmpty)
        #expect(throws: (any Error).self) { try repository.attachGeneratedThoughtPhotos(Array(repeating: jpeg, count: 5), id: id) }
        try repository.attachGeneratedThoughtPhotos(Array(repeating: jpeg, count: 4), id: id)
        let reopened = try SQLiteThoughtRepository(databaseURL: url)
        #expect(try reopened.fetchThoughtPhotos(id: id).count == 4)
        #expect(try reopened.fetchThoughtPhotos(id: id).allSatisfy(\.isGenerated))
        #expect(try reopened.fetchThoughtPhoto(id: id) == jpeg)
        #expect(try reopened.softDelete(id: id, at: Date()))
        #expect(try reopened.fetchThoughtPhotos(id: id).isEmpty)
    }
    @Test func humanFourPhotosAreAtomicAndLegacyFirstPhotoStillWorks() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let repository = try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("db.sqlite3"))
        let jpeg = Data([0xFF,0xD8,0xFF,0x00])
        let failed = Thought(body: "失敗は全体を戻す")
        #expect(throws: (any Error).self) { try repository.create(failed, authorPersonaID: Persona.defaultHumanID, mentions: [], photoJPEGs: [jpeg, Data([0])]) }
        #expect(try repository.fetchByID(failed.id) == nil)
        let thought = Thought(body: "4枚の写真")
        try repository.create(thought, authorPersonaID: Persona.defaultHumanID, mentions: [], photoJPEGs: Array(repeating: jpeg, count: 4))
        #expect(try repository.fetchThoughtPhotos(id: thought.id).count == 4)
        #expect(try repository.fetchThoughtPhotos(id: thought.id).allSatisfy { !$0.isGenerated })
        #expect(try repository.fetchThoughtPhoto(id: thought.id) == jpeg)
    }

    @Test func migrationFromV29KeepsOriginalPhotoWithoutDuplicatingIt() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("db.sqlite3")
        let thought = Thought(body: "以前の写真", createdAt: Date(timeIntervalSince1970: 1795000000))
        let jpeg = Data([0xFF,0xD8,0xFF,0x00])
        do {
            let repository = try SQLiteThoughtRepository(databaseURL: url)
            try repository.create(thought, authorPersonaID: Persona.defaultHumanID, mentions: [], photoJPEG: jpeg)
        }
        var database: OpaquePointer?
        #expect(sqlite3_open(url.path, &database) == SQLITE_OK)
        defer { sqlite3_close(database) }
        #expect(sqlite3_exec(database, "DROP TABLE thought_additional_photos; DROP TABLE IF EXISTS cloud_workspace_posts; DROP TABLE IF EXISTS cloud_persona_sync; PRAGMA user_version = 29", nil, nil, nil) == SQLITE_OK)
        let migrated = try SQLiteThoughtRepository(databaseURL: url)
        #expect(try migrated.fetchByID(thought.id) == thought)
        #expect(try migrated.fetchThoughtPhotos(id: thought.id).count == 1)
        #expect(try migrated.fetchThoughtPhotos(id: thought.id).first?.jpeg == jpeg)
    }

    @Test func newsCannotGenerateWhileArtistsCanAndLiteratureHasOwnVoice() {
        let id = UUID()
        #expect(!AIPersonaCreativePolicy.allowsImages(name: "朝刊", configuration: .init(personaID: id, role: "ニュースの写真を紹介", instructions: "")))
        #expect(AIPersonaCreativePolicy.allowsImages(name: "風景", configuration: .init(personaID: id, role: "スケッチ仲間", instructions: "")))
        #expect(AIPersonaCreativePolicy.style(name: "ことば", configuration: .init(personaID: id, role: "読書好き", instructions: "")).contains("随筆"))
    }
}
