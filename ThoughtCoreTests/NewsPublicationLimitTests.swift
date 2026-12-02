import Foundation
import Testing
@testable import ThoughtCore

@Suite("保存済みニュースの日次上限")
struct NewsPublicationLimitTests {
    private func generation(_ thought: Thought, persona: Persona) -> AIPostGeneration {
        .init(thoughtID: thought.id, personaID: persona.id, userRequest: "ニュース", provider: "openai", model: "test", promptVersion: 1, generatedAt: thought.createdAt)
    }

    @Test func reopenAndStaleSchedulerCannotExceedLimitAndNextDayStartsFresh() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("test.sqlite3")
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        let persona = Persona(displayName: "ニュース", kind: .ai)
        try repository.createAIPersona(persona, configuration: .init(personaID: persona.id, role: "解説", instructions: "短く"))
        let day = try #require(Calendar.current.dateInterval(of: .day, for: Date()))
        let first = Thought(body: "保存済み", createdAt: day.start.addingTimeInterval(1))
        for index in 0..<19 {
            let thought = index == 0 ? first : Thought(body: "記事\(index)", createdAt: day.start.addingTimeInterval(Double(index + 1)))
            #expect(try repository.saveGeneratedNews(thought, authorPersonaID: persona.id, generation: generation(thought, persona: persona), source: URL(string: "https://example.com/\(index)")!))
        }
        let reopened = try SQLiteThoughtRepository(databaseURL: url)
        #expect(try reopened.publishedNewsCount(for: persona.id, during: day) == 19)
        let twentieth = Thought(body: "20件目", createdAt: day.start.addingTimeInterval(30))
        #expect(try repository.saveGeneratedNews(twentieth, authorPersonaID: persona.id, generation: generation(twentieth, persona: persona), source: URL(string: "https://example.com/20")!))
        let excess = Thought(body: "保存しない", createdAt: twentieth.createdAt)
        #expect(try !reopened.saveGeneratedNews(excess, authorPersonaID: persona.id, generation: generation(excess, persona: persona), source: URL(string: "https://example.com/21")!))
        #expect(try reopened.fetchByID(excess.id) == nil)
        #expect(try reopened.recentNewsSources(for: persona.id, limit: 30).count == 20)
        // 削除で生成枠が復活しない。UserDefaultsを失ってもDBの件数から復帰する。
        try repository.softDelete(id: first.id, at: twentieth.createdAt)
        let count = try reopened.publishedNewsCount(for: persona.id, during: day)
        #expect(count == 20)
        var emptyState = AutomaticNewsPostState()
        emptyState.reconcilePublications(count, on: twentieth.createdAt)
        #expect(emptyState.nextAttempt(on: twentieth.createdAt, calendar: .current) == day.end)
        let otherPersona = Persona(displayName: "別の担当", kind: .ai)
        try repository.createAIPersona(otherPersona, configuration: .init(personaID: otherPersona.id, role: "解説", instructions: "短く"))
        let otherPost = Thought(body: "別の人の1件目", createdAt: twentieth.createdAt)
        #expect(try reopened.saveGeneratedNews(otherPost, authorPersonaID: otherPersona.id, generation: generation(otherPost, persona: otherPersona), source: URL(string: "https://example.com/other")!))
        #expect(try reopened.publishedNewsCount(for: otherPersona.id, during: day) == 1)
        let tomorrow = try #require(Calendar.current.dateInterval(of: .day, for: day.end))
        #expect(try reopened.publishedNewsCount(for: persona.id, during: tomorrow) == 0)
        let next = Thought(body: "翌日", createdAt: tomorrow.start)
        #expect(try reopened.saveGeneratedNews(next, authorPersonaID: persona.id, generation: generation(next, persona: persona), source: URL(string: "https://example.com/next")!))
        #expect(try reopened.publishedNewsCount(for: persona.id, during: tomorrow) == 1)
    }

    @Test func failedSaveDoesNotConsumeCountAndMemoryMatchesPersistence() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let repositories: [any AIPersonaRepository & ThoughtRepository] = [
            try SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("test.sqlite3")), MemoryThoughtRepository()
        ]
        let day = try #require(Calendar.current.dateInterval(of: .day, for: Date()))
        for repository in repositories {
            let persona = Persona(displayName: "担当", kind: .ai)
            try repository.createAIPersona(persona, configuration: .init(personaID: persona.id, role: "担当", instructions: "説明"))
            let thought = Thought(body: "本文", createdAt: day.start)
            let invalid = AIPostGeneration(thoughtID: UUID(), personaID: persona.id, userRequest: "", provider: "test", model: "test", promptVersion: 1, generatedAt: thought.createdAt)
            #expect(throws: (any Error).self) {
                try repository.saveGeneratedNews(thought, authorPersonaID: persona.id, generation: invalid, source: URL(string: "https://example.com/valid")!)
            }
            #expect(try repository.publishedNewsCount(for: persona.id, during: day) == 0)
            #expect(try repository.recentNewsSources(for: persona.id, limit: 1).isEmpty)
            #expect(try repository.saveGeneratedNews(thought, authorPersonaID: persona.id, generation: generation(thought, persona: persona), source: URL(string: "https://example.com/valid")!))
            #expect(try repository.publishedNewsCount(for: persona.id, during: day) == 1)
            #expect(try repository.publishedNewsCount(for: UUID(), during: day) == 0)
        }
    }
}
