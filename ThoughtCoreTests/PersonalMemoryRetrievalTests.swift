import Foundation
import Testing
@testable import ThoughtCore

@Suite("確認済み記憶の関連取得")
struct PersonalMemoryRetrievalTests {
    private let now = Date(timeIntervalSince1970: 1_000_000)
    private func memory(_ title: String, body: String, at date: Date, personaID: UUID? = nil, status: KnowledgeDraftReviewStatus = .approved) -> KnowledgeDraft {
        .init(title: title, type: .memory, project: PersonalMemory.project, source: .manual,
              createdAt: date, body: body, reviewStatus: status, provenance: .init(personaID: personaID))
    }

    @Test func olderRelevantMemoryIsIncludedBeforeTwelveRecentUnrelatedItems() throws {
        let actor = UUID()
        let old = memory("珈琲の好み", body: "自家焙煎の深煎りが好き", at: now.addingTimeInterval(-1000))
        let recent = (0..<20).map { memory("経理メモ\($0)", body: "帳簿番号\($0)", at: now.addingTimeInterval(-Double($0))) }
        let selected = PersonalMemory.selected(recent + [old], for: actor, query: "自家焙煎について教えて", asOf: now)
        #expect(selected.count == 12)
        #expect(selected.first?.id == old.id)
        let context = PersonalMemory.context(recent + [old], for: actor, query: "自家焙煎", asOf: now)
        let source = try #require(context.first)
        #expect(source.documentPath == "secondbrain-memory/" + old.id.uuidString)
        #expect(source.heading.contains("話題の文字列が一致"))
        #expect(source.relevance > 0)
        #expect(source.updated == old.updatedAt.ISO8601Format())
        #expect(source.excerpt == old.body)
    }

    @Test func retrievalScopeAndTimeCannotBeOverriddenByStrongTextMatches() throws {
        let owner = UUID(), other = UUID()
        let shared = memory("共通", body: "海辺の散歩が好き", at: now)
        let privateForOwner = memory("この人だけ", body: "海辺の散歩", at: now, personaID: owner)
        let privateForOther = memory("海辺の散歩", body: "海辺の散歩", at: now, personaID: other)
        let pending = memory("海辺の散歩", body: "海辺の散歩", at: now, status: .unreviewed)
        let rejected = memory("海辺の散歩", body: "海辺の散歩", at: now, status: .rejected)
        let future = memory("海辺の散歩", body: "海辺の散歩", at: now.addingTimeInterval(1))
        var updatedLater = memory("海辺の散歩", body: "後から確認した記憶", at: now.addingTimeInterval(-10))
        updatedLater.updatedAt = now.addingTimeInterval(1)
        var document = shared; document.type = .knowledge
        var wrongProject = shared; wrongProject.project = "別の資料"
        let all = [shared, privateForOwner, privateForOther, pending, rejected, future, updatedLater, document, wrongProject]
        let result = PersonalMemory.selected(all, for: owner, query: "海辺の散歩", asOf: now)
        #expect(Set(result.map(\.id)) == Set([shared.id, privateForOwner.id]))
        let paths = PersonalMemory.context(all, for: owner, query: "海辺の散歩", asOf: now).map(\.documentPath)
        #expect(!paths.contains("secondbrain-memory/" + privateForOther.id.uuidString))
    }

    @Test func greetingsUseRecentFallbackAndContextRemainsBounded() throws {
        let actor = UUID()
        let old = memory("古い", body: "昔の好み", at: now.addingTimeInterval(-20))
        let new = memory("新しい", body: String(repeating: "あ", count: 3000), at: now)
        let selected = PersonalMemory.selected([old, new], for: actor, query: "こんにちは。最近どう思う？", asOf: now)
        #expect(selected.first?.id == new.id)
        let context = PersonalMemory.context([old, new], for: actor, query: "", asOf: now)
        #expect(try #require(context.first).excerpt.count == PersonalMemory.maximumBodyLength)
        #expect(context.allSatisfy { $0.heading.contains("新しい確認済み記憶") })
        #expect(PersonalMemory.promptSection(context).contains("確認日の文脈"))
    }

    @Test func selectionSurvivesSQLiteReopenWithoutChangingStoredRecords() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let url = root.appendingPathComponent("test.sqlite3")
        let repository = try SQLiteThoughtRepository(databaseURL: url)
        let value = memory("旅の記憶", body: "旧市街の写真を撮った", at: now)
        try repository.saveKnowledgeDraft(value)
        let reopened = try SQLiteThoughtRepository(databaseURL: url)
        let records = try reopened.fetchKnowledgeDrafts()
        let selected = PersonalMemory.selected(records, for: UUID(), query: "旧市街の写真", asOf: now)
        #expect(selected == [value])
        #expect(try reopened.fetchKnowledgeDrafts() == records)
    }
}
