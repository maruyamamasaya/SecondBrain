import Foundation
import Testing
@testable import ThoughtCore

struct CloudPostTests {
    private func decode(id: UUID, persona: UUID, body: String = "クラウドからの投稿") throws -> CloudPost {
        let value: [String: Any] = ["id": id.uuidString, "personaId": persona.uuidString,
            "body": body, "model": "test", "createdAt": "2026-11-19T03:00:00.123456+00:00",
            "sources": [["id": "doc", "sha256": "sha", "title": "資料", "excerpt": "生成時の抜粋"]]]
        return try JSONDecoder().decode(CloudPost.self, from: JSONSerialization.data(withJSONObject: value))
    }

    @Test func onlyExplicitRevokedRefreshTokenRequiresAnotherLogin() {
        #expect(CloudSessionPolicy.requiresNewLogin(httpStatus: 400, oauthError: "invalid_grant"))
        for (status, error) in [(500, "server_error"), (429, "slow_down"), (400, "invalid_client"), (401, "unauthorized_client"), (0, "network"), (503, "invalid_grant")] {
            #expect(!CloudSessionPolicy.requiresNewLogin(httpStatus: status, oauthError: error))
        }
        #expect(!CloudSessionPolicy.requiresNewLogin(httpStatus: 400, oauthError: nil))
    }

    @Test func cloudImagesAreOptionalAndRejectUnsafeIndexesOrHashes() throws {
        let id = UUID(), persona = UUID()
        let original = try decode(id: id, persona: persona)
        #expect(original.images == nil)
        var object = try JSONSerialization.jsonObject(with: JSONEncoder().encode(original)) as! [String: Any]
        object["images"] = [["index": 0, "sha256": String(repeating: "a", count: 64)]]
        object["imageState"] = "ready"
        let ready = try JSONDecoder().decode(CloudPost.self, from: JSONSerialization.data(withJSONObject: object))
        #expect(try ready.records().0.id == id)
        for image in [["index": -1, "sha256": String(repeating: "a", count: 64)], ["index": 0, "sha256": "invalid"]] as [[String: Any]] {
            object["images"] = [image]
            let invalid = try JSONDecoder().decode(CloudPost.self, from: JSONSerialization.data(withJSONObject: object))
            #expect(throws: (any Error).self) { try invalid.records() }
        }
    }

    @Test func replayAndSoftDeletePreserveOneUUIDAndReferences() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let repository = try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("db.sqlite3"))
        let persona = Persona(displayName: "凪", kind: .ai)
        try repository.createAIPersona(persona, configuration: .init(personaID: persona.id, role: "対話", instructions: "静か"))
        let post = try decode(id: UUID(), persona: persona.id, body: "AIとSwiftのアプリ開発")
        #expect(try repository.importCloudPost(post))
        let tags = try repository.fetchTags(for: post.id)
        #expect(tags.count == 4)
        for tag in tags { _ = try repository.removeTag(id: tag.id, from: post.id) }
        #expect(try !repository.importCloudPost(post))
        #expect(try repository.fetchTags(for: post.id).isEmpty)
        #expect(try repository.fetchPersona(for: post.id)?.id == persona.id)
        #expect(try repository.fetchAIPostGeneration(for: post.id)?.sources.first?.excerpt == "生成時の抜粋")
        #expect(try repository.softDelete(id: post.id, at: Date()))
        #expect(try !repository.importCloudPost(post))
        #expect(try repository.fetchTimeline().isEmpty)
    }

    @Test func invalidRecordDoesNotAdvanceStorageAndInactiveAuthorIsKept() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let repository = try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("db.sqlite3"))
        let persona = Persona(displayName: "空", kind: .ai)
        try repository.createAIPersona(persona, configuration: .init(personaID: persona.id, role: "対話", instructions: "自然"))
        #expect(try repository.deactivatePersona(id: persona.id, at: Date()))
        let post = try decode(id: UUID(), persona: persona.id)
        #expect(try repository.importCloudPost(post))
        let conflict = try decode(id: post.id, persona: persona.id, body: "異なる内容")
        #expect(throws: (any Error).self) { try repository.importCloudPost(conflict) }
        let differentAuthor = try decode(id: post.id, persona: UUID())
        #expect(throws: (any Error).self) { try repository.importCloudPost(differentAuthor) }
        let invalid = try decode(id: UUID(), persona: persona.id, body: String(repeating: "あ", count: 4001))
        #expect(throws: (any Error).self) { try repository.importCloudPost(invalid) }
        #expect(try repository.fetchPersonas(includeInactive: false).allSatisfy { $0.id != persona.id })
    }

    private func replying(_ original: CloudPost, to parent: UUID) throws -> CloudPost {
        var object = try JSONSerialization.jsonObject(with: JSONEncoder().encode(original)) as! [String: Any]
        object["parentId"] = parent.uuidString
        return try JSONDecoder().decode(CloudPost.self, from: JSONSerialization.data(withJSONObject: object))
    }

    @Test func cloudCommentaryStoresReplyRelationAndSourcesExactlyOnce() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let repository = try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("db.sqlite3"))
        let source = Persona(displayName: "発見担当", kind: .ai), commentator = Persona(displayName: "解説担当", kind: .ai)
        for p in [source, commentator] {
            try repository.createAIPersona(p, configuration: .init(personaID: p.id, role: "案内", instructions: "根拠を示す"))
        }
        let parent = try decode(id: UUID(), persona: source.id)
        let reply = try replying(decode(id: UUID(), persona: commentator.id, body: "仕組みを一般向けにほどく解説"), to: parent.id)
        #expect(try repository.importCloudPost(parent))
        #expect(try repository.importCloudPost(reply))
        #expect(try !repository.importCloudPost(reply))
        let relations = try repository.fetchBySourceThoughtID(reply.id)
        #expect(relations.count == 1)
        #expect(relations.first?.type == .repliesTo)
        #expect(relations.first?.targetThoughtID == parent.id)
        let generation = try repository.fetchAIPostGeneration(for: reply.id)
        #expect(generation?.kind == .reply)
        #expect(generation?.replyTargetThoughtID == parent.id)
        #expect(generation?.sources.count == 1)
        let another = try decode(id: UUID(), persona: source.id)
        #expect(try repository.importCloudPost(another))
        let changed = try replying(reply, to: another.id)
        #expect(throws: (any Error).self) { try repository.importCloudPost(changed) }
    }

    @Test func cloudCommentaryRejectsSelfAndMissingParentWithoutPartialSave() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let repository = try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("db.sqlite3"))
        let persona = Persona(displayName: "解説担当", kind: .ai)
        try repository.createAIPersona(persona, configuration: .init(personaID: persona.id, role: "解説", instructions: "根拠"))
        let original = try decode(id: UUID(), persona: persona.id)
        let selfReply = try replying(original, to: original.id)
        #expect(throws: (any Error).self) { try selfReply.records() }
        let missing = try replying(original, to: UUID())
        #expect(throws: (any Error).self) { try repository.importCloudPost(missing) }
        #expect(try repository.fetchTimeline().isEmpty)
        #expect(try repository.fetchBySourceThoughtID(missing.id).isEmpty)
    }
}

struct ArticleImageURLTests {
    @Test func acceptsPublicHTTPSAndRejectsUnsafeReferences() {
        #expect(ArticleImageURL.url("https://cdn.example.com/photo.jpg?q=1") != nil)
        for value in ["http://example.com/a", "https://127.0.0.1/a", "https://[::1]/a", "https://u:p@example.com/a", "https://example.com:88/a", "https://a.local/a", "data:image/png,a"] {
            #expect(ArticleImageURL.url(value) == nil)
        }
    }
    @Test func selectsArticleMetadataWithoutInventingAnImage() {
        let base = URL(string: "https://example.com/news/one")!
        let html = #"<meta name='twitter:image' content='/fallback.jpg'><META content="https://cdn.example.com/a.jpg?a=1&amp;b=2" property="og:image">"#
        #expect(ArticleImageURL.metadataImageURL(html: html, base: base)?.absoluteString == "https://cdn.example.com/a.jpg?a=1&b=2")
        #expect(ArticleImageURL.metadataImageURL(html: "<img src='/logo.jpg'>", base: base) == nil)
        #expect(ArticleImageURL.metadataImageURL(html: #"<meta property='og:image' content='http://example.com/a'>"#, base: base) == nil)
        #expect(ArticleImageURL.metadataImageURL(html: #"<meta property='og:image' content='../photo.jpg'>"#, base: base)?.absoluteString == "https://example.com/photo.jpg")
    }
}
