import Foundation
import Testing
@testable import ThoughtCore

struct UserProfileStorageTests {
    @Test func switchingProfilesKeepsExistingStoreAndSeparatesPostsAndRestorePaths() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent("user-profiles-\(UUID())")
        defer { try? FileManager.default.removeItem(at: root) }
        let legacyID = UUID()
        let anotherID = UUID()
        let originalRoot = UserProfileStorage.directory(root: root, profileID: legacyID, legacy: true)
        #expect(originalRoot == root)
        let newRoot = UserProfileStorage.directory(root: root, profileID: anotherID, legacy: false)
        #expect(newRoot != originalRoot)
        let oldURL = originalRoot.appendingPathComponent("ThoughtTimeline/thought-timeline.sqlite3")
        let newURL = newRoot.appendingPathComponent("ThoughtTimeline/thought-timeline.sqlite3")
        let original = try SQLiteThoughtRepository(databaseURL: oldURL)
        let oldPost = Thought(body: "最初のプロフィールの投稿")
        try original.create(oldPost)
        let another = try ThoughtDatabaseStartup.open(databaseURL: newURL, applicationSupportDirectory: newRoot)
        #expect(try another.fetchAll().isEmpty)
        let newPost = Thought(body: "別プロフィールの投稿")
        try another.create(newPost)
        #expect(try original.fetchByID(newPost.id) == nil)
        #expect(try another.fetchByID(oldPost.id) == nil)
        let reopened = try ThoughtDatabaseStartup.open(databaseURL: oldURL, applicationSupportDirectory: originalRoot)
        #expect(try reopened.fetchByID(oldPost.id)?.body == oldPost.body)
        #expect(try reopened.fetchByID(newPost.id) == nil)
        #expect(UserProfileStorage.directory(root: root, profileID: anotherID, legacy: false) == newRoot)
    }
}
