import Foundation
import Testing
@testable import ThoughtCore

private actor BudgetClientSpy: ReviewSummaryClient {
    private(set) var requests: [ReviewSummaryRequest] = []
    func generateSummary(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse {
        requests.append(request)
        return .init(text: "結果", provider: "test", model: "test")
    }
}
private actor BudgetTransportSpy: ReviewSummaryGeneratingTransport {
    private(set) var calls = 0
    func generateContent(prompt: String, modelName: String, generationProfile: AIGenerationProfile) async throws -> String? {
        calls += 1
        return "結果"
    }
}
private final class BudgetUsageRepository: AIAPIUsageRepository, @unchecked Sendable {
    private let lock = NSLock()
    private var records: [AIAPIUsageRecord] = []
    func saveUsage(_ record: AIAPIUsageRecord) throws { lock.withLock { records.append(record) } }
    func fetchUsage(from start: Date?, to end: Date?) throws -> [AIAPIUsageRecord] { lock.withLock { records } }
}

@Suite("AI送信前の共通入力予算")
struct AIRequestInputBudgetTests {
    @Test(arguments: [AIGenerationProfile.concisePersona, .dailySummary, .knowledgeDraft, .reviewSummary, .weeklySummary, .weeklyPlan])
    func exactLimitAcceptedButOneExtraCharacterIsRejected(profile: AIGenerationProfile) throws {
        let budget = AIRequestInputBudget(profile: profile)
        let prompt = String(repeating: "あ", count: budget.maximumCharacters)
        try budget.validate(prompt)
        #expect(throws: ReviewSummaryServiceError.inputTooLarge) { try budget.validate(prompt + "あ") }
    }

    @Test func combiningCharactersCannotBypassByteLimit() throws {
        let prompt = "a" + String(repeating: "\u{0301}", count: 140_000)
        #expect(prompt.count == 1)
        #expect(throws: ReviewSummaryServiceError.inputTooLarge) {
            try AIRequestInputBudget(profile: .concisePersona).validate(prompt)
        }
    }

    @Test(arguments: [AIProvider.openAI, .gemini])
    func routingRejectsBeforeCallingAnyProviderAndPreservesAcceptedInput(provider: AIProvider) async throws {
        let gemini = BudgetClientSpy(), openAI = BudgetClientSpy()
        let client = ProviderRoutingReviewSummaryClient(gemini: gemini, openAI: openAI)
        let invalid = ReviewSummaryRequest(prompt: String(repeating: "x", count: 64_001), provider: provider, generationProfile: .concisePersona)
        await #expect(throws: ReviewSummaryServiceError.inputTooLarge) { try await client.generateSummary(invalid) }
        #expect(await gemini.requests.isEmpty)
        #expect(await openAI.requests.isEmpty)
        let valid = ReviewSummaryRequest(prompt: "  本人の原文と参照資料\n\n末尾  ", provider: provider, generationProfile: .concisePersona, webSearch: true)
        _ = try await client.generateSummary(valid)
        #expect(await (provider == .gemini ? gemini.requests : openAI.requests) == [valid])
    }

    @Test func directFirebaseClientAlsoRejectsBeforeTransport() async {
        let transport = BudgetTransportSpy()
        let client = FirebaseReviewSummaryClient(transport: transport)
        let request = ReviewSummaryRequest(prompt: String(repeating: "x", count: 128_001))
        await #expect(throws: ReviewSummaryServiceError.inputTooLarge) { try await client.generateSummary(request) }
        #expect(await transport.calls == 0)
    }

    @Test func recorderClassifiesLocalRejectionWithoutClientOrPersistenceCallback() async throws {
        let usage = BudgetUsageRepository(), client = BudgetClientSpy()
        let request = ReviewSummaryRequest(prompt: String(repeating: "x", count: 64_001), usageContext: .init(feature: .thoughtReply), generationProfile: .concisePersona)
        await #expect(throws: ReviewSummaryServiceError.inputTooLarge) {
            try await AIAPIUsageRecorder(repository: usage).call(client: client, request: request) { _ in
                Issue.record("予算超過で保存コールバックが呼ばれた")
                return "保存しない"
            }
        }
        #expect(await client.requests.isEmpty)
        let record = try #require(usage.fetchUsage(from: nil, to: nil).first)
        #expect(record.errorCategory == .inputTooLarge)
        #expect(record.inputTokens == nil && record.outputTokens == nil)
    }
}
