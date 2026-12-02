import AuthenticationServices
import Combine
import CryptoKit
import Foundation
import Security
import UIKit

/// 公開設定だけを保持。APIキー・AWS credentialはアプリへ配布しない。
struct CloudConfiguration {
    let apiURL: URL
    let loginURL: URL
    let clientID: String
    static let callback = "port-secondbrain://oauth/callback"
    static var deployed: CloudConfiguration? {
        guard let url = Bundle.main.url(forResource: "CloudConfiguration", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let values = try? JSONDecoder().decode([String: String].self, from: data),
              let api = values["ApiUrl"].flatMap(URL.init(string:)), api.scheme == "https",
              let login = values["LoginDomain"].flatMap(URL.init(string:)), login.scheme == "https",
              let id = values["AppClientId"], !id.isEmpty else { return nil }
        return CloudConfiguration(apiURL: api, loginURL: login, clientID: id)
    }
}

struct CloudFollowState: Codable { let following: Bool }

struct CloudPersona: Codable, Sendable {
    let id: UUID
    let name: String
    let instructions: String
    let topics: String
    let enabled: Bool
    let revision: Int
    let archive: String?
    var documentIds: [String]? = nil
    var externalSearchEnabled: Bool? = nil
    var externalSearchTopics: String? = nil
    var externalSearchDomains: [String]? = nil
    var externalSearchMode: String? = nil
    var youtubeSettings: CloudYouTubeSettings? = nil
    var accountRole: String? = nil
    var groupId: String? = nil
    var newsEntities: [String]? = nil
    var icon: CloudPersonaIconReference? = nil
    var syncToken: String? = nil
    var headerTemplateId: String? = nil

    var roleLabel: String {
        switch accountRole {
        case "groupOfficial": return "グループ公式窓口"
        case "individual": return "個人"
        case "editorial": return "情報編集"
        case "bot": return "bot（定時情報）"
        default: return "従来の人物設定"
        }
    }
}
struct CloudYouTubeSettings: Codable, Sendable {
    let channelIds: [String]
    let maxAgeHours: Int
    let minViews: Int
    let includeTerms: [String]
    let excludeTerms: [String]
}
struct CloudDocument: Decodable, Identifiable {
    let id: String
    let title: String
    let sourcePath: String
}
struct CloudDocumentList: Decodable { let items: [CloudDocument] }
struct CloudPersonaSourceSettings: Encodable {
    let revision: Int
    let documentIds: [String]
    let externalSearchEnabled: Bool
    let externalSearchTopics: String
    let externalSearchDomains: [String]
}
struct CloudPersonaList: Decodable { let items: [CloudPersona] }
struct CloudPersonaIconReference: Codable, Sendable {
    let sha256: String
    let byteCount: Int
    let mimeType: String
    var isValid: Bool {
        sha256.count == 64 && sha256.allSatisfy { "0123456789abcdef".contains($0) }
            && (3...256 * 1024).contains(byteCount) && mimeType == "image/jpeg"
    }
}
struct CloudPersonaIconPayload: Decodable {
    let sha256: String
    let byteCount: Int
    let mimeType: String
    let jpeg: String
}
struct CloudPersonaSyncManifest: Decodable {
    struct Entry: Decodable { let id: UUID; let revision: Int; let icon: CloudPersonaIconReference?; let syncToken: String? }
    let protocolVersion: Int?
    let items: [Entry]
}
struct CloudPersonaSyncBatch: Decodable { let protocolVersion: Int; let items: [CloudPersona] }

struct CloudPostPage: Decodable {
    let items: [CloudPost]
    let after: String
    let hasMore: Bool
}

/// 秘密値・投稿本文を含まない読み取り専用の運用snapshot。
struct CloudOperationalSummary: Decodable {
    struct Costs: Decodable {
        struct Service: Decodable { let name: String; let amount: String }
        let state: String
        let amount: String?
        let currency: String?
        let month: String?
        let checkedAt: String?
        let services: [Service]?
        var amountLabel: String {
            if state == "notFetched" { return "まだ取得していません" }
            guard state == "ok", let amount, let number = Double(amount), currency == "USD" else { return "取得できません" }
            return String(format: "$%.4f USD", abs(number) < 0.00005 ? 0 : number)
        }
    }
    let costs: Costs?

    struct News: Decodable {
        let enabled: Bool
        let source: String
        let intervalHours: Int
        let lastCheckedAt: String?
        let state: String
        let itemCount: Int
        var title: String {
            guard enabled else { return "停止中" }
            switch state {
            case "ok": return "取得成功"
            case "failed": return "取得失敗・次回再確認"
            case "checking": return "取得中"
            default: return "初回取得待ち"
            }
        }
    }
    struct Job: Decodable {
        let state: String
        let createdAt: String?
        let finishedAt: String?
        let errorCode: String?
        var title: String {
            switch state {
            case "posted": return "投稿済み"
            case "running": return "処理中（完了未確認）"
            case "failed": return "失敗"
            case "skipped": return "話題なし・見送り"
            case "repeated": return "類似する投稿のため見送り"
            case "cancelled": return "設定変更により中止"
            default: return "未確認"
            }
        }
    }
    let checkedAt: String
    let date: String
    let enabled: Bool
    let dailyLimit: Int
    let model: String
    let keyConfigured: Bool
    let attempts: Int
    let posted: Int
    let personaCount: Int
    let activePersonaCount: Int
    let documentCount: Int
    let lastDocumentUpdatedAt: String?
    let lastPostAt: String?
    let lastJob: Job?
    let news: News?

    static func dateLabel(_ raw: String?) -> String {
        guard let raw, !raw.isEmpty else { return "記録なし" }
        let parser = ISO8601DateFormatter()
        parser.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        let fractional = parser.date(from: raw)
        parser.formatOptions = [.withInternetDateTime]
        guard let date = fractional ?? parser.date(from: raw) else { return "日時未確認" }
        return date.formatted(.dateTime.month().day().hour().minute().locale(Locale(identifier: "ja_JP")))
    }
}

enum CloudConnectionError: LocalizedError {
    case unavailable, login, sessionLocked, expired, rejected(Int), conflict, invalid
    var errorDescription: String? {
        switch self {
        case .unavailable: return "クラウドの公開設定がありません。構築済み設定でアプリをビルドしてください。"
        case .sessionLocked: return "端末のロック中は認証情報を読み出せません。ロック解除後にもう一度更新してください。"
        case .expired: return "クラウドのログイン期限が切れました。再ログインしてください。端末のデータは保持しています。"
        case .login: return "クラウドへログインしてください。端末の自動投稿は再開しません。"
        case .rejected(let status): return "クラウドとの通信に失敗しました（HTTP \(status)）。後で同期し直してください。"
        case .conflict: return "AIがクラウド側でも変更されています。設定を確認してください。端末の内容は保持しています。"
        case .invalid: return "クラウドの応答を確認できませんでした。端末のデータは保持しています。"
        }
    }
}

@MainActor
final class CloudConnection: NSObject, ObservableObject, ASWebAuthenticationPresentationContextProviding {
    @Published private(set) var signedIn = false {
        didSet { if !signedIn { personaFollows.removeAll(); personaFollowVersions.removeAll(); personaFollowWrites.removeAll() } }
    }
    /// 一覧・プロフィールで共有するサーバー確認済みの状態。未取得と未フォローを区別する。
    @Published private(set) var personaFollows: [UUID: Bool] = [:]
    private var personaFollowVersions: [UUID: UUID] = [:]
    private var personaFollowWrites: Set<UUID> = []
    func personaFollowVersion(for id: UUID, changing: Bool = false) -> UUID {
        let version = changing ? UUID() : (personaFollowVersions[id] ?? UUID())
        personaFollowVersions[id] = version
        if changing { personaFollowWrites.insert(id) }
        return version
    }
    func recordPersonaFollow(_ following: Bool, for id: UUID, version: UUID, changing: Bool = false) {
        guard personaFollowVersions[id] == version, changing || !personaFollowWrites.contains(id) else { return }
        if changing { personaFollowWrites.remove(id) }
        personaFollows[id] = following
        // 確定前に始まった別画面の取得結果は、確定値を上書きしない。
        personaFollowVersions[id] = UUID()
    }
    func invalidatePersonaFollow(for id: UUID, version: UUID) {
        guard personaFollowVersions[id] == version else { return }
        personaFollowWrites.remove(id)
        personaFollows.removeValue(forKey: id)
        personaFollowVersions[id] = UUID()
    }

    @Published private(set) var busy = false
    @Published var message: String?
    private var session: ASWebAuthenticationSession?
    private var accessToken: String?
    private var refreshTask: Task<String, Error>?
    private var sessionGeneration = 0
    private var expiresAt = Date.distantPast
    var workspaceProfileHandle = UserProfileSelection.current?.id.uuidString.lowercased()
    private let configuration: CloudConfiguration?
    var personaSyncScope: String { (configuration?.apiURL.absoluteString ?? "unconfigured") + "#" + (configuration?.clientID ?? "") }
    private var keychainQuery: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "SecondBrain.CloudOAuth",
         kSecAttrAccount as String: configuration?.clientID ?? "unconfigured"]
    }

    init(configuration: CloudConfiguration? = .deployed) {
        self.configuration = configuration
        super.init()
        signedIn = refreshToken() != nil
    }

    func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor {
        UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .flatMap(\.windows).first(where: \.isKeyWindow) ?? ASPresentationAnchor()
    }

    private func random() throws -> String {
        var bytes = [UInt8](repeating: 0, count: 32)
        guard SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes) == errSecSuccess else { throw CloudConnectionError.invalid }
        return Self.base64(Data(bytes))
    }
    private static func base64(_ data: Data) -> String {
        data.base64EncodedString().replacingOccurrences(of: "+", with: "-").replacingOccurrences(of: "/", with: "_").replacingOccurrences(of: "=", with: "")
    }
    private func refreshToken() -> String? { try? loadRefreshToken() }

    private func loadRefreshToken() throws -> String? {
        var query = keychainQuery
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: AnyObject?
        let status = SecItemCopyMatching(query as CFDictionary, &result)
        if status == errSecItemNotFound { return nil }
        if status == errSecInteractionNotAllowed || status == errSecNotAvailable { throw CloudConnectionError.sessionLocked }
        guard status == errSecSuccess, let data = result as? Data, let value = String(data: data, encoding: .utf8) else { throw CloudConnectionError.invalid }
        return value
    }

    /// ロック中の初期化や一時的な通信失敗で、保存済みログインを失わない。
    func restoreSavedSession() throws {
        if let _ = accessToken, expiresAt > Date() { signedIn = true; return }
        signedIn = try loadRefreshToken() != nil
    }

    private func saveRefresh(_ value: String) throws {
        let attributes: [String: Any] = [kSecValueData as String: Data(value.utf8), kSecAttrAccessible as String: kSecAttrAccessibleWhenUnlockedThisDeviceOnly]
        let status = SecItemUpdate(keychainQuery as CFDictionary, attributes as CFDictionary)
        if status == errSecItemNotFound {
            guard SecItemAdd(keychainQuery.merging(attributes) { _, new in new } as CFDictionary, nil) == errSecSuccess else { throw CloudConnectionError.invalid }
        } else if status != errSecSuccess { throw CloudConnectionError.invalid }
    }

    func signIn() async {
        guard !busy else { return }
        sessionGeneration += 1
        let generation = sessionGeneration
        refreshTask?.cancel(); refreshTask = nil
        busy = true
        defer { if generation == sessionGeneration { busy = false; session = nil } }
        do {
            guard let configuration else { throw CloudConnectionError.unavailable }
            let verifier = try random(), state = try random()
            var components = URLComponents(url: configuration.loginURL.appendingPathComponent("oauth2/authorize"), resolvingAgainstBaseURL: false)!
            components.queryItems = ["response_type": "code", "client_id": configuration.clientID,
                "redirect_uri": CloudConfiguration.callback, "scope": "openid secondbrain/app", "state": state,
                "code_challenge_method": "S256", "code_challenge": Self.base64(Data(SHA256.hash(data: Data(verifier.utf8))))]
                .map { URLQueryItem(name: $0.key, value: $0.value) }
            let callback: URL = try await withCheckedThrowingContinuation { continuation in
                let auth = ASWebAuthenticationSession(url: components.url!, callbackURLScheme: "port-secondbrain") { url, error in
                    if let url { continuation.resume(returning: url) }
                    else { continuation.resume(throwing: error ?? CloudConnectionError.login) }
                }
                auth.presentationContextProvider = self
                auth.prefersEphemeralWebBrowserSession = true
                session = auth
                if !auth.start() { continuation.resume(throwing: CloudConnectionError.login) }
            }
            try Task.checkCancellation()
            guard generation == sessionGeneration else { throw CancellationError() }
            let values = URLComponents(url: callback, resolvingAgainstBaseURL: false)?.queryItems ?? []
            guard callback.scheme == "port-secondbrain", callback.host == "oauth", callback.path == "/callback",
                  values.filter({ $0.name == "state" }).count == 1,
                  values.first(where: { $0.name == "state" })?.value == state,
                  let code = values.first(where: { $0.name == "code" })?.value else { throw CloudConnectionError.login }
            try await exchange(["grant_type": "authorization_code", "code": code, "redirect_uri": CloudConfiguration.callback, "code_verifier": verifier])
            guard generation == sessionGeneration else { return }
            message = "ログインしました。次に既存AIを引き継いでください。"
        } catch { if generation == sessionGeneration { message = "ログインを完了できませんでした。もう一度お試しください。" } }
    }

    private struct Tokens: Decodable {
        let access_token: String
        let expires_in: Int
        let refresh_token: String?
    }
    private func form(_ values: [String: String]) -> Data {
        var components = URLComponents()
        components.queryItems = values.map { URLQueryItem(name: $0.key, value: $0.value) }
        return Data((components.percentEncodedQuery ?? "").replacingOccurrences(of: "+", with: "%2B").utf8)
    }
    private func exchange(_ values: [String: String]) async throws {
        let generation = sessionGeneration
        guard let configuration else { throw CloudConnectionError.unavailable }
        var request = URLRequest(url: configuration.loginURL.appendingPathComponent("oauth2/token"))
        request.httpMethod = "POST"
        request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
        request.httpBody = form(values.merging(["client_id": configuration.clientID]) { _, new in new })
        let (data, response) = try await URLSession.shared.data(for: request)
        try Task.checkCancellation()
        guard generation == sessionGeneration else { throw CancellationError() }
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard status == 200 else {
            let oauthError = (try? JSONSerialization.jsonObject(with: data) as? [String: Any])?["error"] as? String
            if values["grant_type"] == "refresh_token", CloudSessionPolicy.requiresNewLogin(httpStatus: status, oauthError: oauthError) { throw CloudConnectionError.expired }
            throw CloudConnectionError.rejected(status)
        }
        try Task.checkCancellation()
        guard generation == sessionGeneration else { throw CancellationError() }
        let tokens = try JSONDecoder().decode(Tokens.self, from: data)
        guard !tokens.access_token.isEmpty, tokens.expires_in > 0,
              tokens.refresh_token.map({ !$0.isEmpty }) ?? true else { throw CloudConnectionError.invalid }
        if let refresh = tokens.refresh_token { try saveRefresh(refresh) }
        accessToken = tokens.access_token
        expiresAt = Date().addingTimeInterval(Double(tokens.expires_in) - 60)
        signedIn = true
    }
    private func token() async throws -> String {
        try Task.checkCancellation()
        if let accessToken, expiresAt > Date() { return accessToken }
        if let refreshTask { return try await refreshTask.value }
        let generation = sessionGeneration
        let task = Task { @MainActor () throws -> String in
            guard generation == sessionGeneration else { throw CancellationError() }
            guard let refresh = try loadRefreshToken() else { signedIn = false; throw CloudConnectionError.login }
            do { try await exchange(["grant_type": "refresh_token", "refresh_token": refresh]) }
            catch CloudConnectionError.expired {
                guard generation == sessionGeneration else { throw CancellationError() }
                signedIn = false
                SecItemDelete(keychainQuery as CFDictionary)
                throw CloudConnectionError.expired
            }
            guard generation == sessionGeneration else { throw CancellationError() }
            // 通信・ロック・5xx等は保存済みrefresh tokenとログイン状態を保持する。
            guard let accessToken else { throw CloudConnectionError.invalid }
            return accessToken
        }
        refreshTask = task
        defer { if generation == sessionGeneration { refreshTask = nil } }
        return try await task.value
    }
    func request<T: Decodable>(_ path: String, method: String = "GET", data: Data? = nil) async throws -> T {
        let generation = sessionGeneration
        let profile = workspaceProfileHandle
        // AI管理設定の更新は管理コンソール専用。利用者のフォロー操作だけ許可する。
        if path.hasPrefix("/v1/app/personas/"), method != "GET", !path.hasSuffix("/follow") {
            throw CloudConnectionError.invalid
        }
        guard let configuration else { throw CloudConnectionError.unavailable }
        var scopedPath = path
        if (path.hasPrefix("/v1/app/workspace/") || path == "/v1/app/mio/tools"), let handle = workspaceProfileHandle,
           let encoded = handle.addingPercentEncoding(withAllowedCharacters: .alphanumerics) {
            scopedPath += (path.contains("?") ? "&" : "?") + "profile=" + encoded
        }
        guard path.hasPrefix("/v1/app/"), let url = URL(string: configuration.apiURL.absoluteString + scopedPath) else { throw CloudConnectionError.invalid }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 30)
        request.httpMethod = method
        request.httpBody = data
        request.setValue("Bearer " + (try await token()), forHTTPHeaderField: "Authorization")
        try Task.checkCancellation()
        guard generation == sessionGeneration, signedIn,
              !(path.hasPrefix("/v1/app/workspace/") || path == "/v1/app/mio/tools") || profile == workspaceProfileHandle else { throw CancellationError() }
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        let (result, response) = try await URLSession.shared.data(for: request)
        try Task.checkCancellation()
        guard generation == sessionGeneration, signedIn,
              !(path.hasPrefix("/v1/app/workspace/") || path == "/v1/app/mio/tools") || profile == workspaceProfileHandle else { throw CancellationError() }
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        if status == 409 { throw CloudConnectionError.conflict }
        guard status == 200 else { throw CloudConnectionError.rejected(status) }
        return try JSONDecoder().decode(T.self, from: result)
    }
    func signOut() async {
        sessionGeneration += 1
        let generation = sessionGeneration
        refreshTask?.cancel(); refreshTask = nil
        session?.cancel(); session = nil; busy = false
        // まず端末から除去し、ネットワークがなくても認証情報を残さない。
        let refresh = refreshToken()
        SecItemDelete(keychainQuery as CFDictionary)
        accessToken = nil; expiresAt = .distantPast; signedIn = false
        if let configuration, let refresh {
            var request = URLRequest(url: configuration.loginURL.appendingPathComponent("oauth2/revoke"))
            request.httpMethod = "POST"
            request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
            request.httpBody = form(["client_id": configuration.clientID, "token": refresh])
            _ = try? await URLSession.shared.data(for: request)
        }
        if generation == sessionGeneration { message = "ログアウトしました。端末の投稿とクラウド切替状態は保持しています。" }
    }
}

struct CloudThoughtViewsPage: Decodable {
    struct Item: Decodable { let id: UUID; let aiReference: Int }
    let items: [Item]
}

struct CloudPostImagePayload: Decodable { let jpeg: String; let sha256: String }
struct CloudPersonaImageSettings: Encodable { let revision: Int; let generateImages: Bool; let imageCount: Int }

struct CloudUserProfile: Codable, Identifiable, Sendable {
    let id: UUID
    var handle: String
    var displayName: String
    var revision: Int
    var legacy: Bool
    var icon: CloudPersonaIconReference?
    var iconJPEG: String?
}
struct CloudUserProfileList: Decodable { let items: [CloudUserProfile] }

enum UserProfileSelection {
    static let changed = Notification.Name("SecondBrainUserProfileChanged")
    static var current: CloudUserProfile? {
        guard let data = UserDefaults.standard.data(forKey: "cloud.userProfile.selection") else { return nil }
        return try? JSONDecoder().decode(CloudUserProfile.self, from: data)
    }
    static func remember(_ profile: CloudUserProfile) throws {
        var pointer = profile
        pointer.iconJPEG = nil
        UserDefaults.standard.set(try JSONEncoder().encode(pointer), forKey: "cloud.userProfile.selection")
    }
    static var defaults: UserDefaults {
        guard let profile = current, !profile.legacy else { return .standard }
        return UserDefaults(suiteName: "SecondBrain.Profile." + profile.id.uuidString.lowercased())!
    }
    static func directory(_ root: URL) -> URL {
        UserProfileStorage.directory(root: root, profileID: current?.id, legacy: current?.legacy ?? true)
    }
}
