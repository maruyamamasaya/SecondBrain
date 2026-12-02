import Foundation
import Testing
@testable import ThoughtCore

@Test func mioManagementRefreshNeedsDirectRequestAndDoesNotUseQuotedInstructions() {
    for text in ["ミオ、再確認して", "状況をもう一度確認して", "最新の状況を確認してほしい"] {
        #expect(MioManagement.requestsRefresh(text))
    }
    for text in ["状況を教えて", "> 再確認して", "再確認しないで", "再確認は不要", "これは引用：再確認して"] {
        #expect(!MioManagement.requestsRefresh(text))
    }
}

@Test func mioManagementContextIsLimitedToMioAndNeverInventsUnavailableCounts() throws {
    let value = "{\"registeredPersonaCount\":26,\"checkedAt\":\"2026-11-23T04:00:00Z\"}"
    #expect(MioManagement.section(personaID: UUID(), context: value).isEmpty)
    let section = MioManagement.section(personaID: MioManagement.personaID, context: value)
    #expect(section.contains(value))
    #expect(section.contains("依頼受付は確認完了ではありません"))
    #expect(MioManagement.section(personaID: MioManagement.personaID, context: nil).contains("未取得"))
    #expect(!MioManagement.section(personaID: MioManagement.personaID, context: String(repeating:"x",count:32_001)).contains(String(repeating:"x",count:100)))
    let response = try JSONDecoder().decode(MioManagementResponse.self, from: Data("{\"context\":\"確認結果\",\"checkedAt\":\"日時\"}".utf8))
    #expect(response.context == "確認結果")
}

@Test func mioManagementSnapshotReachesTheActualReplyAndPostPrompt() throws {
    let persona = Persona(id: MioManagement.personaID, displayName: "ミオ", kind: .ai)
    let configuration = AIPersonaConfiguration(personaID: persona.id, role: "管理補助", instructions: "実際の状態を案内")
    let target = Thought(body: "状況を教えて")
    let context = AIReplyContext(entries: [.init(thought: target, author: Persona(displayName: "自分", kind: .human))], targetThoughtID: target.id, relations: [])
    let snapshot = "管理状態fixture：登録26人"
    let reply = try AIThoughtReplyPrompt.prepare(persona: persona, configuration: configuration, targetThought: target, userRequest: "返信", context: context, managementContext: snapshot)
    #expect(reply.request.prompt.contains(snapshot))
    let post = try AIPostPrompt.prepare(persona: persona, configuration: configuration, userRequest: "状況確認", managementContext: snapshot)
    #expect(post.request.prompt.contains(snapshot))
}
