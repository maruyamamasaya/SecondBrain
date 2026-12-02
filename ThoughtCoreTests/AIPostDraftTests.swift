import Foundation
import Testing
@testable import ThoughtCore
#if canImport(SQLite3)
import SQLite3
#else
import CSQLite
#endif

struct AIPostDraftTests {
    @Test func failedPublicationRetriesSameDraftWithoutAnotherGeneration() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("db.sqlite3")
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        let persona = Persona(displayName: "相棒", handle: "partner", kind: .ai)
        let configuration = AIPersonaConfiguration(personaID: persona.id, role: "対話", instructions: "簡潔に")
        try repository.createAIPersona(persona, configuration: configuration)
        let preview = try AIPostPrompt.prepare(persona: persona, configuration: configuration, userRequest: "今日の気づき")
        let client = DraftCountingClient()
        let generator = GenerateAIPost(client: client, repository: repository)
        let draft = try await generator.generateDraft(preview: preview)
        #expect(try repository.fetchTimeline().isEmpty)
        try execute("CREATE TRIGGER reject_generated_post BEFORE INSERT ON thoughts BEGIN SELECT RAISE(ABORT, 'test write failure'); END", at: url)
        #expect(throws: (any Error).self) { try generator.publish(draft: draft) }
        #expect(try repository.fetchTimeline().isEmpty)
        try execute("DROP TRIGGER reject_generated_post", at: url)
        let saved = try generator.publish(draft: draft)
        #expect(saved.id == draft.id)
        #expect(saved.body == draft.body)
        #expect(try repository.fetchTimeline().map(\.id) == [draft.id])
        let metadata = try #require(try repository.fetchAIPostGeneration(for: draft.id))
        #expect(metadata.userRequest == preview.userRequest)
        #expect(metadata.provider == "test")
        #expect(metadata.model == "draft-model")
        #expect(await client.count == 1)
        try repository.flushRollingBackup()
    }

    @Test func manualDraftRejectsNewsBeforeCallingAI() async throws {
        let repository = MemoryThoughtRepository()
        let persona = Persona(displayName: "相棒", handle: "partner", kind: .ai)
        let configuration = AIPersonaConfiguration(personaID: persona.id, role: "対話", instructions: "簡潔に")
        try repository.createAIPersona(persona, configuration: configuration)
        let preview = try AIPostPrompt.prepare(persona: persona, configuration: configuration, userRequest: "ニュース", webSearch: true)
        let client = DraftCountingClient()
        let generator = GenerateAIPost(client: client, repository: repository)
        await #expect(throws: AIPostError.invalidRequest) { try await generator.generateDraft(preview: preview) }
        #expect(await client.count == 0)
        #expect(try repository.fetchTimeline().isEmpty)
    }

    private func execute(_ sql: String, at url: URL) throws {
        var connection: OpaquePointer?
        guard sqlite3_open(url.path, &connection) == SQLITE_OK, let connection else {
            if let connection { sqlite3_close(connection) }
            throw CocoaError(.fileWriteUnknown)
        }
        defer { sqlite3_close(connection) }
        guard sqlite3_exec(connection, sql, nil, nil, nil) == SQLITE_OK else { throw CocoaError(.fileWriteUnknown) }
    }
}

private actor DraftCountingClient: ReviewSummaryClient {
    private(set) var count = 0
    func generateSummary(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse {
        count += 1
        return .init(text: "生成した内容を保存だけ再試行します。", provider: "test", model: "draft-model")
    }
}

struct NewsArticleReferenceTests {
    @Test func newsStoresOnlyImageURLAndKeepsTextWhenImageIsMissing() async throws {
        for image in ["https://cdn.example.com/photo.jpg", nil] {
            let repository = MemoryThoughtRepository()
            let persona = Persona(displayName: "ニュース担当", kind: .ai)
            let configuration = AIPersonaConfiguration(personaID: persona.id, role: "ニュース", instructions: "正確に")
            try repository.createAIPersona(persona, configuration: configuration)
            let preview = try AIPostPrompt.prepare(persona: persona, configuration: configuration, userRequest: "ニュース", webSearch: true)
            let generator = GenerateAIPost(client: NewsArticleClient(), repository: repository, articleImage: { _ in image })
            let id = UUID()
            let source = try await generator.news(preview: preview, excluding: [], thoughtID: id)
            #expect(source?.absoluteString == "https://example.com/article")
            let saved = try #require(try repository.fetchByID(id))
            #expect(saved.body.contains("ニュース本文"))
            let metadata = try #require(try repository.fetchAIPostGeneration(for: id))
            #expect(metadata.sources.last?.type == "news-reference")
            #expect(metadata.sources.last?.imageURL == image)
            #expect(metadata.sources.last?.excerpt == source?.absoluteString)
        }
    }
}
private struct NewsArticleClient: ReviewSummaryClient {
    func generateSummary(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse {
        .init(text: "ニュース本文", provider: "test", model: "test", citedURLs: [URL(string: "https://example.com/article")!])
    }
}
