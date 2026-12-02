import BackgroundTasks
import Darwin
import Combine
import os
import SwiftUI
import UIKit
import UserNotifications

@main
struct AiTextApp: App {
    private static let newsRefreshIdentifier = "com.example.AiTextApp.news-refresh"
    private static let logger = Logger(subsystem: "com.example.AiTextApp", category: "NewsRefresh")

    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var accountStore: AccountStoreContainer
    private var store: ThoughtStore { accountStore.store }
    @StateObject private var themeController = ThemeController()

    init() {
        #if DEBUG
        if SelectedBackupErasureTransfer.runLocalIfRequested() { exit(EXIT_SUCCESS) }
        if ProcessInfo.processInfo.arguments.contains("--export-selected-backup-erasure") || ProcessInfo.processInfo.arguments.contains("--apply-selected-backup-erasure") {
            SelectedBackupErasureTransfer.runIfRequested()
            exit(EXIT_SUCCESS)
        }
        #endif
        UNUserNotificationCenter.current().delegate = AILetterNotificationDelegate.shared
        // UI tests use an isolated repository so automation never touches a
        // person's Application Support database.
        if ProcessInfo.processInfo.arguments.contains("--ui-testing-reply-notification") {
            let repository = MemoryThoughtRepository()
            let persona = Persona(displayName: "返信通知AI", handle: "reply_notice", kind: .ai)
            try! repository.createAIPersona(persona, configuration: .init(personaID: persona.id, role: "案内", instructions: "簡潔に"))
            let target = Thought(body: "通知からこの会話に戻りたい", createdAt: Date().addingTimeInterval(-60))
            try! repository.create(target)
            let reply = Thought(body: "通知を開いたら、この返信から会話を続けられます。")
            try! repository.saveGeneratedReply(reply, authorPersonaID: persona.id, targetThoughtID: target.id, generation: .init(thoughtID: reply.id, personaID: persona.id, userRequest: "通知導線の検証", provider: "mock", model: "mock", promptVersion: 1, generatedAt: reply.createdAt, kind: .reply, replyTargetThoughtID: target.id), relationID: UUID())
            let defaults = UserDefaults(suiteName: "reply-notification-ui-\(UUID())")!
            defaults.set(reply.id.uuidString, forKey: "notifications.aiReply.openReply")
            defaults.set(target.id.uuidString, forKey: "notifications.aiReply.openTarget")
            _accountStore = StateObject(wrappedValue: AccountStoreContainer(store: ThoughtStore(repository: repository, userDefaults: defaults)))
        } else if ProcessInfo.processInfo.arguments.contains("--ui-testing-letters") || ProcessInfo.processInfo.arguments.contains("--ui-testing-letter-notification") {
            let root = FileManager.default.temporaryDirectory.appendingPathComponent("letters-ui-\(UUID())")
            let repository = try! SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("letters.sqlite3"))
            let persona = Persona(displayName: "レター担当", handle: "letter_test", kind: .ai)
            try! repository.createAIPersona(persona, configuration: .init(personaID: persona.id, role: "音楽", instructions: "穏やかに"))
            let thought = Thought(body: "好きな作品の続報が気になる", createdAt: Date().addingTimeInterval(-3600))
            try! repository.create(thought)
            let letter = AILetter(personaID: persona.id, senderName: persona.displayName,
                body: String(repeating: "気になっていた作品について、新しい公式発表がありました。確認できた内容と、あなたの関心に重なる部分をお伝えします。\n\n", count: 8),
                sourceKey: "fixture-news", sourceURL: URL(string: "https://example.com/official-news"), matchReason: "直近の作品への関心と公式発表が一致しました", thoughtIDs: [thought.id])
            try! repository.saveLetter(letter)
            let summary = AIInterestSummary(id: "fixture", windowStart: Date().addingTimeInterval(-48*3600), createdAt: Date(), body: "最近の関心: 作品の続報\n・好きな作品の続報が気になる", thoughtIDs: [thought.id])
            try! repository.saveInterestSummary(summary)
            let defaults = UserDefaults(suiteName: "letters-ui-\(UUID())")!
            if ProcessInfo.processInfo.arguments.contains("--ui-testing-letter-notification") {
                let notified = AILetter(id: UUID(uuidString: "00000000-0000-0000-0000-000000000882")!, personaID: persona.id, senderName: persona.displayName,
                    body: String(repeating: "通知から直接開いたレター本文です。最近の関心と重なる公式発表をお伝えします。\n\n", count: 8),
                    createdAt: Date().addingTimeInterval(-60), sourceKey: "fixture-notified-letter", sourceURL: URL(string: "https://example.com/notified-news"), matchReason: "通知で指定したレターです", thoughtIDs: [thought.id])
                try! repository.saveLetter(notified)
                defaults.set(notified.id.uuidString, forKey: "letters.openLetterID")
            }
            _accountStore = StateObject(wrappedValue: AccountStoreContainer(store: ThoughtStore(repository: repository, userDefaults: defaults)))
        } else if ProcessInfo.processInfo.arguments.contains("--ui-testing-gallery") {
            let root = FileManager.default.temporaryDirectory.appendingPathComponent("gallery-ui-\(UUID())")
            let repository = try! SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("gallery.sqlite3"))
            let artist = Persona(displayName: "ギャラリー担当", handle: "gallery_test", kind: .ai)
            try! repository.createAIPersona(artist, configuration: .init(personaID: artist.id, role: "画家", instructions: "色を描く"))
            let thought = Thought(id: UUID(uuidString: "A1111111-1111-1111-1111-111111111111")!, body: "4枚の創作画像の表示を確認します。")
            try! repository.saveGeneratedThought(thought, authorPersonaID: artist.id, generation: .init(thoughtID: thought.id, personaID: artist.id, userRequest: "画像UI確認", provider: "mock", model: "mock", promptVersion: 1, generatedAt: thought.createdAt))
            let photos = [UIColor.systemPink, .systemBlue, .systemGreen, .systemOrange].map { color in
                UIGraphicsImageRenderer(size: CGSize(width: 600, height: 600)).jpegData(withCompressionQuality: 0.8) { context in
                    color.setFill(); context.fill(CGRect(x: 0, y: 0, width: 600, height: 600))
                }
            }
            try! repository.attachGeneratedThoughtPhotos(photos, id: thought.id)
            let defaults = UserDefaults(suiteName: "gallery-ui-\(UUID())")!
            _accountStore = StateObject(wrappedValue: AccountStoreContainer(store: ThoughtStore(repository: repository, userDefaults: defaults)))
        } else if ProcessInfo.processInfo.arguments.contains("--ui-testing-scroll") {
            let root = FileManager.default.temporaryDirectory.appendingPathComponent("scroll-ui-\(UUID())")
            let repository = try! SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("thoughts.sqlite3"))
            let renderer = UIGraphicsImageRenderer(size: CGSize(width: 900, height: 600))
            let jpeg = renderer.jpegData(withCompressionQuality: 0.8) { context in
                UIColor.systemTeal.setFill()
                context.fill(CGRect(x: 0, y: 0, width: 900, height: 600))
            }
            for number in 0..<120 {
                let thought = Thought(
                    body: "スクロール確認 \(number) " + String(repeating: "今日の記録を残します。", count: 5),
                    createdAt: Date(timeIntervalSince1970: 1_000_000 + Double(number))
                )
                if number % 4 == 0 {
                    try! repository.create(thought, authorPersonaID: Persona.defaultHumanID, mentions: [], photoJPEG: jpeg)
                } else {
                    try! repository.create(thought)
                }
            }
            let defaults = UserDefaults(suiteName: "scroll-ui-\(UUID())")!
            _accountStore = StateObject(wrappedValue: AccountStoreContainer(store: ThoughtStore(repository: repository, userDefaults: defaults)))
        } else if ProcessInfo.processInfo.arguments.contains("--ui-testing-reflection-save") {
            // Isolated SQLite fixture: no production database or GitHub destination.
            let root = FileManager.default.temporaryDirectory.appendingPathComponent("reflection-ui-\(UUID().uuidString)")
            try? FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
            let repository = try! SQLiteThoughtRepository(databaseURL: root.appendingPathComponent("db.sqlite3"))
            let today = Calendar.current.startOfDay(for: Date())
            try? repository.create(Thought(body: "今日を振り返るための記録", createdAt: Date()))
            var journal = KnowledgeDraft(title: "保存待ちの日記", type: .journal, source: .dailyThoughts, createdAt: today, body: "端末に残る日記本文")
            journal.knowledgePath = ReflectionSave.path(for: journal); journal.syncStatus = .failed
            try? repository.saveKnowledgeDraft(journal)
            let defaults = UserDefaults(suiteName: "reflection-ui-\(UUID().uuidString)")!
            let writer: any ReflectionWriting = ProcessInfo.processInfo.arguments.contains("--ui-testing-save-success") ? UITestReflectionWriter() : GitHubReflectionWriter()
            let manager = ExternalBrainManager(rootURL: root.appendingPathComponent("cache"), defaults: defaults, reflectionWriter: writer)
            if ProcessInfo.processInfo.arguments.contains("--ui-testing-save-success") {
                manager.repository = .init(owner: "ui-test", repository: "isolated", branch: "main")
            }
            _accountStore = StateObject(wrappedValue: AccountStoreContainer(store: ThoughtStore(repository: repository, summaryClient: MockReviewSummaryClient(text: "{\"overview\":\"生成された振り返り\",\"themes\":[\"今日の記録\"]}"), externalBrainManager: manager, userDefaults: defaults)))
        } else if ProcessInfo.processInfo.arguments.contains("--ui-testing") {
            let repository: MemoryThoughtRepository
            if ProcessInfo.processInfo.arguments.contains("--ui-testing-reply-collapse") {
                let root = Thought(body: "折りたたみ元", createdAt: Date(timeIntervalSince1970: 1))
                repository = MemoryThoughtRepository(records: [root])
                if let firstReply = try? repository.createHumanReply(
                    body: "最初の返信",
                    targetThoughtID: root.id,
                    mentionedPersonaID: nil,
                    now: Date(timeIntervalSince1970: 2),
                    thoughtID: UUID(),
                    relationID: UUID()
                ) {
                    _ = try? repository.createHumanReply(
                        body: "2件目の返信",
                        targetThoughtID: firstReply.id,
                        mentionedPersonaID: nil,
                        now: Date(timeIntervalSince1970: 3),
                        thoughtID: UUID(),
                        relationID: UUID()
                    )
                }
            } else {
                repository = MemoryThoughtRepository()
            }
            let testsPendingReview = ProcessInfo.processInfo.arguments.contains("--ui-testing-pending-review")
            if testsPendingReview, let yesterday = Calendar.current.date(byAdding: .day, value: -1, to: Date()) {
                try? repository.create(Thought(body: "昨日の振り返り用の投稿", createdAt: yesterday))
            }
            // 旧設定がオフだったAIでも自動返信できることを検証する。
            let mio = Persona(displayName: "Mio", handle: "mio", kind: .ai)
            try? repository.createAIPersona(mio, configuration: .init(personaID: mio.id, role: "対話相手", instructions: "短く自然に返信する", autoReplyEnabled: false))
            let testsAutomaticPost = ProcessInfo.processInfo.arguments.contains("--ui-testing-automatic-post")
            let response = ProcessInfo.processInfo.arguments.contains("--ui-testing-long-ai-reply")
                ? String(repeating: "あ", count: 3_998) + "末尾"
                : (testsAutomaticPost ? "散歩の途中で、普段は通らない道を一本選ぶと、どんな発見があるだろう。" : "一緒に考えてみましょう。")
            let defaults = testsAutomaticPost || testsPendingReview
                ? UserDefaults(suiteName: "thought-flow-ui-\(UUID())")!
                : .standard
            if testsAutomaticPost {
                let mock = MockReviewSummaryClient(response: .init(
                    text: response, provider: AIProvider.openAI.rawValue, model: "mock",
                    citedURLs: [URL(string: "https://example.com/local-news")!]
                ))
                let store = ThoughtStore(repository: repository, summaryClient: mock, userDefaults: defaults)
                store.saveAutomaticPostSettings(newsTopics: "地域のニュース", for: mio)
                _accountStore = StateObject(wrappedValue: AccountStoreContainer(store: store))
            } else {
                _accountStore = StateObject(wrappedValue: AccountStoreContainer(store: ThoughtStore(repository: repository, summaryClient: MockReviewSummaryClient(text: response), userDefaults: defaults)))
            }
        } else {
            _accountStore = StateObject(wrappedValue: AccountStoreContainer(store: ThoughtStore(
                summaryClient: OpenAIReviewSummaryClientFactory.makeProductionClient()
            )))
        }
    }

    var body: some Scene {
        WindowGroup {
            ThemeHost(controller: themeController) {
                if store.isReady {
                    if ProcessInfo.processInfo.arguments.contains("--ui-testing-accessibility-text") {
                        MainTabView(store: store).dynamicTypeSize(.accessibility5)
                    } else {
                        MainTabView(store: store)
                    }
                } else {
                    VStack(spacing: 16) {
                        if store.startupPhase == .preparing {
                            ProgressView("保存データを準備しています…")
                                .accessibilityIdentifier("startupLoadingView")
                        } else {
                            Image(systemName: "externaldrive.badge.exclamationmark").font(.largeTitle)
                            Text("保存データを開けませんでした").font(.headline)
                            Text(store.startupFailureMessage ?? "データを削除せず、バックアップを確認してください。")
                                .multilineTextAlignment(.center)
                                .accessibilityIdentifier("startupFailureMessage")
                            Button("再試行") { Task { await store.startIfNeeded(retry: true) } }
                                .buttonStyle(.borderedProminent)
                                .accessibilityIdentifier("startupRetryButton")
                        }
                    }
                    .padding(24)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .task { await store.startIfNeeded() }
                }
            }
            .id(accountStore.generation)
            .environmentObject(themeController)
        }
        .onChange(of: scenePhase) { phase in
            if phase == .background {
                scheduleNewsRefresh()
            }
        }
        .onChange(of: store.automaticNewsPostingEnabled) { enabled in
            if !enabled { scheduleNewsRefresh() }
        }
        .backgroundTask(.appRefresh(Self.newsRefreshIdentifier)) {
            await refreshNewsInBackground()
        }
    }

    @MainActor
    private func refreshNewsInBackground() async {
        await store.startIfNeeded()
        guard store.isReady else { return }
        scheduleNewsRefresh()
        defer { scheduleNewsRefresh() }
        await store.runBackgroundNewsPost()
        await store.syncCloudIfNeeded()
        await store.checkRelevantLetters(inBackground: true)
    }

    @MainActor
    private func scheduleNewsRefresh() {
        guard store.isReady else { return }
        let scheduler = BGTaskScheduler.shared
        guard let earliestDate = [store.nextBackgroundNewsPostDate, store.nextLetterRefreshDate].compactMap({ $0 }).min() else {
            scheduler.cancel(taskRequestWithIdentifier: Self.newsRefreshIdentifier)
            return
        }

        let request = BGAppRefreshTaskRequest(identifier: Self.newsRefreshIdentifier)
        request.earliestBeginDate = earliestDate
        do {
            try scheduler.submit(request)
        } catch {
            Self.logger.error("Unable to schedule news refresh: \(error.localizedDescription, privacy: .public)")
        }
    }
}

/// Only injected into the isolated UI fixture. Never makes a network request.
private struct UITestReflectionWriter: ReflectionWriting {
    func save(path: String, markdown: String, expectedSHA: String?, configuration: ExternalBrainRepositoryConfiguration, token: String) async throws -> String {
        try await Task.sleep(nanoseconds: 2_000_000_000)
        return "ui-test-saved-sha"
    }
}

private final class AILetterNotificationDelegate: NSObject, UNUserNotificationCenterDelegate, @unchecked Sendable {
    static let shared = AILetterNotificationDelegate()
    func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification, withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        completionHandler([.banner, .sound])
    }
    func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse, withCompletionHandler completionHandler: @escaping () -> Void) {
        guard response.actionIdentifier == UNNotificationDefaultActionIdentifier else { completionHandler(); return }
        if let payload = AIReplyNotificationPayload(userInfo: response.notification.request.content.userInfo) {
            UserDefaults.standard.removeObject(forKey: "letters.openLetterID")
            UserDefaults.standard.removeObject(forKey: "letters.openOnLaunch")
            UserDefaults.standard.set(payload.replyThoughtID.uuidString, forKey: "notifications.aiReply.openReply")
            UserDefaults.standard.set(payload.targetThoughtID.uuidString, forKey: "notifications.aiReply.openTarget")
            DispatchQueue.main.async { NotificationCenter.default.post(name: .init("openAIReplyConversation"), object: nil) }
        } else if let value = response.notification.request.content.userInfo["aiLetterID"] as? String,
                  let id = UUID(uuidString: value) {
            UserDefaults.standard.removeObject(forKey: "notifications.aiReply.openReply")
            UserDefaults.standard.removeObject(forKey: "notifications.aiReply.openTarget")
            UserDefaults.standard.set(id.uuidString, forKey: "letters.openLetterID")
            DispatchQueue.main.async { NotificationCenter.default.post(name: .init("openAILetters"), object: nil) }
        }
        completionHandler()
    }
}


@MainActor
private final class AccountStoreContainer: ObservableObject {
    @Published var store: ThoughtStore
    @Published var generation = UUID()
    private var observer: NSObjectProtocol?
    private var storeObservation: AnyCancellable?
    init(store: ThoughtStore) {
        self.store = store
        observeStore()
        observer = NotificationCenter.default.addObserver(forName: UserProfileSelection.changed, object: nil, queue: .main) { [weak self] _ in
            Task { @MainActor in
                guard let self else { return }
                self.store.stopForProfileSwitch()
                self.store = ThoughtStore(summaryClient: OpenAIReviewSummaryClientFactory.makeProductionClient())
                self.observeStore()
                self.generation = UUID()
            }
        }
    }
    private func observeStore() {
        storeObservation = store.objectWillChange.sink { [weak self] _ in self?.objectWillChange.send() }
    }
    deinit { if let observer { NotificationCenter.default.removeObserver(observer) } }
}
