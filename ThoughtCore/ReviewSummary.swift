import Foundation

public struct ReviewSummary: Identifiable, Equatable, Sendable {
    public let id: UUID
    public let periodStart: Date
    public let periodEnd: Date
    public let content: String
    public let createdAt: Date
    public let provider: String
    public let model: String
    public let promptVersion: Int
    public let thoughtCount: Int

    public init(
        id: UUID = UUID(),
        periodStart: Date,
        periodEnd: Date,
        content: String,
        createdAt: Date = Date(),
        provider: String,
        model: String,
        promptVersion: Int,
        thoughtCount: Int
    ) {
        self.id = id
        self.periodStart = periodStart
        self.periodEnd = periodEnd
        self.content = content
        self.createdAt = createdAt
        self.provider = provider
        self.model = model
        self.promptVersion = promptVersion
        self.thoughtCount = thoughtCount
    }
}

public protocol ReviewSummaryRepository: Sendable {
    func save(_ summary: ReviewSummary) throws
    func fetchSummary(id: UUID) throws -> ReviewSummary?
    func fetchSummaries(from startDate: Date, to endDate: Date) throws -> [ReviewSummary]
    /// Deletes exactly one derived summary by its unique identifier.
    @discardableResult func deleteSummary(id: UUID) throws -> Bool
}

public struct ReviewSummaryRequest: Equatable, Sendable {
    public let prompt: String
    public let usageContext: AIAPIUsageContext?
    public let provider: AIProvider
    public let generationProfile: AIGenerationProfile
    public let model: String?
    public let webSearch: Bool

    public init(
        prompt: String,
        usageContext: AIAPIUsageContext? = nil,
        provider: AIProvider = .openAI,
        generationProfile: AIGenerationProfile = .reviewSummary,
        model: String? = nil,
        webSearch: Bool = false
    ) {
        self.prompt = prompt
        self.usageContext = usageContext
        self.provider = provider
        self.generationProfile = generationProfile
        self.model = model
        self.webSearch = webSearch
    }
}

/// モデルのtoken上限とは別の、送信前に適用するアプリ共通の入力予算。
/// 超過時は本文・参照資料を黙って切り捨てず、通信前に中止する。
public struct AIRequestInputBudget: Equatable, Sendable {
    public let maximumCharacters: Int
    public let maximumUTF8Bytes: Int

    public init(profile: AIGenerationProfile) {
        switch profile {
        case .concisePersona, .weeklyPlan: maximumCharacters = 64_000
        case .dailySummary, .knowledgeDraft, .reviewSummary, .weeklySummary: maximumCharacters = 128_000
        }
        maximumUTF8Bytes = maximumCharacters * 4
    }

    public func validate(_ prompt: String) throws {
        guard prompt.utf8.count <= maximumUTF8Bytes, prompt.count <= maximumCharacters else {
            throw ReviewSummaryServiceError.inputTooLarge
        }
    }
}

public extension ReviewSummaryRequest {
    var inputBudget: AIRequestInputBudget { .init(profile: generationProfile) }
    func validateInputBudget() throws { try inputBudget.validate(prompt) }
}

public struct ReviewSummaryPreview: Identifiable, Equatable, Sendable {
    public let id: UUID
    public let interval: DateInterval
    public let thoughts: [Thought]
    public let request: ReviewSummaryRequest

    public init(
        id: UUID = UUID(),
        interval: DateInterval,
        thoughts: [Thought],
        request: ReviewSummaryRequest
    ) {
        self.id = id
        self.interval = interval
        self.thoughts = thoughts
        self.request = request
    }

    public var thoughtCount: Int { thoughts.count }
    public var payloadCharacterCount: Int { request.prompt.count }
    public var thoughtCharacterCount: Int { thoughts.reduce(0) { $0 + $1.body.count } }
}

public struct ReviewSummaryResponse: Equatable, Sendable {
    public let text: String
    public let provider: String
    public let model: String
    public let tokenUsage: AIAPITokenUsage?
    public let citedURLs: [URL]

    public init(text: String, provider: String, model: String, tokenUsage: AIAPITokenUsage? = nil, citedURLs: [URL] = []) {
        self.text = text
        self.provider = provider
        self.model = model
        self.tokenUsage = tokenUsage
        self.citedURLs = citedURLs
    }
}

public protocol ReviewSummaryClient: Sendable {
    func generateSummary(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse
}

public enum AIProvider: String, Codable, CaseIterable, Identifiable, Sendable {
    case gemini = "firebase-ai-logic"
    case openAI = "openai"

    public var id: String { rawValue }
    public var displayName: String {
        switch self {
        case .gemini: "Gemini"
        case .openAI: "OpenAI"
        }
    }
    public var defaultModel: String {
        switch self {
        case .gemini: ReviewSummaryAIConfiguration.geminiModelName
        case .openAI: ReviewSummaryAIConfiguration.openAIModelName
        }
    }
}

public enum AIReasoningEffort: String, Equatable, Sendable {
    case low
    case medium
}

public enum AIGenerationProfile: String, Equatable, Sendable {
    case concisePersona
    case dailySummary
    case knowledgeDraft
    case reviewSummary
    case weeklySummary
    case weeklyPlan

    public var reasoningEffort: AIReasoningEffort {
        switch self {
        case .concisePersona, .weeklyPlan: .low
        case .dailySummary, .knowledgeDraft, .reviewSummary, .weeklySummary: .medium
        }
    }

    public var maxOutputTokens: Int {
        switch self {
        case .concisePersona: 8_192
        case .reviewSummary: 2_048
        case .knowledgeDraft: 4_096
        case .dailySummary: 8_192
        case .weeklySummary: 8_192
        case .weeklyPlan: 4_096
        }
    }
}

public enum ReviewSummaryAIConfiguration {
    public static let providerName = AIProvider.gemini.rawValue
    public static let modelName = geminiModelName
    public static let geminiModelName = "gemini-3.7-flash"
    public static let openAIModelName = "gpt-5.6-luna"
    public static let weeklyReviewModelName = "gpt-5.6-terra"
}

public enum ReviewSummaryServiceError: Error, LocalizedError, Equatable, Sendable {
    case firebaseNotConfigured
    case openAIKeyMissing
    case openAIAuthentication
    case appCheck
    case rateLimited
    case inputTooLarge
    case network
    case api

    public var errorDescription: String? {
        switch self {
        case .firebaseNotConfigured:
            "Firebaseが未設定です。GoogleService-Info.plistとFirebase設定を確認してください。"
        case .openAIKeyMissing:
            "OpenAI API keyが未設定です。設定画面からKeychainへ保存してください。"
        case .openAIAuthentication:
            "OpenAI API keyを認証できませんでした。キーを確認または再発行してください。"
        case .appCheck:
            "App Checkを確認できませんでした。設定またはDebug tokenを確認してください。"
        case .inputTooLarge:
            "送信内容が上限を超えています。対象期間・依頼文・参照資料を減らしてください。原文は変更していません。"
        case .rateLimited:
            "AI要約の利用上限に達しました。時間をおいて再試行してください。"
        case .network:
            "ネットワークに接続できません。通信状態を確認してください。"
        case .api:
            "AIサービスでエラーが発生しました。時間をおいて再試行してください。"
        }
    }

    public static func classify(domain: String, code: Int, description: String) -> Self {
        let domain = domain.lowercased()
        let description = description.lowercased()
        if domain.contains("appcheck") || description.contains("app check") ||
            description.contains("appcheck") || description.contains("attest") {
            return .appCheck
        }
        if code == 429 || description.contains("resource_exhausted") ||
            description.contains("quota") || description.contains("rate limit") {
            return .rateLimited
        }
        if domain == NSURLErrorDomain.lowercased() {
            return .network
        }
        if description.contains("googleservice-info") ||
            description.contains("firebase app has not been configured") {
            return .firebaseNotConfigured
        }
        return .api
    }
}

public struct ProviderRoutingReviewSummaryClient: ReviewSummaryClient {
    private let gemini: any ReviewSummaryClient
    private let openAI: any ReviewSummaryClient

    public init(gemini: any ReviewSummaryClient, openAI: any ReviewSummaryClient) {
        self.gemini = gemini
        self.openAI = openAI
    }

    public func generateSummary(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse {
        try request.validateInputBudget()
        return try await route(request)
    }

    private func route(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse {
        switch request.provider {
        case .gemini: try await gemini.generateSummary(request)
        case .openAI: try await openAI.generateSummary(request)
        }
    }
}

public protocol ReviewSummaryGeneratingTransport: Sendable {
    func generateContent(
        prompt: String,
        modelName: String,
        generationProfile: AIGenerationProfile
    ) async throws -> String?
}

/// Provider-independent client logic around the Firebase AI Logic transport.
/// The transport is the only layer that imports the Firebase SDK.
public struct FirebaseReviewSummaryClient: ReviewSummaryClient {
    private let transport: any ReviewSummaryGeneratingTransport
    public let modelName: String

    public init(
        transport: any ReviewSummaryGeneratingTransport,
        modelName: String = ReviewSummaryAIConfiguration.modelName
    ) {
        self.transport = transport
        self.modelName = modelName
    }

    public func generateSummary(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse {
        try request.validateInputBudget()
        guard let text = try await transport.generateContent(
            prompt: request.prompt,
            modelName: modelName,
            generationProfile: request.generationProfile
        ) else {
            throw ReviewSummaryError.emptyResponse
        }
        return ReviewSummaryResponse(
            text: text,
            provider: ReviewSummaryAIConfiguration.providerName,
            model: modelName
        )
    }
}

public struct UnavailableReviewSummaryClient: ReviewSummaryClient {
    public let error: ReviewSummaryServiceError

    public init(error: ReviewSummaryServiceError) {
        self.error = error
    }

    public func generateSummary(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse {
        throw error
    }
}

public enum ReviewSummaryError: Error, LocalizedError, Equatable {
    case noThoughts
    case emptyResponse
    case stalePreview

    public var errorDescription: String? {
        switch self {
        case .noThoughts: "要約する投稿がありません。"
        case .emptyResponse: "AIから要約文を取得できませんでした。"
        case .stalePreview: "確認後に投稿が変更されました。"
        }
    }
}

public enum ReviewSummaryPrompt {
    public static let version = 1

    /// Only Thought bodies are included as user data. UUIDs, database metadata,
    /// app state, relation data, and other internal information are omitted.
    public static func make(thoughts: [Thought]) throws -> String {
        guard !thoughts.isEmpty else { throw ReviewSummaryError.noThoughts }
        let bodies = thoughts.enumerated().map { index, thought in
            "\(index + 1). \(thought.body)"
        }.joined(separator: "\n")
        return """
        以下は利用者が選択した期間の短いメモです。記載内容だけを根拠に、日本語で簡潔に要約してください。
        推測で個人情報を補わず、診断や断定を避けてください。
        次の3項目を各1〜3文で出力してください。

        主な話題:
        流れ:
        気づき:

        メモ（古い順）:
        \(bodies)
        """
    }
}

public struct PrepareReviewSummary: Sendable {
    private let repository: any ThoughtRepository

    public init(repository: any ThoughtRepository) {
        self.repository = repository
    }

    /// Fetches the active Thoughts for the exact Review interval and freezes the
    /// final request used by both the preview screen and the AI submission.
    public func callAsFunction(interval: DateInterval) throws -> ReviewSummaryPreview {
        let thoughts = try repository.fetchThoughts(from: interval.start, to: interval.end)
        let prompt = try ReviewSummaryPrompt.make(thoughts: thoughts)
        return ReviewSummaryPreview(
            interval: interval,
            thoughts: thoughts,
            request: ReviewSummaryRequest(prompt: prompt, generationProfile: .reviewSummary)
        )
    }
}

public struct ValidateReviewSummaryPreview: Sendable {
    private let repository: any ThoughtRepository

    public init(repository: any ThoughtRepository) {
        self.repository = repository
    }

    public func callAsFunction(_ preview: ReviewSummaryPreview) throws {
        let current = try repository.fetchThoughts(
            from: preview.interval.start,
            to: preview.interval.end
        )
        guard current == preview.thoughts else { throw ReviewSummaryError.stalePreview }
    }
}

public struct GenerateReviewSummary: Sendable {
    private let client: any ReviewSummaryClient
    private let repository: any ReviewSummaryRepository

    public init(client: any ReviewSummaryClient, repository: any ReviewSummaryRepository) {
        self.client = client
        self.repository = repository
    }

    public func callAsFunction(
        preview: ReviewSummaryPreview,
        now: Date = Date()
    ) async throws -> ReviewSummary {
        guard !preview.thoughts.isEmpty else { throw ReviewSummaryError.noThoughts }
        let response = try await client.generateSummary(preview.request)
        let content = response.text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !content.isEmpty else { throw ReviewSummaryError.emptyResponse }
        let summary = ReviewSummary(
            periodStart: preview.interval.start,
            periodEnd: preview.interval.end,
            content: content,
            createdAt: now,
            provider: response.provider,
            model: response.model,
            promptVersion: ReviewSummaryPrompt.version,
            thoughtCount: preview.thoughtCount
        )
        try repository.save(summary)
        return summary
    }
}

public struct MockReviewSummaryClient: ReviewSummaryClient, @unchecked Sendable {
    public var result: Result<ReviewSummaryResponse, Error>

    public init(text: String = "主な話題: 日々のThoughtの振り返り\n\n流れ: 記録を重ねながら、次の行動を考えています。\n\n気づき: 小さな変化を継続して見返すことが役立ちそうです。") {
        result = .success(.init(text: text, provider: "mock", model: "mock-review-summary-v1"))
    }

    public init(error: Error) {
        result = .failure(error)
    }

    public init(response: ReviewSummaryResponse) {
        result = .success(response)
    }

    public func generateSummary(_ request: ReviewSummaryRequest) async throws -> ReviewSummaryResponse {
        try result.get()
    }
}
