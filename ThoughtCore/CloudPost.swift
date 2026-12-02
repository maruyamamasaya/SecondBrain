import Foundation

/// クラウドの確定済み投稿。UUIDを再利用し、端末での削除を取り消さない。
public struct CloudPost: Codable, Equatable, Sendable {
    public struct Source: Codable, Equatable, Sendable {
        public let id: String
        public let sha256: String
        public let title: String
        public let excerpt: String
        public let imageURL: String?
    }
    public struct Image: Codable, Equatable, Sendable {
        public let index: Int
        public let sha256: String
    }
    public let images: [Image]?
    public let imageState: String?
    public let id: UUID
    public let personaId: UUID
    public let body: String
    public let model: String
    public let createdAt: String
    public let sources: [Source]
    public let parentId: UUID?

    public func records() throws -> (Thought, AIPostGeneration) {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        guard let date = formatter.date(from: createdAt), !body.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              body.count <= ThoughtDraft.aiCharacterLimit, parentId != id,
              sources.count <= 3, sources.allSatisfy({ $0.excerpt.count <= 2000 }) else {
            throw CocoaError(.coderReadCorrupt)
        }
        let photos = images ?? []
        guard photos.count <= 4, photos.enumerated().allSatisfy({ offset, image in
            image.index == offset && image.sha256.count == 64 && image.sha256.allSatisfy { "0123456789abcdef".contains($0) }
        }) else { throw CocoaError(.coderReadCorrupt) }
        let references = sources.enumerated().map { offset, source in
            ExternalBrainRetrievedChunk(documentPath: "cloud/\(source.id)/\(source.sha256)", title: source.title,
                heading: "AWS生成時の参照資料", excerpt: source.excerpt, routeRank: offset,
                project: "SecondBrain", type: "cloud-reference", status: "snapshot", priority: "", updated: createdAt, relevance: 1, imageURL: source.imageURL)
        }
        return (Thought(id: id, body: body, createdAt: date),
                AIPostGeneration(thoughtID: id, personaID: personaId, userRequest: "AWSの自動投稿", provider: AIProvider.openAI.rawValue,
                    model: model, promptVersion: 1, generatedAt: date,
                    kind: parentId == nil ? .standalone : .reply, replyTargetThoughtID: parentId, sources: references))
    }
}


/// Cognitoが更新トークンの失効を明示した場合だけ再ログインを求める。
public enum CloudSessionPolicy {
    public static func requiresNewLogin(httpStatus: Int, oauthError: String?) -> Bool {
        httpStatus == 400 && oauthError == "invalid_grant"
    }
}

/// Webで作成した共有投稿。旧クラウド自動投稿とは別の追加専用取得経路を使う。
public struct CloudWorkspacePost: Codable, Equatable, Sendable {
    public let id: UUID
    public let threadId: UUID
    public let parentId: UUID?
    public let role: String
    public let personaId: UUID
    public let body: String
    public let createdAt: String
    public let model: String
    public let sequence: String

    public func thought() throws -> Thought {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        guard let date = formatter.date(from: createdAt), role == "human" || role == "ai",
              (role == "human") == (personaId == Persona.defaultHumanID),
              !body.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              body.count <= (role == "human" ? ThoughtDraft.characterLimit : ThoughtDraft.aiCharacterLimit),
              sequence.count == 20, sequence.utf8.allSatisfy({ (48...57).contains($0) }), sequence != String(repeating: "0", count: 20),
              parentId != id, parentId != nil || threadId == id,
              role != "ai" || (parentId != nil && !model.isEmpty) else { throw CocoaError(.coderReadCorrupt) }
        return Thought(id: id, body: body, createdAt: date)
    }
}

public struct CloudWorkspacePostPage: Decodable, Sendable {
    public let items: [CloudWorkspacePost]
    public let after: String
    public let hasMore: Bool

    /// 全行を保存前に検査し、途中の不正応答でMAX(sequence)が先へ進まないようにする。
    public func validate(after cursor: String) throws {
        guard cursor == "0" || (cursor.utf8.count == 20 && cursor.utf8.allSatisfy({ (48...57).contains($0) })) else {
            throw CocoaError(.coderReadCorrupt)
        }
        var previous = cursor == "0" ? String(repeating: "0", count: 20) : cursor
        var ids = Set<UUID>()
        for post in items {
            _ = try post.thought()
            guard post.sequence > previous, ids.insert(post.id).inserted else { throw CocoaError(.coderReadCorrupt) }
            previous = post.sequence
        }
        guard items.isEmpty ? (after == cursor && !hasMore) : after == previous else {
            throw CocoaError(.coderReadCorrupt)
        }
    }
}

/// 設定保存と同じtransactionで確定する。アイコンは実際に保存できたhashだけを記録する。
public struct CloudPersonaSyncVersion: Equatable, Sendable {
    public let revision: Int
    public let iconSHA256: String?
    public let syncToken: String?
    public init(revision: Int, iconSHA256: String?, syncToken: String? = nil) {
        self.revision = revision
        self.iconSHA256 = iconSHA256
        self.syncToken = syncToken
    }
}

/// 記事画像はHTTPSの公開hostをURL参照し、永続的な写真添付に変換しない。
public enum ArticleImageURL {
    public static func metadataImageURL(html: String, base: URL) -> URL? {
        guard let tags = try? NSRegularExpression(pattern: #"<meta\b[^>]*>"#, options: .caseInsensitive),
              let attributes = try? NSRegularExpression(pattern: #"([a-zA-Z:]+)\s*=\s*["']([^"']*)["']"#) else { return nil }
        let text = html as NSString
        var images: [String: String] = [:]
        for tag in tags.matches(in: html, range: NSRange(location: 0, length: text.length)) {
            let raw = text.substring(with: tag.range) as NSString
            var attrs: [String: String] = [:]
            for match in attributes.matches(in: raw as String, range: NSRange(location: 0, length: raw.length)) {
                attrs[raw.substring(with: match.range(at: 1)).lowercased()] = raw.substring(with: match.range(at: 2))
            }
            if let key = (attrs["property"] ?? attrs["name"])?.lowercased(), let content = attrs["content"], images[key] == nil {
                images[key] = content.replacingOccurrences(of: "&amp;", with: "&")
            }
        }
        for key in ["og:image:secure_url", "og:image", "twitter:image", "twitter:image:src"] {
            if let value = images[key], !value.isEmpty, let resolved = URL(string: value, relativeTo: base)?.absoluteURL,
               let safe = url(resolved.absoluteString) { return safe }
        }
        return nil
    }

    public static func url(_ value: String) -> URL? {
        guard value.count <= 2000, let url = URL(string: value),
              url.scheme == "https", let host = url.host?.lowercased(), host.contains("."),
              url.user == nil, url.password == nil, url.port == nil || url.port == 443,
              !host.allSatisfy({ $0.isNumber || $0 == "." }), !host.contains(":"),
              ![".local", ".localhost", ".internal", ".test", ".invalid"].contains(where: host.hasSuffix) else { return nil }
        return url
    }
}

