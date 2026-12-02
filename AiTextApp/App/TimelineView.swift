import SwiftUI
import PhotosUI
import ImageIO
import UIKit
import UniformTypeIdentifiers

struct MainTabView: View {
    @ObservedObject var store: ThoughtStore
    @Environment(\.appTheme) private var theme
    @State private var selection: Tab = .home

    @Environment(\.scenePhase) private var scenePhase
    private enum Tab: Hashable { case home, ai, letters, blog, profile }

    var body: some View {
        TabView(selection: $selection) {
            TimelineView(store: store)
                .tabItem { Label("ホーム", systemImage: "house") }
                .tag(Tab.home)
                .accessibilityIdentifier("homeTab")

            AILettersView(store: store)
                .tabItem { Label("AIレター", systemImage: "envelope") }
                .badge(store.unreadLetterCount)
                .tag(Tab.letters)

            AIBlogView(connection: store.cloud)
                .tabItem { Label("AIブログ", systemImage: "book.closed") }
                .tag(Tab.blog)

            ProfileTabView(store: store)
                .tabItem { Label("プロフィール", systemImage: "person.crop.circle") }
                .tag(Tab.profile)
                .accessibilityIdentifier("profileTab")

            AIFeaturesView(store: store)
                .tabItem { Label("設定", systemImage: "gearshape") }
                .tag(Tab.ai)
                .accessibilityIdentifier("settingsTab")
        }
        .tint(theme.colors.accent)
        .onAppear {
            if UserDefaults.standard.bool(forKey: "letters.openOnLaunch") {
                selection = .letters
                UserDefaults.standard.removeObject(forKey: "letters.openOnLaunch")
            }
            if store.consumePendingLetterNotification() { selection = .letters }
            let previousReplyRouteID = store.replyNotificationRoute?.id
            store.consumePendingReplyNotification()
            if store.replyNotificationRoute?.id != previousReplyRouteID { selection = .home }
            if scenePhase == .active { store.activateAutomaticNewsPosting() }
        }
        .task {
            await store.requestReplyNotificationPermissionIfNeeded()
#if DEBUG
            await store.schedulePhysicalReplyNotificationVerificationIfRequested()
#endif
            // 投稿・画像の同期をiCloud資料の読み込み待ちで遅らせない。
            await store.syncCloudIfNeeded(); await store.localKnowledge.refresh(); await store.checkRelevantLetters()
        }
        .onChange(of: scenePhase) { phase in
            if phase == .background {
                store.stopForegroundAutomaticPostIfNeeded()
                store.flushBackupsForBackground()
            }
            if phase == .active {
                if store.consumePendingLetterNotification() { selection = .letters }
                store.consumePendingReplyNotification()
                store.activateAutomaticNewsPosting()
                Task { await store.syncCloudIfNeeded(); await store.checkRelevantLetters() }
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: .init("openAIReplyConversation"))) { _ in store.consumePendingReplyNotification() }
        .onChange(of: store.replyNotificationRoute?.id) { _ in selection = .home }
        .onReceive(NotificationCenter.default.publisher(for: .init("openAILetters"))) { _ in
            selection = .letters
            store.consumePendingLetterNotification()
        }
        .onChange(of: store.letterNotificationRoute?.id) { _ in
            if store.letterNotificationRoute != nil { selection = .letters }
        }
        .onChange(of: store.postNavigationRequest?.id) { _ in
            guard store.postNavigationRequest != nil else { return }
            selection = .home
        }
    }

}

struct TimelineView: View {
    @ObservedObject var store: ThoughtStore
    var isSearchPage = false
    @Environment(\.appTheme) private var theme
    @State private var replyTarget: Thought?
    @State private var highlightedThoughtID: UUID?
    @State private var composerIsPresented = false
    @State private var selectedAuthorID: UUID?
    @State private var hidesLaterReplies = true
    @State private var searchQuery = ""
    @State private var navigationPath = NavigationPath()
    @State private var openedReplyNotificationID: UUID?
    @State private var isRefreshing = false
    @State private var refreshSpeaker: Persona?

    private var visibleThoughts: [Thought] {
        let source = isSearchPage && store.hasSearchQuery ? store.searchResults : store.thoughts
        let authorFiltered = selectedAuthorID.map { authorID in
            source.filter { store.personasByThoughtID[$0.id]?.id == authorID }
        } ?? source
        guard hidesLaterReplies else { return authorFiltered }
        return authorFiltered.filter { thought in
            thought.id == store.postNavigationRequest?.thoughtID || !isLaterReply(thought)
        }
    }

    var body: some View {
        Group {
            if isSearchPage { timelineContent }
            else { NavigationStack(path: $navigationPath) { timelineContent } }
        }
    }

    private var timelineContent: some View {
        let visibleThoughts = self.visibleThoughts
        return Group {
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(spacing: 0) {
                    timelineFilterStatus
                    if visibleThoughts.isEmpty {
                        if !store.isSearching { emptyState }
                    } else {
                        ForEach(visibleThoughts) { thought in
                            let replyTarget = store.replyTargetsByThoughtID[thought.id]
                            ThoughtRow(
                                store: store,
                                thought: thought,
                                persona: store.personasByThoughtID[thought.id] ?? store.defaultHumanPersona,
                                mentionedPersona: store.mentionedPersonasByThoughtID[thought.id],
                                replyTarget: replyTarget,
                                replyTargetPersona: replyTarget.flatMap { store.personasByThoughtID[$0.id] },
                                tags: store.tagsByThoughtID[thought.id] ?? [],
                                onRequestReply: { self.replyTarget = thought },
                                onDelete: { store.requestDeletion(of: thought) }
                            )
                            .id(thought.id)
                            .background(highlightedThoughtID == thought.id ? theme.colors.accent.opacity(0.12) : Color.clear)
                            if let states = store.automaticRepliesByTargetID[thought.id] {
                                ForEach(Array(states.keys), id: \.self) { personaID in
                                    if let persona = store.personas.first(where: { $0.id == personaID }), let state = states[personaID] {
                                        HStack(spacing: 8) {
                                            PersonaIcon(persona: persona, size: 24)
                                            switch state {
                                            case .generating:
                                                ProgressView().controlSize(.small)
                                                Text("\(persona.displayName)が考えています…")
                                            case .failed:
                                                Text("返信を生成できませんでした").foregroundStyle(.red)
                                                Spacer()
                                                Button("再試行") { store.retryAutomaticReply(to: thought, personaID: personaID) }
                                            }
                                        }
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                        .padding(.horizontal, 58)
                                        .padding(.bottom, 8)
                                    }
                                }
                            }
                        }
                    }
                    if (isSearchPage && store.hasSearchQuery) {
                        if store.isSearching {
                            ProgressView("投稿を検索中…")
                                .frame(maxWidth: .infinity)
                                .padding()
                        } else if store.hasMoreSearchResults {
                            Button("検索結果をさらに表示") { store.loadMoreSearchResults() }
                                .frame(minHeight: 44)
                                .accessibilityIdentifier("loadMoreSearchResultsButton")
                        }
                    } else {
                        TimelineLoadMoreView(store: store)
                    }
                    }
                }
                .refreshable { await refreshHome() }
                .overlay(alignment: .top) {
                    if isRefreshing { refreshStatus }
                }
                .onChange(of: store.postNavigationRequest?.id) { _ in
                    if store.postNavigationRequest?.resetsNavigation == true {
                        navigationPath = NavigationPath()
                    }
                    guard let thoughtID = store.postNavigationRequest?.thoughtID else { return }
                    focusOnPostedThought(thoughtID, proxy: proxy)
                }
                .onAppear {
                    guard let thoughtID = store.postNavigationRequest?.thoughtID else { return }
                    DispatchQueue.main.async { focusOnPostedThought(thoughtID, proxy: proxy) }
                }
            }
            .background(theme.colors.background.ignoresSafeArea())
            .scrollDismissesKeyboard(.interactively)

            .navigationTitle(isSearchPage ? "投稿を検索" : "SecondBrain")
            .navigationBarTitleDisplayMode(.inline)
            .modifier(TimelineSearchModifier(enabled: isSearchPage, query: $searchQuery))
            .onChange(of: searchQuery) { if isSearchPage { store.search($0) } }
            .toolbar {
                if !isSearchPage {
                    ToolbarItem(placement: .topBarTrailing) {
                        NavigationLink { TimelineView(store: store, isSearchPage: true) } label: {
                            Image(systemName: "magnifyingglass")
                        }
                        .accessibilityLabel("投稿を検索")
                        .accessibilityIdentifier("homeSearchButton")
                    }
                }
                if isSearchPage {

                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        hidesLaterReplies.toggle()
                    } label: {
                        Image(systemName: hidesLaterReplies ? "bubble.left" : "bubble.left.and.bubble.right")
                    }
                    .accessibilityLabel(hidesLaterReplies ? "返信をすべて表示" : "2件目以降の返信を隠す")
                    .accessibilityValue(hidesLaterReplies ? "1件だけ表示" : "すべて表示")
                    .accessibilityIdentifier("homeReplyVisibilityButton")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        NavigationLink(value: SavedPostsRoute.index) { Label("ブックマーク", systemImage: "bookmark") }
                        NavigationLink(value: TagBrowserRoute.index) { Label("タグで探す", systemImage: "number") }
                        Button {
                            selectedAuthorID = nil
                        } label: {
                            Label("すべてのユーザー", systemImage: selectedAuthorID == nil ? "checkmark" : "person.2")
                        }
                        ForEach(store.personas) { persona in
                            Button {
                                selectedAuthorID = persona.id
                            } label: {
                                Label(persona.displayName, systemImage: selectedAuthorID == persona.id ? "checkmark" : "person.crop.circle")
                            }
                            .accessibilityIdentifier("homeAuthorFilter_\(persona.id.uuidString)")
                        }
                    } label: {
                        Image(systemName: selectedAuthorID == nil ? "line.3.horizontal.decrease.circle" : "line.3.horizontal.decrease.circle.fill")
                    }
                    .accessibilityLabel("投稿者でフィルター")
                    .accessibilityValue(selectedAuthorName ?? "すべてのユーザー")
                    .accessibilityIdentifier("homeAuthorFilterButton")
                }
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        composerIsPresented = true
                    } label: {
                        Image(systemName: "square.and.pencil")
                    }
                    .accessibilityLabel("新しい投稿を書く")
                    .accessibilityHint("投稿画面を開きます")
                    .accessibilityIdentifier("openComposerButton")
                }
            }
            .onChange(of: store.replyNotificationRoute?.id) { _ in openReplyNotificationConversation() }
            .onAppear {
                if isSearchPage { store.search(searchQuery) }
                else { openReplyNotificationConversation() }
            }
            .navigationDestination(for: UUID.self) { thoughtID in
                ThoughtDetailView(store: store, initialThoughtID: thoughtID)
            }
            .navigationDestination(for: SavedPostsRoute.self) { _ in SavedThoughtsView(store: store) }
            .navigationDestination(for: TagBrowserRoute.self) { _ in
                ThoughtTagListView(store: store)
            }
            .navigationDestination(for: TagRoute.self) { route in
                TaggedThoughtListView(store: store, tag: route.tag)
            }
            .sheet(item: $store.exportArtifact) { artifact in
                ShareSheet(url: artifact.url, onFailure: store.sharingFailed)
            }
            .sheet(item: $replyTarget) { thought in AIReplyRequestView(store: store, thought: thought) }
            .sheet(isPresented: $composerIsPresented) {
                NewThoughtComposerView(store: store)
            }
            .confirmationDialog(
                "この投稿を削除しますか？",
                isPresented: deletionDialogIsPresented,
                titleVisibility: .visible
            ) {
                Button("削除", role: .destructive) {
                    let candidate = store.deletionCandidate
                    Task { await store.confirmDeletion(candidate: candidate) }
                }
                .disabled(store.isDeletingThought)
                    .accessibilityIdentifier("confirmDeleteButton")
                Button("キャンセル", role: .cancel) { store.cancelDeletion() }
                    .accessibilityIdentifier("cancelDeleteButton")
            } message: {
                Text("削除した投稿はタイムラインに表示されなくなります。")
            }
            .alert("エラー", isPresented: errorIsPresented) {
                Button("OK") { store.errorMessage = nil }
            } message: {
                Text(store.operationNotices[.app]?.message ?? store.errorMessage ?? "")
            }
        }
    }

    private var timelineFilterStatus: some View {
        Group {
            if (isSearchPage && store.hasSearchQuery) || selectedAuthorID != nil || !hidesLaterReplies {
                VStack(alignment: .leading, spacing: 4) {
                    Group {
                        Text("投稿者：\(selectedAuthorName ?? "すべて")")
                        Text(hidesLaterReplies ? "返信：各会話の最初の返信を表示" : "返信：すべて表示")
                    }
                }
                .font(.caption).foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 16).padding(.vertical, 8)
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("homeTimelineFilterStatus")
    }

    @MainActor
    private func refreshHome() async {
        guard !isRefreshing else { return }
        let clock = ContinuousClock()
        let earliestCompletion = clock.now.advanced(by: .milliseconds(2_300))
        refreshSpeaker = store.personas.filter { $0.kind == .ai }.randomElement()
        isRefreshing = true
        defer {
            isRefreshing = false
            refreshSpeaker = nil
        }

        await Task.yield()
        guard !Task.isCancelled else { return }
        await store.refreshHomeTimeline(searchQuery: searchQuery)
        try? await clock.sleep(until: earliestCompletion)
    }

    private var refreshStatus: some View {
        HStack(spacing: 8) {
            if let refreshSpeaker {
                PersonaIcon(persona: refreshSpeaker, size: 24)
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(refreshSpeaker.displayName).fontWeight(.semibold)
                    Text("ちょっと見てくるね。")
                }
            } else {
                Text("ホームを更新中…")
            }
        }
        .font(.caption)
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 14))
        .padding(.horizontal, 16)
        .padding(.top, 4)
        .allowsHitTesting(false)
        .accessibilityElement(children: .combine)
    }

    private func openReplyNotificationConversation() {
        guard let route = store.replyNotificationRoute, openedReplyNotificationID != route.id else { return }
        openedReplyNotificationID = route.id
        composerIsPresented = false
        replyTarget = nil
        navigationPath = NavigationPath()
        navigationPath.append(route.thoughtID)
    }

    private func focusOnPostedThought(_ thoughtID: UUID, proxy: ScrollViewProxy) {
        guard let request = store.postNavigationRequest, request.thoughtID == thoughtID else { return }
        highlightedThoughtID = thoughtID
        withAnimation(.easeOut(duration: 0.3)) { proxy.scrollTo(thoughtID, anchor: .center) }
        Task {
            try? await Task.sleep(nanoseconds: 1_600_000_000)
            guard highlightedThoughtID == thoughtID else { return }
            withAnimation(.easeOut(duration: 0.3)) { highlightedThoughtID = nil }
            store.acknowledgePostNavigationRequest(id: request.id)
        }
    }

    private var emptyState: some View {
        VStack(spacing: 6) {
            Image(systemName: (isSearchPage && store.hasSearchQuery) ? "text.magnifyingglass" : "square.and.pencil")
                .font(.title2)
                .foregroundStyle(.secondary)
            Text(emptyStateTitle)
                .font(.headline)
            Text(emptyStateDetail)
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 48)
        .padding(.horizontal, 24)
        .multilineTextAlignment(.center)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier((isSearchPage && store.hasSearchQuery) ? "thoughtSearchEmptyState" : "timelineEmptyState")
    }

    private var emptyStateTitle: String {
        if (isSearchPage && store.hasSearchQuery) { return "一致する投稿はありません" }
        if store.hasMoreTimelineThoughts { return "読み込み済みの範囲に表示できる投稿はありません" }
        return selectedAuthorID == nil ? "まだ投稿はありません" : "このユーザーの投稿はありません"
    }

    private var emptyStateDetail: String {
        if (isSearchPage && store.hasSearchQuery) { return "別のキーワードを試してください。" }
        if store.hasMoreTimelineThoughts { return "過去の投稿を読み込んで確認できます。" }
        if selectedAuthorID != nil { return "投稿者の選択を変更できます。" }
        return "右上の鉛筆から\n140文字以内で残してみましょう。"
    }

    private var selectedAuthorName: String? {
        guard let selectedAuthorID else { return nil }
        return store.personas.first(where: { $0.id == selectedAuthorID })?.displayName
    }

    private var deletionDialogIsPresented: Binding<Bool> {
        Binding(
            get: { store.deletionCandidate != nil },
            set: { if !$0 { store.cancelDeletion() } }
        )
    }

    private var errorIsPresented: Binding<Bool> {
        Binding(
            get: { store.errorMessage != nil },
            set: { if !$0 { store.errorMessage = nil } }
        )
    }

    private func isLaterReply(_ thought: Thought) -> Bool {
        guard let replyTargetID = store.replyTargetIDsByThoughtID[thought.id] else { return false }
        return store.replyTargetIDsByThoughtID[replyTargetID] != nil
    }
}

private struct NewThoughtComposerView: View {
    @ObservedObject var store: ThoughtStore
    @Environment(\.dismiss) private var dismiss
    @FocusState private var composerIsFocused: Bool

    @State private var selectedPhotos: [PhotosPickerItem] = []
    @State private var photoJPEGs: [Data] = []
    @State private var photoPreviews: [UIImage?] = []
    @State private var composerError: String?

    var body: some View {
        NavigationStack {
            ScrollView {
                composer
                    .disabled(store.isPosting)
                    .padding(.vertical, 16)
            }
                .scrollDismissesKeyboard(.interactively)
                .background(Color(uiColor: .systemGroupedBackground))
                .navigationTitle("新しい投稿")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("キャンセル") { dismiss() }.disabled(store.isPosting)
                    }
                    ToolbarItem(placement: .confirmationAction) {
                        Button("投稿") {
                            Task {
                                if await store.post(photoJPEGs: photoJPEGs) {
                                    dismiss()
                                } else {
                                    composerError = store.errorMessage ?? "投稿を保存できませんでした。"
                                    store.errorMessage = nil
                                }
                            }
                        }
                        .disabled(!store.canPost || !selectedPhotos.isEmpty)
                        .accessibilityLabel("投稿する")
                        .accessibilityHint("入力した投稿するします")
                        .accessibilityIdentifier("postButton")
                    }
                }
        }
        .interactiveDismissDisabled(store.isPosting)
        .overlay { if store.isPosting { ProgressView("保存中") } }
        .onAppear { composerIsFocused = true }
        .task(id: selectedPhotos) {
            let selection = selectedPhotos
            guard !selection.isEmpty else { return }
            composerError = nil
            do {
                var decoded: [Data] = []
                var previews: [UIImage?] = []
                for item in selection.prefix(4) {
                    guard let data = try await item.loadTransferable(type: Data.self),
                          let jpeg = await Task.detached(priority: .userInitiated, operation: { ThoughtPhotoEncoding.jpeg(from: data) }).value else { throw CocoaError(.fileReadCorruptFile) }
                    try Task.checkCancellation()
                    decoded.append(jpeg)
                    let preview = await ThoughtPhotoCache.shared.decode(jpeg, key: "composer-\(UUID())", maximumPixels: 160)
                    previews.append(preview.map { UIImage(cgImage: $0.image) })
                }
                guard selectedPhotos == selection else { return }
                photoJPEGs = decoded
                photoPreviews = previews
            } catch {
                guard !Task.isCancelled, selectedPhotos == selection else { return }
                composerError = "写真を読み込めませんでした。写真を選び直してください。"
            }
            selectedPhotos = []
        }
    }

    private var composer: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 10) {
                PersonaIcon(persona: store.defaultHumanPersona, size: 36)
                VStack(alignment: .leading, spacing: 1) {
                    Text(store.defaultHumanPersona.displayName)
                        .font(.subheadline.weight(.semibold))
                    Text("投稿する")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
            }

            VStack(spacing: 0) {
                ZStack(alignment: .topLeading) {
                    if store.draft.isEmpty {
                        Text("今なに考えてる？")
                            .foregroundStyle(.tertiary)
                            .padding(.horizontal, 5)
                            .padding(.vertical, 12)
                            .allowsHitTesting(false)
                            .accessibilityHidden(true)
                    }

                    TextEditor(text: Binding(get: { store.draft }, set: store.updateDraft))
                        .focused($composerIsFocused)
                        .scrollContentBackground(.hidden)
                        .padding(.horizontal, 1)
                        .padding(.vertical, 4)
                        .frame(minHeight: 132)
                        .accessibilityLabel("投稿を入力")
                        .accessibilityHint("140文字以内で入力します")
                        .accessibilityIdentifier("thoughtComposer")
                }

                Divider()

                HStack(spacing: 12) {
                    mentionMenu
                    Spacer()
                    characterCount
                }
                .padding(.horizontal, 12)
                .frame(minHeight: 44)
            }
            .padding(.horizontal, 12)
            .background(Color(uiColor: .secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
            .overlay {
                RoundedRectangle(cornerRadius: 16, style: .continuous)
                    .stroke(Color.primary.opacity(0.08), lineWidth: 1)
            }

            PhotosPicker(selection: $selectedPhotos, maxSelectionCount: 4, matching: .images) {
                Label(photoJPEGs.isEmpty ? "写真を添付（最大4枚）" : "写真を選び直す", systemImage: "photo.on.rectangle")
            }
            .disabled(!selectedPhotos.isEmpty)
            if !selectedPhotos.isEmpty { ProgressView("写真を読み込み中") }
            if !photoJPEGs.isEmpty {
                HStack(spacing: 4) {
                    ForEach(photoJPEGs.indices, id: \.self) { index in
                        if photoPreviews.indices.contains(index), let photo = photoPreviews[index] {
                            Image(uiImage: photo).resizable().scaledToFill().frame(width: 64, height: 64).clipped()
                                .accessibilityLabel("添付する写真\(index + 1)")
                        }
                    }
                }
                Button("写真をすべて外す", role: .destructive) { photoJPEGs = []; photoPreviews = [] }.disabled(!selectedPhotos.isEmpty)
            }
            if let composerError {
                Text(composerError)
                    .font(.footnote)
                    .foregroundStyle(.red)
            }

            if !store.mentionSuggestions.isEmpty {
                mentionSuggestionList
                    .transition(.move(edge: .top).combined(with: .opacity))
            }
        }
        .padding(.horizontal, 16)
        .animation(.easeOut(duration: 0.16), value: store.mentionSuggestions.map(\.id))
    }

    private var mentionMenu: some View {
        Menu {
            ForEach(store.personas) { persona in
                Button("\(persona.displayName)  @\(persona.handle)") { store.insertMention(persona) }
            }
            if store.selectedMentionPersona != nil {
                Button("メンションを外す", role: .destructive) { store.removeSelectedMention() }
            }
        } label: {
            Label("メンション", systemImage: "at")
                .font(.subheadline.weight(.semibold))
        }
        .disabled(store.personas.allSatisfy { $0.kind != .ai })
        .accessibilityLabel(store.selectedMentionPersona.map { "\($0.displayName)をメンション中" } ?? "AIをメンション")
        .accessibilityIdentifier("mentionPersonaMenu")
    }

    private var mentionSuggestionList: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("メンション候補")
                .font(.caption.weight(.semibold))
                .foregroundStyle(.secondary)
                .padding(.horizontal, 12)
                .padding(.vertical, 8)

            Divider()

            ScrollView {
                LazyVStack(alignment: .leading, spacing: 0) {
                    ForEach(store.mentionSuggestions) { persona in
                        Button { store.insertMention(persona) } label: {
                            HStack(spacing: 10) {
                                PersonaIcon(persona: persona, size: 30)
                                VStack(alignment: .leading, spacing: 1) {
                                    HStack(spacing: 5) {
                                        Text(persona.displayName)
                                            .font(.subheadline.weight(.medium))
                                        ExternalBrainBadge(store: store, persona: persona)
                                    }
                                    Text("@\(persona.handle)")
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                Text(persona.kind == .human ? "人間" : "AI")
                                    .font(.caption2.weight(.semibold))
                                    .foregroundStyle(.secondary)
                            }
                            .contentShape(Rectangle())
                            .padding(.horizontal, 12)
                            .frame(height: 52)
                        }
                        .buttonStyle(.plain)
                        .accessibilityIdentifier("mentionSuggestion_\(persona.handle)")
                    }
                }
            }
            .frame(height: CGFloat(min(store.mentionSuggestions.count, 3)) * 52)
        }
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay {
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .stroke(Color.primary.opacity(0.08), lineWidth: 1)
        }
        .shadow(color: .black.opacity(0.08), radius: 10, y: 4)
        .accessibilityIdentifier("mentionSuggestionList")
    }

    private var characterCount: some View {
        Text("\(store.draft.count) / \(ThoughtDraft.characterLimit)")
            .font(.caption2.monospacedDigit())
            .foregroundStyle(store.draft.count >= 130 ? Color.orange : Color.secondary)
            .accessibilityLabel("文字数 \(store.draft.count)、上限 \(ThoughtDraft.characterLimit)")
    }

}

private struct TimelineSearchModifier: ViewModifier {
    let enabled: Bool
    @Binding var query: String

    @ViewBuilder
    func body(content: Content) -> some View {
        if enabled {
            content.searchable(text: $query, placement: .navigationBarDrawer(displayMode: .always), prompt: "投稿本文を検索")
        } else {
            content
        }
    }
}

private struct SettingsView: View {
    @ObservedObject var store: ThoughtStore
    @EnvironmentObject private var themeController: ThemeController

    var body: some View {
        NavigationStack {
            Form {
                Section("AI") {
                    NavigationLink { AIPersonaManagementView(store: store, connection: store.cloud) } label: {
                        Label("AIを見る", systemImage: "person.2")
                    }.accessibilityIdentifier("aiPersonaDashboardButton")
                    NavigationLink { AIPostRequestView(store: store) } label: {
                        Label("AIに投稿を依頼", systemImage: "square.and.pencil")
                    }.accessibilityIdentifier("aiPostRequestPageButton")
                    NavigationLink { CloudSettingsView(store: store, connection: store.cloud) } label: {
                        Label("クラウドの運用状況", systemImage: "icloud")
                    }.accessibilityIdentifier("aiCloudDashboardButton")
                    NavigationLink { AIConfigurationView(store: store) } label: {
                        Label("AI設定", systemImage: "slider.horizontal.3")
                    }.accessibilityIdentifier("aiConfigurationButton")
                }
                Section("受信と関心") {
                    NavigationLink { AILetterSettingsView(store: store) } label: {
                        Label("AIレター設定", systemImage: "envelope")
                    }.accessibilityIdentifier("aiLetterSettingsButton")
                    NavigationLink { AIInterestSummariesView(store: store) } label: {
                        Label("最近の関心サマリー", systemImage: "text.magnifyingglass")
                    }
                }
                Section("記憶とナレッジ") {
                    NavigationLink { PersonalMemoryListView(store: store) } label: {
                        Label("あなたについての記憶", systemImage: "brain")
                    }.accessibilityIdentifier("personalMemoriesButton")
                    NavigationLink { KnowledgeManagementView(store: store) } label: {
                        Label("ナレッジ", systemImage: "doc.text.magnifyingglass")
                    }.accessibilityIdentifier("knowledgeManagementButton")
                }
                Section {
                    NavigationLink { InsightsContentView(store: store) } label: {
                        Label("振り返り", systemImage: "sparkles")
                    }.accessibilityIdentifier("legacyInsightsButton")
                } header: {
                    Text("旧機能")
                } footer: {
                    Text("振り返り・サマリー・日記・分析は引き続き利用できます。")
                }
                Section("アプリの設定") {
                    NavigationLink {
                        AppearanceThemeView(controller: themeController)
                    } label: {
                        LabeledContent {
                            Text(themeController.selection.name).foregroundStyle(.secondary)
                        } label: {
                            Label("外観とテーマ", systemImage: "circle.lefthalf.filled")
                        }
                    }
                    .accessibilityIdentifier("appearanceThemeButton")
                    Toggle(isOn: $store.replyNotificationsEnabled) {
                        Label("AI返信の通知", systemImage: "bell")
                    }
                        .accessibilityIdentifier("aiReplyNotificationsToggle")
                    Button { Task { await store.requestLetterNotifications() } } label: {
                        Label("通知の状態を確認", systemImage: "bell.badge")
                    }
                    Text(store.letterNotificationStatus).font(.caption).foregroundStyle(.secondary)
                    Text("通知をタップすると、元の投稿とAIの返信がつながる会話を開きます。")
                        .font(.footnote).foregroundStyle(.secondary)
                }
                Section("投稿の共有") {
                    Button { store.export(.markdown) } label: {
                        Label {
                            VStack(alignment: .leading, spacing: 4) {
                                Text("Markdownを共有")
                                Text("投稿の本文を共有。写真なし").font(.footnote).foregroundStyle(.secondary)
                            }
                        } icon: {
                            Image(systemName: "square.and.arrow.up")
                        }
                    }
                    .accessibilityIdentifier("exportMarkdownButton")

                    Button { store.export(.json) } label: {
                        Label {
                            VStack(alignment: .leading, spacing: 4) {
                                Text("JSONを共有")
                                Text("投稿データを共有。写真なし").font(.footnote).foregroundStyle(.secondary)
                            }
                        } icon: {
                            Image(systemName: "curlybraces")
                        }
                    }
                    .accessibilityIdentifier("exportJSONButton")
                }

                if let manager = store.externalBackupManager {
                    Section("バックアップと復元") {
                        NavigationLink {
                            BackupManagementView(manager: manager)
                        } label: {
                            Label {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text("バックアップ")
                                    Text("写真を含むアプリデータの保存・復元").font(.footnote).foregroundStyle(.secondary)
                                }
                            } icon: {
                                Image(systemName: "externaldrive.badge.timemachine")
                            }
                        }
                        .accessibilityIdentifier("backupManagementButton")
                    }
                }
                Section("トラブル対応") {
                    NavigationLink { OperationErrorLogView(store: store) } label: { Label("エラーログ", systemImage: "exclamationmark.bubble") }
                        .accessibilityIdentifier("operationErrorLogButton")
                }
            }
            .labelStyle(WorkspaceSettingsLabelStyle())
            .themedScrollableBackground()
            .themedScreen(.calm)
            .navigationTitle("設定")
            .navigationBarTitleDisplayMode(.inline)
            .sheet(item: $store.exportArtifact) { artifact in
                ShareSheet(url: artifact.url, onFailure: store.sharingFailed)
            }
        }
    }
}

private struct AIFeaturesView: View {
    @ObservedObject var store: ThoughtStore

    var body: some View { SettingsView(store: store) }
}

private struct PersonalMemoryListView: View {
    @ObservedObject var store: ThoughtStore
    @State private var editing: KnowledgeDraft?

    var body: some View {
        List {
            Section {
                Text("ここで確認して保存した情報を、AIとの会話で参照します。AIの人物像は管理Web、参照資料は「iCloudの資料フォルダ」で管理します。")
                    .font(.footnote).foregroundStyle(.secondary)
                Text("各依頼では、共有先に合う確認済みの記憶から、話題の文字列が一致するものを優先して最大12件参照します。同じ関連度なら新しく更新したものを使います。")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            if let error = store.personalMemoryError {
                Section { Text(error).foregroundStyle(.red) }
            }
            if store.personalMemories.isEmpty {
                Text("保存した記憶はありません").foregroundStyle(.secondary)
            }
            ForEach(store.personalMemories) { memory in
                Button { editing = memory } label: {
                    VStack(alignment: .leading, spacing: 5) {
                        Text(memory.title).foregroundStyle(.primary)
                        Text(memory.body).lineLimit(3).foregroundStyle(.secondary)
                        Text(memory.reviewStatus == .approved ? "確認済み" : "参照を停止中")
                            .font(.caption)
                        Text(memory.provenance.personaID.flatMap { id in
                            store.personas.first { $0.id == id }?.displayName
                        } ?? (memory.provenance.personaID == nil ? "すべてのAIに共有" : "無効化されたAIのみ"))
                            .font(.caption).foregroundStyle(.secondary)
                    }
                }
                .accessibilityIdentifier("personalMemory_\(memory.id.uuidString)")
            }
        }
        .navigationTitle("あなたについての記憶")
        .task { await store.loadPersonalMemories() }
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button {
                    editing = KnowledgeDraft(title: "", type: .memory, project: PersonalMemory.project, source: .manual, body: "")
                } label: {
                    Label("記憶を追加", systemImage: "plus")
                }
                .accessibilityIdentifier("addPersonalMemoryButton")
            }
        }
        .sheet(item: $editing) {
            PersonalMemoryEditorView(store: store, initial: $0)
        }
    }
}

private struct PersonalMemoryEditorView: View {
    @ObservedObject var store: ThoughtStore
    let initial: KnowledgeDraft
    @Environment(\.dismiss) private var dismiss
    @State private var title: String
    @State private var bodyText: String
    @State private var personaID: UUID?
    @State private var enabled: Bool
    @State private var confirmsDeletion = false
    @State private var error: String?

    init(store: ThoughtStore, initial: KnowledgeDraft) {
        self.store = store
        self.initial = initial
        _title = State(initialValue: initial.title)
        _bodyText = State(initialValue: initial.body)
        _personaID = State(initialValue: initial.provenance.personaID)
        _enabled = State(initialValue: initial.reviewStatus != .rejected)
    }

    var body: some View {
        NavigationStack {
            Form {
                Section("あなたが確認した情報") {
                    TextField("タイトル", text: $title)
                        .accessibilityIdentifier("personalMemoryTitle")
                    TextEditor(text: $bodyText)
                        .frame(minHeight: 150)
                        .accessibilityIdentifier("personalMemoryBody")
                    Text("\(bodyText.count) / 2,000文字").font(.caption).foregroundStyle(.secondary)
                }
                Section {
                    Picker("共有する相手", selection: $personaID) {
                        Text("すべてのAI").tag(Optional<UUID>.none)
                        ForEach(store.personas.filter { $0.kind == .ai }) { persona in
                            Text(persona.displayName).tag(Optional(persona.id))
                        }
                        if let id = personaID, !store.personas.contains(where: { $0.id == id }) {
                            Text("無効化されたAI").tag(Optional(id))
                        }
                    }
                    Toggle("会話で参照する", isOn: $enabled)
                        .accessibilityIdentifier("personalMemoryEnabled")
                } footer: {
                    Text("オンで保存すると、選んだ相手へのAI送信時に内容を含めます。内容を訂正するときは、この画面で編集して保存してください。")
                }
                Section("出所") {
                    if let source = initial.provenance.sourceID, let id = UUID(uuidString: source) {
                        NavigationLink("元の投稿を確認") {
                            ThoughtDetailView(store: store, initialThoughtID: id)
                        }
                    } else {
                        Text("本人がこの画面で入力")
                    }
                    LabeledContent("更新日", value: initial.updatedAt.formatted(date: .abbreviated, time: .shortened))
                }
                if store.personalMemories.contains(where: { $0.id == initial.id }) {
                    Section {
                        Button("記憶を削除", role: .destructive) { confirmsDeletion = true }
                    }
                }
                if let error { Section { Text(error).foregroundStyle(.red) } }
            }
            .disabled(store.isSavingPersonalMemory)
            .navigationTitle("記憶を確認")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("キャンセル") { dismiss() }.disabled(store.isSavingPersonalMemory) }
                ToolbarItem(placement: .confirmationAction) {
                    Button("確認して保存") {
                        Task {
                            var value = initial
                            value.title = title.trimmingCharacters(in: .whitespacesAndNewlines)
                            value.body = bodyText.trimmingCharacters(in: .whitespacesAndNewlines)
                            value.provenance.personaID = personaID
                            value.reviewStatus = enabled ? .approved : .rejected
                            value.approvedAt = enabled ? Date() : nil
                            if await store.savePersonalMemory(value) { dismiss() }
                            else { error = store.personalMemoryError }
                        }
                    }
                    .disabled(store.isSavingPersonalMemory)
                    .accessibilityIdentifier("savePersonalMemoryButton")
                }
            }
            .confirmationDialog("この記憶を削除しますか？", isPresented: $confirmsDeletion, titleVisibility: .visible) {
                Button("削除", role: .destructive) {
                    Task {
                        if await store.deletePersonalMemory(initial) { dismiss() }
                        else { error = store.personalMemoryError }
                    }
                }
                Button("キャンセル", role: .cancel) {}
            } message: {
                Text("今後の生成では参照しなくなります。過去の返信に保存された参照内容は履歴として残ります。")
            }
        }
        .interactiveDismissDisabled(store.isSavingPersonalMemory)
        .overlay { if store.isSavingPersonalMemory { ProgressView("保存中") } }
    }
}

private struct AIConfigurationView: View {
    @ObservedObject var store: ThoughtStore

    var body: some View {
        Form {
            Section("AIの設定と運用") {
                NavigationLink { CloudSettingsView(store: store, connection: store.cloud) } label: {
                    Label("AWSの設定・稼働状況", systemImage: "icloud")
                }
                Link("管理コンソールを開く", destination: URL(string: "https://d21p2t01zzan3k.cloudfront.net/index.html")!)
                Text("人物像・モデル・自動投稿・参照資料はサーバーで管理します。iPhoneではAIをフォローして投稿を読み、会話や保存ができます。")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            Section("この端末の会話用接続") {
                NavigationLink { AIProviderSettingsView(store: store) } label: {
                    Label("会話・振り返り用の接続", systemImage: "network")
                }
                Text("会話・振り返りは現在、端末のAPI接続を使用します。サーバーの自動投稿設定とは別です。")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            Section("手動返信") {
                AIReplyPreviewPreferenceToggle(store: store)
                Text("メンションへの自動返信には、この設定は適用されません。")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }

            Section("利用状況") {
                NavigationLink {
                    AIAPIUsageAnalyticsView(store: store)
                } label: {
                    Label("AI使用状況", systemImage: "waveform.path.ecg")
                }
                .accessibilityIdentifier("aiUsageAnalyticsButton")
            }
        }
        .themedScrollableBackground()
        .themedScreen(.expressive)
        .navigationTitle("AI設定")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct AIProviderSettingsView: View {
    @ObservedObject var store: ThoughtStore

    private var hasGeminiConfiguration: Bool {
        Bundle.main.path(forResource: "GoogleService-Info", ofType: "plist") != nil
    }

    var body: some View {
        Form {
            Section("プロバイダー") {
                NavigationLink {
                    GeminiProviderSettingsView(isConfigured: hasGeminiConfiguration)
                } label: {
                    AIProviderSettingsRow(
                        name: "Gemini",
                        detail: hasGeminiConfiguration ? "設定済み" : "未設定",
                        state: hasGeminiConfiguration ? .configured : .notConfigured
                    )
                }
                .accessibilityIdentifier("geminiProviderSettingsButton")

                NavigationLink {
                    OpenAIProviderSettingsView(store: store)
                } label: {
                    AIProviderSettingsRow(
                        name: "OpenAI",
                        detail: store.openAIConnectionLabel,
                        state: store.openAIConnectionIndicator
                    )
                }
                .accessibilityIdentifier("openAIProviderSettingsButton")

                NavigationLink {
                    ClaudeProviderSettingsView()
                } label: {
                    AIProviderSettingsRow(name: "Claude", detail: "未対応", state: .unavailable)
                }
                .accessibilityIdentifier("claudeProviderSettingsButton")
            }

            Section {
                Text("生成にはOpenAIを使います。詳細画面で接続を確認できます。")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
        }
        .themedScrollableBackground()
        .themedScreen(.expressive)
        .navigationTitle("AIサービスの接続")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct AIProviderSettingsRow: View {
    enum State {
        case configured
        case notConfigured
        case unverified
        case unavailable

        var color: Color {
            switch self {
            case .configured: .green
            case .notConfigured: .orange
            case .unverified, .unavailable: .secondary
            }
        }
    }

    let name: String
    let detail: String
    let state: State

    var body: some View {
        HStack(spacing: 10) {
            Circle()
                .fill(state.color)
                .frame(width: 10, height: 10)
                .accessibilityHidden(true)
            Text(name)
            Spacer()
            Text(detail)
                .font(.caption)
                .foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("\(name)、\(detail)")
    }
}

private extension ThoughtStore {
    var openAIConnectionIndicator: AIProviderSettingsRow.State {
        guard hasOpenAIAPIKey else { return .notConfigured }
        switch openAIConnectionCheck {
        case .unchecked, .checking: return .unverified
        case .succeeded: return .configured
        case .failed: return .notConfigured
        }
    }
}

private struct GeminiProviderSettingsView: View {
    let isConfigured: Bool

    var body: some View {
        Form {
            Section("状態") {
                AIProviderSettingsRow(
                    name: "Gemini",
                    detail: isConfigured ? "設定済み" : "未設定",
                    state: isConfigured ? .configured : .notConfigured
                )
                LabeledContent("接続方式", value: "Firebase AI Logic")
                LabeledContent("Model", value: ReviewSummaryAIConfiguration.geminiModelName)
            }

            Section("生成元") {
                Text("現在の生成にはOpenAIを使います。")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
        }
        .themedScrollableBackground()
        .themedScreen(.expressive)
        .navigationTitle("Gemini")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct OpenAIProviderSettingsView: View {
    @ObservedObject var store: ThoughtStore
    @State private var apiKey = ""
    @State private var confirmsRemoval = false
    @State private var keySaveError: String?

    var body: some View {
        Form {
            Section("状態") {
                AIProviderSettingsRow(
                    name: "OpenAI",
                    detail: store.openAIConnectionLabel,
                    state: store.openAIConnectionIndicator
                )
            }

            Section("API key") {
                SecureField("新しいOpenAI API key", text: $apiKey)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .privacySensitive()
                    .accessibilityIdentifier("openAIAPIKeyField")
                Button(store.hasOpenAIAPIKey ? "API keyを置き換える" : "API keyを保存") {
                    if apiKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                        keySaveError = "入力欄にOpenAI APIキーを貼り付けてください。"
                    } else if store.saveOpenAIAPIKey(apiKey) {
                        apiKey = ""
                    } else {
                        keySaveError = store.openAIAPIKeyMessage ?? "端末にキーを保存できませんでした。"
                    }
                }
                .accessibilityIdentifier("saveOpenAIAPIKeyButton")
                if store.hasOpenAIAPIKey {
                    Button("API keyを削除", role: .destructive) {
                        confirmsRemoval = true
                    }
                }
                if let message = store.openAIAPIKeyMessage {
                    Text(message)
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }

            if store.hasOpenAIAPIKey {
                Section {
                    Button("OpenAIへの接続を確認") { Task { await store.checkOpenAIConnection() } }
                        .disabled(store.openAIConnectionCheck == .checking)
                        .accessibilityIdentifier("checkOpenAIConnectionButton")
                    if store.openAIConnectionCheck == .checking {
                        ProgressView("確認中…")
                    }
                    if case .failed(let message) = store.openAIConnectionCheck {
                        Text(message).font(.footnote).foregroundStyle(.secondary)
                    }
                } footer: {
                    Text("確認用の短い文章をOpenAIに送ります。APIの利用料金がかかる場合があります。")
                }
            }

            Section("ヘルプ") {
                DisclosureGroup("APIキーの取得と利用料金") {
                    Text("特典を受け取ったAPI組織のプロジェクトキーを保存すると、その組織のクレジットが使われます。APIは利用量に応じて課金されます。")
                    Link("特典の受け取り・連携手順", destination: URL(string: "https://developers.openai.com/api/docs/guides/chatgpt-api-credits")!)
                    Link("API組織のクレジット残高を確認", destination: URL(string: "https://platform.openai.com/settings/organization/billing/overview")!)
                    Text("API Platformで組織とプロジェクトを選び、「Create new secret key」で作ったキーをこの画面に貼り付けます。")
                    Link("APIキーの管理画面を開く", destination: URL(string: "https://platform.openai.com/api-keys")!)
                }

                DisclosureGroup("生成できないとき") {
                    Text("認証エラー（401・403）は、キーの有効性とプロジェクトの権限を確認してください。")
                    Text("利用上限（429）は、キーの所属組織の残高・有効期限と組織／プロジェクトの利用上限を確認してください。一時的な制限なら時間をおいて再試行できます。")
                }

                DisclosureGroup("接続情報") {
                    LabeledContent("接続方式", value: "OpenAI Responses API")
                    LabeledContent("モデル", value: ReviewSummaryAIConfiguration.openAIModelName)
                    Text("キーはこの端末限定のKeychainに保存されます。接続確認の結果はアプリを開いている間だけ表示します。")
                }
            }
        }
        .themedScrollableBackground()
        .themedScreen(.expressive)
        .navigationTitle("OpenAI")
        .navigationBarTitleDisplayMode(.inline)
        .alert("APIキーを保存できませんでした", isPresented: Binding(
            get: { keySaveError != nil },
            set: { if !$0 { keySaveError = nil } }
        )) {
            Button("OK", role: .cancel) {}
        } message: {
            Text(keySaveError ?? "")
        }
        .confirmationDialog("OpenAI API keyを削除しますか？", isPresented: $confirmsRemoval, titleVisibility: .visible) {
            Button("削除", role: .destructive) { store.removeOpenAIAPIKey() }
            Button("キャンセル", role: .cancel) {}
        }
    }
}

private struct ClaudeProviderSettingsView: View {
    var body: some View {
        Form {
            Section("状態") {
                AIProviderSettingsRow(name: "Claude", detail: "未対応", state: .unavailable)
            }

            Section {
                Text("Claude APIは現在の生成経路へまだ接続されていません。API keyを保存しても利用できないため、設定欄は有効にしていません。")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
        }
        .themedScrollableBackground()
        .themedScreen(.expressive)
        .navigationTitle("Claude")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct MentionsView: View {
    @ObservedObject var store: ThoughtStore
    @State private var selection: InboxKind = .mentions
    @State private var replyTarget: Thought?

    private enum InboxKind: String, CaseIterable, Identifiable {
        case mentions = "メンション"
        case replies = "返信"

        var id: Self { self }
    }

    private var items: [Thought] {
        store.incomingMentionAndReplyThoughts().filter { thought in
            let isReply = store.replyTargetIDsByThoughtID[thought.id] != nil
            return selection == .replies ? isReply : !isReply
        }
    }

    var body: some View {
        let items = self.items
        VStack(spacing: 0) {
            Picker("履歴の種類", selection: $selection) {
                ForEach(InboxKind.allCases) { kind in
                    Text(kind.rawValue).tag(kind)
                }
            }
            .pickerStyle(.segmented)
            .padding(.horizontal, 16)
            .padding(.vertical, 10)
            .accessibilityIdentifier("mentionsKindPicker")

            ScrollView {
                LazyVStack(spacing: 0) {
                    if items.isEmpty {
                        emptyState
                    } else {
                        ForEach(items) { thought in
                            let replyTarget = store.replyTargetsByThoughtID[thought.id]
                            ThoughtRow(
                                store: store,
                                thought: thought,
                                persona: store.personasByThoughtID[thought.id] ?? store.defaultHumanPersona,
                                mentionedPersona: store.mentionedPersonasByThoughtID[thought.id],
                                replyTarget: replyTarget,
                                replyTargetPersona: replyTarget.flatMap { store.personasByThoughtID[$0.id] },
                                tags: store.tagsByThoughtID[thought.id] ?? [],
                                onRequestReply: { self.replyTarget = thought },
                                onDelete: { store.requestDeletion(of: thought) }
                            )
                            .accessibilityIdentifier("mentionItem_\(thought.id.uuidString)")
                            if thought.id != items.last?.id {
                                Divider().padding(.leading, 16)
                            }
                        }
                    }
                    TimelineLoadMoreView(store: store)
                }
            }
        }
        .themedScreen(.calm)
        .navigationTitle("メンション・返信履歴")
        .navigationBarTitleDisplayMode(.inline)
        .navigationDestination(for: UUID.self) { thoughtID in
            ThoughtDetailView(store: store, initialThoughtID: thoughtID)
        }
        .sheet(item: $replyTarget) { thought in
            AIReplyRequestView(store: store, thought: thought)
        }
        .confirmationDialog(
            "この投稿を削除しますか？",
            isPresented: deletionDialogIsPresented,
            titleVisibility: .visible
        ) {
            Button("削除", role: .destructive) {
                let candidate = store.deletionCandidate
                Task { await store.confirmDeletion(candidate: candidate) }
            }
            .disabled(store.isDeletingThought)
            Button("キャンセル", role: .cancel) { store.cancelDeletion() }
        } message: {
            Text("削除した投稿はタイムラインに表示されなくなります。")
        }
    }

    private var emptyState: some View {
        VStack(spacing: 8) {
            Image(systemName: selection == .mentions ? "at" : "arrowshape.turn.up.left")
                .font(.title2)
                .foregroundStyle(.secondary)
            Text(store.hasMoreTimelineThoughts ? "読み込み済みの範囲に履歴はありません"
                 : selection == .mentions ? "メンションはありません" : "返信はありません")
                .font(.headline)
            Text(selection == .mentions
                 ? "自分またはAI宛てのメンションがここに表示されます。"
                 : "投稿への返信がここに表示されます。")
                .font(.subheadline)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
        }
        .frame(maxWidth: .infinity, minHeight: 240)
        .padding(.horizontal, 24)
        .accessibilityIdentifier("mentionsEmptyState")
    }

    private var deletionDialogIsPresented: Binding<Bool> {
        Binding(
            get: { store.deletionCandidate != nil },
            set: { if !$0 { store.cancelDeletion() } }
        )
    }
}

private struct TimelineLoadMoreView: View {
    @ObservedObject var store: ThoughtStore

    var body: some View {
        Group {
            if let message = store.timelinePaginationError {
                VStack(spacing: 8) {
                    Text(message)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    Button("再読み込み") { store.loadMoreTimelineThoughts() }
                        .buttonStyle(.bordered)
                }
                .padding(.vertical, 16)
            } else if store.isLoadingTimelinePage {
                ProgressView("過去の投稿を読み込み中…")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .padding(.vertical, 16)
            } else if store.hasMoreTimelineThoughts {
                Button("過去の投稿を30件読み込む") { store.loadMoreTimelineThoughts() }
                    .buttonStyle(.bordered)
                    .padding(.vertical, 16)
            }
        }
        .frame(maxWidth: .infinity)
        .accessibilityIdentifier("timelineLoadMore")
    }
}

private struct InsightsContentView: View {
    @ObservedObject var store: ThoughtStore
    @Environment(\.scenePhase) private var scenePhase
    @State private var pendingReviews: [ThoughtStore.PendingReview] = []

    var body: some View {
        List {
            if !pendingReviews.isEmpty {
                Section("まだ作成していない振り返り") {
                    ForEach(pendingReviews) { review in
                        NavigationLink {
                            reviewDestination(review)
                        } label: {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(review.title)
                                Text(review.period).font(.subheadline).foregroundStyle(.secondary)
                            }
                        }
                        .accessibilityIdentifier("pendingReview_\(review.id)")
                        Button("この期間をスキップ") {
                            store.skipReviewPrompt(review)
                            refreshPendingReviews()
                        }
                        .accessibilityIdentifier("skipReviewPrompt_\(review.id)")
                    }
                }
            }
            Section("サマリー") {
                NavigationLink {
                    SummaryLibraryView(store: store)
                } label: {
                    Label("サマリーを見る", systemImage: "doc.text.magnifyingglass")
                }
                .accessibilityIdentifier("insightsSummaryLibraryButton")
            }
            Section("日記") {
                NavigationLink {
                    JournalCalendarView(store: store)
                } label: {
                    Label("日記を見る", systemImage: "book.closed")
                }
                .accessibilityIdentifier("insightsJournalButton")
            }
            Section("作成") {
                NavigationLink {
                    WeeklyReviewListView(store: store)
                } label: {
                    Label("週間レビュー", systemImage: "calendar.badge.clock")
                }
                .accessibilityIdentifier("insightsWeeklyReviewButton")
                NavigationLink {
                    DailySummaryCalendarView(store: store)
                } label: {
                    Label("日次サマリー", systemImage: "calendar.badge.checkmark")
                }
                .accessibilityIdentifier("insightsDailySummaryButton")
            }
            Section("分析") {
                NavigationLink {
                    ThoughtAnalyticsView(store: store)
                } label: {
                    Label("投稿の分析", systemImage: "chart.line.uptrend.xyaxis")
                }
                .accessibilityIdentifier("insightsAnalyticsButton")
            }
        }
        .themedScrollableBackground()
        .themedScreen(.expressive)
        .navigationTitle("振り返り")
        .onAppear(perform: refreshPendingReviews)
        .onChange(of: scenePhase) { phase in
            if phase == .active { refreshPendingReviews() }
        }
        .navigationBarTitleDisplayMode(.inline)
    }

    private func refreshPendingReviews() {
        pendingReviews = store.pendingReviews()
    }

    @ViewBuilder
    private func reviewDestination(_ review: ThoughtStore.PendingReview) -> some View {
        switch review.kind {
        case .daily:
            DailySummaryDetailView(store: store, day: review.interval.start)
        case .weekly:
            WeeklyReviewDetailView(store: store, interval: review.interval, calendar: reviewCalendar)
        }
    }

    private var reviewCalendar: Calendar {
        var calendar = Calendar.current
        calendar.firstWeekday = 2
        calendar.locale = Locale(identifier: "ja_JP")
        return calendar
    }
}

private struct ToolsView: View {
    @ObservedObject var store: ThoughtStore
    @Environment(\.openURL) private var openURL
    @State private var launchError: String?

    private let columns = Array(repeating: GridItem(.flexible(), spacing: 12), count: 3)

    var body: some View {
        NavigationStack {
            ScrollView {
                LazyVGrid(columns: columns, spacing: 12) {
                    ForEach(store.secondBrainApps) { app in
                        tile(for: app)
                    }
                }
                .padding(16)
            }
            .themedScreen(.expressive)
            .navigationTitle("ツール")
            .navigationBarTitleDisplayMode(.inline)
            .overlay {
                if store.secondBrainApps.isEmpty {
                    VStack(spacing: 12) {
                        Image(systemName: "square.grid.3x3")
                            .font(.largeTitle)
                            .foregroundStyle(.secondary)
                        Text("ツールはありません")
                            .font(.headline)
                        Text("利用できるApp / Toolが追加されると、ここに表示されます。")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                            .multilineTextAlignment(.center)
                    }
                    .padding(24)
                }
            }
            .alert("ツールを開けません", isPresented: launchErrorIsPresented) {
                Button("OK") { launchError = nil }
            } message: {
                Text(launchError ?? "")
            }
        }
    }

    @ViewBuilder
    private func tile(for app: SecondBrainApp) -> some View {
        switch app.launchTarget {
        case .nativeFeature(let feature):
            NavigationLink {
                nativeDestination(feature)
            } label: {
                ToolTile(app: app)
            }
            .buttonStyle(.plain)
            .accessibilityIdentifier("toolTile_\(app.id.uuidString)")
        case .webURL(let value), .localURL(let value), .deepLink(let value):
            Button {
                launch(value, appName: app.name)
            } label: {
                ToolTile(app: app)
            }
            .buttonStyle(.plain)
            .accessibilityIdentifier("toolTile_\(app.id.uuidString)")
        }
    }

    @ViewBuilder
    private func nativeDestination(_ feature: SecondBrainNativeFeature) -> some View {
        switch feature {
        case .ai:
            AIFeaturesView(store: store)
        case .knowledge:
            KnowledgeManagementView(store: store)
        case .insights:
            InsightsContentView(store: store)
        }
    }

    private func launch(_ value: String, appName: String) {
        guard let url = URL(string: value) else {
            launchError = "\(appName)の起動先URLが不正です。"
            return
        }
        openURL(url) { accepted in
            if !accepted {
                launchError = "\(appName)を開けませんでした。"
            }
        }
    }

    private var launchErrorIsPresented: Binding<Bool> {
        Binding(
            get: { launchError != nil },
            set: { if !$0 { launchError = nil } }
        )
    }
}

private struct ToolTile: View {
    let app: SecondBrainApp

    var body: some View {
        VStack(spacing: 8) {
            Image(systemName: app.icon)
                .font(.title2.weight(.semibold))
                .foregroundStyle(.tint)
                .accessibilityHidden(true)
            Text(app.name)
                .font(.caption.weight(.semibold))
                .foregroundStyle(.primary)
                .multilineTextAlignment(.center)
                .lineLimit(2)
                .minimumScaleFactor(0.8)
        }
        .padding(8)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .aspectRatio(1, contentMode: .fit)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay {
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .stroke(Color.primary.opacity(0.08), lineWidth: 1)
        }
        .contentShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
        .accessibilityElement(children: .combine)
        .accessibilityLabel(app.name)
        .accessibilityHint(app.description.isEmpty ? "開きます" : app.description)
    }
}

private struct ProfileTabView: View {
    @ObservedObject var store: ThoughtStore

    var body: some View {
        NavigationStack {
            ActorProfileView(store: store, persona: store.defaultHumanPersona, allowsEditing: true)
                .themedScreen(.expressive)
                .toolbar {
                    ToolbarItem(placement: .topBarLeading) {
                        NavigationLink(value: SavedPostsRoute.index) { Image(systemName: "bookmark") }
                            .accessibilityLabel("ブックマーク")
                    }
                }
                .navigationDestination(for: SavedPostsRoute.self) { _ in SavedThoughtsView(store: store) }
                .navigationDestination(for: UUID.self) { ThoughtDetailView(store: store, initialThoughtID: $0) }
                .navigationDestination(for: TagRoute.self) { TaggedThoughtListView(store: store, tag: $0.tag) }
        }
    }
}

private struct SavedThoughtsView: View {
    @ObservedObject var store: ThoughtStore
    var body: some View {
        List {
            if store.isLoadingBookmarks {
                ProgressView("ブックマークを読み込み中…")
            }
            if let error = store.bookmarksError {
                Text(error).foregroundStyle(.red)
                Button("再取得") { store.loadBookmarks() }
                    .frame(minHeight: 44)
                    .disabled(store.isLoadingBookmarks)
            }
            if store.bookmarkedThoughts.isEmpty && !store.isLoadingBookmarks && store.bookmarksError == nil {
                Text("ブックマークはありません。投稿下のしおりアイコンから追加できます。")
                    .foregroundStyle(.secondary)
            }
            ForEach(store.bookmarkedThoughts) { thought in
                VStack(alignment: .leading, spacing: 8) {
                    NavigationLink(value: thought.id) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(store.personasByThoughtID[thought.id]?.displayName ?? "投稿")
                                .font(.caption).foregroundStyle(.secondary)
                            Text(ThoughtDisplayText.body(thought, author: store.personasByThoughtID[thought.id]))
                                .lineLimit(5)
                        }
                    }
                    Button { store.toggleBookmark(thought) } label: { Label("ブックマークを解除", systemImage: "bookmark.fill") }
                        .font(.caption).buttonStyle(.plain)
                        .disabled(!store.canToggleBookmarks)
                }
                .padding(.vertical, 4)
            }
        }
        .navigationTitle("ブックマーク")
        .onAppear { store.loadBookmarks() }
    }
}

private enum AILetterNavigationRoute: Hashable { case letter(UUID) }

private struct AILettersView: View {
    @ObservedObject var store: ThoughtStore
    @State private var navigationPath = NavigationPath()
    @State private var openedNotificationID: UUID?

    private func openNotifiedLetter() {
        guard let route = store.letterNotificationRoute, openedNotificationID != route.id else { return }
        openedNotificationID = route.id
        navigationPath = NavigationPath()
        navigationPath.append(AILetterNavigationRoute.letter(route.letterID))
        store.acknowledgeLetterNotification(id: route.id)
    }

    var body: some View {
        NavigationStack(path: $navigationPath) {
            List {
                Section("受信箱") {
                    if store.isCheckingLetters { ProgressView("最近の関心とニュースを確認中…") }
                    if store.letters.isEmpty {
                        WorkspaceEmptyState(title: "レターはまだありません", detail: "あなた宛てのレターが届くと、ここに並びます。", symbol: "envelope")
                    }
                    ForEach(store.letters) { letter in
                        NavigationLink(value: AILetterNavigationRoute.letter(letter.id)) {
                            HStack(spacing: 10) {
                                Circle()
                                    .fill(letter.readAt == nil ? Color.accentColor : Color.clear)
                                    .frame(width: 8, height: 8)
                                    .accessibilityHidden(true)
                                Text(letter.matchReason)
                                    .font(.body.weight(letter.readAt == nil ? .semibold : .regular))
                                    .lineLimit(2)
                            }
                            .padding(.vertical, 12)
                        }
                        .accessibilityLabel(letter.matchReason)
                        .accessibilityValue(letter.readAt == nil ? "未読" : "既読")
                        .accessibilityIdentifier("aiLetterRow_\(letter.id.uuidString)")
                    }
                }

            }
            .navigationDestination(for: AILetterNavigationRoute.self) { route in
                switch route {
                case .letter(let id):
                    if let letter = store.letters.first(where: { $0.id == id }) {
                        AILetterDetailView(store: store, letter: letter)
                    } else {
                        Text("このレターは現在表示できません。受信箱から確認してください。")
                            .foregroundStyle(.secondary).padding()
                    }

                }
            }
            .onAppear { store.loadLetters(); openNotifiedLetter() }
            .onChange(of: store.letterNotificationRoute?.id) { _ in openNotifiedLetter() }
            .listStyle(.plain)
            .themedScrollableBackground()
            .themedScreen(.calm)
            .navigationTitle("AIレター")
            .refreshable { await store.syncCloudIfNeeded(); await store.checkRelevantLetters() }
            .task { store.loadLetters(); await store.refreshLetterNotificationStatus(); await store.checkRelevantLetters() }
            .onChange(of: store.lettersEnabled) { enabled in if enabled { Task { await store.checkRelevantLetters() } } }
        }
    }
}

private struct AILetterSettingsView: View {
    @ObservedObject var store: ThoughtStore

    var body: some View {
        Form {
            Section {
                Text("最近48時間のあなたの関心と、新しい公式ニュースが極めて強く一致したときだけ届く私信です。話題がなければ届きません。")
                    .font(.subheadline).foregroundStyle(.secondary)
                Toggle("AIレターを受け取る", isOn: $store.lettersEnabled)
                Text("クラウド同期で保存済みレターをWebにも反映します。受信箱は所有者共通で、既読状態も同期します。")
                    .font(.footnote).foregroundStyle(.secondary)
                Button { Task { await store.requestLetterNotifications() } } label: {
                    Label("新着通知を許可", systemImage: "bell")
                }
                Text(store.letterNotificationStatus).font(.caption).foregroundStyle(.secondary)
            }
            Section {
                Text("通知は受信処理が動いたときに届きます。アプリ終了中の即時プッシュには未対応です。バックグラウンドでの確認はOpenAI設定のバックグラウンド実行許可と、iOSの実行判断に依存します。")
                    .font(.footnote).foregroundStyle(.secondary)
                if let message = store.letterMessage { Text(message).font(.footnote).foregroundStyle(.secondary) }
            }
        }
        .navigationTitle("AIレター設定")
        .navigationBarTitleDisplayMode(.inline)
        .onAppear { store.loadLetters() }
        .task { await store.refreshLetterNotificationStatus() }
        .onChange(of: store.lettersEnabled) { enabled in
            if enabled { Task { await store.checkRelevantLetters() } }
        }
    }
}

private struct AIInterestSummariesView: View {
    @ObservedObject var store: ThoughtStore

    var body: some View {
        List {
            Text("判定には今から48時間以内の本人の発言だけを使います。以下は過去のサマリー記録で、期限が過ぎた内容は次の判定に使いません。")
                .font(.footnote).foregroundStyle(.secondary)
            ForEach(store.interestSummaries) { summary in
                VStack(alignment: .leading, spacing: 8) {
                    Text(ThoughtDateText.string(for: summary.createdAt)).font(.caption).foregroundStyle(.secondary)
                    Text(summary.body).font(.subheadline)
                }
            }
        }
        .navigationTitle("最近の関心")
        .onAppear { store.loadLetters() }
    }
}


private struct AILetterDetailView: View {
    @ObservedObject var store: ThoughtStore
    let letter: AILetter
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Text("\(letter.senderName)から、あなたへ").font(.title3.weight(.semibold))
                Text(ThoughtDateText.string(for: letter.createdAt)).font(.caption).foregroundStyle(.secondary)
                Text(letter.body).font(.body).lineSpacing(7)
                    .accessibilityIdentifier("aiLetterBody_\(letter.id.uuidString)")
                Divider()
                Text("このレターが届いた理由").font(.headline)
                Text(letter.matchReason).font(.subheadline)
                if let url = letter.sourceURL { Link("根拠の公式ニュースを読む", destination: url) }
            }.frame(maxWidth: .infinity, alignment: .leading).padding(24)
        }
        .navigationTitle("AIレター").navigationBarTitleDisplayMode(.inline)
        .onAppear { store.markLetterRead(letter) }
    }
}

private struct BackupManagementView: View {
    enum PickerPurpose: Identifiable { case destination, restore; var id: Int { self == .destination ? 0 : 1 } }
    @ObservedObject var manager: ExternalBackupManager
    @State private var pickerPurpose: PickerPurpose?

    var body: some View {
        Form {
            if let description = manager.operationDescription {
                Section { ProgressView(description).accessibilityIdentifier("externalBackupProgress") }
            }
            Section("保存先") {
                LabeledContent("フォルダ", value: manager.destinationName ?? "未選択")
                LabeledContent("状態", value: manager.destinationAvailable ? "利用可能" : "利用できません")
                Button("バックアップ保存先を選択") { pickerPurpose = .destination }
                    .accessibilityIdentifier("selectBackupDestinationButton")
            }
            Section {
                LabeledContent("最終バックアップ") {
                    Text(manager.lastBackupAt?.formatted(date: .numeric, time: .shortened) ?? "未作成")
                }
                Button("今すぐバックアップ") { manager.createBackup() }
                    .disabled(!manager.destinationAvailable)
                    .accessibilityIdentifier("createExternalBackupButton")
            } header: {
                Text("外部完全バックアップ")
            } footer: {
                Text("SQLite全体をFilesまたはiCloud Driveへ保存します。アプリ内の2世代バックアップやMarkdown／JSONの書き出しとは別の、削除・再インストール時の復旧用です。")
            }
            Section {
                Button("バックアップから復元", role: .destructive) { pickerPurpose = .restore }
                    .accessibilityIdentifier("restoreExternalBackupButton")
            } header: {
                Text("復元")
            } footer: {
                Text("選択後に内容を検証し、確認画面を表示します。現在のデータは次回起動時まで置き換えません。")
            }
        }
        .disabled(manager.isBusy)
        .navigationTitle("バックアップ")
        .navigationBarTitleDisplayMode(.inline)
        .navigationBarBackButtonHidden(manager.isBusy)
        .interactiveDismissDisabled(manager.isBusy)
        .onAppear { manager.refreshDestinationStatus() }
        .sheet(item: $pickerPurpose) { purpose in
            FolderPicker { url in
                pickerPurpose = nil
                if purpose == .destination { manager.selectDestination(url) }
                else { manager.prepareRestoreSelection(url) }
            } onCancel: { pickerPurpose = nil }
        }
        .alert("バックアップから復元", isPresented: restoreConfirmationIsPresented) {
            Button("キャンセル", role: .cancel) { manager.cancelRestore() }
            Button("復元する", role: .destructive) { manager.confirmRestore() }
        } message: {
            Text("現在の投稿・写真・AIなど、アプリのデータをこのバックアップで置き換えます。\n\nバックアップ日時: \(manager.restoreCandidate?.manifest.createdAt.formatted(date: .numeric, time: .shortened) ?? "不明")\n\n適用は次回アプリ起動時です。")
        }
        .alert("バックアップ", isPresented: messageIsPresented) {
            Button("OK") { manager.message = nil }
        } message: { Text(manager.message ?? "") }
    }

    private var restoreConfirmationIsPresented: Binding<Bool> {
        Binding(get: { manager.restoreCandidate != nil && !manager.isBusy && manager.message == nil }, set: { if !$0 { manager.cancelRestore() } })
    }
    private var messageIsPresented: Binding<Bool> {
        Binding(get: { manager.message != nil }, set: { if !$0 { manager.message = nil } })
    }
}

private enum SavedPostsRoute: Hashable { case index }

private enum TagBrowserRoute: Hashable { case index }

private struct TagRoute: Hashable {
    let tag: ThoughtTag
}

/// 本文末尾のタグを文字幅で左詰めに折り返す。
private struct ThoughtTagFlowLayout: Layout {
    private func positions(_ subviews: Subviews, width: CGFloat) -> (points: [CGPoint], size: CGSize) {
        var points: [CGPoint] = []
        var x: CGFloat = 0
        var y: CGFloat = 0
        var rowHeight: CGFloat = 0
        var usedWidth: CGFloat = 0
        for view in subviews {
            let size = view.sizeThatFits(ProposedViewSize(width: width, height: nil))
            if x > 0 && x + size.width > width {
                x = 0
                y += rowHeight + 2
                rowHeight = 0
            }
            points.append(CGPoint(x: x, y: y))
            usedWidth = max(usedWidth, x + size.width)
            x += size.width + 10
            rowHeight = max(rowHeight, size.height)
        }
        return (points, CGSize(width: usedWidth, height: y + rowHeight))
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        positions(subviews, width: proposal.width ?? .greatestFiniteMagnitude).size
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let layout = positions(subviews, width: bounds.width)
        for (index, view) in subviews.enumerated() {
            view.place(at: CGPoint(x: bounds.minX + layout.points[index].x, y: bounds.minY + layout.points[index].y), anchor: .topLeading, proposal: ProposedViewSize(width: bounds.width, height: nil))
        }
    }
}

private struct TagStrip: View {
    let tags: [ThoughtTag]

    var body: some View {
        if !tags.isEmpty {
            ThoughtTagFlowLayout {
                ForEach(Array(tags.prefix(5))) { tag in
                    NavigationLink(value: TagRoute(tag: tag)) {
                        Text("#" + (tag.name.components(separatedBy: "/").last ?? tag.name))
                            .font(.subheadline)
                            .foregroundStyle(.tint)
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(.vertical, 3)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("タグ \(tag.name)")
                    .accessibilityHint("このタグの投稿一覧を開きます")
                    .accessibilityIdentifier("thoughtTag_\(tag.id.uuidString)")
                }
                if tags.count > 5 {
                    Text("+\(tags.count - 5)")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .accessibilityLabel("他\(tags.count - 5)個のタグ")
                }
            }
        }
    }

}

private struct ThoughtTagListView: View {
    @ObservedObject var store: ThoughtStore

    var body: some View {
        Group {
            if store.allTags.isEmpty {
                VStack(spacing: 8) {
                    Image(systemName: "tag").font(.title2).foregroundStyle(.secondary)
                    Text("タグはありません").font(.headline)
                    Text("投稿の詳細からタグを追加できます。").font(.subheadline).foregroundStyle(.secondary)
                }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .padding(24)
                    .accessibilityIdentifier("thoughtTagListEmptyState")
            } else {
                List {
                    Section {
                        Text("共通ジャンルから細かい話題へ絞り込めます。共通ジャンルでは配下の投稿もまとめて表示します。")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                    ForEach(Array(ThoughtTagPolicy.genres.enumerated()), id: \.offset) { index, genre in
                        DisclosureGroup(genre) {
                            NavigationLink("このジャンルのすべて", value: TagRoute(tag: store.allTags.first { $0.name == genre } ?? ThoughtTag(id: UUID(uuidString: String(format: "00000000-0000-0000-0000-%012d", index + 1))!, name: genre)))
                            ForEach(store.allTags.filter { $0.name != genre && ThoughtTagPolicy.genre(of: $0.name) == genre }) { tag in
                                NavigationLink(value: TagRoute(tag: tag)) { Text("#" + (tag.name.components(separatedBy: "/").last ?? tag.name)) }
                                    .accessibilityIdentifier("tagListItem_\(tag.id.uuidString)")
                            }
                        }
                    }
                    Section("その他・これまでのタグ") {
                        ForEach(store.allTags.filter { ThoughtTagPolicy.genre(of: $0.name) == nil }) { tag in
                            NavigationLink(value: TagRoute(tag: tag)) { Text("#" + tag.name) }
                                .accessibilityIdentifier("tagListItem_\(tag.id.uuidString)")
                        }
                    }
                }
            }
        }
        .navigationTitle("タグ")
        .navigationBarTitleDisplayMode(.inline)
        .onAppear { store.loadAllTags() }
    }
}

private struct TaggedThoughtListView: View {
    @ObservedObject var store: ThoughtStore
    let tag: ThoughtTag

    var body: some View {
        Group {
            if store.isLoadingTaggedThoughts {
                ProgressView("投稿を読み込んでいます…")
            } else if let message = store.taggedThoughtsError {
                VStack(spacing: 12) {
                    Text(message).foregroundStyle(.secondary)
                    Button("再読み込み") { Task { await store.loadThoughts(taggedWith: tag) } }
                }
                .padding(24)
            } else if store.taggedThoughts.isEmpty {
                VStack(spacing: 8) {
                    Image(systemName: "tag").font(.title2).foregroundStyle(.secondary)
                    Text("投稿はありません").font(.headline)
                    Text("削除されていない投稿はありません。").font(.subheadline).foregroundStyle(.secondary)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .padding(24)
            } else {
                ScrollView {
                    LazyVStack(spacing: 0) {
                        ForEach(store.taggedThoughts) { thought in
                            VStack(alignment: .leading, spacing: 8) {
                                NavigationLink(value: thought.id) {
                                    VStack(alignment: .leading, spacing: 8) {
                                        Text(ThoughtDisplayText.body(thought, author: store.personasByThoughtID[thought.id]))
                                            .font(.body)
                                            .frame(maxWidth: .infinity, alignment: .leading)
                                            .multilineTextAlignment(.leading)
                                    }
                                }
                                .buttonStyle(.plain)
                                .accessibilityIdentifier("taggedThought_\(thought.id.uuidString)")
                                TagStrip(tags: store.tagsByThoughtID[thought.id] ?? [])
                                Text(ThoughtDateText.string(for: thought.createdAt))
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                            .padding(.horizontal, 16)
                            .padding(.vertical, 14)
                            if thought.id != store.taggedThoughts.last?.id { Divider().padding(.leading, 16) }
                        }
                    }
                }
            }
        }
        .navigationTitle(tag.name)
        .navigationBarTitleDisplayMode(.inline)
        .task(id: tag.id) { await store.loadThoughts(taggedWith: tag) }
        .refreshable { await store.loadThoughts(taggedWith: tag) }
    }
}

private struct ThoughtTagEditorView: View {
    @ObservedObject var store: ThoughtStore
    let thought: Thought
    @State private var newTagName = ""
    @State private var selectedGenre = ThoughtTagPolicy.genres[0]
    @Environment(\.dismiss) private var dismiss

    private var currentTags: [ThoughtTag] { store.tagsByThoughtID[thought.id] ?? [] }
    private var availableTags: [ThoughtTag] {
        let currentIDs = Set(currentTags.map(\.id))
        return store.allTags.filter { !currentIDs.contains($0.id) }
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Text("共通ジャンル＋細かい話題で、合計3〜4個が目安・最大5個。内容に合うものだけ付けます。AIの新しい発言は本文のキーワードから自動分類します。")
                        .font(.footnote).foregroundStyle(.secondary)
                    Text("現在 \(currentTags.count) / 5個")
                }
                Section("ジャンル・話題から選ぶ") {
                    ForEach(ThoughtTagPolicy.genres, id: \.self) { genre in
                        DisclosureGroup(genre) {
                            tagChoice(genre)
                            ForEach(ThoughtTagPolicy.topics.filter { $0.genre == genre }.map { $0.genre + "/" + $0.name }, id: \.self) { name in
                                tagChoice(name)
                            }
                        }
                    }
                }
                Section("現在のタグ") {
                    if currentTags.isEmpty { Text("タグなし").foregroundStyle(.secondary) }
                    ForEach(currentTags) { tag in
                        HStack {
                            Label(tag.name, systemImage: "tag")
                            Spacer()
                            Button("削除", role: .destructive) { Task { await store.removeTag(tag, from: thought.id) } }
                                .accessibilityIdentifier("removeThoughtTag_\(tag.id.uuidString)")
                        }
                    }
                }
                if !availableTags.isEmpty {
                    Section("既存タグを追加") {
                        ForEach(availableTags) { tag in
                            Button { Task { await store.addTag(named: tag.name, to: thought.id) } } label: {
                                Label(tag.name, systemImage: "plus.circle")
                                    .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                                    .contentShape(Rectangle())
                            }
                            .accessibilityIdentifier("attachExistingTag_\(tag.id.uuidString)")
                        }
                    }
                }
                Section("細かい話題を追加") {
                    Picker("共通ジャンル", selection: $selectedGenre) {
                        ForEach(ThoughtTagPolicy.genres, id: \.self) { Text($0).tag($0) }
                    }
                    TextField("タグ名", text: $newTagName)
                        .textInputAutocapitalization(.never)
                        .submitLabel(.done)
                        .accessibilityIdentifier("newThoughtTagField")
                        .onSubmit(addNewTag)
                    Button("タグを追加", action: addNewTag)
                        .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                        .contentShape(Rectangle())
                        .disabled(ThoughtTag.displayName(from: newTagName) == nil || currentTags.count >= 5)
                        .accessibilityIdentifier("addThoughtTagButton")
                }
                if let message = store.tagMessage {
                    Section { Text(message).foregroundStyle(.secondary) }
                }
            }
            .disabled(store.isUpdatingTags)
            .interactiveDismissDisabled(store.isUpdatingTags)
            .navigationTitle("タグを編集")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("完了") { dismiss() }.accessibilityIdentifier("closeThoughtTagEditor")
                }
            }
            .onAppear {
                store.refreshTags(for: [thought.id])
                store.loadAllTags()
                store.tagMessage = nil
            }
        }
    }

    private func tagChoice(_ name: String) -> some View {
        let attached = currentTags.contains { $0.normalizedName == ThoughtTag.normalize(name) }
        return Button { Task { await store.addTag(named: name, to: thought.id) } } label: {
            Label("#" + (name.components(separatedBy: "/").last ?? name), systemImage: attached ? "checkmark" : "plus.circle")
        }
        .disabled(attached || currentTags.count >= ThoughtTagPolicy.maximumCount)
    }

    private func addNewTag() {
        guard let displayName = ThoughtTag.displayName(from: newTagName) else { return }
        let submittedName = newTagName
        let submittedGenre = selectedGenre
        Task {
            let saved = await store.addTag(named: submittedGenre + "/" + displayName.replacingOccurrences(of: "/", with: "・"), to: thought.id)
            if saved, newTagName == submittedName, selectedGenre == submittedGenre { newTagName = "" }
        }
    }
}

private struct ThoughtDetailView: View {
    @ObservedObject var store: ThoughtStore
    let initialThoughtID: UUID
    let startsWithReply: Bool
    @State private var didOpenInitialReply = false
    @Environment(\.dismiss) private var dismiss
    @Environment(\.appTheme) private var theme
    @State private var currentThoughtID: UUID
    @State private var showsComposer = false
    @State private var showsTagEditor = false
    @State private var showsAIReply = false
    @State private var showsHumanReplyComposer = false
    @State private var replyDraftTargetID: UUID?
    @State private var replyDrafts: [UUID: String] = [:]
    @State private var showsAncestors = true
    @State private var memoryToEdit: KnowledgeDraft?
    @State private var knowledgeDraftInput: KnowledgeDraftInput?
    @FocusState private var composerIsFocused: Bool

    init(store: ThoughtStore, initialThoughtID: UUID, startsWithReply: Bool = false) {
        self.store = store
        self.initialThoughtID = initialThoughtID
        self.startsWithReply = startsWithReply
        _currentThoughtID = State(initialValue: initialThoughtID)
    }

    private var currentThought: Thought? {
        store.history.first { $0.id == currentThoughtID }?.thought
    }

    private var conversation: ConversationThread? {
        guard let thread = store.conversationThread, thread.selectedThoughtID == currentThoughtID else { return nil }
        return thread
    }

    var body: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 0) {
                if let currentThought {
                    if let ancestors = conversation?.currentPath.dropLast(), !ancestors.isEmpty {
                        DisclosureGroup(isExpanded: $showsAncestors) {
                            ForEach(ancestors) { thought in
                                conversationRow(thought)
                                Divider()
                            }
                        } label: {
                            Text("ここまでの会話（\(ancestors.count)件）")
                                .font(.subheadline.weight(.semibold))
                        }
                        .padding(.horizontal, 16)
                        .padding(.vertical, 8)
                    }

                    VStack(alignment: .leading, spacing: 10) {
                        let actor = store.personasByThoughtID[currentThought.id] ?? store.defaultHumanPersona
                        NavigationLink {
                            ActorProfileView(store: store, persona: actor)
                        } label: {
                            HStack(spacing: 10) {
                                PersonaIcon(persona: actor, size: 44)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(actor.displayName).font(.subheadline.weight(.semibold))
                                    Text("@\(actor.handle)").font(.caption).foregroundStyle(.secondary)
                                }
                            }
                        }
                        .buttonStyle(.plain)
                        .accessibilityIdentifier("detailActorProfileLink")
                        if currentThought.deletedAt == nil {
                            Text(ThoughtDisplayText.body(currentThought, author: actor))
                                .font(.title3)
                                .lineSpacing(4)
                                .frame(maxWidth: .infinity, alignment: .leading)
                            .accessibilityIdentifier("thoughtBody_\(currentThought.id.uuidString)")
                        } else {
                            Text("削除された投稿")
                                .font(.title3.weight(.semibold))
                                .foregroundStyle(.secondary)
                        }
                        if currentThought.deletedAt == nil {
                            TagStrip(tags: store.tagsByThoughtID[currentThought.id] ?? [])
                        }
                        ThoughtPhotoView(store: store, thought: currentThought, maximumHeight: 320, opensPhoto: true, isGenerated: actor.kind == .ai)
                        Text(ThoughtDateText.string(for: currentThought.createdAt))
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        if actor.kind == .ai, currentThought.deletedAt == nil {
                            ThoughtReplySourcesView(store: store, thought: currentThought)
                        }
                        if actor.kind == .human, currentThought.deletedAt == nil {
                                Button {
                                    memoryToEdit = KnowledgeDraft(
                                        title: String(currentThought.body.prefix(40)),
                                        type: .memory, project: PersonalMemory.project, source: .manual,
                                        body: currentThought.body,
                                        provenance: .init(sourceID: currentThought.id.uuidString)
                                    )
                                } label: {
                                    Label("記憶に登録", systemImage: "brain")
                                }
                                .accessibilityIdentifier("rememberHumanThoughtButton")
                        }
                        if let states = store.automaticRepliesByTargetID[currentThought.id] {
                            ForEach(store.personas.filter { states[$0.id] != nil }) { persona in
                                switch states[persona.id] {
                                case .generating:
                                    HStack(spacing: 6) {
                                        ProgressView().controlSize(.small)
                                        Text("\(persona.displayName)が考えています…")
                                    }
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                                case .failed:
                                    HStack {
                                        Text("返信を生成できませんでした").foregroundStyle(.red)
                                        Button("再試行") {
                                            store.retryAutomaticReply(to: currentThought, personaID: persona.id)
                                        }
                                    }
                                    .font(.caption)
                                case nil:
                                    EmptyView()
                                }
                            }
                        }
                        if currentThought.deletedAt == nil, conversation?.edges.isEmpty == true,
                           (store.personasByThoughtID[currentThought.id]?.kind ?? .human) == .human {
                            Button("続きを書く") {
                                showsComposer.toggle(); showsHumanReplyComposer = false
                                if showsComposer { composerIsFocused = true }
                            }
                            .buttonStyle(.bordered)
                            .buttonBorderShape(.capsule)
                            .accessibilityIdentifier("writeContinuationButton")
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(16)

                    if showsComposer { continuationComposer(parent: currentThought) }

                    if let conversation {
                        let children = conversation.nodes.filter { $0.incomingRelation?.targetThoughtID == currentThought.id }
                        if !children.isEmpty {
                            Divider()
                            Text("この投稿への返信・続き")
                                .font(.headline)
                                .padding(.horizontal, 16)
                                .padding(.top, 16)
                                .accessibilityAddTraits(.isHeader)
                            ForEach(children) { child in
                                conversationRow(child.thought, relation: child.incomingRelation?.type)
                                    .padding(.horizontal, 16)
                                Divider().padding(.horizontal, 16)
                            }
                        }
                    }
                }
            }
        }
        .background(theme.colors.background.ignoresSafeArea())
        .safeAreaInset(edge: .bottom, spacing: 0) {
            if let currentThought, currentThought.deletedAt == nil, !showsComposer {
                VStack(spacing: 0) {
                    Divider()
                    if showsHumanReplyComposer {
                        humanReplyComposer(target: currentThought).padding(.top, 12)
                    } else {
                        Button { toggleReplyComposer(to: currentThought) } label: {
                            HStack(spacing: 12) {
                                PersonaIcon(persona: store.defaultHumanPersona, size: 32)
                                Text(store.personasByThoughtID[currentThought.id]?.kind == .ai ? "このAIに詳しく聞く" : "返信を書く").foregroundStyle(.secondary)
                                Spacer()
                                Image(systemName: "bubble.left").foregroundStyle(.tint)
                            }
                            .frame(minHeight: 54).padding(.horizontal, 16).contentShape(Rectangle())
                        }
                        .buttonStyle(.plain).accessibilityIdentifier("writeReplyButton")
                    }
                }
                .background(theme.colors.background)
            }
        }
        .id(currentThoughtID)
        .sheet(item: $memoryToEdit) {
            PersonalMemoryEditorView(store: store, initial: $0)
        }
        .navigationTitle("投稿の詳細")
        .interactiveDismissDisabled(store.isPosting)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                if let currentThought {
                    Menu {
                        Button {
                            UIPasteboard.general.string = ThoughtDisplayText.body(currentThought, author: store.personasByThoughtID[currentThought.id])
                        } label: {
                            Label("本文をコピー", systemImage: "doc.on.doc")
                        }
                        .accessibilityIdentifier("copyCurrentThoughtBodyButton")
                        Button { store.toggleBookmark(currentThought) } label: {
                            Label(store.isBookmarked(currentThought.id) ? "ブックマークを解除" : "ブックマークに追加", systemImage: store.isBookmarked(currentThought.id) ? "bookmark.fill" : "bookmark")
                        }.disabled(!store.canToggleBookmarks)
                        Button("タグを編集") { showsTagEditor = true }
                        if let input = store.knowledgeDraftInput(for: currentThought) { Button("ナレッジの下書きを作る") { knowledgeDraftInput = input } }
                        Divider()
                        Button("削除", role: .destructive) { store.requestDeletion(of: currentThought) }
                    } label: { Image(systemName: "ellipsis.circle") }
                    .accessibilityLabel("投稿のその他の操作")
                }
            }
        }
        .task(id: currentThoughtID) {
            store.recordHumanView(currentThoughtID)
            await store.loadHistory(for: currentThoughtID)
            guard !Task.isCancelled else { return }
            await store.loadAIReplies(to: currentThoughtID)
            guard !Task.isCancelled else { return }
            if startsWithReply, !didOpenInitialReply, let currentThought {
                didOpenInitialReply = true
                toggleReplyComposer(to: currentThought)
            }
        }
        .sheet(isPresented: Binding(get: { knowledgeDraftInput != nil }, set: { if !$0 { knowledgeDraftInput = nil } })) { if let input = knowledgeDraftInput { KnowledgeDraftFlowView(store: store, input: input) } }
        .sheet(isPresented: $showsTagEditor) {
            if let currentThought {
                ThoughtTagEditorView(store: store, thought: currentThought)
            }
        }
        .sheet(isPresented: $showsAIReply) {
            if let currentThought {
                AIReplyRequestView(store: store, thought: currentThought) {
                    dismiss()
                }
            }
        }
    }

    private func continuationComposer(parent: Thought) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("続きを書く")
                .font(.headline)
            TextEditor(text: Binding(get: { store.continuationDraft }, set: store.updateContinuationDraft))
                .focused($composerIsFocused)
                .frame(minHeight: 96, maxHeight: 140)
                .padding(8)
                .background(.thinMaterial, in: RoundedRectangle(cornerRadius: 12))
                .accessibilityLabel("\(parent.deletedAt == nil ? ThoughtDisplayText.body(parent, author: store.personasByThoughtID[parent.id]) : "削除された投稿")の続きを入力")
                .accessibilityHint("140文字以内で入力します")
                .accessibilityIdentifier("continuationComposer")
            HStack {
                Text("\(store.continuationDraft.count) / \(ThoughtDraft.characterLimit)")
                    .font(.caption.monospacedDigit())
                    .foregroundStyle(store.continuationDraft.count >= 130 ? Color.orange : Color.secondary)
                Spacer()
                Button("投稿") {
                    Task {
                        if let created = await store.postContinuation(parentThoughtID: parent.id) {
                            currentThoughtID = created.id
                            showsComposer = false
                            composerIsFocused = false
                        }
                    }
                }
                .buttonStyle(.borderedProminent)
                .buttonBorderShape(.capsule)
                .disabled(!store.canPostContinuation)
                .accessibilityLabel("続きを投稿")
                .accessibilityIdentifier("postContinuationButton")
            }
        }
        .padding(.horizontal, 16)
        .padding(.bottom, 16)
        .disabled(store.isPosting)
    }

    private func toggleReplyComposer(to thought: Thought) {
        if replyDraftTargetID != thought.id {
            if let previousID = replyDraftTargetID {
                replyDrafts[previousID] = store.humanReplyDraft
            }
            let author = store.personasByThoughtID[thought.id]
            let mention = author.flatMap { $0.kind == .ai ? "@\($0.handle) " : nil } ?? ""
            store.updateHumanReplyDraft(replyDrafts[thought.id] ?? mention)
            replyDraftTargetID = thought.id
        }
        showsHumanReplyComposer.toggle()
        showsComposer = false
        composerIsFocused = showsHumanReplyComposer
    }

    private func conversationRow(_ thought: Thought, relation: ThoughtRelation.RelationType? = nil) -> some View {
        let actor = store.personasByThoughtID[thought.id] ?? store.defaultHumanPersona
        let bodyText = thought.deletedAt == nil
            ? ThoughtDisplayText.body(thought, author: actor)
            : "削除された投稿"
        return Button {
            currentThoughtID = thought.id
            showsComposer = false
            showsHumanReplyComposer = false
            showsAncestors = true
            composerIsFocused = false
            Task { await store.loadHistory(for: thought.id) }
        } label: {
            HStack(alignment: .top, spacing: 10) {
                PersonaIcon(persona: actor, size: 44)
                VStack(alignment: .leading, spacing: 4) {
                    Text(actor.displayName).font(.subheadline.weight(.semibold))
                    Text("@\(actor.handle) · " + ThoughtDateText.string(for: thought.createdAt))
                        .font(.caption).foregroundStyle(.secondary)
                    Text(String(bodyText.prefix(200)) + (bodyText.count > 200 ? "…" : ""))
                        .foregroundStyle(thought.deletedAt == nil ? Color.primary : Color.secondary)
                        .multilineTextAlignment(.leading)
                    if let relation {
                        Text(relation == .repliesTo ? "返信" : "続き")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                }
                Spacer(minLength: 8)
            }
            .padding(.vertical, 10)
            .frame(minHeight: 44)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityIdentifier("historyThought_\(thought.id.uuidString)")
        .accessibilityHint("タップして投稿を開きます")
    }

    private func humanReplyComposer(target: Thought) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("返信先：@" + (store.personasByThoughtID[target.id]?.handle ?? "不明"))
                    .font(.caption).foregroundStyle(.secondary)
                Spacer()
                Button("閉じる") { showsHumanReplyComposer = false; composerIsFocused = false }
                    .font(.subheadline).frame(minHeight: 44)
            }
            TextEditor(text: Binding(get: { store.humanReplyDraft }, set: store.updateHumanReplyDraft))
                .focused($composerIsFocused)
                .frame(minHeight: 80, maxHeight: 120)
                .scrollContentBackground(.hidden)
                .padding(8)
                .background(theme.colors.surface, in: RoundedRectangle(cornerRadius: 12))
                .accessibilityIdentifier("humanReplyComposer")
            HStack {
                Text("\(store.humanReplyDraft.count) / \(ThoughtDraft.characterLimit)")
                    .font(.caption.monospacedDigit())
                Spacer()
                Button("返信") {
                    Task {
                        if let reply = await store.postHumanReply(to: target) {
                            replyDrafts[target.id] = nil
                            replyDraftTargetID = nil
                            showsHumanReplyComposer = false
                            composerIsFocused = false
                            if startsWithReply {
                                currentThoughtID = reply.id
                            } else if store.aiReplyPreview?.targetThought.id == reply.id {
                                currentThoughtID = reply.id
                                if let preview = store.aiReplyPreview {
                                    if store.aiReplyPreviewPreference == .skip {
                                        Task {
                                            if await store.generateAndPublishAIReply(from: preview) == false {
                                                showsAIReply = true
                                            }
                                        }
                                    } else {
                                        showsAIReply = true
                                        Task { await store.generateAIReply(from: preview) }
                                    }
                                }
                            } else {
                                dismiss()
                            }
                        }
                    }
                }
                .buttonStyle(.borderedProminent)
                .disabled(!store.canPostHumanReply)
                .accessibilityIdentifier("postHumanReplyButton")
            }
        }.padding(.horizontal, 16).padding(.bottom, 16)
            .disabled(store.isPosting)
    }
}

enum ThoughtDisplayText {
    private static let webLinks = try? NSDataDetector(types: NSTextCheckingResult.CheckingType.link.rawValue)

    static func body(_ thought: Thought, author: Persona?) -> String {
        author?.kind == .ai ? aiBody(thought.body) : thought.body
    }

    static func aiBody(_ body: String) -> String {
        let text = body.replacingOccurrences(
            of: #"(?m)^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?(?:出典|出典リンク|参照元|Sources?)[：:](?:\*\*)?[ \t]*[^\r\n]*$"#,
            with: "",
            options: .regularExpression
        ).replacingOccurrences(
            of: #"\[([^\]\n]+)\]\(https?://[^\s)]+\)"#,
            with: "$1",
            options: [.regularExpression, .caseInsensitive]
        )
        let result = NSMutableString(string: text)
        let links = webLinks?.matches(in: text, range: NSRange(text.startIndex..., in: text)) ?? []
        for link in links.reversed() where ["http", "https"].contains(link.url?.scheme?.lowercased() ?? "") {
            result.replaceCharacters(in: link.range, with: "")
        }
        return (result as String).trimmingCharacters(in: .whitespacesAndNewlines)
    }
}

private enum ThoughtPhotoEncoding {
    nonisolated static func jpeg(from data: Data) -> Data? {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: 1_600
        ]
        guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { return nil }
        for quality in [0.82, 0.60, 0.40] {
            let result = NSMutableData()
            guard let encoder = CGImageDestinationCreateWithData(result as CFMutableData, UTType.jpeg.identifier as CFString, 1, nil) else { return nil }
            CGImageDestinationAddImage(encoder, image, [kCGImageDestinationLossyCompressionQuality: quality] as CFDictionary)
            if CGImageDestinationFinalize(encoder), result.length <= SQLiteThoughtRepository.maximumThoughtPhotoBytes {
                return result as Data
            }
        }
        return nil
    }
}

private final class DecodedThoughtPhoto: @unchecked Sendable {
    let image: CGImage
    init(_ image: CGImage) { self.image = image }
}

private actor ThoughtPhotoCache {
    static let shared = ThoughtPhotoCache()
    private let cache = NSCache<NSString, DecodedThoughtPhoto>()

    init() {
        cache.countLimit = 60
        cache.totalCostLimit = 48 * 1_024 * 1_024
    }

    func cached(_ key: String) -> DecodedThoughtPhoto? {
        cache.object(forKey: key as NSString)
    }

    func decode(_ data: Data, key: String, maximumPixels: Int) -> DecodedThoughtPhoto? {
        if let cached = cache.object(forKey: key as NSString) { return cached }
        guard let source = CGImageSourceCreateWithData(data as CFData, nil),
              let thumbnail = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                kCGImageSourceCreateThumbnailFromImageAlways: true,
                kCGImageSourceCreateThumbnailWithTransform: true,
                kCGImageSourceShouldCacheImmediately: true,
                kCGImageSourceThumbnailMaxPixelSize: maximumPixels
              ] as CFDictionary) else { return nil }
        let decoded = DecodedThoughtPhoto(thumbnail)
        cache.setObject(decoded, forKey: key as NSString, cost: thumbnail.bytesPerRow * thumbnail.height)
        return decoded
    }
}

private struct ThoughtGalleryItem: Identifiable {
    let id: Int
    let image: UIImage?
    let url: URL?
    let label: String
}

private struct ThoughtPhotoView: View {
    @ObservedObject var store: ThoughtStore
    let thought: Thought
    let maximumHeight: CGFloat
    var opensPhoto = false
    var isGenerated = false
    @State private var items: [ThoughtGalleryItem] = []
    @State private var selected = 0
    @State private var showsPhoto = false

    private struct LoadKey: Equatable {
        let id: UUID
        let available: Bool
        let generated: Bool
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if thought.deletedAt == nil, !items.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    GeometryReader { geometry in
                        HStack(spacing: 3) {
                            if items.count == 3 {
                                tile(items[0], width: (geometry.size.width - 3) / 2, height: maximumHeight)
                                VStack(spacing: 3) {
                                    tile(items[1], width: (geometry.size.width - 3) / 2, height: (maximumHeight - 3) / 2)
                                    tile(items[2], width: (geometry.size.width - 3) / 2, height: (maximumHeight - 3) / 2)
                                }
                            } else if items.count == 4 {
                                ForEach(0..<2) { column in
                                    VStack(spacing: 3) {
                                        ForEach(0..<2) { row in
                                            tile(items[row * 2 + column], width: (geometry.size.width - 3) / 2, height: (maximumHeight - 3) / 2)
                                        }
                                    }
                                }
                            } else {
                                ForEach(items) { item in
                                    tile(item, width: (geometry.size.width - CGFloat(items.count - 1) * 3) / CGFloat(items.count), height: maximumHeight)
                                }
                            }
                        }
                    }
                    .frame(height: maximumHeight)
                    .clipShape(RoundedRectangle(cornerRadius: 12))
                    if isGenerated || items.contains(where: { $0.url != nil }) {
                        Text(items.first?.label ?? "添付画像").font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
        }
        .fullScreenCover(isPresented: $showsPhoto) {
            ThoughtGalleryViewer(items: items, selected: $selected)
        }
        .task(id: LoadKey(id: thought.id, available: store.photoThoughtIDs.contains(thought.id), generated: store.newestGeneratedImageID == thought.id)) {
            let sources = await store.loadReplySources(for: thought.id)
            let articleSources = sources.filter {
                $0.type == "news-reference" || ["cloud/news-", "cloud/feed-", "cloud/web-", "cloud/weekly-"].contains(where: $0.documentPath.hasPrefix)
            }
            var loaded: [ThoughtGalleryItem] = []
            // ニュースは参照画像だけを表示し、過去の生成画像へも戻さない。
            if !articleSources.isEmpty || sources.contains(where: { $0.imageURL != nil }) {
                var seen = Set<String>()
                for source in sources {
                    guard loaded.count < 4, let value = source.imageURL,
                          let url = ArticleImageURL.url(value), seen.insert(value).inserted else { continue }
                    do {
                        guard let data = try await NewsArticleImageLookup.data(for: url, mimePrefix: "image/", limit: 2 * 1024 * 1024),
                              let decoded = await ThoughtPhotoCache.shared.decode(data, key: value, maximumPixels: 1600) else { continue }
                        loaded.append(.init(id: loaded.count, image: UIImage(cgImage: decoded.image), url: url, label: "記事の画像（参照）"))
                    } catch { continue }
                }
            } else {
                let photos = await store.thoughtPhotos(id: thought.id)
                for (index, photo) in photos.prefix(4).enumerated() {
                    let key = "gallery-\(thought.id)-\(index)-\(store.newestGeneratedImageID == thought.id)"
                    if let decoded = await ThoughtPhotoCache.shared.decode(photo.jpeg, key: key, maximumPixels: 1600) {
                        loaded.append(.init(id: loaded.count, image: UIImage(cgImage: decoded.image), url: nil, label: photo.isGenerated ? "AI生成画像" : "投稿の添付写真"))
                    }
                }
            }
            guard !Task.isCancelled else { return }
            items = loaded
        }
    }

    private func tile(_ item: ThoughtGalleryItem, width: CGFloat, height: CGFloat) -> some View {
        Button {
            selected = item.id; showsPhoto = true
        } label: {
            Group {
                if let image = item.image { Image(uiImage: image).resizable().scaledToFill() }
                else if let url = item.url {
                    AsyncImage(url: url) { image in image.resizable().scaledToFill() } placeholder: { Color.secondary.opacity(0.08).overlay(Image(systemName: "photo")) }
                }
            }
            .frame(width: max(0, width), height: height).clipped()
        }
        .buttonStyle(.plain)
        .accessibilityLabel("\(item.label)、\(item.id + 1)枚目／\(items.count)枚")
        .accessibilityHint("タップすると全画面で表示します")
        .accessibilityIdentifier("thoughtImage_\(thought.id.uuidString)_\(item.id)")
    }
}

private struct ThoughtGalleryViewer: View {
    let items: [ThoughtGalleryItem]
    @Binding var selected: Int
    @Environment(\.dismiss) private var dismiss
    @State private var scale: CGFloat = 1
    @GestureState private var magnification: CGFloat = 1
    var body: some View {
        ZStack(alignment: .top) {
            Color.black.ignoresSafeArea()
            TabView(selection: $selected) {
                ForEach(items) { item in
                    Group {
                        if let image = item.image { Image(uiImage: image).resizable().scaledToFit() }
                        else if let url = item.url { AsyncImage(url: url) { image in image.resizable().scaledToFit() } placeholder: { ProgressView().tint(.white) } }
                    }
                    .scaleEffect(min(5, max(1, scale * magnification)))
                    .gesture(MagnificationGesture().updating($magnification) { value, state, _ in state = value }.onEnded { scale = min(5, max(1, scale * $0)) })
                    .onTapGesture(count: 2) { scale = scale > 1 ? 1 : 2 }
                    .tag(item.id)
                    .accessibilityLabel(item.label)
                }
            }
            .tabViewStyle(.page(indexDisplayMode: items.count > 1 ? .always : .never))
        }
        .safeAreaInset(edge: .top, spacing: 0) {
            HStack {
                Button { dismiss() } label: {
                    Image(systemName: "xmark")
                        .font(.title3.weight(.semibold))
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("画像を閉じる")
                .accessibilityIdentifier("closeThoughtGalleryButton")
                Spacer()
                Text("\(selected + 1) / \(items.count)")
            }
            .foregroundStyle(.white)
            .padding(.horizontal)
            .padding(.vertical, 8)
            .background(Color.black)
        }
        .accessibilityAction(.escape) { dismiss() }
        .onChange(of: selected) { _ in scale = 1 }
    }
}

private struct ThoughtRow: View {
    @ObservedObject var store: ThoughtStore
    @Environment(\.appTheme) private var theme
    let thought: Thought
    let persona: Persona
    let mentionedPersona: Persona?
    let replyTarget: Thought?
    let replyTargetPersona: Persona?
    let tags: [ThoughtTag]
    let onRequestReply: () -> Void
    let onDelete: () -> Void
    @State private var sources: [ExternalBrainRetrievedChunk] = []
    @State private var isVisible = false
    @State private var showsFullBody = false
    @State private var showsHumanReply = false
    @ScaledMetric(relativeTo: .body) private var avatarSize: CGFloat = 44

    private static let previewCharacterLimit = 200
    private var bodyText: String { ThoughtDisplayText.body(thought, author: persona) }
    private var hasMoreBody: Bool { persona.kind == .ai && bodyText.count > Self.previewCharacterLimit }
    private var displayBody: String { hasMoreBody ? String(bodyText.prefix(Self.previewCharacterLimit)) + "…" : bodyText }

    var body: some View {
        VStack(spacing: 0) {
            HStack(alignment: .top, spacing: 10) {
                NavigationLink { ActorProfileView(store: store, persona: persona) } label: {
                    PersonaIcon(persona: persona, size: avatarSize).frame(width: avatarSize + 4, height: avatarSize + 4)
                }
                .buttonStyle(.plain)
                .accessibilityLabel("\(persona.displayName)のプロフィールを開く")
                .accessibilityIdentifier("actorIcon_\(thought.id.uuidString)")
                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .center, spacing: 6) {
                        VStack(alignment: .leading, spacing: 2) {
                            HStack(spacing: 6) {
                                NavigationLink { ActorProfileView(store: store, persona: persona) } label: {
                                    Text(persona.displayName).font(.subheadline.weight(.semibold))
                                        .lineLimit(1).truncationMode(.tail)
                                }.buttonStyle(.plain)
                                ExternalBrainBadge(store: store, persona: persona)
                                if persona.kind == .ai { Text("AI").font(.caption2).foregroundStyle(.secondary) }
                            }
                            HStack(spacing: 5) {
                                authorHandle.lineLimit(1).truncationMode(.middle)
                                Text("·").fixedSize()
                                postTime.fixedSize().layoutPriority(1)
                            }
                            .font(.caption).foregroundStyle(.secondary)
                        }
                        .frame(maxWidth: .infinity, minHeight: avatarSize + 4, alignment: .leading)
                        Spacer(minLength: 0)
                        operations
                    }
                    if let replyTarget {
                        NavigationLink(value: thought.id) {
                            HStack(alignment: .top, spacing: 8) {
                                RoundedRectangle(cornerRadius: 1)
                                    .fill(Color.accentColor.opacity(0.45)).frame(width: 2)
                                VStack(alignment: .leading, spacing: 4) {
                                    Label(replyTargetPersona.map { "返信元：\($0.displayName) @\($0.handle)" } ?? "返信元の投稿", systemImage: "arrow.turn.up.left")
                                        .font(.caption).foregroundStyle(.secondary)
                                        .accessibilityIdentifier("replyContext_\(thought.id.uuidString)")
                                    Text(replyTarget.deletedAt == nil ? String(ThoughtDisplayText.body(replyTarget, author: replyTargetPersona).prefix(140)) : "削除された投稿")
                                        .font(.subheadline).foregroundStyle(.secondary)
                                        .lineLimit(2).multilineTextAlignment(.leading)
                                }
                                Spacer(minLength: 0)
                                Image(systemName: "chevron.right").font(.caption2).foregroundStyle(.secondary)
                            }
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(.vertical, 6)
                            .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityIdentifier("replyOrigin_\(thought.id.uuidString)")
                        .accessibilityHint("元の投稿からこの返信までの会話と、続く返信を表示します")
                    }
                    Text(displayBody)
                        .font(.body).lineSpacing(3)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .accessibilityIdentifier("thoughtBody_\(thought.id.uuidString)")
                    if hasMoreBody {
                        Button("続きを読む") { showsFullBody = true }
                            .font(.subheadline).frame(minHeight: 44).buttonStyle(.plain)
                            .accessibilityHint("投稿全文を開きます")
                    }
                    if !hasMoreBody { TagStrip(tags: tags) }
                    ThoughtPhotoView(store: store, thought: thought, maximumHeight: 220, opensPhoto: true, isGenerated: persona.kind == .ai)
                    if let mentionedPersona {
                        NavigationLink { ActorProfileView(store: store, persona: mentionedPersona) } label: {
                            Text("@\(mentionedPersona.handle)").font(.caption).foregroundStyle(.tint)
                        }.buttonStyle(.plain)
                    }
                    actionRow
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .padding(.horizontal, 16).padding(.top, 10)
            .background(alignment: .topLeading) {
                if replyTarget != nil {
                    Rectangle().fill(theme.colors.edge.opacity(0.20))
                        .frame(width: 1).padding(.leading, 18 + avatarSize / 2).padding(.top, avatarSize + 14)
                }
            }
            Divider().overlay(theme.colors.edge.opacity(0.10))
        }
        .onGeometryChange(for: Bool.self) { geometry in
            let frame = geometry.frame(in: .global)
            return frame.width > 0 && frame.height > 0 && frame.intersects(UIScreen.main.bounds)
        } action: { isVisible = $0 }
        .task(id: thought) {
            guard persona.kind == .ai else { sources = []; return }
            let loaded = await store.loadReplySources(for: thought.id)
            guard !Task.isCancelled else { return }
            sources = loaded
        }
        .task(id: isVisible) {
            guard isVisible else { return }
            // Lazyな一覧の先読みだけでは加算せず、短時間の表示を待つ。
            do { try await Task.sleep(nanoseconds: 700_000_000) } catch { return }
            guard !Task.isCancelled else { return }
            store.recordHumanView(thought.id)
        }
        .accessibilityElement(children: .contain)
        .onChange(of: store.replyNotificationRoute?.id) { _ in showsHumanReply = false; showsFullBody = false }
        .sheet(isPresented: $showsFullBody) { ThoughtReadingView(store: store, sources: sources, tags: tags, thought: thought, persona: persona) }
        .sheet(isPresented: $showsHumanReply) {
            NavigationStack {
                ThoughtDetailView(store: store, initialThoughtID: thought.id, startsWithReply: true)
                    .toolbar { ToolbarItem(placement: .topBarLeading) { Button("閉じる") { showsHumanReply = false }.disabled(store.isPosting) } }
                    .navigationDestination(for: TagRoute.self) { TaggedThoughtListView(store: store, tag: $0.tag) }
            }
        }
    }

    private var actionRow: some View {
                    HStack(spacing: 4) {
                        NavigationLink(value: thought.id) {
                            Label("会話", systemImage: "text.bubble").frame(minWidth: 44, minHeight: 44)
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel(timelineAccessibilityLabel)
                        .accessibilityHint("投稿と返信を開きます")
                        .accessibilityIdentifier("timelineThought_\(thought.id.uuidString)")
                        Button { showsHumanReply = true } label: {
                            Label(persona.kind == .ai ? "詳しく聞く" : "返信する", systemImage: "arrowshape.turn.up.left")
                                .frame(minWidth: 44, minHeight: 44)
                        }
                        .buttonStyle(.plain)
                        .accessibilityIdentifier("replyToThought_\(thought.id.uuidString)")
                        if persona.kind == .ai, thought.deletedAt == nil {
                            ReplySourcesLink(sources: sources, library: store.localKnowledge)
                                .frame(minWidth: 44, minHeight: 44)
                        }
                        Spacer(minLength: 0)
                        Menu {
                            let counts = store.thoughtViews[thought.id] ?? ThoughtViewCounts()
                            Text("人の閲覧：\(counts.human)回")
                            Text("AIの参照：\(counts.aiReference)回")
                            Text("学習への利用：\(counts.learning)回")
                        } label: {
                            Label("\(store.thoughtViews[thought.id]?.total ?? 0)", systemImage: "eye")
                                .frame(minWidth: 44, minHeight: 44)
                        }
                        .accessibilityLabel("閲覧数 \(store.thoughtViews[thought.id]?.total ?? 0)回、内訳を表示")
                        Button { store.toggleBookmark(thought) } label: {
                            Image(systemName: store.isBookmarked(thought.id) ? "bookmark.fill" : "bookmark")
                                .font(.body).frame(minWidth: 44, minHeight: 44)
                        }
                        .buttonStyle(.plain)
                        .foregroundStyle(store.isBookmarked(thought.id) ? Color.accentColor : Color.secondary)
                        .accessibilityLabel(store.isBookmarked(thought.id) ? "ブックマークを解除" : "ブックマークに追加")
                        .accessibilityIdentifier("bookmarkThought_\(thought.id.uuidString)")
                        .disabled(!store.canToggleBookmarks)
                    }
                    .labelStyle(.iconOnly)
                    .font(.body).foregroundStyle(.secondary)
    }

    private var authorHandle: some View {
        NavigationLink { ActorProfileView(store: store, persona: persona) } label: { Text("@\(persona.handle)") }
            .buttonStyle(.plain).accessibilityIdentifier("actorHandle_\(thought.id.uuidString)")
    }
    private var postTime: some View { Text(ThoughtDateText.string(for: thought.createdAt)) }
    private var operations: some View {
        Menu {
            Button { UIPasteboard.general.string = bodyText } label: { Label("本文をコピー", systemImage: "doc.on.doc") }
                .accessibilityIdentifier("copyThoughtBodyButton_\(thought.id.uuidString)")
            Button("AIに返信を依頼", action: onRequestReply)
            Button("削除", role: .destructive, action: onDelete)
        } label: {
            Image(systemName: "ellipsis").frame(width: 44, height: 44).contentShape(Rectangle())
        }
        .foregroundStyle(.secondary).accessibilityLabel("投稿の操作")
        .accessibilityIdentifier("thoughtMenu")
    }
    private var timelineAccessibilityLabel: String {
        guard let replyTarget else { return "投稿、\(displayBody)" }
        let targetBody = replyTarget.deletedAt == nil ? String(ThoughtDisplayText.body(replyTarget, author: replyTargetPersona).prefix(Self.previewCharacterLimit)) : "削除された投稿"
        return "\(replyTargetPersona?.displayName ?? "不明")への返信、返信先、\(targetBody)、本文、\(displayBody)"
    }
}

private struct ThoughtReadingView: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(\.appTheme) private var theme
    @ObservedObject var store: ThoughtStore
    let sources: [ExternalBrainRetrievedChunk]
    let tags: [ThoughtTag]
    let thought: Thought
    let persona: Persona

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    HStack(alignment: .top, spacing: 12) {
                        PersonaIcon(persona: persona, size: 44)
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 4) {
                            Text(persona.displayName)
                                .font(.headline)
                            Text(ThoughtDateText.string(for: thought.createdAt))
                                .font(.subheadline)
                                .foregroundStyle(.secondary)
                        }
                    }
                    .accessibilityElement(children: .combine)

                    Divider()

                    let bodyText = ThoughtDisplayText.body(thought, author: persona)
                    Text(bodyText)
                        .font(.body).lineSpacing(6)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .accessibilityIdentifier("fullThoughtBody")
                    TagStrip(tags: tags)
                    HStack(spacing: 4) {
                        NavigationLink(value: thought.id) {
                            Label("会話", systemImage: "text.bubble").frame(minWidth: 44, minHeight: 44)
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel("会話を開く")
                        .accessibilityHint("投稿と返信を開きます")
                        .accessibilityIdentifier("timelineThought_\(thought.id.uuidString)")
                        NavigationLink { ThoughtDetailView(store: store, initialThoughtID: thought.id, startsWithReply: true) } label: {
                            Label(persona.kind == .ai ? "詳しく聞く" : "返信する", systemImage: "arrowshape.turn.up.left")
                                .frame(minWidth: 44, minHeight: 44)
                        }
                        .buttonStyle(.plain)
                        .accessibilityIdentifier("replyToThought_\(thought.id.uuidString)")
                        if persona.kind == .ai, thought.deletedAt == nil {
                            ReplySourcesLink(sources: sources, library: store.localKnowledge)
                                .frame(minWidth: 44, minHeight: 44)
                        }
                        Spacer(minLength: 0)
                        Menu {
                            let counts = store.thoughtViews[thought.id] ?? ThoughtViewCounts()
                            Text("人の閲覧：\(counts.human)回")
                            Text("AIの参照：\(counts.aiReference)回")
                            Text("学習への利用：\(counts.learning)回")
                        } label: {
                            Label("\(store.thoughtViews[thought.id]?.total ?? 0)", systemImage: "eye")
                                .frame(minWidth: 44, minHeight: 44)
                        }
                        .accessibilityLabel("閲覧数 \(store.thoughtViews[thought.id]?.total ?? 0)回、内訳を表示")
                        Button { store.toggleBookmark(thought) } label: {
                            Image(systemName: store.isBookmarked(thought.id) ? "bookmark.fill" : "bookmark")
                                .font(.body).frame(minWidth: 44, minHeight: 44)
                        }
                        .buttonStyle(.plain)
                        .foregroundStyle(store.isBookmarked(thought.id) ? Color.accentColor : Color.secondary)
                        .accessibilityLabel(store.isBookmarked(thought.id) ? "ブックマークを解除" : "ブックマークに追加")
                        .accessibilityIdentifier("bookmarkThought_\(thought.id.uuidString)")
                        .disabled(!store.canToggleBookmarks)
                    }
                    .labelStyle(.iconOnly)
                    .font(.body).foregroundStyle(.secondary)

                }
                .padding(.horizontal, 24)
                .padding(.top, 20)
                .padding(.bottom, 32)
                .frame(maxWidth: 600)
                .frame(maxWidth: .infinity)
            }
            .background(theme.colors.background.ignoresSafeArea())
            .navigationDestination(for: TagRoute.self) { TaggedThoughtListView(store: store, tag: $0.tag) }
            .navigationDestination(for: UUID.self) { id in ThoughtDetailView(store: store, initialThoughtID: id) }
            .navigationTitle("投稿全文")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("閉じる") { dismiss() }
                }
            }
        }
    }
}

private struct ExternalBrainSettingsView: View {
    @ObservedObject var store: ThoughtStore
    @ObservedObject var manager: ExternalBrainManager
    @State private var owner = ""
    @State private var repository = ""
    @State private var branch = "main"
    @State private var token = ""
    @State private var showsToken = false
    @State private var confirmsRepositoryChange = false
    @State private var confirmsTokenRemoval = false
    init(store: ThoughtStore) { self.store = store; self.manager = store.externalBrainManager }
    private var editedConfiguration: ExternalBrainRepositoryConfiguration {
        .init(owner: owner.trimmingCharacters(in: .whitespacesAndNewlines), repository: repository.trimmingCharacters(in: .whitespacesAndNewlines), branch: branch.trimmingCharacters(in: .whitespacesAndNewlines))
    }
    private var hasLocalKnowledge: Bool { !store.knowledgeDrafts.isEmpty || !store.knowledgeDocuments.isEmpty }

    var body: some View {
        Form {
            Section("GitHubリポジトリ") {
                TextField("Owner", text: $owner).textInputAutocapitalization(.never).autocorrectionDisabled()
                TextField("Repository", text: $repository).textInputAutocapitalization(.never).autocorrectionDisabled()
                TextField("Branch", text: $branch).textInputAutocapitalization(.never).autocorrectionDisabled()
                Button("Repository設定を保存") {
                    if hasLocalKnowledge && editedConfiguration != manager.repository { confirmsRepositoryChange = true }
                    else { manager.repository = editedConfiguration }
                }
            }
            Section("パーソナルアクセストークン") {
                HStack {
                    Group {
                        if showsToken { TextField("新しいGitHub token", text: $token) }
                        else { SecureField(manager.hasToken ? "••••••••••••••" : "GitHub fine-grained token", text: $token) }
                    }
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                    Button(showsToken ? "隠す" : "表示") { showsToken.toggle() }.buttonStyle(.borderless)
                }
                LabeledContent("状態", value: manager.hasToken ? "Keychainに設定済み" : "未設定")
                Button("Tokenを保存") { if manager.saveToken(token) { token = ""; showsToken = false } }.disabled(token.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                if manager.hasToken { Button("トークンを削除", role: .destructive) { confirmsTokenRemoval = true } }
            }
            Section("GitHub接続") {
                Button(manager.isTestingConnection ? "確認中…" : "接続を確認") { Task { await manager.testConnection() } }.disabled(manager.isTestingConnection)
                capability("Authentication", manager.connectionCapabilities?.authentication)
                capability("Repository Read", manager.connectionCapabilities?.repositoryRead)
                capability("Branch \(manager.repository.branch)", manager.connectionCapabilities?.branchRead)
                capability("Write Drafts", manager.connectionCapabilities?.writeDrafts)
                capability("Write Knowledge", manager.connectionCapabilities?.writeKnowledge)
                if let issue = manager.connectionCapabilities?.issue { Text(issue.localizedDescription).font(.footnote).foregroundStyle(.red) }
                if let remaining = manager.connectionCapabilities?.rateLimitRemaining { LabeledContent("レート制限の残り", value: "\(remaining)") }
                Text("接続確認はRepository・Branch・権限情報の読取りだけを行い、ファイルを書き込みません。").font(.footnote).foregroundStyle(.secondary)
            }
            Section("保存先") {
                LabeledContent("下書きのパス", value: manager.draftDirectory)
                LabeledContent("ナレッジのパス", value: manager.knowledgeDirectory)
            }
            Section("同期") {
                if let date = manager.manifest.syncedAt { LabeledContent("最終同期", value: date.formatted(date: .abbreviated, time: .shortened)) }
                else { LabeledContent("最終同期", value: "未同期") }
                LabeledContent("キャッシュ", value: ByteCountFormatter.string(fromByteCount: manager.cacheByteCount, countStyle: .file))
                Button(manager.isSyncing ? "同期中…" : "今すぐ同期") { Task { await manager.synchronize() } }.disabled(manager.isSyncing)
                if let message = manager.message { Text(message).font(.footnote).foregroundStyle(.secondary) }
            }
            Section("機能") {
                LabeledContent("GitHub", value: manager.repository.isConfigured ? (manager.connectionCapabilities?.issue == nil && manager.connectionCapabilities != nil ? "接続済み" : "設定済み") : "未設定")
                LabeledContent("リポジトリ", value: manager.repositoryDisplayName)
                LabeledContent("ブランチ", value: manager.repository.branch)
                LabeledContent("下書き", value: manager.canWriteDrafts ? "書き込み可" : "設定または権限が必要")
                LabeledContent("ナレッジ", value: manager.canWriteKnowledge ? "書き込み可" : "設定または権限が必要")
            }
            Section { Text("TokenはKeychainへ保存され、SQLite・Markdown・Usage・ログには含まれません。Write DraftsにはGitHub Contentsのwrite権限が必要です。書き込み失敗はRead機能へ影響しません。").font(.footnote).foregroundStyle(.secondary) }
        }
        .navigationTitle("GitHubの参照資料")
        .onAppear { owner = manager.repository.owner; repository = manager.repository.repository; branch = manager.repository.branch; store.loadKnowledge() }
        .confirmationDialog("GitHub Repositoryを変更しますか？", isPresented: $confirmsRepositoryChange, titleVisibility: .visible) {
            Button("変更する") { manager.repository = editedConfiguration }
            Button("キャンセル", role: .cancel) {}
        } message: { Text("既存のローカルのナレッジと下書きは削除されません。今後のGitHub同期・保存先が変更されます。") }
        .confirmationDialog("GitHub tokenを削除しますか？", isPresented: $confirmsTokenRemoval, titleVisibility: .visible) {
            Button("削除", role: .destructive) { manager.removeToken() }
            Button("キャンセル", role: .cancel) {}
        }
    }

    @ViewBuilder private func capability(_ title: String, _ value: Bool?) -> some View {
        LabeledContent(title, value: value.map { $0 ? "✓" : "×" } ?? "未確認")
    }
}

struct KnowledgeDraftFlowView: View {
    @ObservedObject var store: ThoughtStore
    let input: KnowledgeDraftInput
    @State private var type: KnowledgeDraftType
    @State private var confirmsAdditionalJournal = false
    @Environment(\.dismiss) private var dismiss
    init(store: ThoughtStore, input: KnowledgeDraftInput, initialType: KnowledgeDraftType = .knowledge) {
        self.store = store; self.input = input; _type = State(initialValue: initialType)
    }
    var body: some View {
        NavigationStack {
            Form {
                if store.isGeneratingKnowledgeDraft {
                    Section { ProgressView(type == .journal ? "日記を生成しています…" : "下書きを生成しています…")
                        Text("完了すると確認・編集画面が開きます。そのままお待ちください。").font(.footnote).foregroundStyle(.secondary)
                    }.accessibilityIdentifier("knowledgeGenerationProgress")
                }
                Section("生成元") {
                    LabeledContent("種類", value: input.source.displayName)
                    Text(input.sourceContent).lineLimit(8)
                }
                Section {
                    LabeledContent("送信先", value: store.knowledgeDraftAIProvider.displayName)
                        .accessibilityIdentifier("knowledgeDraftDestination")
                }
                if type != .journal { Section("下書きの種類") { Picker("種類", selection: $type) { ForEach(KnowledgeDraftType.allCases, id: \.self) { Text($0.displayName).tag($0) } }; Text(type.guidance).font(.footnote).foregroundStyle(.secondary) } }
                Section { Text(type == .journal ? "日記を作ると編集画面が開きます。内容を確認して、この端末に保存できます。" : "生成後に内容を確認して、この端末に保存できます。").font(.footnote).foregroundStyle(.secondary) }
                if let error = store.knowledgeDraftError { Section { Text(error).foregroundStyle(.red) } }
            }
            .navigationTitle(type == .journal ? "日記を作る" : "ナレッジ下書き")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("閉じる") { dismiss() }.disabled(store.isGeneratingKnowledgeDraft) }
                ToolbarItem(placement: .confirmationAction) { Button(store.isGeneratingKnowledgeDraft ? "生成中…" : (type == .journal ? "日記を作る" : "下書きを生成")) { if existingJournalCount > 0 && type == .journal { confirmsAdditionalJournal = true } else { generate() } }.disabled(store.isGeneratingKnowledgeDraft).accessibilityIdentifier("generateKnowledgeDraftButton") }
            }
            .operationFeedback(store, scope: .knowledge, enabled: store.knowledgeDraft == nil)
            .interactiveDismissDisabled(store.isGeneratingKnowledgeDraft)
            .onAppear { store.cancelKnowledgeDraft(); store.loadKnowledge() }
            .alert("この日の日記はすでにあります", isPresented: $confirmsAdditionalJournal) {
                Button("別の日記として作る") { generate() }
                Button("キャンセル", role: .cancel) {}
            } message: { Text("この日の日記が\(existingJournalCount)件あります。既存の日記は日記カレンダーから確認・編集できます。追加で作成しますか？") }
            .sheet(item: Binding(get: { store.knowledgeDraft }, set: { if $0 == nil { store.cancelKnowledgeDraft() } }), onDismiss: { if type == .journal { dismiss() } }) { if $0.type == .journal { ReflectionEditorView(store: store, initialDraft: $0) } else { KnowledgeDraftPreviewView(store: store, draft: $0) } }
        }
    }
    private var existingJournalCount: Int {
        guard let day = input.provenance.journalDate ?? input.provenance.dailySummaryDate else { return 0 }
        return store.journalEntries().filter { $0.date == KnowledgeDraftPath.dateString(day) }.count
    }
    private func generate() { Task { await store.generateKnowledgeDraft(input: input, type: type) } }

}

private struct OperationFeedbackModifier: ViewModifier {
    @ObservedObject var store: ThoughtStore
    let scope: OperationErrorScope
    let enabled: Bool
    func body(content: Content) -> some View {
        content.alert(item: Binding(get: { enabled ? store.operationNotices[scope] : nil }, set: { if $0 == nil { store.dismissOperationNotice(scope) } })) { notice in
            Alert(title: Text(notice.title), message: Text(notice.message), dismissButton: .default(Text("確認しました")) { store.dismissOperationNotice(scope) })
        }
    }
}

extension View {
    func operationFeedback(_ store: ThoughtStore, scope: OperationErrorScope, enabled: Bool = true) -> some View {
        modifier(OperationFeedbackModifier(store: store, scope: scope, enabled: enabled))
    }
}

private struct OperationErrorLogView: View {
    @ObservedObject var store: ThoughtStore
    var body: some View {
        List {
            Section { Text("日時・処理・エラー分類を端末に記録しています。最新200件を保持します。本文・キー・Tokenは記録しません。").font(.footnote).foregroundStyle(.secondary) }
            if let error = store.errorLogReadError { Section { Text(error).foregroundStyle(.red) } }
            else if store.errorLogRecords.isEmpty { Section { Text("エラーログはありません。") } }
            ForEach(store.errorLogRecords.reversed()) { record in
                Section {
                    Text(record.occurredAt.formatted(.dateTime.locale(Locale(identifier: "ja_JP")).year().month().day().hour().minute().second()))
                    LabeledContent("処理", value: scopeName(record.scope))
                    LabeledContent("分類", value: categoryName(record.category))
                    LabeledContent("操作", value: record.action == .save ? "保存・GitHub反映" : (record.action == .generate ? "AI生成" : "準備・読み込み・その他"))
                    Text(record.category.recovery).font(.footnote)
                    Text("ログID: \(record.id.uuidString)").font(.caption.monospaced()).textSelection(.enabled)
                }
            }
        }
        .navigationTitle("エラーログ").navigationBarTitleDisplayMode(.inline)
        .onAppear { store.reloadErrorLog() }
    }
    private func scopeName(_ scope: OperationErrorScope) -> String {
        switch scope { case .app: "アプリ操作"; case .dailyReview: "日次振り返り"; case .weeklyReview: "週間レビュー・プラン"; case .knowledge: "日記・ナレッジ生成／保存" }
    }
    private func categoryName(_ category: OperationErrorCategory) -> String {
        switch category { case .settings: "設定不足"; case .permission: "認証・権限"; case .conflict: "変更の競合・保存先変更"; case .network: "通信"; case .storage: "端末保存"; case .limit: "利用上限"; case .stale: "対象の変更"; case .empty: "対象なし"; case .service: "処理失敗" }
    }
}

struct SavedReflectionSection: View {
    let draft: KnowledgeDraft
    var body: some View {
        Section("保存した振り返り") {
            JournalMarkdownView(markdown: draft.body)
            Label(draft.syncStatus == .synced ? "GitHubに保存済み" : "端末に保存済み", systemImage: draft.syncStatus == .synced ? "checkmark.circle" : "clock")
                .font(.caption).foregroundStyle(.secondary)
        }
    }
}

struct ReflectionEditorView: View {
    @ObservedObject var store: ThoughtStore
    let initialDraft: KnowledgeDraft
    @State private var draft: KnowledgeDraft
    @State private var showsSettings = false
    @State private var confirmsDuplicateSave = false
    @Environment(\.dismiss) private var dismiss
    init(store: ThoughtStore, initialDraft: KnowledgeDraft) {
        self.store = store; self.initialDraft = initialDraft
        _draft = State(initialValue: initialDraft)
    }
    var body: some View {
        NavigationStack {
            Form {
                if initialDraft.knowledgePath == nil {
                    Section { Label("生成が完了しました。内容を確認して保存してください。", systemImage: "checkmark.circle.fill").foregroundStyle(.green) }
                }
                if store.duplicateJournalCount(for: draft) > 0 {
                    Section { Label("同じ日の同じ本文の日記がすでにあります。", systemImage: "exclamationmark.triangle").foregroundStyle(.orange) }
                }
                if initialDraft.knowledgePath != nil {
                    Section { Text("保存済みの記録です。保存すると同じ記録を更新します。").font(.footnote).foregroundStyle(.secondary) }
                }
                if let status = store.reflectionSaveStatus {
                    Section {
                        ProgressView(status)
                        Text("処理中です。完了までそのままお待ちください。").font(.footnote).foregroundStyle(.secondary)
                    }.accessibilityIdentifier("reflectionSaveProgress")
                }
                Section("内容を確認・編集") {
                    TextField("タイトル", text: $draft.title)
                    TextEditor(text: $draft.body).frame(minHeight: 320)
                        .accessibilityIdentifier("reflectionBodyEditor")
                }
                .disabled(store.isSavingKnowledgeDraft)
                Section {
                    Text(store.usesLegacyGitHub ? "保存すると、この端末とGitHubに保存します。" : "この端末に保存します。")
                        .font(.footnote).foregroundStyle(.secondary)
                    if store.usesLegacyGitHub, draft.knowledgePath != nil {
                        Label(draft.syncStatus == .synced ? "GitHubに保存済み" : "GitHubへの送信待ち", systemImage: draft.syncStatus == .synced ? "checkmark.circle" : "clock")
                    } else { Text("内容を確認して保存してください。").font(.caption) }
                    if store.usesLegacyGitHub, !store.externalBrainManager.canWriteKnowledge {
                        Button("GitHubの保存先を設定") { showsSettings = true }.disabled(store.isSavingKnowledgeDraft)
                    }
                    if let message = store.knowledgeDraftMessage { Text(message).foregroundStyle(.green) }
                    if let error = store.knowledgeDraftError { Text(error).foregroundStyle(.red) }
                }
            }
            .navigationTitle(draft.type == .journal ? "日記を保存" : "振り返りを保存")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("閉じる") { dismiss() }.disabled(store.isSavingKnowledgeDraft) }
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.isSavingKnowledgeDraft ? (draft.knowledgeSHA == nil ? "反映中…" : "更新中…") : "保存する") {
                        if store.duplicateJournalCount(for: draft) > 0 { confirmsDuplicateSave = true }
                        else { save() }
                    }
                    .disabled(store.isSavingKnowledgeDraft || draft.title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || draft.body.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                    .accessibilityIdentifier("saveReflectionButton")
                }
            }
            .alert("同じ本文の日記がすでにあります", isPresented: $confirmsDuplicateSave) {
                Button("この内容で保存する") { save() }
                Button("キャンセル", role: .cancel) {}
            } message: { Text("別の記録として残ります。日記カレンダーで既存の日記を確認できます。保存を続けますか？") }
            .onAppear { store.knowledgeDraftError = nil; store.knowledgeDraftMessage = nil }
            .operationFeedback(store, scope: .knowledge, enabled: !showsSettings)
            .interactiveDismissDisabled(store.isSavingKnowledgeDraft)
            .sheet(isPresented: $showsSettings) { NavigationStack { ExternalBrainSettingsView(store: store) } }
        }
    }
    private func save() {
        Task {
            _ = await store.saveReflection(draft)
            if let saved = store.knowledgeDraft, saved.id == draft.id { draft = saved }
        }
    }

}

private struct KnowledgeDraftPreviewView: View {
    @ObservedObject var store: ThoughtStore
    @State private var draft: KnowledgeDraft
    @State private var showsGitHubSettings = false
    @Environment(\.dismiss) private var dismiss
    init(store: ThoughtStore, draft: KnowledgeDraft) { self.store = store; _draft = State(initialValue: draft) }
    var body: some View {
        NavigationStack {
            Form {
                Section { Label("生成が完了しました。内容を確認して保存してください。", systemImage: "checkmark.circle.fill").foregroundStyle(.green) }
                Section("下書き") {
                    TextField("Title", text: $draft.title)
                    Picker("種類", selection: $draft.type) { ForEach(KnowledgeDraftType.allCases, id: \.self) { Text($0.displayName).tag($0) } }
                    TextField("Project", text: $draft.project)
                    TextField("Tags（カンマ区切り）", text: Binding(get: { draft.tags.joined(separator: ", ") }, set: { draft.tags = $0.split(separator: ",").map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }.filter { !$0.isEmpty } }))
                    LabeledContent("生成元", value: draft.source.displayName)
                    LabeledContent("保存予定path", value: draft.targetPath)
                }
                Section("Markdown本文") { TextEditor(text: $draft.body).frame(minHeight: 260).font(.system(.caption, design: .monospaced)) }
                Section("Markdown全文") { Text(draft.markdown).font(.system(.caption, design: .monospaced)).textSelection(.enabled) }
                Section("関連する既存資料") {
                    if draft.relatedDocuments.isEmpty { Text("なし").foregroundStyle(.secondary) }
                    ForEach(Array(draft.relatedDocuments.enumerated()), id: \.offset) { item in VStack(alignment: .leading) { Text(item.element.displayPath).font(.subheadline.weight(.semibold)); Text(item.element.heading).font(.caption).foregroundStyle(.secondary) } }
                }
                if let message = store.knowledgeDraftMessage { Section { Text(message).foregroundStyle(.green) } }
                if let error = store.knowledgeDraftError { Section { Text(error).foregroundStyle(.red) } }
                if store.usesLegacyGitHub, !store.externalBrainManager.canWriteDrafts {
                    Section("GitHub") {
                        Text("GitHubが設定されていません。").foregroundStyle(.secondary)
                        Button("GitHub設定を開く") { showsGitHubSettings = true }
                    }
                }
                if store.usesLegacyGitHub, draft.savedPath == nil { Section { Text("保存の承認はGitHub drafts/への新規作成までです。ナレッジへの登録ではありません。").font(.footnote).foregroundStyle(.secondary) } }
            }
            .operationFeedback(store, scope: .knowledge, enabled: !showsGitHubSettings)
            .navigationTitle("下書きのプレビュー")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("閉じる") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) { Button(store.isSavingKnowledgeDraft ? "保存中…" : (store.usesLegacyGitHub ? "GitHubへ保存" : "端末に保存")) { Task { await store.saveKnowledgeDraft(draft); if let saved = store.knowledgeDraft { draft = saved } } }.disabled(store.isSavingKnowledgeDraft || (store.usesLegacyGitHub && draft.savedPath != nil && !store.hasPendingRemoteDraftSave(draft.id)) || draft.title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || draft.project.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty) }
            }
            .sheet(isPresented: $showsGitHubSettings) { NavigationStack { ExternalBrainSettingsView(store: store) } }
        }
    }
}

struct KnowledgeManagementView: View {
    @ObservedObject var store: ThoughtStore
    @State private var filter: KnowledgeDraftReviewStatus?
    @State private var query = ""
    private var drafts: [KnowledgeDraft] { store.knowledgeDrafts.filter { filter == nil || $0.reviewStatus == filter } }
    var body: some View {
        List {
            Section { NavigationLink { KnowledgeQualityView(store:store) } label: { Label("品質チェック",systemImage:"checkmark.seal") } }
            Section("確認結果の集計") { ForEach([KnowledgeLifecycleEventType.approved,.rejected,.promoted],id:\.rawValue) { type in LabeledContent(reviewEventTitle(type),value:"\(store.knowledgeLifecycleEvents.filter { $0.type == type }.count)") } }
            Section {
                Picker("状態", selection:$filter) { Text("すべて").tag(Optional<KnowledgeDraftReviewStatus>.none); ForEach(KnowledgeDraftReviewStatus.allCases,id:\.self) { Text($0.displayName).tag(Optional($0)) } }
                TextField("下書きを検索",text:$query).textInputAutocapitalization(.never).onSubmit { store.loadKnowledge(search:query, draftsOnly:true) }
                if !query.isEmpty { Button("検索をクリア") { query=""; store.loadKnowledge(draftsOnly:true) } }
            }
            Section("下書き") { if drafts.isEmpty { Text("下書きはありません").foregroundStyle(.secondary) }; ForEach(drafts) { draft in NavigationLink { KnowledgeDraftReviewView(store:store,draftID:draft.id) } label: { VStack(alignment:.leading,spacing:4) { Text(draft.title).font(.headline); Text("\(draft.type.displayName) · \(draft.source.displayName)").font(.caption); Text("\(draft.reviewStatus.displayName) · \(draft.syncStatus.displayName)").font(.caption2).foregroundStyle(.secondary); Text("作成 \(draft.createdAt.formatted())").font(.caption2).foregroundStyle(.secondary); Text("更新 \(draft.updatedAt.formatted())").font(.caption2).foregroundStyle(.secondary) } } } }
            Section("正式ナレッジ") { if store.knowledgeDocuments.isEmpty { Text("正式ナレッジはありません").foregroundStyle(.secondary) }; ForEach(store.knowledgeDocuments) { document in NavigationLink { KnowledgeDocumentDetailView(store:store,documentID:document.id) } label: { VStack(alignment:.leading) { Text(document.title); Text("\(document.status.displayName) · \(document.path)").font(.caption).foregroundStyle(.secondary) } } } }
        }.overlay { if store.isLoadingKnowledge { ProgressView("読み込み中") } }
        .navigationTitle("ナレッジ").onAppear { store.loadKnowledge() }
    }

    private func reviewEventTitle(_ type: KnowledgeLifecycleEventType) -> String {
        switch type {
        case .approved: return "承認"
        case .rejected: return "却下"
        case .promoted: return "正式登録"
        default: return "その他"
        }
    }
}

private extension KnowledgeDocumentStatus {
    var displayName: String {
        switch self {
        case .active: return "利用中"
        case .superseded: return "置き換え済み"
        case .archived: return "アーカイブ済み"
        }
    }
}

private struct KnowledgeDocumentDetailView: View {
    @ObservedObject var store:ThoughtStore; let documentID:UUID
    private var document:KnowledgeDocument? { store.knowledgeDocuments.first{$0.id==documentID} }
    var body: some View { List { if let document { Section("詳細情報") { LabeledContent("作成元",value:document.source.displayName); LabeledContent("状態",value:document.status.displayName); LabeledContent("保存先",value:document.path); LabeledContent("タグ",value:document.tags.joined(separator:", ")); LabeledContent("更新日",value:document.updatedAt.formatted()); LabeledContent("AIの参照回数",value:"\(document.retrievalCount)回"); LabeledContent("最終参照",value:document.lastRetrievedAt?.formatted() ?? "未使用"); if let id=document.supersededByKnowledgeID { LabeledContent("置き換え先",value:id.uuidString) } }; Section("Markdown") { Text(document.markdown).font(.system(.caption,design:.monospaced)).textSelection(.enabled) }; if document.status == .active { Section { Button("アーカイブする",role:.destructive) { Task { await store.archiveKnowledge(document) } } } } } }.navigationTitle(document?.title ?? "ナレッジ").onAppear { store.loadKnowledge() } }
}

private struct KnowledgeQualityView: View {
    @ObservedObject var store:ThoughtStore
    var body: some View { List {
        Section { Button("ナレッジを解析") { Task { await store.analyzeKnowledgeQuality() } }; Text("ローカル解析のみ。ナレッジ本文・状態を自動変更せず、AI APIも呼びません。").font(.footnote).foregroundStyle(.secondary) }
        candidateSection("重複候補",type:.duplicate)
        candidateSection("類似ナレッジ",type:.similar)
        candidateSection("古いナレッジ候補",type:.stale)
        Section("最近参照されたナレッジ") { ForEach(store.knowledgeDocuments.filter{$0.lastRetrievedAt != nil}.sorted{$0.lastRetrievedAt! > $1.lastRetrievedAt!}.prefix(10)) { document in NavigationLink { KnowledgeDocumentDetailView(store:store,documentID:document.id) } label: { VStack(alignment:.leading) { Text(document.title); Text("\(document.retrievalCount)回参照 · \(document.lastRetrievedAt?.formatted() ?? "")").font(.caption).foregroundStyle(.secondary) } } } }
        if let message=store.knowledgeDraftMessage { Section { Text(message).foregroundStyle(.secondary) } }
    }.disabled(store.isKnowledgeBusy).navigationTitle("ナレッジの品質").onAppear { store.loadKnowledge() } }
    @ViewBuilder private func candidateSection(_ title:String,type:KnowledgeQualityCandidateType)->some View { Section(title) { let values=store.knowledgeQualityCandidates.filter{$0.type==type && $0.status == .open}; if values.isEmpty { Text("候補なし").foregroundStyle(.secondary) }; ForEach(values) { candidate in VStack(alignment:.leading,spacing:8) { if let first=store.knowledgeDocuments.first(where:{$0.id==candidate.knowledgeID}) { Text(first.title).font(.headline); Text("\(first.source.displayName) · \(first.updatedAt.formatted())").font(.caption) }; if let relatedID=candidate.relatedKnowledgeID,let second=store.knowledgeDocuments.first(where:{$0.id==relatedID}) { Text("↔ \(second.title)").font(.subheadline); Text("\(second.source.displayName) · \(second.updatedAt.formatted())").font(.caption); Text(candidate.score >= 0.75 ? "類似度が高い" : "類似度が中程度").font(.caption.weight(.semibold)); NavigationLink("比較する") { KnowledgeCompareView(store:store,candidate:candidate) }; Button("統合下書きを作る") { Task { await store.createMergeDraft(candidate) } } }; Text(candidate.reason).font(.caption).foregroundStyle(.secondary); Button("候補から外す") { Task { await store.dismissQualityCandidate(candidate) } } } } } }
}

private struct KnowledgeCompareView: View {
    @ObservedObject var store:ThoughtStore; let candidate:KnowledgeQualityCandidate
    @State private var confirmsSupersede=false
    private var first:KnowledgeDocument? { store.knowledgeDocuments.first{$0.id==candidate.knowledgeID} }; private var second:KnowledgeDocument? { guard let id=candidate.relatedKnowledgeID else{return nil}; return store.knowledgeDocuments.first{$0.id==id} }
    var body: some View { List { if let first { comparison(first,label:"ナレッジ A") }; if let second { comparison(second,label:"ナレッジ B") }; if let first,let second,first.status == .active,second.status == .active { Section("操作") { Button("AをBで置き換える",role:.destructive) { confirmsSupersede=true }; Button("統合下書きを作る") { Task { await store.createMergeDraft(candidate) } } } } }.disabled(store.isKnowledgeBusy).navigationTitle("比較する").confirmationDialog("ナレッジ AをBで置き換えますか？",isPresented:$confirmsSupersede,titleVisibility:.visible) { Button("置き換える",role:.destructive) { if let first,let second { Task { await store.supersedeKnowledge(first,by:second) } } }; Button("キャンセル",role:.cancel){} } }
    @ViewBuilder private func comparison(_ document:KnowledgeDocument,label:String)->some View { Section(label) { Text(document.title).font(.headline); LabeledContent("作成元",value:document.source.displayName); LabeledContent("作成日",value:document.createdAt.formatted()); LabeledContent("更新日",value:document.updatedAt.formatted()); LabeledContent("タグ",value:document.tags.joined(separator:", ")); Text(document.markdown).font(.system(.caption,design:.monospaced)).textSelection(.enabled) } }
}

private struct KnowledgeDraftReviewView: View {
    @ObservedObject var store: ThoughtStore
    let draftID: UUID
    @Environment(\.dismiss) private var dismiss
    @State private var edited: KnowledgeDraft?
    @State private var confirmsPromotion=false
    @State private var confirmsDeletion=false
    private var current: KnowledgeDraft? { edited ?? store.knowledgeDrafts.first { $0.id == draftID } }
    var body: some View {
        Form {
            if let draft = current {
                Section("内容を確認・編集") { TextField("タイトル",text:Binding(get:{ edited?.title ?? draft.title },set:{ edited = edited ?? draft; edited?.title=$0 })); Picker("種類",selection:Binding(get:{ edited?.type ?? draft.type },set:{ edited = edited ?? draft; edited?.type=$0 })) { ForEach(KnowledgeDraftType.allCases,id:\.self) { Text($0.displayName).tag($0) } }; TextField("プロジェクト",text:Binding(get:{ edited?.project ?? draft.project },set:{ edited = edited ?? draft; edited?.project=$0 })); TextField("タグ（カンマ区切り）",text:Binding(get:{ (edited?.tags ?? draft.tags).joined(separator:", ") },set:{ edited = edited ?? draft; edited?.tags=$0.split(separator:",").map { $0.trimmingCharacters(in:.whitespacesAndNewlines) }.filter { !$0.isEmpty } })); TextEditor(text:Binding(get:{ edited?.body ?? draft.body },set:{ edited = edited ?? draft; edited?.body=$0 })).frame(minHeight:240).disabled(draft.reviewStatus == .promoted || store.isKnowledgeLocked(draft.id)); if edited != nil && draft.reviewStatus != .promoted && !store.isKnowledgeLocked(draft.id) { Button("編集を保存") { if let edited { Task { if await store.updateKnowledgeDraft(edited) { self.edited = nil } } } } } }.disabled(store.isKnowledgeLocked(draft.id))
                Section {
                    LabeledContent("状態", value: draft.reviewStatus.displayName)
                    DisclosureGroup("詳細情報") {
                        LabeledContent("作成元", value: draft.source.displayName)
                        LabeledContent("保存先", value: draft.savedPath ?? "この端末")
                        if store.usesLegacyGitHub {
                            LabeledContent("GitHub", value: draft.syncStatus.displayName)
                        }
                        if let path = draft.knowledgePath { LabeledContent("正式ナレッジの保存先", value: path) }
                        LabeledContent("作成日", value: draft.createdAt.formatted())
                        LabeledContent("更新日", value: draft.updatedAt.formatted())
                        if let id = draft.provenance.sourceID { LabeledContent("作成元ID", value: id) }
                        if let persona = draft.provenance.personaID { LabeledContent("AIID", value: persona.uuidString) }
                    }
                }
                if !draft.relatedDocuments.isEmpty {
                    Section("関連ナレッジ") {
                        ForEach(Array(draft.relatedDocuments.enumerated()), id: \.offset) { _, document in
                            Text("\(document.documentPath) > \(document.heading)")
                        }
                    }
                }
                if draft.reviewStatus != .promoted {
                    Section {
                        if !store.isKnowledgeLocked(draft.id), draft.reviewStatus == .unreviewed || draft.reviewStatus == .rejected {
                            Button("承認する") {
                                Task { if await store.reviewKnowledgeDraft(edited ?? draft, status: .approved) { edited = nil } }
                            }
                        }
                        if !store.isKnowledgeLocked(draft.id), draft.reviewStatus == .unreviewed || draft.reviewStatus == .approved {
                            Button("却下する", role: .destructive) {
                                Task { if await store.reviewKnowledgeDraft(edited ?? draft, status: .rejected) { edited = nil } }
                            }
                        }
                        if store.usesLegacyGitHub, draft.reviewStatus == .approved {
                            Button(store.pendingKnowledgePromotionIDs.contains(draft.id) ? "端末への保存を再試行" : "正式ナレッジに登録") { confirmsPromotion = true }
                        }
                        Button(store.isDeletingKnowledgeDraft ? "削除中…" : "下書きを削除", role: .destructive) {
                            confirmsDeletion = true
                        }
                        .disabled(store.isDeletingKnowledgeDraft || store.isKnowledgeLocked(draft.id))
                    } header: {
                        Text("操作")
                    } footer: {
                        Text(store.usesLegacyGitHub
                             ? "編集を保存すると下書きが更新されます。承認後は正式ナレッジとして登録できます。"
                             : "編集を保存すると端末内の下書きが更新されます。承認・却下で確認結果を記録できます。")
                    }
                }
                if let message=store.knowledgeDraftMessage { Section { Text(message).foregroundStyle(.green) } }; if let error=store.knowledgeDraftError { Section { Text(error).foregroundStyle(.red) } }
            }
        }.disabled(store.isKnowledgeBusy)
        .interactiveDismissDisabled(store.isKnowledgeBusy)
        .navigationTitle("下書きの確認").onAppear { store.loadKnowledge() }.confirmationDialog("正式ナレッジとして登録しますか？",isPresented:$confirmsPromotion,titleVisibility:.visible) { Button("登録する") { if let current { Task { await store.promoteKnowledgeDraft(current) } } }; Button("キャンセル",role:.cancel) {} } message: { if let current { Text("タイトル：\(current.title)\n保存先：\(KnowledgeDocumentPath.targetPath(date:Date(),title:current.title))\n作成元：\(current.source.displayName)") } }
        .confirmationDialog("この下書きを削除しますか？",isPresented:$confirmsDeletion,titleVisibility:.visible) { Button("削除",role:.destructive) { if let current { Task { if await store.deleteKnowledgeDraft(current) { dismiss() } } } }; Button("キャンセル",role:.cancel) {} } message: { if let current { Text(!store.usesLegacyGitHub || current.savedPath == nil ? "端末内の下書きを削除します。" : "GitHubのファイルと端末内の下書きを削除します。\n\(current.savedPath ?? "")") } }
    }
}

private struct AIReplyPreviewPreferenceToggle: View {
    @ObservedObject var store: ThoughtStore

    var body: some View {
        Toggle(
            "手動のAI返信を送信前に確認",
            isOn: Binding(
                get: { store.aiReplyPreviewPreference == .alwaysShow },
                set: { store.aiReplyPreviewPreference = $0 ? .alwaysShow : .skip }
            )
        )
        .accessibilityIdentifier("aiReplyPreviewPreference")
    }
}

private struct AIReplyRequestView: View {
    @ObservedObject var store: ThoughtStore
    let thought: Thought
    var onReplyGenerated: () -> Void = {}
    @Environment(\.dismiss) private var dismiss
    @State private var userRequest = "このThoughtに返信してください"
    @State private var isSubmitting = false
    @State private var submissionTask: Task<Void, Never>?
    var body: some View {
        NavigationStack {
            List {
                if let persona = store.mentionedPersonasByThoughtID[thought.id] {
                    Section("返信するAI") { HStack { PersonaIcon(persona: persona, size: 40); VStack(alignment: .leading) { Text(persona.displayName).font(.headline); Text(store.aiConfigurations[persona.id]?.role ?? "").font(.caption).foregroundStyle(.secondary) } } }
                    Section("対象の投稿") { Text(ThoughtDisplayText.body(thought, author: store.personasByThoughtID[thought.id])) }
                    Section("依頼") { TextField("AIへの今回の依頼", text: $userRequest, axis: .vertical).lineLimit(2...5) }
                    if let configuration = store.aiConfigurations[persona.id] { Section("指示") { Text(configuration.instructions) } }
                }
                Section {
                    AIReplyPreviewPreferenceToggle(store: store)
                        .disabled(isSubmitting)
                } footer: {
                    Text(store.aiReplyPreviewPreference == .alwaysShow
                        ? "「確認」で送信内容を表示し、その画面から送信します。"
                        : "「送信」でAIに依頼し、生成した返信をそのまま投稿します。")
                }
                if let error = store.aiReplyError { Section { Text(error).foregroundStyle(.red) } }
            }
            .navigationTitle("AIに返信を依頼")
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button("閉じる") { submissionTask?.cancel(); store.cancelAIReplyPreview(); dismiss() }.disabled(store.isPublishingAIReply) }; ToolbarItem(placement: .confirmationAction) { Button(store.aiReplyPreviewPreference == .alwaysShow ? "確認" : (isSubmitting ? "送信中…" : "送信")) { submit() }.disabled(userRequest.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || isSubmitting) } }
            .sheet(item: previewPresentation) {
                AIReplyPreviewView(
                    store: store,
                    preview: $0,
                    parentDismiss: dismiss,
                    onReplyGenerated: onReplyGenerated
                )
            }
        }
        .interactiveDismissDisabled(store.isPublishingAIReply)
        .onDisappear {
            if isSubmitting { submissionTask?.cancel(); store.cancelAIReplyPreview() }
        }
    }

    private var previewPresentation: Binding<AIThoughtReplyPreview?> {
        Binding(
            get: { store.aiReplyPreviewPreference == .alwaysShow ? store.aiReplyPreview : nil },
            set: { if $0 == nil { store.cancelAIReplyPreview() } }
        )
    }

    private func submit() {
        guard !isSubmitting else { return }
        isSubmitting = true
        submissionTask = Task {
            defer { isSubmitting = false; submissionTask = nil }
            await store.prepareAIReply(to: thought, userRequest: userRequest)
            guard store.aiReplyPreviewPreference == .skip, let preview = store.aiReplyPreview else { return }
            if await store.generateAndPublishAIReply(from: preview) {
                dismiss()
                onReplyGenerated()
            }
        }
    }
}

private struct AIReplyPreviewView: View {
    @ObservedObject var store: ThoughtStore
    let preview: AIThoughtReplyPreview
    let parentDismiss: DismissAction
    let onReplyGenerated: () -> Void
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            List {
                Section("送信先と内容") {
                    LabeledContent("AIサービス", value: preview.request.provider.displayName)
                    LabeledContent("返信するAI", value: preview.persona.displayName)
                    LabeledContent("会話の投稿", value: "\(preview.context.entries.count)件")
                    LabeledContent("関連する過去会話", value: "\(preview.pastExchanges.count)件")
                    LabeledContent("参照資料の抜粋", value: "\(preview.externalBrain?.chunks.count ?? 0)件")
                    if let context = preview.externalBrain {
                        Text(context.retrievalStatus.message).font(.footnote).foregroundStyle(.secondary)
                    }
                    LabeledContent("確認済みの記憶", value: "\(preview.memories.count)件")
                    LabeledContent("有効なスキル", value: preview.configuration.skillSummary)
                    LabeledContent("送信する文章", value: "\(preview.request.prompt.count.formatted())文字")
                    AIInputBudgetNotice(request: preview.request)

                }
                Section("依頼") {
                    Text(preview.userRequest)
                    LabeledContent("対象の投稿", value: ThoughtDisplayText.body(preview.targetThought, author: store.personasByThoughtID[preview.targetThought.id]))
                }
                Section {
                    DisclosureGroup("送信する全文") {
                        Text(preview.request.prompt)
                            .font(.caption)
                            .textSelection(.enabled)
                    }
                    .accessibilityIdentifier("fullAISendRequest")
                } footer: {
                    Text("AIの指示と、この依頼に使う情報は「送信する全文」で確認できます。")
                }
                if let draft = store.aiReplyDraft, draft.preview.id == preview.id {
                    Section("返信のプレビュー") { Text(ThoughtDisplayText.aiBody(draft.body)).font(.body); Text("投稿するまでタイムラインには保存されません。").font(.footnote).foregroundStyle(.secondary) }
                }
                if let error = store.aiReplyError { Section { Text(error).foregroundStyle(.red) } }
            }
            .navigationTitle("送信前プレビュー")
            .interactiveDismissDisabled(store.isPublishingAIReply)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("キャンセル") { store.cancelAIReplyPreview(); dismiss() }
                        .disabled(store.isPublishingAIReply)
                }
                ToolbarItem(placement: .confirmationAction) {
                    if let draft = store.aiReplyDraft, draft.preview.id == preview.id {
                        Button(store.isPublishingAIReply ? "保存中…" : "投稿する") {
                            Task {
                                if await store.publishAIReply(draft) { dismiss(); parentDismiss(); onReplyGenerated() }
                            }
                        }.disabled(store.isPublishingAIReply)
                    } else {
                        Button(store.isGeneratingAIReply ? "生成中…" : "返信を生成") {
                            Task { await store.generateAIReply(from: preview) }
                        }.disabled(store.isGeneratingAIReply || store.isPublishingAIReply)
                    }
                }
            }
        }
    }
}

struct PersonaIcon: View {
    let persona: Persona
    let size: CGFloat

    var body: some View {
        Group {
            if let data = persona.iconData, let image = UIImage(data: data) {
                Image(uiImage: image).resizable().scaledToFill()
            } else {
                Image(systemName: "person.crop.circle.fill").resizable().foregroundStyle(.secondary)
            }
        }
        .frame(width: size, height: size)
        .clipShape(Circle())
    }
}

private struct PersonaRoleBadge: View {
    let role: String?

    var body: some View {
        if let title = role?.trimmingCharacters(in: .whitespacesAndNewlines), !title.isEmpty {
            Text(title)
                .font(.caption.weight(.semibold))
                .foregroundStyle(Color.accentColor)
                .padding(.horizontal, 10)
                .padding(.vertical, 4)
                .background(Color.accentColor.opacity(0.12), in: Capsule())
                .accessibilityLabel("称号、\(title)")
        }
    }
}

private struct ExternalBrainBadge: View {
    @ObservedObject private var manager: ExternalBrainManager
    let persona: Persona

    init(store: ThoughtStore, persona: Persona) {
        manager = store.externalBrainManager
        self.persona = persona
    }

    var body: some View {
        if persona.kind == .ai, manager.configuration(for: persona.id).enabled {
            Image(systemName: "medal.fill")
                .font(.caption.weight(.semibold))
                .symbolRenderingMode(.palette)
                .foregroundStyle(Color.yellow, Color.orange)
                .padding(4)
                .background(Color.orange.opacity(0.13), in: Circle())
                .accessibilityLabel("じぶんRAGを使用")
                .accessibilityIdentifier("externalBrainConnectedBadge_\(persona.id.uuidString)")
        }
    }
}

// Web同梱SVGと同じパレット・構図。ネットワーク画像の取得は不要。
private struct PersonaHeaderArtwork: View {
    let templateID: String
    private static let palettes: [String: [Color]] = [
        "dawn": [Color(red: 1.000000, green: 0.850980, blue: 0.670588), Color(red: 0.862745, green: 0.552941, blue: 0.615686), Color(red: 0.384314, green: 0.356863, blue: 0.533333)],
        "ocean": [Color(red: 0.611765, green: 0.870588, blue: 0.941176), Color(red: 0.215686, green: 0.560784, blue: 0.682353), Color(red: 0.109804, green: 0.349020, blue: 0.490196)],
        "forest": [Color(red: 0.768627, green: 0.874510, blue: 0.741176), Color(red: 0.392157, green: 0.603922, blue: 0.509804), Color(red: 0.156863, green: 0.360784, blue: 0.349020)],
        "sakura": [Color(red: 0.988235, green: 0.878431, blue: 0.913725), Color(red: 0.913725, green: 0.647059, blue: 0.749020), Color(red: 0.650980, green: 0.466667, blue: 0.619608)],
        "night": [Color(red: 0.078431, green: 0.156863, blue: 0.301961), Color(red: 0.266667, green: 0.313725, blue: 0.513725), Color(red: 0.141176, green: 0.176471, blue: 0.349020)],
        "lavender": [Color(red: 0.890196, green: 0.858824, blue: 1.000000), Color(red: 0.647059, green: 0.603922, blue: 0.823529), Color(red: 0.450980, green: 0.411765, blue: 0.619608)],
        "sunset": [Color(red: 1.000000, green: 0.819608, blue: 0.627451), Color(red: 0.870588, green: 0.545098, blue: 0.556863), Color(red: 0.501961, green: 0.349020, blue: 0.521569)],
        "snow": [Color(red: 0.898039, green: 0.952941, blue: 0.980392), Color(red: 0.666667, green: 0.784314, blue: 0.870588), Color(red: 0.431373, green: 0.541176, blue: 0.662745)],
        "mint": [Color(red: 0.843137, green: 0.960784, blue: 0.909804), Color(red: 0.478431, green: 0.788235, blue: 0.709804), Color(red: 0.231373, green: 0.576471, blue: 0.556863)],
        "desert": [Color(red: 0.968627, green: 0.874510, blue: 0.698039), Color(red: 0.839216, green: 0.678431, blue: 0.470588), Color(red: 0.666667, green: 0.501961, blue: 0.356863)],
        "autumn": [Color(red: 0.972549, green: 0.839216, blue: 0.658824), Color(red: 0.807843, green: 0.596078, blue: 0.439216), Color(red: 0.529412, green: 0.364706, blue: 0.345098)],
        "rain": [Color(red: 0.815686, green: 0.862745, blue: 0.909804), Color(red: 0.545098, green: 0.666667, blue: 0.729412), Color(red: 0.337255, green: 0.482353, blue: 0.568627)],
        "aurora": [Color(red: 0.090196, green: 0.160784, blue: 0.266667), Color(red: 0.329412, green: 0.560784, blue: 0.603922), Color(red: 0.392157, green: 0.423529, blue: 0.643137)],
        "peach": [Color(red: 1.000000, green: 0.901961, blue: 0.850980), Color(red: 0.929412, green: 0.713725, blue: 0.678431), Color(red: 0.788235, green: 0.572549, blue: 0.678431)],
        "lake": [Color(red: 0.843137, green: 0.929412, blue: 0.949020), Color(red: 0.545098, green: 0.709804, blue: 0.705882), Color(red: 0.321569, green: 0.498039, blue: 0.556863)],
        "cosmos": [Color(red: 0.129412, green: 0.109804, blue: 0.278431), Color(red: 0.474510, green: 0.419608, blue: 0.647059), Color(red: 0.262745, green: 0.243137, blue: 0.470588)],
        "lemon": [Color(red: 0.988235, green: 0.952941, blue: 0.776471), Color(red: 0.780392, green: 0.843137, blue: 0.607843), Color(red: 0.541176, green: 0.686275, blue: 0.529412)],
        "city": [Color(red: 0.145098, green: 0.203922, blue: 0.329412), Color(red: 0.494118, green: 0.490196, blue: 0.627451), Color(red: 0.258824, green: 0.286275, blue: 0.400000)],
        "island": [Color(red: 0.709804, green: 0.921569, blue: 0.933333), Color(red: 0.392157, green: 0.741176, blue: 0.737255), Color(red: 0.219608, green: 0.552941, blue: 0.600000)],
        "ink": [Color(red: 0.901961, green: 0.913725, blue: 0.898039), Color(red: 0.635294, green: 0.705882, blue: 0.690196), Color(red: 0.376471, green: 0.490196, blue: 0.478431)]
    ]
    static func contains(_ id: String) -> Bool { palettes[id] != nil }
    var body: some View {
        if let colors = Self.palettes[templateID] {
            Canvas { context, size in
                let scale = size.width / 1200
                let heightScale = size.height / 400
                context.scaleBy(x: scale, y: heightScale)
                context.fill(Path(CGRect(x: 0, y: 0, width: 1200, height: 400)), with: .linearGradient(Gradient(colors: [colors[0], colors[1]]), startPoint: .zero, endPoint: CGPoint(x: 0, y: 400)))
                if ["night", "aurora", "cosmos", "city"].contains(templateID) {
                    for j in 0..<28 {
                        let r = CGFloat(1 + j % 3)
                        context.fill(Path(ellipseIn: CGRect(x: CGFloat((j * 137 + 45) % 1200) - r, y: CGFloat((j * 59 + 23) % 180) - r, width: r * 2, height: r * 2)), with: .color(.white.opacity(0.65)))
                    }
                }
                context.fill(Path(ellipseIn: CGRect(x: 877, y: 63, width: 86, height: 86)), with: .color(Color(red: 1, green: 0.96, blue: 0.85).opacity(0.7)))
                var far = Path(); far.move(to: CGPoint(x: 0, y: 270))
                far.addQuadCurve(to: CGPoint(x: 360, y: 260), control: CGPoint(x: 180, y: 130))
                far.addQuadCurve(to: CGPoint(x: 720, y: 230), control: CGPoint(x: 540, y: 390))
                far.addQuadCurve(to: CGPoint(x: 1200, y: 240), control: CGPoint(x: 900, y: 70))
                far.addLine(to: CGPoint(x: 1200, y: 400)); far.addLine(to: CGPoint(x: 0, y: 400)); far.closeSubpath()
                context.fill(far, with: .color(colors[1]))
                var near = Path(); near.move(to: CGPoint(x: 0, y: 340))
                near.addQuadCurve(to: CGPoint(x: 430, y: 310), control: CGPoint(x: 200, y: 220))
                near.addQuadCurve(to: CGPoint(x: 850, y: 300), control: CGPoint(x: 660, y: 400))
                near.addQuadCurve(to: CGPoint(x: 1200, y: 280), control: CGPoint(x: 1040, y: 200))
                near.addLine(to: CGPoint(x: 1200, y: 400)); near.addLine(to: CGPoint(x: 0, y: 400)); near.closeSubpath()
                context.fill(near, with: .color(colors[2]))
                if templateID == "city" {
                    for j in 0..<19 { context.fill(Path(CGRect(x: j * 65, y: 160 + (j * 37) % 110, width: 48, height: 200)), with: .color(colors[2])) }
                }
            }
        }
    }
}

private struct ActorProfileView: View {
    @ObservedObject var store: ThoughtStore
    let originalPersona: Persona
    var allowsEditing = false
    @State private var headerTemplateID: String?
    @State private var headerError: String?
    @State private var showsEditor = false
    @State private var showsProfileSwitcher = false

    init(store: ThoughtStore, persona: Persona, allowsEditing: Bool = false) {
        self.store = store
        self.originalPersona = persona
        self.allowsEditing = allowsEditing
    }

    private var persona: Persona {
        if originalPersona.id == store.defaultHumanPersona.id { return store.defaultHumanPersona }
        return store.personas.first { $0.id == originalPersona.id } ?? originalPersona
    }

    private var configuration: AIPersonaConfiguration? { store.aiConfigurations[persona.id] }
    var body: some View {
        List {
            Section {
                VStack(spacing: 12) {
                    if let headerTemplateID {
                        PersonaHeaderArtwork(templateID: headerTemplateID)
                            .frame(height: 130).clipShape(RoundedRectangle(cornerRadius: 12))
                            .accessibilityLabel("AIのヘッダー画像")
                    }
                    PersonaIcon(persona: persona, size: 104)
                    HStack(spacing: 7) {
                        Text(persona.displayName)
                            .font(.title2.weight(.bold))
                        ExternalBrainBadge(store: store, persona: persona)
                    }
                    PersonaRoleBadge(role: configuration?.role)
                    Text("@\(persona.handle)")
                        .font(.subheadline.monospaced())
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("actorProfileHandle")
                    Text(persona.kind == .ai ? "AI" : "人間")
                        .font(.caption.weight(.bold))
                        .foregroundStyle(persona.kind == .ai ? Color.accentColor : Color.secondary)
                        .padding(.horizontal, 12)
                        .padding(.vertical, 5)
                        .background((persona.kind == .ai ? Color.accentColor : Color.secondary).opacity(0.12), in: Capsule())
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 12)
            }

            Section("プロフィール") {
                LabeledContent("表示名", value: persona.displayName)
                LabeledContent("@ID", value: "@\(persona.handle)")
                LabeledContent("ユーザー種別", value: persona.kind == .ai ? "AI" : "人間")
                VStack(alignment: .leading, spacing: 6) {
                    Text("自己紹介").font(.caption).foregroundStyle(.secondary)
                    Text(description)
                }
            }

            if allowsEditing {
                Section {
                    Button { showsEditor = true } label: {
                        Label("プロフィールを編集", systemImage: "square.and.pencil")
                    }
                    .accessibilityIdentifier("profileEditPageButton")
                    Button { showsProfileSwitcher = true } label: {
                        Label("プロフィールを切り替える", systemImage: "arrow.triangle.2.circle")
                    }
                    .accessibilityIdentifier("profileSwitcherButton")
                }
                Section("履歴") {
                    NavigationLink {
                        MentionsView(store: store)
                    } label: {
                        Label("メンション・返信履歴", systemImage: "at")
                    }
                    .accessibilityIdentifier("mentionsHistoryButton")
                }
            }

            if persona.kind == .ai {
                Section { CloudPersonaFollowButton(connection: store.cloud, personaID: persona.id) }
                Section("ヘッダー画像") {
                    Text("画像の選択・変更はWebのAI設定から行えます。20種類のテンプレートを用意しています。")
                        .font(.footnote).foregroundStyle(.secondary)
                    if let headerError {
                        Text(headerError).font(.footnote).foregroundStyle(.secondary)
                        Button("再読み込み") { Task { await loadHeader() } }
                    }
                }
                Section("AI") {
                    VStack(alignment: .leading, spacing: 8) {
                        Label("役割", systemImage: "sparkles")
                            .font(.caption.weight(.semibold))
                            .foregroundStyle(.tint)
                        Text(configuration?.role ?? "役割は未設定です")
                            .font(.title3.weight(.semibold))
                    }
                    .padding(.vertical, 6)
                    LabeledContent("会話・通常投稿に使うAI", value: configuration?.provider.displayName ?? "未設定")
                    VStack(alignment: .leading, spacing: 6) {
                        Text("指示と個性").font(.caption).foregroundStyle(.secondary)
                        Text(configuration?.instructions ?? "指示と個性は未設定です")
                    }
                }

                Section("自動動作と参照") {
                    LabeledContent("iCloud資料の参照", value: store.externalBrainManager.configuration(for: persona.id).enabled ? "オン" : "オフ")
                }

            }

        }
        .task(id: store.cloud.signedIn) { await loadHeader() }
        .themedScrollableBackground()
        .navigationTitle("プロフィール")
        .navigationBarTitleDisplayMode(.inline)
        .accessibilityIdentifier("actorProfileView")
        .toolbar {
            if allowsEditing && persona.kind == .human {
                ToolbarItem(placement: .navigationBarLeading) {
                    Button("編集") { showsEditor = true }
                        .accessibilityIdentifier("editProfileButton")
                }

            }
        }
        .sheet(isPresented: $showsEditor) {
            ProfileEditorView(store: store)
        }
        .sheet(isPresented: $showsProfileSwitcher) {
            ProfileEditorView(store: store, switchingOnly: true)
        }
    }

    @MainActor private func loadHeader() async {
        guard persona.kind == .ai, store.cloud.signedIn else { headerTemplateID = nil; headerError = nil; return }
        do {
            let remote: CloudPersona = try await store.cloud.request("/v1/app/personas/" + persona.id.uuidString.lowercased())
            guard store.cloud.signedIn else { return }
            headerTemplateID = remote.headerTemplateId.flatMap { PersonaHeaderArtwork.contains($0) ? $0 : nil }
            headerError = nil
        } catch { headerError = "ヘッダー設定を取得できませんでした。" }
    }

    private var description: String {
        if persona.kind == .ai {
            return configuration.map { "\($0.role)として会話に参加するAIです。" }
                ?? "タイムラインに参加するAIです。"
        }
        return "投稿を記録し、AIと対話するユーザーです。"
    }
}

private struct PersonaExternalBrainConnectionChecker: View {
    @ObservedObject var manager: ExternalBrainManager
    let persona: Persona

    init(store: ThoughtStore, persona: Persona) {
        manager = store.externalBrainManager
        self.persona = persona
    }

    private var status: PersonaExternalBrainConnectionStatus {
        manager.connectionStatus(for: persona.id)
    }

    var body: some View {
        Section("GitHubの参照資料接続") {
            HStack(alignment: .top, spacing: 12) {
                ZStack {
                    Circle().fill(statusColor.opacity(0.18)).frame(width: 28, height: 28)
                    Circle().fill(statusColor).frame(width: 12, height: 12)
                }
                .accessibilityHidden(true)

                VStack(alignment: .leading, spacing: 4) {
                    Text(statusTitle).font(.headline)
                    Text(statusDetail).font(.footnote).foregroundStyle(.secondary)
                    if let checkedAt = manager.connectionCheckedAt {
                        Text("最終確認: \(checkedAt.formatted(date: .abbreviated, time: .shortened))")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                }
            }
            .accessibilityElement(children: .combine)
            .accessibilityLabel("GitHubの参照資料接続、\(statusTitle)、\(statusDetail)")
            .accessibilityIdentifier("personaExternalBrainConnectionStatus")

            Button {
                Task { await manager.testConnection() }
            } label: {
                if manager.isTestingConnection {
                    HStack { ProgressView(); Text("確認中…") }
                } else {
                    Label("接続を確認", systemImage: "network")
                }
            }
            .disabled(manager.isTestingConnection || !canTestConnection)
            .accessibilityIdentifier("personaExternalBrainConnectionCheckButton")

            Text("AI APIは呼びません。GitHubのRepositoryとBranchを読み取るだけなので、AIトークン消費はありません。")
                .font(.footnote)
                .foregroundStyle(.secondary)
        }
    }

    private var canTestConnection: Bool {
        let configuration = manager.configuration(for: persona.id)
        return configuration.enabled && manager.repository.isConfigured && manager.hasToken
    }

    private var statusColor: Color {
        switch status {
        case .verified: .green
        case .verificationNeeded, .synchronizationNeeded: .orange
        case .disabled: .secondary
        case .invalidAgentPath, .repositoryNotConfigured, .tokenMissing, .failed: .red
        }
    }

    private var statusTitle: String {
        switch status {
        case .disabled: "使用しない設定"
        case .invalidAgentPath: "AGENT.mdの設定が必要"
        case .repositoryNotConfigured: "Repositoryが未設定"
        case .tokenMissing: "GitHub tokenが未設定"
        case .verificationNeeded(let hasLocalCache): hasLocalCache ? "ローカル利用可・接続未確認" : "接続未確認"
        case .synchronizationNeeded: "GitHub接続済み・同期が必要"
        case .verified: "接続確認済み"
        case .failed: "接続できません"
        }
    }

    private var statusDetail: String {
        switch status {
        case .disabled:
            "このAIではGitHubの参照資料がOFFです。"
        case .invalidAgentPath:
            "AI編集で安全なAGENT.mdのパスを設定してください。"
        case .repositoryNotConfigured:
            "設定の「GitHubの参照資料設定」でGitHub Repositoryを設定してください。"
        case .tokenMissing:
            "設定の「GitHubの参照資料設定」でGitHub tokenを保存してください。"
        case .verificationNeeded(let hasLocalCache):
            hasLocalCache
                ? "同期済みキャッシュは使えます。現在のGitHub接続は未確認です。"
                : "接続確認後に同期すると、このAIから参照できます。"
        case .synchronizationNeeded:
            "Repositoryへ接続できました。GitHubの参照資料を使うには同期してください。"
        case .verified:
            "GitHub接続と、このAIの同期済みAGENT.mdを確認できました。"
        case .failed(let issue):
            issue.localizedDescription
        }
    }
}

private struct AIPersonaJSONDocument: FileDocument {
    static var readableContentTypes: [UTType] { [.json] }
    let data: Data

    init(data: Data) { self.data = data }

    init(configuration: ReadConfiguration) throws {
        guard let data = configuration.file.regularFileContents else { throw CocoaError(.fileReadCorruptFile) }
        self.data = data
    }

    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: data)
    }
}

// 担当名と公開検索語で一覧用ジャンルを付ける。人物の指示本文は分類しない。
func personaGenreTags(_ input: String) -> [String] {
    let value = input.replacingOccurrences(of: "(?i)Mrs\\.?\\s*GREEN\\s*APPLE", with: "", options: .regularExpression)
        .replacingOccurrences(of: "AIペルソナ", with: "").replacingOccurrences(of: "AIアシスタント", with: "")
    let rules: [(String, [String])] = [
        ("コーヒー", ["コーヒー", "珈琲", "喫茶"]),
        ("AI・テック", ["AI", "技術", "テック", "開発", "Apple", "GPU", "ガジェット", "ロボット"]),
        ("音楽", ["音楽", "楽曲", "ライブ", "アルバム", "ギター", "音響", "Mrs."]),
        ("アニメ・漫画", ["アニメ", "漫画"]),
        ("VTuber", ["VTuber", "バーチャル"]),
        ("ゲーム", ["ゲーム", "ポケモン", "任天堂", "Nintendo"]),
        ("映画・番組", ["映画", "番組"]),
        ("bot（定時情報）", ["bot", "定時情報"]),
        ("暮らし", ["暮らし", "育児", "ベビー", "ファッション", "民藝", "天気", "防災", "行政", "車", "EV"]),
        ("学び・仕事", ["学び", "読書", "科学", "宇宙", "仕事", "資料", "記録", "整理", "分類"]),
        ("アート", ["アート", "映像", "デザイン"])
    ]
    let tags = rules.filter { rule in rule.1.contains { value.localizedCaseInsensitiveContains($0) } }.map(\.0)
    return tags.isEmpty ? ["日常・会話"] : tags
}

private struct AIPersonaManagementView: View {
    @ObservedObject var store: ThoughtStore
    @ObservedObject var connection: CloudConnection
    @AppStorage("secondbrain.aiList.followingOnly.v1") private var followingOnly = false
    @State private var loadingFollows = false
    @State private var followError: String?
    @AppStorage("secondbrain.aiList.genre.v1") private var selectedGenre = ""
    @AppStorage("secondbrain.aiList.search.v1") private var search = ""
    private var personas: [Persona] { store.personas.filter { $0.kind == .ai && $0.deletedAt == nil } }
    private func tags(_ persona: Persona) -> [String] {
        personaGenreTags(persona.displayName + " " + (store.aiConfigurations[persona.id]?.role ?? "") + " " + store.automaticNewsTopics(for: persona))
    }
    private var genres: [String] { Array(Set(personas.flatMap(tags))).sorted() }
    private var filtered: [Persona] {
        personas.filter { persona in
            (!followingOnly || connection.personaFollows[persona.id] == true) &&
            (selectedGenre.isEmpty || tags(persona).contains(selectedGenre)) &&
            (search.isEmpty || (persona.displayName + " " + tags(persona).joined(separator: " ")).localizedCaseInsensitiveContains(search))
        }
    }
    @MainActor private func loadFollowStates() async {
        guard connection.signedIn, !loadingFollows else { return }
        loadingFollows = true
        followError = nil
        defer { loadingFollows = false }
        // フィルターで画面外になったAIも確認する。未取得を未フォローと確定しない。
        let ids = personas.map(\.id).filter { connection.personaFollows[$0] == nil }
        do {
            for id in ids {
                try Task.checkCancellation()
                // 既存APIの毎秒5件枠を他の画面・同期と共有するため、順次取得する。
                try await Task.sleep(nanoseconds: 350_000_000)
                var result: CloudFollowState?
                let followVersion = connection.personaFollowVersion(for: id)
                for attempt in 0..<3 {
                    do {
                        result = try await connection.request("/v1/app/personas/" + id.uuidString.lowercased() + "/follow")
                        break
                    } catch CloudConnectionError.rejected(429) where attempt < 2 {
                        try await Task.sleep(nanoseconds: 1_000_000_000)
                    }
                }
                try Task.checkCancellation()
                guard connection.signedIn else { return }
                guard let result else { throw CloudConnectionError.invalid }
                connection.recordPersonaFollow(result.following, for: id, version: followVersion)
            }
        } catch {
            guard !Task.isCancelled, connection.signedIn else { return }
            followError = "一部のフォロー状態を確認できませんでした。確認済みのAIだけを表示しています。"
        }
    }
    private func validateSelectedGenre() {
        if !genres.isEmpty && !selectedGenre.isEmpty && !genres.contains(selectedGenre) {
            selectedGenre = ""
        }
    }
    var body: some View {
        List {
            Section {
                HStack(spacing: 12) {
                    Toggle(isOn: $followingOnly) {
                        Label("フォロー中", systemImage: "person.crop.circle.badge.checkmark")
                    }
                    .accessibilityIdentifier("aiListFollowingOnly")
                }
                Picker(selection: $selectedGenre) {
                    Text("すべてのジャンル").tag("")
                    ForEach(genres, id: \.self) { Text($0).tag($0) }
                } label: {
                    Label("得意ジャンル", systemImage: "tag")
                }
                if followingOnly {
                    if loadingFollows { ProgressView("フォロー状態を確認中…") }
                    if !connection.signedIn {
                        Text("フォロー中のAIを表示するにはクラウドへログインしてください。")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                    if let followError {
                        Text(followError).font(.footnote).foregroundStyle(.secondary)
                        Button { Task { await loadFollowStates() } } label: {
                            Label("フォロー状態を再取得", systemImage: "arrow.clockwise")
                        }.disabled(loadingFollows || !connection.signedIn)
                    }
                }
            } header: {
                Label("絞り込み", systemImage: "line.3.horizontal.decrease.circle")
            }
            Section {
                ForEach(filtered) { persona in
                    VStack(alignment: .leading, spacing: 12) {
                        NavigationLink {
                            ActorProfileView(store: store, persona: persona, allowsEditing: false)
                        } label: {
                            HStack(spacing: 10) {
                                PersonaIcon(persona: persona, size: 52)
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(persona.displayName)
                                        .font(.headline)
                                        .foregroundStyle(.primary)
                                        .fixedSize(horizontal: false, vertical: true)
                                    Text(tags(persona).map { "#" + $0 }.joined(separator: " "))
                                        .font(.footnote).foregroundStyle(.secondary)
                                        .fixedSize(horizontal: false, vertical: true)
                                }
                                Spacer(minLength: 0)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel(persona.displayName + "のプロフィールを開く")
                        .accessibilityIdentifier("aiListProfile-" + persona.id.uuidString.lowercased())
                        CloudPersonaFollowButton(connection: store.cloud, personaID: persona.id,
                            compact: true, personaName: persona.displayName)
                    }
                    .padding(.vertical, 8)
                }
                if filtered.isEmpty && !loadingFollows {
                    Text(followingOnly && (followError != nil || !connection.signedIn) ? "確認できたフォロー中のAIはありません。" : "条件に合うAIはいません。")
                }
            } header: {
                HStack {
                    Text("AI · \(filtered.count)人")
                    Spacer()
                    if !search.isEmpty || !selectedGenre.isEmpty || followingOnly {
                        Button("解除") { search = ""; selectedGenre = ""; followingOnly = false }
                            .accessibilityLabel("絞り込みを解除")
                            .accessibilityIdentifier("aiListResetFilters")
                    }
                }
            }
            Section {
                NavigationLink("サーバーの設定・フォローを確認") { CloudPersonaParametersView(connection: store.cloud) }
            }
        }
        .listStyle(.insetGrouped)
        .themedScrollableBackground()
        .themedScreen(.calm)
        .searchable(text: $search, placement: .navigationBarDrawer(displayMode: .always), prompt: "名前・ジャンルを検索")
        .navigationTitle("AIを探す")
        .onAppear { validateSelectedGenre() }
        .onChange(of: genres) { _ in validateSelectedGenre() }
        .task(id: connection.signedIn) {
            if connection.signedIn { await loadFollowStates() }
        }
    }
}

private struct PersonaSkillSelectionView: View {
    @Binding var enabledSkills: Set<AIPersonaSkill>

    var body: some View {
        List {
            Section {
                ForEach(AIPersonaSkill.allCases) { skill in
                    Toggle(isOn: Binding(
                        get: { enabledSkills.contains(skill) },
                        set: { enabled in
                            if enabled { enabledSkills.insert(skill) }
                            else { enabledSkills.remove(skill) }
                        }
                    )) {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(skill.title)
                            Text(skill.guidance).font(.caption).foregroundStyle(.secondary)
                        }
                    }
                    .toggleStyle(.switch)
                    .accessibilityIdentifier("personaSkill_\(skill.rawValue)")
                }
            } footer: {
                Text("話題に合うスキルを使います。変更は前の画面の「保存」で反映されます。")
            }
        }
        .navigationTitle("スキル")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct AIPersonaEditorView: View {
    @ObservedObject var store: ThoughtStore
    let persona: Persona?
    @Environment(\.dismiss) private var dismiss
    @State private var displayName: String
    @State private var handle: String
    @State private var iconData: Data?
    @State private var selectedItem: PhotosPickerItem?
    @State private var role: String
    @State private var instructions: String
    @State private var enabledSkills: Set<AIPersonaSkill>
    @State private var characterParameters: [CharacterParameterDraft]

    private struct CharacterParameterDraft: Identifiable {
        let id = UUID()
        var parameter: AIPersonaCharacterParameter
    }

    private func applyAssistantRole(_ title: String, skills: Set<AIPersonaSkill>, guidance: String) {
        role = title
        enabledSkills = skills
        let parameter = AIPersonaCharacterParameter(name: "情報の使い方", value: guidance + " 外部情報は実際に取得した根拠だけを使う。内部資料は質問に関係するものを比較・整理するために参照し、過去の作業ログを無関係に掘り返して投稿しない。資料がなければ読んだふりをしない。")
        if let index = characterParameters.firstIndex(where: { $0.parameter.name == parameter.name }) {
            characterParameters[index].parameter = parameter
        } else if characterParameters.count < AIPersonaCharacterParameter.maximumCount {
            characterParameters.append(CharacterParameterDraft(parameter: parameter))
        } else {
            saveError = "称号とスキルを設定しました。情報の使い方を追加するには詳細を1項目減らしてください。"
        }
    }

    private let suggestedParameterNames = [
        "性格", "口調", "価値観", "得意分野", "背景", "関心分野", "ユーザーとの距離感", "避けたい話題", "発言例"
    ]
    @State private var automaticNewsTopics: String
    @State private var automaticPostTopicMode: AutomaticPostTopicMode
    @State private var automaticNewsImageCount: Int
    @State private var automaticNewsImageEnabled: Bool
    @State private var brainEnabled: Bool
    @State private var selectedDocumentPaths: Set<String>
    private let agentPath: String
    @State private var maxChunks: Int
    @State private var saveError: String?
    @State private var isLoadingPhoto = false
    @State private var showsDeactivateConfirmation = false

    init(store: ThoughtStore, persona: Persona?) {
        self.store = store; self.persona = persona
        _displayName = State(initialValue: persona?.displayName ?? "")
        _handle = State(initialValue: persona?.handle ?? "")
        _iconData = State(initialValue: persona?.iconData)
        let configuration = persona.flatMap { store.aiConfigurations[$0.id] }
        _role = State(initialValue: configuration?.role ?? "")
        _instructions = State(initialValue: configuration?.instructions ?? "")
        _enabledSkills = State(initialValue: Set(configuration?.enabledSkills ?? []))
        _characterParameters = State(initialValue: (configuration?.characterParameters ?? []).map {
            CharacterParameterDraft(parameter: $0)
        })
        _automaticNewsTopics = State(initialValue: persona.map { store.automaticNewsTopics(for: $0) } ?? "")
        _automaticPostTopicMode = State(initialValue: persona.map { store.automaticPostTopicMode(for: $0) } ?? .newTopic)
        _automaticNewsImageCount = State(initialValue: persona.map { store.automaticImageCount(for: $0) } ?? 1)
        _automaticNewsImageEnabled = State(initialValue: persona.map { store.isAutomaticNewsImageEnabled(for: $0) } ?? false)
        let brain = persona.map { store.externalBrainManager.configuration(for: $0.id) }
        _selectedDocumentPaths = State(initialValue: Set(brain?.documentPaths ?? []))
        _brainEnabled = State(initialValue: brain?.enabled ?? false)
        agentPath = brain?.agentPath ?? ""
        _maxChunks = State(initialValue: brain?.maxRetrievedChunks ?? 5)
    }

    var body: some View {
        NavigationStack {
            Form {
                Section("プロフィール") {
                    HStack { Spacer(); PersonaIcon(persona: previewPersona, size: 96); Spacer() }
                    PhotosPicker(selection: $selectedItem, matching: .images) { Label("写真を選ぶ", systemImage: "photo") }
                    if isLoadingPhoto { ProgressView("写真を読み込み中") }
                    if iconData != nil { Button("アイコンを削除", role: .destructive) { selectedItem = nil; iconData = nil } }
                    TextField("表示名", text: $displayName)
                    TextField("@ID（例：nagi）", text: $handle)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .accessibilityIdentifier("aiPersonaHandleField")
                    Text("@IDは名前と別に、メンションで使う識別名です。半角英数字と _ で3〜30文字。")
                        .font(.footnote).foregroundStyle(.secondary)
                }
                Section {
                    TextField("称号・役割（例：AIクリエイター）", text: $role, axis: .vertical)
                    Menu("アシスタントの役割を設定") {
                        Button("ヒラメ：発想パートナー") { applyAssistantRole("発想パートナー", skills: [.create, .explore], guidance: "専門分野の外部情報から意外なつながりを見つけ、方向の異なる新しい案を提案する。事実と創作案を区別する。") }
                        Button("ナビィ：比較・道案内") { applyAssistantRole("比較・道案内", skills: [.organize, .review, .plan], guidance: "本人の目的に沿って内部の案と外部の選択肢を同じ判断軸で比較し、違いと次の一歩を示す。根拠不足の内容は省き、考察は自分の見方として自然に述べる。") }
                        Button("ミオ：AIクリエイター") { applyAssistantRole("AIクリエイター", skills: [.create, .review], guidance: "生成AIや表現技法の情報を制作に結びつけ、企画・文章・ビジュアルの具体案と小さく試す方法を提案する。利用していないツールの体験談は作らない。") }
                    }
                    Text("選ぶと称号・スキルと詳細の「情報の使い方」を更新します。保存で反映されます。")
                        .font(.footnote).foregroundStyle(.secondary)
                    TextField("話し方・行動の指示", text: $instructions, axis: .vertical)
                        .lineLimit(3...8)
                } header: {
                    Text("キャラクター")
                } footer: {
                    Text("称号・役割は一覧とプロフィールにバッジで表示します。名前や@IDとは別に設定できます。指示には話し方や振る舞いを書きます。")
                }
                Section {
                    NavigationLink {
                        PersonaSkillSelectionView(enabledSkills: $enabledSkills)
                    } label: {
                        LabeledContent("スキル", value: "\(enabledSkills.count)件オン")
                    }
                    .accessibilityIdentifier("personaSkillsDisclosure")
                } footer: {
                    Text("アプリが用意した得意分野をオンにします。性格や口調を保ちながら、話題に合うスキルを使います。")
                }
                Section {
                    DisclosureGroup("キャラクターの詳細（\(characterParameters.count)件）") {
                        characterDetails
                    }
                    .accessibilityIdentifier("personaCharacterDetails")
                } footer: {
                    Text("価値観や発言例など、基本設定に補足したい内容を最大16項目まで追加できます。")
                }
                Section("会話と返信") {
                    LabeledContent("会話・通常投稿に使うAI", value: AIProvider.openAI.displayName)
                    Text("あなたが投稿でこのAIを @メンションしたときに返信します。")
                        .font(.footnote).foregroundStyle(.secondary)
                }
                if let persona {
                    Section("ニュースの自動投稿") {
                        LabeledContent("投稿の状態", value: newsPostingStatus(for: persona))
                            .accessibilityIdentifier("personaNewsPostingStatus")
                        Toggle("アプリ全体の自動投稿", isOn: $store.automaticNewsPostingEnabled).disabled(store.cloudPostingMode)
                            .accessibilityIdentifier("personaNewsGlobalToggle")
                        TextField("関心分野（例：生成AIの新機能、日本の科学技術）", text: $automaticNewsTopics, axis: .vertical)
                            .lineLimit(2...4)
                        Text("関心分野の変更は「保存」で反映されます。投稿はAIごとに1日最大\(AutomaticNewsPostState.dailyLimit)件です。")
                            .font(.footnote).foregroundStyle(.secondary)
                        Picker("話題の選び方", selection: $automaticPostTopicMode) {
                            ForEach(AutomaticPostTopicMode.allCases, id: \.self) { mode in
                                Text(mode.title).tag(mode)
                            }
                        }
                        Text("OpenAIに、このAIの直近最大20件の投稿・返信の抜粋を渡します。")
                            .font(.footnote).foregroundStyle(.secondary)
                        Toggle("創作投稿にAI画像を添える", isOn: $automaticNewsImageEnabled)
                        Stepper("1投稿の画像：\(automaticNewsImageCount)枚", value: $automaticNewsImageCount, in: 1...4)
                            .disabled(!automaticNewsImageEnabled)
                        Text("画像生成はOpenAIの追加料金がかかります。創作・写真・絵などを担当するAIが対象です。ニュース・公式窓口では生成しません。AWS全体で24時間に合計4枚まで。アプリを閉じていても画像付きで投稿されます。設定変更は次のクラウド同期で反映します。")
                            .font(.footnote).foregroundStyle(.secondary)
                        NavigationLink {
                            OpenAIProviderSettingsView(store: store)
                        } label: {
                            VStack(alignment: .leading, spacing: 4) {
                                Text("OpenAIキー・バックグラウンド投稿")
                                Text(store.openAIConnectionLabel)
                                    .font(.footnote).foregroundStyle(.secondary)
                            }
                        }
                        if store.hasOpenAIAPIKey {
                            LabeledContent("バックグラウンド投稿", value: store.backgroundNewsPostingEnabled ? "許可済み" : "オフ")
                        }
                    }
                }
                if let persona, store.cloudPostingMode {
                    Section("AWSの自動投稿") {
                        NavigationLink("参照資料・専門分野の外部検索") {
                            CloudPersonaSourcesView(cloud: store.cloud, personaID: persona.id)
                        }
                        Text("この画面で保存するiCloud設定とは別に、AWSに保存します。")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                }
                Section("資料の参照") {
                    Toggle("iCloud資料を参照", isOn: $brainEnabled)
                        .accessibilityIdentifier("aiPersonaLocalKnowledgeToggle")
                    if brainEnabled {
                        NavigationLink {
                            LocalKnowledgeSettingsView(library: store.localKnowledge)
                        } label: {
                            LocalKnowledgeReadinessRow(library: store.localKnowledge)
                        }
                        NavigationLink {
                            List {
                                Section {
                                    ForEach(store.localKnowledge.indexedPaths, id: \.self) { path in
                                        Toggle(path.split(separator: "/").dropFirst().joined(separator: "/"), isOn: Binding(get: { selectedDocumentPaths.contains(path) }, set: { value in
                                            if value { selectedDocumentPaths.insert(path) } else { selectedDocumentPaths.remove(path) }
                                        }))
                                    }
                                } footer: {
                                    Text("選んだ資料だけを会話・投稿の関連検索に使います。未選択なら送信しません。フォルダを変更した場合は選び直してください。")
                                }
                            }.navigationTitle("参照を許可する資料")
                        } label: { LabeledContent("参照する資料を選ぶ", value: "\(selectedDocumentPaths.count)件") }
                        Stepper("送信する関連資料の上限 \(maxChunks)件", value: $maxChunks, in: 1...5)
                    }
                }
                if persona != nil {
                    Section {
                        Button("AIを無効化", role: .destructive) { showsDeactivateConfirmation = true }
                    }
                }
            }
            .navigationTitle(persona == nil ? "AIを追加" : "AIを編集")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("キャンセル") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存") {
                        guard !isLoadingPhoto else {
                            saveError = "写真を読み込んでいます。完了してからもう一度「保存」を押してください。"
                            return
                        }
#if DEBUG
                        NSLog("[AIPersona][Editor] save button action fired mode=%@ handle=%@", persona == nil ? "create" : "update", handle)
#endif
                        let parameters: [AIPersonaCharacterParameter]
                        do {
                            parameters = try AIPersonaCharacterParameter.validated(characterParameters.map(\.parameter))
                        } catch {
                            saveError = error.localizedDescription
                            return
                        }
                        saveError = nil
                        let saved = persona.map { store.updateAIPersona($0, displayName: displayName, handle: handle, iconData: iconData, role: role, instructions: instructions, characterParameters: parameters, enabledSkills: AIPersonaSkill.allCases.filter(enabledSkills.contains)) }
                            ?? store.createAIPersona(displayName: displayName, handle: handle, iconData: iconData, role: role, instructions: instructions, externalBrainEnabled: brainEnabled, agentPath: agentPath, maxRetrievedChunks: maxChunks, characterParameters: parameters, enabledSkills: AIPersonaSkill.allCases.filter(enabledSkills.contains))
                        if saved {
                            if let persona {
                                store.externalBrainManager.savePersona(.init(personaID: persona.id, enabled: brainEnabled, agentPath: agentPath, maxRetrievedChunks: maxChunks, documentPaths: selectedDocumentPaths.sorted()))
                                store.saveAutomaticPostSettings(newsTopics: automaticNewsTopics, topicMode: automaticPostTopicMode, for: persona)
                                store.saveAutomaticNewsImageSetting(automaticNewsImageEnabled, for: persona)
                                store.saveAutomaticImageCount(automaticNewsImageCount, for: persona)
                            }
                            if persona == nil, let created = store.personas.first(where: { $0.handle == handle.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() }) {
                                store.externalBrainManager.savePersona(.init(personaID: created.id, enabled: brainEnabled, agentPath: agentPath, maxRetrievedChunks: maxChunks, documentPaths: selectedDocumentPaths.sorted()))
                            }
                            dismiss()
                        } else {
                            saveError = store.errorMessage ?? "AI設定を保存できませんでした。"
                        }
                    }
                    .accessibilityIdentifier("saveAIPersonaButton")
                }
            }
            .alert("保存できませんでした", isPresented: Binding(
                get: { saveError != nil },
                set: { if !$0 { saveError = nil } }
            )) {
                Button("OK", role: .cancel) {}
            } message: {
                Text(saveError ?? "")
                    .accessibilityIdentifier("aiPersonaSaveError")
            }
            .confirmationDialog("このAIを無効化しますか？", isPresented: $showsDeactivateConfirmation, titleVisibility: .visible) {
                Button("無効化する", role: .destructive) {
                    guard let persona else { return }
                    if store.deactivateAIPersona(persona) { dismiss() }
                    else { saveError = store.errorMessage ?? "AIを無効化できませんでした。" }
                }
                Button("キャンセル", role: .cancel) {}
            } message: {
                Text("今後は投稿や返信をしなくなります。過去の投稿は残ります。")
            }
            .task(id: selectedItem) {
                guard let item = selectedItem else { isLoadingPhoto = false; return }
                isLoadingPhoto = true
                let data = try? await item.loadTransferable(type: Data.self)
                guard !Task.isCancelled else { return }
                isLoadingPhoto = false
                if let data, let image = UIImage(data: data)?.squareJPEG(maxPixels: 512, quality: 0.82) {
                    iconData = image
                } else {
                    saveError = "選んだ写真を読み込めませんでした。別の写真を選んでください。"
                }
            }
        }
    }

    private var availableParameterNames: [String] {
        let names = Set(characterParameters.map { $0.parameter.name.trimmingCharacters(in: .whitespacesAndNewlines) })
        return suggestedParameterNames.filter { !names.contains($0) }
    }

    private func addCharacterParameter(named name: String) {
        characterParameters.append(CharacterParameterDraft(parameter: .init(name: name)))
    }

    @ViewBuilder
    private var characterDetails: some View {
        ForEach($characterParameters) { $row in
            VStack(alignment: .leading, spacing: 8) {
                TextField("項目名", text: $row.parameter.name)
                    .font(.headline)
                TextField("内容", text: $row.parameter.value, axis: .vertical)
                    .lineLimit(2...5)
                    .accessibilityLabel("内容：\(row.parameter.name)")
                Button("項目を削除", role: .destructive) {
                    characterParameters.removeAll { $0.id == row.id }
                }
                .buttonStyle(.borderless)
            }
        }
        Menu {
            ForEach(availableParameterNames, id: \.self) { name in
                Button(name) { addCharacterParameter(named: name) }
            }
            Button("自由に追加") { addCharacterParameter(named: "") }
        } label: {
            Label("詳細項目を追加", systemImage: "plus.circle")
        }
        .disabled(characterParameters.count >= AIPersonaCharacterParameter.maximumCount)
    }

    private func newsPostingStatus(for persona: Persona) -> String {
        if !store.automaticNewsPostingEnabled { return "全体設定がオフ" }
        if !store.hasOpenAIAPIKey { return "OpenAIキーを設定してください" }
        if store.isAutomaticNewsPostingStopped(for: persona) { return "エラーで停止中。保存すると再開できます" }
        let savedTopics = store.automaticNewsTopics(for: persona)
        if savedTopics.isEmpty {
            return automaticNewsTopics.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                ? "関心分野を入力して保存してください"
                : "関心分野を保存してください"
        }
        let now = Date()
        if let next = store.nextNewsPostingAttempt(for: persona, now: now), next > now {
            return "待機中（\(next.formatted(.dateTime.month().day().hour().minute()))以降）"
        }
        return "設定済み・実行待ち"
    }

    private var previewPersona: Persona { Persona(id: persona?.id ?? UUID(), displayName: displayName, handle: handle.isEmpty ? nil : handle, kind: .ai, iconData: iconData, iconMIMEType: iconData == nil ? nil : "image/jpeg") }
}

struct AIPostRequestView: View {
    @ObservedObject var store: ThoughtStore
    @Environment(\.dismiss) private var dismiss
    @State private var selectedPersonaID: UUID?
    @State private var userRequest = ""

    init(store: ThoughtStore) {
        self.store = store
        _selectedPersonaID = State(initialValue: store.personas.first(where: { $0.kind == .ai })?.id)
    }

    private var aiPersonas: [Persona] { store.personas.filter { $0.kind == .ai } }
    private var selectedPersona: Persona? { aiPersonas.first { $0.id == selectedPersonaID } }

    var body: some View {
        Form {
            Section("AI") {
                if aiPersonas.isEmpty {
                    Text("利用できるAIがありません。管理WebのAI設定を確認してください。")
                        .foregroundStyle(.secondary)
                } else {
                    Picker("投稿するAI", selection: $selectedPersonaID) {
                        ForEach(aiPersonas) { persona in
                            Text(persona.displayName).tag(Optional(persona.id))
                        }
                    }
                    .accessibilityIdentifier("aiPostPersonaPicker")

                    if let persona = selectedPersona {
                        HStack(spacing: 12) {
                            PersonaIcon(persona: persona, size: 44)
                            VStack(alignment: .leading) {
                                HStack(spacing: 5) {
                                    Text(persona.displayName).font(.headline)
                                    ExternalBrainBadge(store: store, persona: persona)
                                }
                                Text(store.aiConfigurations[persona.id]?.role ?? "")
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
            }
            Section("依頼") {
                TextField("AIに考えて投稿してほしいこと", text: $userRequest, axis: .vertical)
                    .lineLimit(3...8)
                    .accessibilityIdentifier("aiPostRequestEditor")
            }
            Section { Text("投稿を押すと確認画面へ進みます。確認画面で送信するまでAI通信も投稿も行いません。").font(.footnote).foregroundStyle(.secondary) }
            if let error = store.aiPostError { Section { Text(error).foregroundStyle(.red) } }
        }
        .onDisappear { if store.isPreparingAIPost { store.cancelAIPostPreview() } }
        .navigationTitle("AIに投稿を依頼")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button("投稿") {
                    guard let persona = selectedPersona else { return }
                    Task { await store.prepareAIPost(persona: persona, userRequest: userRequest) }
                }
                .disabled(store.isPreparingAIPost || selectedPersona == nil || userRequest.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                .accessibilityIdentifier("prepareAIPostButton")
            }
        }
        .sheet(item: $store.aiPostPreview) {
            AIPostPreviewView(store: store, preview: $0, parentDismiss: dismiss)
        }
    }
}

private struct AIPostPreviewView: View {
    @ObservedObject var store: ThoughtStore
    let preview: AIPostPreview
    var parentDismiss: DismissAction? = nil
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List {
                Section("送信先と内容") {
                    LabeledContent("AIサービス", value: preview.request.provider.displayName)
                    LabeledContent("投稿するAI", value: preview.persona.displayName)
                    LabeledContent("参照資料の抜粋", value: "\(preview.externalBrain?.chunks.count ?? 0)件")
                    if let context = preview.externalBrain {
                        Text(context.retrievalStatus.message).font(.footnote).foregroundStyle(.secondary)
                    }
                    LabeledContent("確認済みの記憶", value: "\(preview.memories.count)件")
                    LabeledContent("有効なスキル", value: preview.configuration.skillSummary)
                    LabeledContent("送信する文章", value: "\(preview.request.prompt.count.formatted())文字")
                    AIInputBudgetNotice(request: preview.request)

                }
                Section("依頼") { Text(preview.userRequest) }
                Section {
                    DisclosureGroup("送信する全文") {
                        Text(preview.request.prompt)
                            .font(.caption)
                            .textSelection(.enabled)
                    }
                    .accessibilityIdentifier("fullAISendRequest")
                } footer: {
                    Text("AIの指示と、この依頼に使う情報は「送信する全文」で確認できます。")
                }
                if let draft = store.aiPostDraft, draft.preview.id == preview.id {
                    Section("生成済みの投稿") {
                        Text(draft.body).textSelection(.enabled)
                        Text("保存だけを再試行できます。AIへの再送信は行いません。").font(.footnote).foregroundStyle(.secondary)
                    }
                }
                if let error = store.aiPostError { Section { Text(error).foregroundStyle(.red) } }
            }
            .navigationTitle("送信前プレビュー")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("キャンセル") { store.cancelAIPostPreview(); dismiss() }.disabled(store.isGeneratingAIPost) }
                ToolbarItem(placement: .confirmationAction) { Button(store.isGeneratingAIPost ? "処理中…" : (store.aiPostDraft?.preview.id == preview.id ? "保存を再試行" : "送信")) { Task { await store.generateAIPost(from: preview); if store.aiPostError == nil { dismiss(); parentDismiss?() } } }.disabled(store.isGeneratingAIPost) }
            }
        }
        .interactiveDismissDisabled(store.isGeneratingAIPost)
    }
}

private struct ProfileEditorView: View {
    @ObservedObject var store: ThoughtStore
    let switchingOnly: Bool
    @Environment(\.dismiss) private var dismiss
    @State private var displayName: String
    @State private var handle: String
    @State private var iconData: Data?
    @State private var selectedItem: PhotosPickerItem?
    @State private var saveError: String?
    @State private var switchHandle = ""
    @State private var newProfileName = ""
    @State private var availableProfiles: [CloudUserProfile] = []
    @State private var profileListError: String?

    init(store: ThoughtStore, switchingOnly: Bool = false) {
        self.store = store
        self.switchingOnly = switchingOnly
        _displayName = State(initialValue: store.defaultHumanPersona.displayName)
        _handle = State(initialValue: store.defaultHumanPersona.handle)
        _iconData = State(initialValue: store.defaultHumanPersona.iconData)
    }

    var body: some View {
        NavigationStack {
            Form {
                if !switchingOnly {
                    Section("アイコン") {
                        HStack { Spacer(); PersonaIcon(persona: previewPersona, size: 96); Spacer() }
                        PhotosPicker(selection: $selectedItem, matching: .images) { Label("写真を選ぶ", systemImage: "photo") }
                        if iconData != nil { Button("アイコンを削除", role: .destructive) { iconData = nil } }
                    }
                    Section("表示名") { TextField("自分", text: $displayName).textInputAutocapitalization(.never) }
                    Section("@ID") { TextField("myself", text: $handle).textInputAutocapitalization(.never).autocorrectionDisabled() }
                    Section {
                        Text("表示名・@ID・画像はAWSに保存します。投稿と会話は@IDごとに分かれ、iPhone内の保存先も切り替わります。")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                }
                if switchingOnly {
                    Section("プロフィールを選択") {
                        ForEach(availableProfiles) { profile in
                            Button {
                                Task {
                                    do { try await store.selectUserProfile(handle: profile.handle, create: false, displayName: ""); dismiss() }
                                    catch { saveError = "切り替えられませんでした。同期や生成の完了後、接続を確認して再試行してください。" }
                                }
                            } label: {
                                HStack {
                                    VStack(alignment: .leading, spacing: 4) {
                                        Text(profile.displayName)
                                        Text("@\(profile.handle)").font(.caption).foregroundStyle(.secondary)
                                    }
                                    Spacer()
                                    if profile.handle == store.defaultHumanPersona.handle {
                                        Image(systemName: "checkmark").accessibilityLabel("選択中")
                                    }
                                }
                            }
                            .disabled(profile.handle == store.defaultHumanPersona.handle || store.isSyncingCloud)
                        }
                        if let profileListError {
                            Text(profileListError).foregroundStyle(.secondary)
                            Button("再試行") { Task { await loadProfiles() } }
                        }
                    }
                    Section("アカウントを追加") {
                        TextField("新しい@ID", text: $switchHandle).textInputAutocapitalization(.never).autocorrectionDisabled()
                        TextField("新しいプロフィールの表示名", text: $newProfileName)
                        Button("新しい@IDを作って切り替える") {
                            Task {
                                do { try await store.selectUserProfile(handle: switchHandle, create: true, displayName: newProfileName); dismiss() }
                                catch { saveError = "作成できませんでした。@IDの重複、表示名、クラウド接続を確認してください。" }
                            }
                        }
                        .disabled(newProfileName.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                        Text("追加の本人確認はありません。接続済みのワークスペース内で選択します。")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                    .disabled(store.isSavingUserProfile || store.isSyncingCloud)
                }
            }
            .task { if switchingOnly { await loadProfiles() } }
            .navigationTitle(switchingOnly ? "プロフィールの切り替え" : "プロフィールを編集")
            .navigationBarTitleDisplayMode(.inline)
            .disabled(store.isSavingUserProfile)
            .overlay { if store.isSavingUserProfile { ProgressView("AWSへ接続中…") } }
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("キャンセル") { dismiss() } }
                if !switchingOnly {
                    ToolbarItem(placement: .confirmationAction) {
                        Button("保存") {
                            Task {
                                if await store.saveUserProfile(displayName: displayName, handle: handle, iconData: iconData) {
                                    dismiss()
                                } else {
                                    saveError = store.errorMessage ?? "プロフィールを保存できませんでした。"
                                }
                            }
                        }
                    }
                }
            }
            .alert(switchingOnly ? "切り替えできませんでした" : "保存できませんでした", isPresented: Binding(
                get: { saveError != nil },
                set: { if !$0 { saveError = nil } }
            )) {
                Button("OK", role: .cancel) {}
            } message: {
                Text(saveError ?? "")
            }
            .onChange(of: selectedItem) { item in
                Task {
                    guard let data = try? await item?.loadTransferable(type: Data.self), let image = UIImage(data: data) else { return }
                    iconData = image.squareJPEG(maxPixels: 512, quality: 0.82)
                }
            }
        }
    }

    private func loadProfiles() async {
        profileListError = nil
        do {
            let list: CloudUserProfileList = try await store.cloud.request("/v1/app/profiles")
            availableProfiles = list.items
        } catch {
            profileListError = "一覧を取得できませんでした。接続を確認して再試行してください。"
        }
    }

    private var previewPersona: Persona {
        Persona(id: store.defaultHumanPersona.id, displayName: displayName, handle: handle, kind: .human, iconData: iconData, iconMIMEType: iconData == nil ? nil : "image/jpeg")
    }
}

private extension UIImage {
    func squareJPEG(maxPixels: CGFloat, quality: CGFloat) -> Data? {
        let side = min(size.width, size.height)
        guard side > 0 else { return nil }
        let targetSide = min(maxPixels, side)
        let renderer = UIGraphicsImageRenderer(size: CGSize(width: targetSide, height: targetSide))
        let output = renderer.image { _ in
            let scale = targetSide / side
            let drawnSize = CGSize(width: size.width * scale, height: size.height * scale)
            draw(in: CGRect(x: (targetSide - drawnSize.width) / 2, y: (targetSide - drawnSize.height) / 2, width: drawnSize.width, height: drawnSize.height))
        }
        return output.jpegData(compressionQuality: quality)
    }
}

enum ThoughtDateText {
    static func string(for date: Date, now: Date = Date(), calendar: Calendar = .current) -> String {
        let time = date.formatted(date: .omitted, time: .shortened)
        if calendar.isDate(date, inSameDayAs: now) { return time }
        if let yesterday = calendar.date(byAdding: .day, value: -1, to: now),
           calendar.isDate(date, inSameDayAs: yesterday) {
            return "昨日 \(time)"
        }
        return date.formatted(.dateTime.month(.defaultDigits).day().hour().minute())
    }
}

#Preview {
    TimelineView(store: ThoughtStore(repository: MemoryThoughtRepository(records: [
        Thought(body: "AIを入れる前に、まず毎日使える入力体験を完成させたい。"),
        Thought(body: "SQLite化まで終わったので、次はUIをもっと軽くしたい。", createdAt: .now.addingTimeInterval(-3_600))
    ])))
}

private struct LocalKnowledgeReadinessRow: View {
    @ObservedObject var library: LocalKnowledgeLibrary

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(library.folderName ?? "iCloudの資料フォルダ")
            Text(library.searchReadiness)
                .font(.footnote)
                .foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("personaLocalKnowledgeReadiness")
    }
}

private struct LocalKnowledgeSettingsView: View {
    @ObservedObject var library: LocalKnowledgeLibrary
    @State private var showsPicker = false
    @State private var selectionError = false
    @State private var testQuery = ""
    @State private var testResults: [ExternalBrainRetrievedChunk] = []
    @State private var testError: String?
    @State private var didSearch = false
    @State private var isSearching = false
    @State private var searchRequestID = UUID()

    private func clearSearchPreview() {
        searchRequestID = UUID(); isSearching = false
        testResults = []; didSearch = false; testError = nil
    }

    @MainActor private func searchPreview() async {
        guard !isSearching else { return }
        let requestID = UUID(); searchRequestID = requestID
        let query = testQuery
        isSearching = true; testError = nil; didSearch = false; testResults = []
        defer { if searchRequestID == requestID { isSearching = false } }
        do {
            let results = try await library.previewSearch(query)
            guard searchRequestID == requestID, !Task.isCancelled else { return }
            testResults = results; didSearch = true
        } catch {
            guard searchRequestID == requestID, !Task.isCancelled else { return }
            testError = "資料を検索できませんでした。「資料を更新」で準備してください。"; didSearch = true
        }
    }

    var body: some View {
        Form {
            Section("資料フォルダ") {
                LabeledContent("フォルダ", value: library.folderName ?? "未設定")
                Button(library.folderName == nil ? "フォルダを選ぶ" : "フォルダを変更") { showsPicker = true }
                    .disabled(library.isRefreshing)
                if library.folderName != nil {
                    Button("資料を更新") { Task { await library.refresh() } }
                        .disabled(library.isRefreshing)
                }
                if library.isRefreshing { ProgressView("資料を確認中…") }
                if let status = library.status { Text(status).font(.footnote) }
                Text("資料の内容は知識として参照します。あなたについての記憶は「あなたについての記憶」で確認・保存します。")
                    .font(.footnote).foregroundStyle(.secondary)
                if selectionError { Text("フォルダを開けませんでした。").font(.footnote).foregroundStyle(.secondary) }
            }
            Section {
                Text("iCloud Drive → Learnleaf Documents → 学習")
                    .textSelection(.enabled)
                Text("Learnleafの学習記事を使う場合は「学習」を選びます。選んだフォルダ内の下位フォルダもすべて検索対象です。")
                    .font(.footnote).foregroundStyle(.secondary)
                if let location = library.folderLocation {
                    DisclosureGroup("選択中の場所") { Text(location).font(.caption).textSelection(.enabled) }
                }
                NavigationLink("読み込み済みのファイル（\(library.indexedPaths.count)件）") {
                    List(library.indexedPaths, id: \.self) { path in
                        NavigationLink {
                            ReplySourceView(source: library.sourceForIndexedPath(path), library: library)
                        } label: {
                            Text(library.sourceForIndexedPath(path).displayPath)
                        }
                    }
                    .navigationTitle("参照資料")
                }
                .accessibilityIdentifier("indexedLearningFilesButton")
            } header: {
                Text("Learnleafと共有する資料")
            }

            Section("検索を試す") {
                TextField("探したい内容", text: $testQuery)
                    .accessibilityIdentifier("learningSearchQuery")
                Button("資料を検索") {
                    Task { await searchPreview() }
                }
                .disabled(testQuery.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || library.isRefreshing || isSearching)
                if isSearching { ProgressView("資料を検索中…") }
                if let testError { Text(testError).foregroundStyle(.secondary) }
                else if didSearch, testResults.isEmpty { Text("一致する資料はありません。").foregroundStyle(.secondary) }
                ForEach(Array(testResults.enumerated()), id: \.offset) { _, result in
                    NavigationLink {
                        ReplySourceView(source: result, library: library)
                    } label: {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(result.displayPath)
                            Text(result.excerpt).font(.caption).lineLimit(3).foregroundStyle(.secondary)
                        }
                    }
                }
            }
            Section("資料を参照する条件") {
                Text("ファイルからiCloud Driveのフォルダを選びます。MarkdownとUTF-8テキストを起動時に確認し、変更分を端末内の検索に反映します。")
                Text("資料の参照範囲はAIごとの設定に従います。送信前画面で今回使う資料を確認してください。返信時は関連する抜粋だけをAIサービスへ送り、送った抜粋を返信の参照元として端末に残します。")
                Text("読み込み待ちの資料は、ダウンロード後に「資料を更新」で反映できます。")
            }
        }
        .navigationTitle("iCloudの資料フォルダ")
        .navigationBarTitleDisplayMode(.inline)
        .onChange(of: library.folderName) { _ in
            clearSearchPreview()
        }
        .onChange(of: library.isRefreshing) { refreshing in if refreshing { clearSearchPreview() } }
        .onChange(of: testQuery) { _ in clearSearchPreview() }
        .onDisappear { clearSearchPreview() }
        .fileImporter(isPresented: $showsPicker, allowedContentTypes: [.folder]) { result in
            switch result {
            case .success(let url):
                selectionError = false
                Task { await library.select(url) }
            case .failure:
                selectionError = true
            }
        }
    }
}

private struct ThoughtReplySourcesView: View {
    @ObservedObject var store: ThoughtStore
    let thought: Thought
    @State private var sources: [ExternalBrainRetrievedChunk] = []
    @State private var loadedThoughtID: UUID?

    var body: some View {
        ReplySourcesLink(sources: loadedThoughtID == thought.id ? sources : [], library: store.localKnowledge)
            .task(id: thought) {
                loadedThoughtID = nil
                let values = await store.loadReplySources(for: thought.id)
                guard !Task.isCancelled else { return }
                sources = values
                loadedThoughtID = thought.id
            }
    }
}

private struct ReplySourcesLink: View {
    let sources: [ExternalBrainRetrievedChunk]
    let library: LocalKnowledgeLibrary

    var body: some View {
        if !sources.isEmpty {
            NavigationLink {
                List {
                    Section {
                        ForEach(Array(sources.enumerated()), id: \.offset) { _, source in
                            NavigationLink {
                                ReplySourceView(source: source, library: library)
                            } label: {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(source.title)
                                    Text(source.heading).font(.caption).foregroundStyle(.secondary)
                                }
                            }
                        }
                    } footer: {
                        Text("返信の生成時にAIへ渡した資料です。")
                    }
                }
                .navigationTitle("参照資料")
                .navigationBarTitleDisplayMode(.inline)
            } label: {
                Label("参照した資料・記憶・会話 \(sources.count)件", systemImage: "doc.text.magnifyingglass")
                    .font(.subheadline)
            }
            .buttonStyle(.borderless)
            .accessibilityIdentifier("replySourcesButton")
        }
    }
}

private struct ReplySourceView: View {
    let source: ExternalBrainRetrievedChunk
    let library: LocalKnowledgeLibrary
    @State private var original: String?
    @State private var attempted = false
    @State private var loading = false

    private var officialNewsURL: URL? {
        guard source.type == "cloud-reference", source.documentPath.hasPrefix("cloud/news-") else { return nil }
        return source.excerpt.split(whereSeparator: \.isWhitespace).compactMap { URL(string: String($0)) }.first {
            $0.scheme == "https" && $0.host == "mrsgreenapple.com" && $0.user == nil && $0.password == nil && $0.port == nil
                && $0.query == nil && $0.fragment == nil && $0.path.hasPrefix("/news/detail/")
                && !$0.lastPathComponent.isEmpty && $0.lastPathComponent.allSatisfy(\.isNumber)
        }
    }

    private var externalSearchURL: URL? {
        guard source.type == "news-reference" || (source.type == "cloud-reference" && ["cloud/web-", "cloud/feed-", "cloud/weekly-"].contains(where: source.documentPath.hasPrefix)) else { return nil }
        return source.excerpt.split(whereSeparator: \.isWhitespace).compactMap { URL(string: String($0)) }.first {
            $0.scheme == "https" && $0.host?.contains(".") == true && $0.user == nil && $0.password == nil && ($0.port == nil || $0.port == 443)
        }
    }

    var body: some View {
        List {
            if source.type == "confirmed-personal-memory" {
                Section("記憶の出所") {
                    Text(source.heading).textSelection(.enabled)
                    LabeledContent("確認日", value: source.updated)
                    Text("この内容は返信を生成した時点の記憶です。現在の内容は「あなたについての記憶」で確認できます。")
                        .font(.footnote).foregroundStyle(.secondary)
                }
            } else if source.type == "past-conversation" {
                Section("過去会話の出所") {
                    Text(source.heading).textSelection(.enabled)
                    LabeledContent("会話の日時", value: source.updated)
                    Text("この人物とあなたの会話から、返信時に参照した抜粋です。過去の計画や状況が現在も同じとは限りません。")
                        .font(.footnote).foregroundStyle(.secondary)
                }
            } else if source.type == "cloud-reference" || source.type == "news-reference" {
                Section("記事・クラウドの参照元") {
                    if let url = officialNewsURL {
                        Link("公式の発表を開く", destination: url)
                    }
                    if let url = externalSearchURL { Link("検索の出典を開く", destination: url) }
                    Text("下の抜粋は生成時点の記録です。参照先のページは、その後更新されている場合があります。")
                        .font(.footnote).foregroundStyle(.secondary)
                }
            } else {
            Section("ファイル") {
                Text(source.displayPath).textSelection(.enabled)
                Button("現在の原文を読み込む") {
                    loading = true
                    Task {
                        original = await library.readSource(source)
                        attempted = true
                        loading = false
                    }
                }
                .disabled(loading)
                if attempted, original == nil { Text("原文を開けません。返信時の抜粋は下に残っています。").font(.footnote) }
            }
            }
            Section("生成時に参照した内容") {
                Text(source.heading).font(.headline)
                Text(source.excerpt).textSelection(.enabled)
            }
            if let original {
                Section("現在の原文") { Text(original).textSelection(.enabled) }
            }
        }
        .navigationTitle(source.title)
        .navigationBarTitleDisplayMode(.inline)
    }
}


struct CloudArticlePage: Decodable {
    struct Article: Decodable, Identifiable {
        let id: String
        let title: String
        let html: String
        let personaName: String
        let createdAt: String
        let sourcePostIds: [String]
        struct HeaderImage: Decodable { let sha256: String }
        let headerImage: HeaderImage?
    }
    let items: [Article]
    let after: String
    let hasMore: Bool
}
