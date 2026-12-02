import Foundation
import Testing
@testable import ThoughtCore

@Suite("生成・写真・会話・復元の複合回帰")
struct WorkspaceRestoreIntegrationTests {
    @Test func restorePreservesPublishedContentAndNeverRegeneratesAI() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let sourceURL = root.appendingPathComponent("source/db.sqlite3")
        let files = root.appendingPathComponent("Files")
        let targetSupport = root.appendingPathComponent("restored")
        let targetURL = targetSupport.appendingPathComponent("db.sqlite3")
        let client = RestoreCountingClient()
        let repository = try SQLiteThoughtRepository(databaseURL: sourceURL)
        let persona = Persona(displayName: "相棒", handle: "restore_partner", kind: .ai)
        let configuration = AIPersonaConfiguration(personaID: persona.id, role: "対話", instructions: "簡潔に")
        try repository.createAIPersona(persona, configuration: configuration)
        let jpeg = Data([0xFF, 0xD8, 0xFF, 0x00])
        let human = Thought(body: "写真と一緒に記録する")
        try repository.create(human, authorPersonaID: Persona.defaultHumanID, mentions: [], photoJPEGs: [jpeg, jpeg])
        _ = try repository.addTag(named: "暮らし・心身/記録", to: human.id)
        try repository.setBookmarked(true, thoughtID: human.id, at: human.createdAt)

        // Preparing and generating a draft must not publish anything.
        let preview = try AIPostPrompt.prepare(persona: persona, configuration: configuration, userRequest: "今日の気づき")
        #expect(await client.calls == 0)
        let generator = GenerateAIPost(client: client, repository: repository)
        let draft = try await generator.generateDraft(preview: preview)
        #expect(try repository.fetchTimeline().map(\.id) == [human.id])
        let post = try generator.publish(draft: draft)
        try repository.attachGeneratedThoughtPhotos([jpeg], id: post.id)
        let reply = try #require(try repository.createHumanReply(body: "その考えを試してみる", targetThoughtID: post.id, mentionedPersonaID: persona.id, now: Date(), thoughtID: UUID(), relationID: UUID()))
        let context = try repository.loadAIReplyContext(targetThoughtID: reply.id, maximumEntries: AIThoughtReplyPrompt.maximumContextEntries)
        let storedReply = try #require(try repository.fetchByID(reply.id))
        let storedPersona = try #require(try repository.fetchActiveAIReplyPersona(id: persona.id))
        let replyPreview = try AIThoughtReplyPrompt.prepare(persona: storedPersona, configuration: configuration, targetThought: storedReply, userRequest: "返信して", context: context)
        let replyGenerator = GenerateAIThoughtReply(client: client, repository: repository)
        let replyDraft = try await replyGenerator.generate(preview: replyPreview)
        #expect(try repository.fetchAIReplies(to: reply.id).isEmpty)
        let aiReply = try replyGenerator.publish(draft: replyDraft)

        // A deleted news post still occupies its publication ledger entry after restore.
        let news = Thought(body: "保存されたニュース")
        let newsSource = URL(string: "https://example.com/news/restore")!
        let newsGeneration = AIPostGeneration(thoughtID: news.id, personaID: persona.id, userRequest: "ニュース", provider: "test", model: "restore-model", promptVersion: 1, generatedAt: news.createdAt)
        #expect(try repository.saveGeneratedNews(news, authorPersonaID: persona.id, generation: newsGeneration, source: newsSource))
        let deletionDate = Date(timeIntervalSince1970: 1_795_000_000)
        #expect(try repository.softDelete(id: news.id, at: deletionDate))
        let beforeBackup = try repository.fetchAll()
        let postMetadata = try repository.fetchAIPostGeneration(for: post.id)
        let replyMetadata = try repository.fetchAIPostGeneration(for: aiReply.id)
        let visibleIDs = Set(try repository.fetchTimeline().map(\.id))
        let backup = ExternalBackupService(repository: repository, appVersion: "test", buildVersion: "1")
        _ = try backup.createBackup(in: files)
        let generation = files.appendingPathComponent("AiText Backup/latest")
        // Neither later source edits nor pre-existing destination records belong to this backup.
        try repository.create(Thought(body: "バックアップ後の投稿"))
        #expect(try repository.softDelete(id: human.id, at: Date()))
        do {
            let destination = try SQLiteThoughtRepository(databaseURL: targetURL)
            try destination.create(Thought(body: "復元前の置換対象"))
            try destination.flushRollingBackup()
        }
        _ = try RestoreCoordinator.stageRestore(from: generation, applicationSupportDirectory: targetSupport)
        #expect(try RestoreCoordinator.applyPendingRestoreIfNeeded(databaseURL: targetURL, applicationSupportDirectory: targetSupport))
        #expect(try !RestoreCoordinator.applyPendingRestoreIfNeeded(databaseURL: targetURL, applicationSupportDirectory: targetSupport))
        let restored = try SQLiteThoughtRepository(databaseURL: targetURL)
        #expect(try restored.fetchAll() == beforeBackup)
        #expect(Set(try restored.fetchTimeline().map(\.id)) == visibleIDs)
        #expect(try restored.fetchPersona(for: post.id)?.id == persona.id)
        #expect(try restored.fetchAIPostGeneration(for: post.id) == postMetadata)
        #expect(try restored.fetchAIPostGeneration(for: aiReply.id) == replyMetadata)
        #expect(try restored.fetchReplyTargets(for: [reply.id, aiReply.id]) == [reply.id: post.id, aiReply.id: reply.id])
        #expect(try restored.fetchThoughtPhotos(id: human.id).map(\.jpeg) == [jpeg, jpeg])
        #expect(try restored.fetchThoughtPhotos(id: human.id).allSatisfy { !$0.isGenerated })
        #expect(try restored.fetchThoughtPhotos(id: post.id).map(\.jpeg) == [jpeg])
        #expect(try restored.fetchThoughtPhotos(id: post.id).allSatisfy(\.isGenerated))
        #expect(try restored.fetchTags(for: human.id).map(\.name) == ["暮らし・心身/記録"])
        #expect(try restored.fetchBookmarkedThoughts().map(\.id) == [human.id])
        #expect(try restored.fetchByID(news.id)?.deletedAt == deletionDate)
        let day = try #require(Calendar.current.dateInterval(of: .day, for: news.createdAt))
        #expect(try restored.publishedNewsCount(for: persona.id, during: day) == 1)
        let duplicate = Thought(body: "再投稿しない")
        let duplicateMetadata = AIPostGeneration(thoughtID: duplicate.id, personaID: persona.id, userRequest: "ニュース", provider: "test", model: "restore-model", promptVersion: 1, generatedAt: duplicate.createdAt)
        #expect(try !restored.saveGeneratedNews(duplicate, authorPersonaID: persona.id, generation: duplicateMetadata, source: newsSource))
        #expect(try restored.fetchByID(duplicate.id) == nil)
        let restoredReplies = GenerateAIThoughtReply(client: client, repository: restored)
        await #expect(throws: AIPostError.duplicateReply) {
            try await restoredReplies.generate(preview: replyPreview)
        }
        #expect(await client.calls == 2)
        try repository.flushRollingBackup()
        try restored.flushRollingBackup()
    }
}

private actor RestoreCountingClient: ReviewSummaryClient {
    private(set) var calls = 0
    func generateSummary(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse {
        calls += 1
        return .init(text: "保存した考えを次の行動につなげます。", provider: "test", model: "restore-model")
    }
}
