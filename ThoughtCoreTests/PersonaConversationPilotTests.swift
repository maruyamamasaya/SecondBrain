import Foundation
import Testing
@testable import ThoughtCore

@Test func pilotRetrievesRelatedPastHumanExchangesWithoutLeakingOtherPeopleOrDeletedPosts() throws {
    let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    defer { try? FileManager.default.removeItem(at: directory) }
    let repository = try SQLiteThoughtRepository(databaseURL: directory.appendingPathComponent("test.sqlite3"))
    let pilotID = UUID(uuidString: "BE209FBD-469E-4B4D-BFF4-3D20945A343C")!
    let pilot = Persona(id: pilotID, displayName: "ミオ", kind: .ai)
    let other = Persona(displayName: "別の人物", kind: .ai)
    for persona in [pilot, other] {
        try repository.createAIPersona(persona, configuration: .init(personaID: persona.id, role: "相棒", instructions: "自然に"))
    }
    let now = Date()
    let question = Thought(body: "家族アルバムの設計を考えている", createdAt: now.addingTimeInterval(-200))
    try repository.create(question)
    func reply(_ persona: Persona, to target: Thought, body: String) throws -> Thought {
        let thought = Thought(body: body, createdAt: now.addingTimeInterval(-100))
        try repository.saveGeneratedReply(thought, authorPersonaID: persona.id, targetThoughtID: target.id,
            generation: .init(thoughtID: thought.id, personaID: persona.id, userRequest: "返信", provider: "openai", model: "test", promptVersion: 1, generatedAt: thought.createdAt, kind: .reply, replyTargetThoughtID: target.id), relationID: UUID())
        return thought
    }
    let expected = try reply(pilot, to: question, body: "写真を見返したくなる入口が気になる")
    _ = try reply(other, to: question, body: "他の人物の非共有会話")
    _ = try reply(pilot, to: expected, body: "AI同士の会話")
    let candidates = try repository.fetchPastExchanges(personaID: pilotID, before: now)
    #expect(candidates.map(\.reply.id) == [expected.id])
    let selected = PersonaPastExchange.select(candidates, query: "@mio_aicreater 家族アルバムを改良したい", excluding: [], before: now)
    #expect(selected.count == 1)
    #expect(PersonaPastExchange.select(candidates, query: "こんにちは", excluding: [], before: now).isEmpty)
    #expect(PersonaPastExchange.select(candidates, query: question.body, excluding: [question.id], before: now).isEmpty)
    #expect(try repository.fetchPastExchanges(personaID: pilotID, before: question.createdAt).isEmpty)
    _ = try repository.softDelete(id: question.id, at: now)
    #expect(try repository.fetchPastExchanges(personaID: pilotID, before: now).isEmpty)
}

@Test func pilotPromptUsesGroundedDatedHistoryAndKeepsOtherPersonasUnchanged() throws {
    let persona = Persona(id: UUID(uuidString: "BE209FBD-469E-4B4D-BFF4-3D20945A343C")!, displayName: "ミオ", kind: .ai)
    let target = Thought(body: "家族アルバムの続きを考えたい")
    let question = Thought(body: "家族アルバムは作った", createdAt: Date(timeIntervalSince1970: 100))
    let reply = Thought(body: "見返す入口が気になる", createdAt: Date(timeIntervalSince1970: 101))
    let context = AIReplyContext(entries: [.init(thought: target, author: Persona(displayName: "自分", kind: .human))], targetThoughtID: target.id, relations: [])
    let preview = try AIThoughtReplyPrompt.prepare(persona: persona, configuration: .init(personaID: persona.id, role: "創作", instructions: "提案する"), targetThought: target, userRequest: "返信", context: context, pastExchanges: [.init(question: question, reply: reply)])
    #expect(preview.request.prompt.contains("毎回の義務ではない"))
    #expect(preview.request.prompt.contains(question.id.uuidString))
    #expect(preview.request.prompt.contains("1970-01-01"))
    #expect(preview.request.prompt.contains("昔の希望・計画を現在の事実と断定しない"))
    #expect(PersonaConversationPilot.guidance(for: UUID()).isEmpty)
}

@Test func pilotDoesNotRecallUnrelatedConversationsBecauseOfRepeatedGreetings() {
    let old = PersonaPastExchange(question: Thought(body: "最近どうしている？こんにちは", createdAt: Date(timeIntervalSince1970: 100)), reply: Thought(body: "ここにいるよ", createdAt: Date(timeIntervalSince1970: 101)))
    #expect(PersonaPastExchange.select([old], query: "@mio_aicreater 最近どうしている？こんにちは", excluding: [], before: Date()).isEmpty)
}
