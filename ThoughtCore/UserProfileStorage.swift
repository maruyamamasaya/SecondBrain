import Foundation

/// @IDが変わっても不変UUIDで同じ保存先を使う。最初の所有者は従来の保存先を維持する。
public enum UserProfileStorage {
    public static func directory(root: URL, profileID: UUID?, legacy: Bool) -> URL {
        guard let profileID, !legacy else { return root }
        return root.appendingPathComponent("UserProfiles", isDirectory: true)
            .appendingPathComponent(profileID.uuidString.lowercased(), isDirectory: true)
    }
}
