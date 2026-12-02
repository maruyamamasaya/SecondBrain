import Foundation

public struct ThoughtTag: Identifiable, Equatable, Hashable, Sendable {
    public let id: UUID
    public let name: String
    public let normalizedName: String
    public let createdAt: Date

    public init(id: UUID = UUID(), name: String, normalizedName: String? = nil, createdAt: Date = Date()) {
        self.id = id
        self.name = name
        self.normalizedName = normalizedName ?? Self.normalize(name)
        self.createdAt = createdAt
    }

    public static func displayName(from value: String) -> String? {
        let trimmed = value.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.isEmpty ? nil : trimmed.precomposedStringWithCanonicalMapping
    }

    public static func normalize(_ value: String) -> String {
        guard let displayName = displayName(from: value) else { return "" }
        return displayName.lowercased(with: Locale(identifier: "en_US_POSIX"))
    }
}

public enum ThoughtTagAssignment: Equatable, Sendable {
    case added(ThoughtTag)
    case alreadyAttached(ThoughtTag)
    case limitReached
    case invalidName
}

public protocol ThoughtTagRepository: Sendable {
    func addTag(named name: String, to thoughtID: UUID, at date: Date) throws -> ThoughtTagAssignment
    @discardableResult func removeTag(id tagID: UUID, from thoughtID: UUID) throws -> Bool
    func fetchTags(for thoughtID: UUID) throws -> [ThoughtTag]
    func fetchTags(for thoughtIDs: [UUID]) throws -> [UUID: [ThoughtTag]]
    func fetchAllTags() throws -> [ThoughtTag]
    func fetchThoughts(taggedWith tagID: UUID) throws -> [Thought]
    /// Returns active Thoughts in the date range carrying one tag, ordered for Review.
    /// `from` is inclusive and `to` is exclusive.
    func fetchThoughts(from startDate: Date, to endDate: Date, taggedWith tagID: UUID) throws -> [Thought]
}

public extension ThoughtTagRepository {
    func fetchTags(for thoughtIDs: [UUID]) throws -> [UUID: [ThoughtTag]] {
        var result: [UUID: [ThoughtTag]] = [:]
        for id in Set(thoughtIDs) { result[id] = try fetchTags(for: id) }
        return result
    }

    func addTag(named name: String, to thoughtID: UUID) throws -> ThoughtTagAssignment {
        try addTag(named: name, to: thoughtID, at: Date())
    }
}

/// 共通ジャンルは固定し、細分類は「共通ジャンル/話題」で保存する。
public enum ThoughtTagPolicy {
    public static let maximumCount = 5
    public static let genres = ["知識・学び", "仕事・開発", "暮らし・心身", "文化・趣味"]
    public static let topics: [(genre: String, name: String, keywords: [String])] = [
        (genres[0], "AI", ["AI", "人工知能", "OpenAI", "ChatGPT", "ペルソナ"]),
        (genres[0], "学習", ["学習", "勉強", "読書", "学ぶ"]),
        (genres[0], "科学", ["科学", "宇宙", "研究"]),
        (genres[1], "アプリ開発", ["アプリ", "Swift", "iOS", "コード", "実装", "プログラミング"]),
        (genres[1], "仕事", ["仕事", "会議", "業務", "働"]),
        (genres[1], "設計・運用", ["設計", "AWS", "データベース", "運用", "バックアップ"]),
        (genres[2], "健康", ["健康", "睡眠", "運動", "散歩", "体調"]),
        (genres[2], "気持ち", ["気持ち", "不安", "嬉し", "楽しい", "疲れ"]),
        (genres[2], "日常", ["料理", "ご飯", "暮らし", "家事", "買い物"]),
        (genres[3], "音楽", ["音楽", "楽曲", "ライブ", "アルバム", "Mrs. GREEN APPLE"]),
        (genres[3], "ゲーム", ["ゲーム", "プレイ", "任天堂", "Nintendo"]),
        (genres[3], "作品・お出かけ", ["映画", "アニメ", "漫画", "旅行", "美術", "展示"])
    ]

    public static func genre(of name: String) -> String? {
        let root = name.components(separatedBy: "/").first ?? name
        return genres.contains(root) ? root : nil
    }

    /// 追加通信をせず本文の明示語だけで分類する。数合わせのタグは付けない。
    public static func automaticNames(for body: String) -> [String] {
        let matches = topics.enumerated().compactMap { index, topic -> (Int, Int)? in
            let score = topic.keywords.filter { keyword in
                if keyword == "AI" {
                    return body.range(of: #"(?i)(?<![a-z])AI(?![a-z])"#, options: .regularExpression) != nil
                }
                return body.localizedCaseInsensitiveContains(keyword)
            }.count
            return score > 0 ? (index, score) : nil
        }.sorted { $0.1 == $1.1 ? $0.0 < $1.0 : $0.1 > $1.1 }
        var names: [String] = []
        for (index, _) in matches {
            let topic = topics[index]
            let additions = (names.contains(topic.genre) ? [] : [topic.genre]) + [topic.genre + "/" + topic.name]
            if names.count + additions.count > 4 { continue }
            names += additions
        }
        return names
    }
}
