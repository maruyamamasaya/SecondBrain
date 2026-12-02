import XCTest

final class ThoughtFlowUITests: XCTestCase {
    private var app: XCUIApplication!

    override func setUpWithError() throws {
        continueAfterFailure = false
        app = XCUIApplication()
        app.launchArguments.append("--ui-testing")
        app.launch()
    }

    private func openSearchPage() {
        let search = app.buttons["homeSearchButton"]
        if search.exists { search.tap() }
        XCTAssertTrue(app.navigationBars["投稿を検索"].waitForExistence(timeout: 5))
    }

    private func openLegacyInsights() {
        app.tabBars.buttons["設定"].tap()
        let link = app.buttons["legacyInsightsButton"]
        XCTAssertTrue(link.waitForExistence(timeout: 5))
        if !link.isHittable { app.swipeUp() }
        link.tap()
    }

    func testSettingsAndSearchEntriesAreConsolidated() {
        let tabs = app.tabBars.buttons
        XCTAssertEqual(tabs.element(boundBy: tabs.count - 1).label, "設定")
        XCTAssertFalse(app.searchFields.firstMatch.exists)
        XCTAssertFalse(app.buttons["homeInsightsButton"].exists)
        XCTAssertFalse(app.buttons["homeAuthorFilterButton"].exists)
        openSearchPage()
        XCTAssertTrue(app.searchFields.firstMatch.exists)
        XCTAssertTrue(app.buttons["homeAuthorFilterButton"].exists)
        XCTAssertTrue(app.buttons["homeReplyVisibilityButton"].exists)
        app.navigationBars["投稿を検索"].buttons.element(boundBy: 0).tap()
        app.tabBars.buttons["プロフィール"].tap()
        XCTAssertFalse(app.buttons["settingsButton"].exists)
        openLegacyInsights()
        XCTAssertTrue(app.navigationBars["振り返り"].waitForExistence(timeout: 5))
    }

    func testPersonaSaveExplainsMissingInputAndAllowsICloudWithoutLegacyPath() {
        app.tabBars.buttons["設定"].tap()
        app.buttons["aiConfigurationButton"].tap()
        app.buttons["aiPersonasButton"].tap()
        app.buttons["addAIPersonaButton"].tap()
        app.buttons["saveAIPersonaButton"].tap()

        let alert = app.alerts["保存できませんでした"]
        XCTAssertTrue(alert.waitForExistence(timeout: 5))
        XCTAssertTrue(alert.staticTexts["表示名は1〜40文字で入力してください。"].exists)
        alert.buttons["OK"].tap()
        app.buttons["キャンセル"].tap()

        app.buttons["aiPersonaProfileButton"].firstMatch.tap()
        app.buttons["editProfileButton"].tap()
        let newsToggle = app.switches["personaNewsGlobalToggle"]
        for _ in 0..<4 where !newsToggle.isHittable { app.swipeUp() }
        XCTAssertTrue(newsToggle.isHittable)
        XCTAssertEqual(newsToggle.value as? String, "0")

        let toggle = app.switches["aiPersonaLocalKnowledgeToggle"]
        for _ in 0..<5 where !toggle.isHittable { app.swipeUp() }
        XCTAssertEqual(toggle.value as? String, "0")
        toggle.coordinate(withNormalizedOffset: CGVector(dx: 0.93, dy: 0.5)).tap()
        XCTAssertEqual(toggle.value as? String, "1")
        let folderLink = app.buttons.containing(NSPredicate(format: "label CONTAINS %@", "フォルダを選んでください")).firstMatch
        for _ in 0..<3 where !folderLink.isHittable { app.swipeUp() }
        XCTAssertTrue(folderLink.isHittable)
        app.buttons["saveAIPersonaButton"].tap()
        XCTAssertTrue(app.buttons["editProfileButton"].waitForExistence(timeout: 5))
        app.buttons["editProfileButton"].tap()
        for _ in 0..<5 where !toggle.isHittable { app.swipeUp() }
        XCTAssertEqual(toggle.value as? String, "1")
    }

    func testPersonaPublishesAutomaticallyAfterOptInAndAppResume() {
        app.terminate()
        app.launchArguments.append("--ui-testing-automatic-post")
        app.launch()

        let sample = "散歩の途中で、普段は通らない道を一本選ぶと、どんな発見があるだろう。"
        XCTAssertFalse(timelineRow(containing: sample).exists)
        app.tabBars.buttons["設定"].tap()
        app.buttons["aiConfigurationButton"].tap()
        let toggle = app.switches["automaticNewsPostingToggle"]
        XCTAssertTrue(toggle.waitForExistence(timeout: 3))
        XCTAssertEqual(toggle.value as? String, "0")
        toggle.coordinate(withNormalizedOffset: CGVector(dx: 0.93, dy: 0.5)).tap()
        XCTAssertEqual(toggle.value as? String, "1")
        app.tabBars.buttons["ホーム"].tap()
        XCTAssertFalse(timelineRow(containing: sample).exists)

        XCUIDevice.shared.press(.home)
        app.activate()
        XCTAssertTrue(timelineRow(containing: sample).waitForExistence(timeout: 10))

        XCUIDevice.shared.press(.home)
        app.activate()
        let rows = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@ AND label CONTAINS %@", "timelineThought_", sample))
        XCTAssertEqual(rows.count, 1)
        rows.firstMatch.tap()
        XCTAssertTrue(app.navigationBars["投稿の詳細"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["出典を開く"].exists)
        XCTAssertFalse(app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", "https://")).firstMatch.exists)
    }

    func testAIPostReturnsHomeAndPreservesProfileNavigation() {
        let tabBar = app.tabBars.firstMatch
        tabBar.buttons["プロフィール"].tap()
        app.buttons["mentionsHistoryButton"].tap()
        XCTAssertTrue(app.navigationBars["メンション・返信履歴"].waitForExistence(timeout: 5))

        tabBar.buttons["設定"].tap()
        app.buttons["aiPostRequestPageButton"].tap()
        let request = app.descendants(matching: .any).matching(identifier: "aiPostRequestEditor").firstMatch
        XCTAssertTrue(request.waitForExistence(timeout: 5))
        request.tap()
        request.typeText("短い投稿をお願いします")
        app.buttons["prepareAIPostButton"].tap()

        XCTAssertTrue(app.navigationBars["送信前プレビュー"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.descendants(matching: .any).matching(identifier: "fullAISendRequest").firstMatch.exists)
        app.buttons["送信"].tap()

        XCTAssertTrue(app.navigationBars["SecondBrain"].waitForExistence(timeout: 5))
        XCTAssertTrue(timelineRow(containing: "一緒に考えてみましょう。").exists)
        tabBar.buttons["プロフィール"].tap()
        XCTAssertTrue(app.navigationBars["メンション・返信履歴"].waitForExistence(timeout: 5))
        tabBar.buttons["設定"].tap()
        XCTAssertTrue(app.navigationBars["設定"].waitForExistence(timeout: 5))
    }

    func testPendingReviewAppearsInInsightsWithoutInterruptingHome() {
        app.terminate()
        app.launchArguments.append("--ui-testing-pending-review")
        app.launch()

        app.tabBars.buttons["設定"].tap()
        let insights = app.buttons["legacyInsightsButton"]
        XCTAssertTrue(insights.waitForExistence(timeout: 5))
        XCTAssertTrue(insights.isHittable)
        insights.tap()

        let dailyReview = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@", "pendingReview_reviewPrompt.daily.")).firstMatch
        XCTAssertTrue(dailyReview.waitForExistence(timeout: 5))
        let skip = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@", "skipReviewPrompt_reviewPrompt.daily.")).firstMatch
        XCTAssertTrue(skip.isHittable)
        skip.tap()
        XCTAssertFalse(dailyReview.exists)
    }

    func testDailySummaryGenerationOpensSaveEditor() {
        app.terminate()
        app.launchArguments.append("--ui-testing-reflection-save")
        app.launch()
        openLegacyInsights()
        app.buttons["insightsDailySummaryButton"].tap()
        let day = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "あなたの投稿あり、未要約")).firstMatch
        XCTAssertTrue(day.waitForExistence(timeout: 5))
        day.tap()
        app.buttons["prepareDailySummaryButton"].tap()
        let send = app.buttons["送信"]
        XCTAssertTrue(send.waitForExistence(timeout: 5))
        send.tap()
        let body = app.textViews["reflectionBodyEditor"]
        XCTAssertTrue(body.waitForExistence(timeout: 10))
        XCTAssertTrue((body.value as? String)?.contains("生成された振り返り") == true)
        XCTAssertTrue(app.buttons["saveReflectionButton"].exists)
    }

    func testReflectionSaveShowsProgressAndCompletion() {
        app.terminate()
        app.launchArguments += ["--ui-testing-reflection-save", "--ui-testing-save-success"]
        app.launch()
        openLegacyInsights()
        app.buttons["insightsJournalButton"].tap()
        let journalDay = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "日記1件")).firstMatch
        XCTAssertTrue(journalDay.waitForExistence(timeout: 5))
        journalDay.tap()
        let edit = app.buttons["編集・保存する"]
        XCTAssertTrue(edit.waitForExistence(timeout: 5))
        edit.tap()
        let save = app.buttons["saveReflectionButton"]
        XCTAssertTrue(save.waitForExistence(timeout: 5))
        save.tap()
        let progress = app.staticTexts["GitHubへ反映しています…"]
        XCTAssertTrue(progress.waitForExistence(timeout: 2))
        XCTAssertFalse(save.isEnabled)
        let completed = app.alerts["保存が完了しました"]
        XCTAssertTrue(completed.waitForExistence(timeout: 5))
        completed.buttons["確認しました"].tap()
        XCTAssertTrue(app.staticTexts["GitHubに保存済み"].exists)
        save.tap()
        let updated = app.alerts["更新が完了しました"]
        XCTAssertTrue(updated.waitForExistence(timeout: 5))
        updated.buttons["確認しました"].tap()
    }

    func testPersonaBuiltInSkillsCanBeToggledAndPersisted() {
        app.tabBars.buttons["設定"].tap()
        app.buttons["aiConfigurationButton"].tap()
        app.buttons["aiPersonasButton"].tap()
        app.buttons["aiPersonaProfileButton"].firstMatch.tap()
        app.buttons["editProfileButton"].tap()
        let skills = app.buttons["personaSkillsDisclosure"]
        for _ in 0..<5 where !skills.isHittable { app.swipeUp() }
        skills.tap()
        XCTAssertTrue(app.navigationBars["スキル"].waitForExistence(timeout: 5))
        let toggle = app.switches["personaSkill_organize"]
        XCTAssertTrue(toggle.waitForExistence(timeout: 5))
        let original = toggle.value as? String
        toggle.coordinate(withNormalizedOffset: CGVector(dx: 0.93, dy: 0.5)).tap()
        XCTAssertNotEqual(toggle.value as? String, original, "スキルを切り替えられる")
        app.navigationBars["スキル"].buttons.firstMatch.tap()
        app.buttons["saveAIPersonaButton"].tap()
        XCTAssertTrue(app.buttons["editProfileButton"].waitForExistence(timeout: 5))
        app.buttons["editProfileButton"].tap()
        for _ in 0..<5 where !skills.isHittable { app.swipeUp() }
        skills.tap()
        XCTAssertTrue(app.navigationBars["スキル"].waitForExistence(timeout: 5))
        XCTAssertNotEqual(toggle.value as? String, original)
        add(XCTAttachment(screenshot: app.screenshot()).named("AIの定義済みスキル"))
    }

    func testPersonalMemoryCanBeConfirmedEditedAndDisabled() {
        app.terminate()
        app.launchArguments.append("--ui-testing-reflection-save")
        app.launch()
        let humanPost = timelineRow(containing: "今日を振り返るための記録")
        XCTAssertTrue(humanPost.waitForExistence(timeout: 5))
        humanPost.tap()
        let remember = app.buttons["rememberHumanThoughtButton"]
        XCTAssertTrue(remember.waitForExistence(timeout: 5))
        remember.tap()
        XCTAssertTrue(app.buttons["元の投稿を確認"].waitForExistence(timeout: 5))
        app.buttons["キャンセル"].tap()
        app.tabBars.buttons["設定"].tap()
        app.buttons["personalMemoriesButton"].tap()
        XCTAssertTrue(app.staticTexts["保存した記憶はありません"].waitForExistence(timeout: 5))
        app.buttons["addPersonalMemoryButton"].tap()
        let title = app.textFields["personalMemoryTitle"]
        XCTAssertTrue(title.waitForExistence(timeout: 5))
        title.tap()
        title.typeText("休日の過ごし方")
        let body = app.textViews["personalMemoryBody"]
        body.tap()
        body.typeText("散歩が好き")
        app.buttons["savePersonalMemoryButton"].tap()
        XCTAssertTrue(app.navigationBars["あなたについての記憶"].waitForExistence(timeout: 5))
        let item = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@", "personalMemory_")).firstMatch
        XCTAssertTrue(item.waitForExistence(timeout: 5))
        XCTAssertTrue(item.label.contains("確認済み"))
        item.tap()
        let enabled = app.switches["personalMemoryEnabled"]
        for _ in 0..<4 where !enabled.isHittable { app.swipeUp() }
        XCTAssertTrue(enabled.isHittable)
        enabled.coordinate(withNormalizedOffset: CGVector(dx: 0.93, dy: 0.5)).tap()
        app.buttons["savePersonalMemoryButton"].tap()
        XCTAssertTrue(item.waitForExistence(timeout: 5))
        XCTAssertTrue(item.label.contains("参照を停止中"))
        item.tap()
        XCTAssertEqual(title.value as? String, "休日の過ごし方")
        XCTAssertEqual(body.value as? String, "散歩が好き")
    }

    func testJournalCreationWarnsAboutExistingDay() {
        app.terminate()
        app.launchArguments.append("--ui-testing-reflection-save")
        app.launch()
        openLegacyInsights()
        app.buttons["insightsJournalButton"].tap()
        let journalDay = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "日記1件")).firstMatch
        XCTAssertTrue(journalDay.waitForExistence(timeout: 5))
        journalDay.tap()
        let create = app.buttons["createJournalFromCalendarButton"]
        XCTAssertTrue(create.waitForExistence(timeout: 5))
        create.tap()
        let generate = app.buttons["generateKnowledgeDraftButton"]
        XCTAssertTrue(generate.waitForExistence(timeout: 5))
        XCTAssertTrue(app.descendants(matching: .any).matching(identifier: "knowledgeDraftDestination").firstMatch.exists)
        generate.tap()
        let alert = app.alerts["この日の日記はすでにあります"]
        XCTAssertTrue(alert.waitForExistence(timeout: 5))
        XCTAssertTrue(alert.buttons["別の日記として作る"].exists)
        alert.buttons["キャンセル"].tap()
        XCTAssertFalse(app.textViews["reflectionBodyEditor"].exists)
    }

    func testJournalSaveFailureKeepsEditedContentInCalendar() {
        app.terminate()
        app.launchArguments.append("--ui-testing-reflection-save")
        app.launch()
        openLegacyInsights()
        app.buttons["insightsJournalButton"].tap()
        let journalDay = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "日記1件")).firstMatch
        XCTAssertTrue(journalDay.waitForExistence(timeout: 5))
        journalDay.tap()
        let edit = app.buttons["編集・保存する"]
        XCTAssertTrue(edit.waitForExistence(timeout: 5))
        edit.tap()
        let body = app.textViews["reflectionBodyEditor"]
        XCTAssertTrue(body.waitForExistence(timeout: 5))
        body.tap()
        body.typeText("追記した記録")
        app.buttons["saveReflectionButton"].tap()
        let pending = app.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", "端末に保存済み・GitHubへの送信待ちです。")).firstMatch
        XCTAssertTrue(pending.waitForExistence(timeout: 5))
        let alert = app.alerts["処理を完了できませんでした"]
        XCTAssertTrue(alert.waitForExistence(timeout: 5))
        XCTAssertTrue(alert.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", "次の対応")).firstMatch.exists)
        XCTAssertTrue(alert.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", "ログID:")).firstMatch.exists)
        alert.buttons["確認しました"].tap()
        app.buttons["閉じる"].tap()
        XCTAssertTrue(app.staticTexts["送信待ち"].waitForExistence(timeout: 5))
        app.buttons["編集・保存する"].tap()
        XCTAssertTrue(body.waitForExistence(timeout: 5))
        XCTAssertTrue((body.value as? String)?.contains("追記した記録") == true)
    }

    func testPostCancelDeleteThenConfirmDelete() {
        let composer = openComposer()
        let post = app.buttons["postButton"]
        let body = "UIテスト Thought 🚀"

        XCTAssertTrue(composer.waitForExistence(timeout: 5))
        XCTAssertFalse(post.isEnabled, "空文字では投稿できない")
        composer.tap()
        composer.typeText(body)
        XCTAssertTrue(post.waitForExistence(timeout: 2))
        XCTAssertTrue(post.isEnabled)
        post.tap()

        XCTAssertFalse(composer.exists, "投稿後に投稿画面を閉じる")
        let postedThought = thoughtBody(matching: body)
        XCTAssertTrue(postedThought.waitForExistence(timeout: 2), "投稿がTimeline先頭に表示される")

        openThoughtMenuAndChooseDelete()
        let dialog = app.sheets["この投稿を削除しますか？"]
        XCTAssertTrue(dialog.waitForExistence(timeout: 3))
        let cancel = app.buttons["cancelDeleteButton"]
        if cancel.exists { cancel.tap() }
        else {
            // iOS can present a popover without a separate cancel button.
            app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.75)).tap()
        }
        XCTAssertTrue(dialog.waitForNonExistence(timeout: 3))
        XCTAssertTrue(postedThought.exists, "キャンセル時はThoughtが残る")

        openThoughtMenuAndChooseDelete()
        let confirm = app.buttons.matching(identifier: "confirmDeleteButton").firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 2))
        confirm.tap()
        XCTAssertTrue(postedThought.waitForNonExistence(timeout: 5), "削除確定後はTimelineから消える")
    }

    func testTimelineBodyDoesNotEnterTextSelectionOnTap() {
        let composer = openComposer()
        let body = "通常表示の本文"
        composer.tap()
        composer.typeText(body)
        app.buttons["postButton"].tap()
        let text = thoughtBody(matching: body)
        XCTAssertTrue(text.waitForExistence(timeout: 5))
        text.tap()
        XCTAssertTrue(app.navigationBars["SecondBrain"].exists)
        XCTAssertFalse(app.keyboards.firstMatch.exists)
        XCTAssertFalse(app.menuItems["コピー"].exists)
    }

    func testBookmarkCanBeSavedAndRemovedFromSavedPosts() {
        let composer = openComposer()
        composer.tap(); composer.typeText("あとで読む保存確認")
        app.buttons["postButton"].tap()
        let bookmark = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@", "bookmarkThought_")).firstMatch
        XCTAssertTrue(bookmark.waitForExistence(timeout: 5)); bookmark.tap()
        XCTAssertEqual(bookmark.label, "ブックマークを解除")
        openSearchPage()
        app.buttons["homeAuthorFilterButton"].tap()
        app.buttons["ブックマーク"].tap()
        XCTAssertTrue(app.navigationBars["ブックマーク"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["あとで読む保存確認"].exists)
        app.buttons["ブックマークを解除"].tap()
        XCTAssertTrue(app.staticTexts["ブックマークはありません。投稿下のしおりアイコンから追加できます。"].waitForExistence(timeout: 3))
    }

    func testReplyIconOpensHumanComposerAndAIRepliesToFollowUp() {
        let composer = openComposer()
        composer.tap(); composer.typeText("@mio 深掘りの導線確認")
        app.buttons["postButton"].tap()
        XCTAssertTrue(thoughtBody(matching: "一緒に考えてみましょう。").waitForExistence(timeout: 8))
        let actions = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@ AND label == %@", "replyToThought_", "詳しく聞く"))
        XCTAssertTrue(actions.firstMatch.waitForExistence(timeout: 5)); actions.firstMatch.tap()
        let replyComposer = app.textViews["humanReplyComposer"]
        XCTAssertTrue(replyComposer.waitForExistence(timeout: 5))
        replyComposer.tap(); replyComposer.typeText("具体例をもう少し教えて")
        app.buttons["postHumanReplyButton"].tap()
        XCTAssertTrue(thoughtBody(matching: "@mio 具体例をもう少し教えて").waitForExistence(timeout: 8))
        XCTAssertTrue(app.navigationBars["投稿の詳細"].exists, "深掘り後は会話に留まる")
        let responseToQuestion = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@ AND label CONTAINS %@", "historyThought_", "一緒に考えてみましょう。")).firstMatch
        XCTAssertTrue(responseToQuestion.waitForExistence(timeout: 8), "深掘りした質問の詳細に、対象AIからの返信を表示する")
    }

    func testPrivateLetterInboxMarksReadAndKeepsLettersOutOfTimeline() {
        app.terminate(); app.launchArguments.append("--ui-testing-letters"); app.launch()
        XCTAssertFalse(thoughtBody(matching: "気になっていた作品について").exists)
        app.tabBars.buttons["AIレター"].tap()
        let letterRow = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@", "aiLetterRow_")).firstMatch
        XCTAssertTrue(letterRow.waitForExistence(timeout: 5))
        XCTAssertEqual(letterRow.value as? String, "未読")
        XCTAssertFalse(app.switches["AIレターを受け取る"].exists)
        XCTAssertFalse(app.buttons["最近の関心サマリー"].exists)
        XCTAssertFalse(app.staticTexts["レター担当"].exists)
        letterRow.tap()
        XCTAssertTrue(app.staticTexts["レター担当から、あなたへ"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["このレターが届いた理由"].exists)
        app.navigationBars["AIレター"].buttons.firstMatch.tap()
        XCTAssertEqual(letterRow.value as? String, "既読")
        app.tabBars.buttons["設定"].tap()
        app.buttons["aiLetterSettingsButton"].tap()
        XCTAssertTrue(app.switches["AIレターを受け取る"].waitForExistence(timeout: 5))
        app.navigationBars["AIレター設定"].buttons.firstMatch.tap()
        app.buttons["最近の関心サマリー"].tap()
        XCTAssertTrue(app.navigationBars["最近の関心"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", "最近の関心: 作品の続報")).firstMatch.exists)
    }

    func testReplyOriginPreviewOpensExpandedConversation() {
        let composer = openComposer()
        let original = "@mio 元の投稿から会話をたどりたい"
        composer.tap(); composer.typeText(original)
        app.buttons["postButton"].tap()
        XCTAssertTrue(thoughtBody(matching: "一緒に考えてみましょう。").waitForExistence(timeout: 8))
        let origin = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@", "replyOrigin_")).firstMatch
        XCTAssertTrue(origin.waitForExistence(timeout: 5))
        XCTAssertTrue(origin.label.contains(original))
        origin.tap()
        XCTAssertTrue(app.navigationBars["投稿の詳細"].waitForExistence(timeout: 5))
        let parent = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@ AND label CONTAINS %@", "historyThought_", original)).firstMatch
        XCTAssertTrue(parent.waitForExistence(timeout: 5), "返信元が最初から展開される")
        XCTAssertTrue(thoughtBody(matching: "一緒に考えてみましょう。").exists)
        parent.tap()
        XCTAssertTrue(thoughtBody(matching: original).waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["この投稿への返信・続き"].exists)
    }

    func testReplyNotificationColdLaunchOpensConversationAndCanContinue() {
        app.terminate(); app.launchArguments.append("--ui-testing-reply-notification"); app.launch()
        XCTAssertTrue(app.navigationBars["投稿の詳細"].waitForExistence(timeout: 8))
        XCTAssertTrue(thoughtBody(matching: "通知を開いたら、この返信から会話を続けられます。").exists)
        let original = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@ AND label CONTAINS %@", "historyThought_", "通知からこの会話に戻りたい")).firstMatch
        XCTAssertTrue(original.exists, "通知から元投稿も展開する")
        app.buttons["writeReplyButton"].tap()
        let composer = app.textViews["humanReplyComposer"]
        XCTAssertTrue(composer.waitForExistence(timeout: 3))
        XCTAssertTrue((composer.value as? String ?? "").contains("@reply_notice"))
    }

    func testLetterNotificationOpensSpecificLetterOnColdLaunch() {
        app.terminate(); app.launchArguments.append("--ui-testing-letter-notification"); app.launch()
        let id = "00000000-0000-0000-0000-000000000882"
        XCTAssertTrue(app.descendants(matching: .any)["aiLetterBody_" + id].waitForExistence(timeout: 8), "最新ではなく通知で指定されたレターを直接開く")
        XCTAssertTrue(app.staticTexts["レター担当から、あなたへ"].exists)
        app.navigationBars["AIレター"].buttons.firstMatch.tap()
        let row = app.buttons["aiLetterRow_" + id]
        XCTAssertTrue(row.waitForExistence(timeout: 5))
        XCTAssertFalse(row.label.contains("新着"), "開いたレターを既読にする")
        row.tap()
        XCTAssertTrue(app.descendants(matching: .any)["aiLetterBody_" + id].waitForExistence(timeout: 5))
    }

    func testThoughtBodyCopyActionIsAvailableFromTimelineMenu() {
        let composer = openComposer()
        let body = "コピーするThought"
        composer.tap()
        composer.typeText(body)
        app.buttons["postButton"].tap()

        XCTAssertTrue(thoughtBody(matching: body).waitForExistence(timeout: 2))
        let menu = app.buttons.matching(identifier: "thoughtMenu").firstMatch
        XCTAssertTrue(menu.waitForExistence(timeout: 2))
        menu.tap()

        let copy = app.buttons["本文をコピー"]
        XCTAssertTrue(copy.waitForExistence(timeout: 2))
        copy.tap()
        XCTAssertFalse(copy.exists, "コピー後に操作メニューを閉じる")
    }

    func testMentionSuggestionsAppearBelowComposerAndInsertSelection() {
        let composer = openComposer()
        composer.typeText("@")

        let suggestion = app.buttons["mentionSuggestion_mio"]
        XCTAssertTrue(suggestion.waitForExistence(timeout: 2))
        XCTAssertGreaterThanOrEqual(
            suggestion.frame.minY,
            composer.frame.maxY,
            "メンション候補は入力欄の下に表示する"
        )

        suggestion.tap()
        XCTAssertTrue((composer.value as? String)?.contains("@mio ") == true)
        XCTAssertFalse(suggestion.exists)
    }

    func testMentionMenuSelectionInsertsHandleIntoEmptyComposer() {
        let composer = openComposer()
        app.buttons["mentionPersonaMenu"].tap()

        let mioMenuItem = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "@mio")).firstMatch
        XCTAssertTrue(mioMenuItem.waitForExistence(timeout: 2))
        mioMenuItem.tap()

        XCTAssertTrue((composer.value as? String)?.contains("@mio ") == true, "AI Personaの選択をThought本文に反映する")
    }

    func testActorIconOpensReadOnlyProfileAndPostDetail() {
        let composer = openComposer()
        let body = "プロフィールから開くThought"
        XCTAssertTrue(composer.waitForExistence(timeout: 5))
        composer.tap()
        composer.typeText(body)
        app.buttons["postButton"].tap()

        let actorIcon = app.buttons.matching(
            NSPredicate(format: "identifier BEGINSWITH %@", "actorIcon_")
        ).firstMatch
        XCTAssertTrue(actorIcon.waitForExistence(timeout: 2))
        actorIcon.tap()

        XCTAssertTrue(app.navigationBars["プロフィール"].waitForExistence(timeout: 2))
        XCTAssertTrue(app.staticTexts["表示名"].exists)
        XCTAssertTrue(app.staticTexts["@myself"].exists)
        XCTAssertFalse(app.staticTexts["Posts / 過去の発言"].exists)
        app.navigationBars["プロフィール"].buttons.element(boundBy: 0).tap()
        timelineRow(containing: body).tap()
        XCTAssertTrue(app.navigationBars["投稿の詳細"].waitForExistence(timeout: 2))
        XCTAssertTrue(app.buttons["detailActorProfileLink"].exists)
    }

    func testCreateContinuationAndShowItInHistoryAndTimeline() {
        let composer = openComposer()
        let parent = "History A"
        let child = "History B"
        XCTAssertTrue(composer.waitForExistence(timeout: 5))
        composer.tap()
        composer.typeText(parent)
        app.buttons["postButton"].tap()

        let parentText = thoughtBody(matching: parent)
        XCTAssertTrue(parentText.waitForExistence(timeout: 2))
        timelineRow(containing: parent).tap()
        let writeContinuation = app.buttons["writeContinuationButton"]
        XCTAssertTrue(writeContinuation.waitForExistence(timeout: 2))
        writeContinuation.tap()

        let continuationComposer = app.textViews["continuationComposer"]
        XCTAssertTrue(continuationComposer.waitForExistence(timeout: 2))
        continuationComposer.tap()
        continuationComposer.typeText(child)
        app.buttons["postContinuationButton"].tap()

        XCTAssertTrue(thoughtBody(matching: parent).waitForExistence(timeout: 2))
        XCTAssertTrue(thoughtBody(matching: child).waitForExistence(timeout: 2))
        XCTAssertTrue(app.navigationBars["SecondBrain"].waitForExistence(timeout: 2))
        XCTAssertTrue(thoughtBody(matching: child).waitForExistence(timeout: 2), "Continuationが通常Timelineにも表示される")
    }

    func testWriteReplyOpensFocusedComposerAndPostsReply() {
        let composer = openComposer()
        let parent = "返信先Thought"
        let reply = "返信したThought"
        XCTAssertTrue(composer.waitForExistence(timeout: 5))
        composer.tap()
        composer.typeText(parent)
        app.buttons["postButton"].tap()

        timelineRow(containing: parent).tap()
        let writeReply = app.buttons["writeReplyButton"]
        XCTAssertTrue(writeReply.waitForExistence(timeout: 2))
        writeReply.tap()

        let replyComposer = app.textViews["humanReplyComposer"]
        XCTAssertTrue(replyComposer.waitForExistence(timeout: 2))
        XCTAssertLessThanOrEqual(replyComposer.frame.height, 140, "下部返信欄が投稿全体を覆わない")
        XCTAssertTrue(app.keyboards.element.waitForExistence(timeout: 2), "返信入力欄へfocusする")
        replyComposer.typeText(reply)
        let postReply = app.buttons["postHumanReplyButton"]
        XCTAssertTrue(postReply.isEnabled)
        postReply.tap()

        XCTAssertTrue(app.navigationBars["SecondBrain"].waitForExistence(timeout: 2), "返信後はTimelineへ戻る")
        XCTAssertTrue(thoughtBody(matching: reply).waitForExistence(timeout: 2))
        XCTAssertFalse(replyComposer.exists)
        XCTAssertTrue(
            app.descendants(matching: .any)
                .matching(NSPredicate(format: "identifier BEGINSWITH %@", "replyContext_"))
                .firstMatch
                .waitForExistence(timeout: 2),
            "Timelineの返信に返信先を表示する"
        )
    }

    func testMentionedAIAutoRepliesAndReplyTargetsSelectedPost() {
        let composer = openComposer()
        let root = "@mio このUIどう思う？"
        composer.tap()
        composer.typeText(root)
        app.buttons["postButton"].tap()

        XCTAssertTrue(thoughtBody(matching: root).waitForExistence(timeout: 3), "本人の投稿はAI通信を待たず表示する")
        XCTAssertTrue(thoughtBody(matching: "一緒に考えてみましょう。").waitForExistence(timeout: 5), "旧設定がオフの@mioも自動返信する")

        let rootRow = app.buttons.matching(
            NSPredicate(format: "identifier BEGINSWITH %@ AND label == %@", "timelineThought_", "投稿、\(root)")
        ).firstMatch
        XCTAssertTrue(rootRow.waitForExistence(timeout: 2))
        rootRow.tap()
        XCTAssertTrue(app.staticTexts["この投稿への返信・続き"].waitForExistence(timeout: 2))
        let aiReply = app.buttons.matching(
            NSPredicate(format: "identifier BEGINSWITH %@ AND label CONTAINS %@", "historyThought_", "一緒に考えてみましょう。")
        ).firstMatch
        XCTAssertTrue(aiReply.exists)

        app.buttons["writeReplyButton"].tap()
        let replyComposer = app.textViews["humanReplyComposer"]
        XCTAssertTrue(replyComposer.waitForExistence(timeout: 2))
        replyComposer.typeText("元の投稿への返信")
        app.buttons["postHumanReplyButton"].tap()

        XCTAssertTrue(app.navigationBars["SecondBrain"].waitForExistence(timeout: 3))
        XCTAssertTrue(timelineRow(containing: "元の投稿への返信").waitForExistence(timeout: 3))
        rootRow.tap()

        let siblingReply = app.buttons.matching(
            NSPredicate(format: "identifier BEGINSWITH %@ AND label CONTAINS %@", "historyThought_", "元の投稿への返信")
        ).firstMatch
        XCTAssertTrue(siblingReply.waitForExistence(timeout: 3), "元の投稿への返信はAI返信と同じ階層に並ぶ")
        aiReply.tap()
        XCTAssertTrue(app.buttons["ここまでの会話（1件）"].waitForExistence(timeout: 3))
        XCTAssertFalse(siblingReply.exists, "別の枝の返信をAI返信の子として表示しない")

        app.buttons["writeReplyButton"].tap()
        XCTAssertTrue(replyComposer.waitForExistence(timeout: 2))
        replyComposer.typeText("もう少し詳しく")
        app.buttons["postHumanReplyButton"].tap()

        XCTAssertTrue(app.navigationBars["SecondBrain"].waitForExistence(timeout: 3))
        openSearchPage()
        app.buttons["homeReplyVisibilityButton"].tap()
        let humanReply = app.buttons.matching(
            NSPredicate(format: "identifier BEGINSWITH %@ AND label ENDSWITH %@", "timelineThought_", "本文、@mio もう少し詳しく")
        ).firstMatch
        XCTAssertTrue(humanReply.waitForExistence(timeout: 3))
        XCTAssertTrue(humanReply.label.contains("一緒に考えてみましょう。"), "開いているAI投稿を返信先にする")
    }

    func testLongAIReplyOpensFullBodyWithoutExpandingTimelineRow() {
        app.terminate()
        app.launchArguments.append("--ui-testing-long-ai-reply")
        app.launch()

        let composer = openComposer()
        composer.tap()
        composer.typeText("@mio 詳しく教えて")
        app.buttons["postButton"].tap()

        let preview = String(repeating: "あ", count: 200) + "…"
        let row = timelineRow(containing: preview)
        XCTAssertTrue(row.waitForExistence(timeout: 5))
        XCTAssertFalse(row.label.contains("末尾"))
        let readMore = app.buttons["続きを読む"]
        XCTAssertTrue(readMore.exists)
        let originalFrame = row.frame
        readMore.tap()

        let sheet = app.navigationBars["投稿全文"]
        XCTAssertTrue(sheet.waitForExistence(timeout: 5))
        let fullBody = String(repeating: "あ", count: 3_998) + "末尾"
        let body = app.descendants(matching: .any)["fullThoughtBody"]
        XCTAssertTrue(body.exists)
        XCTAssertEqual(body.label, fullBody)
        sheet.buttons["閉じる"].tap()

        XCTAssertTrue(row.waitForExistence(timeout: 5))
        XCTAssertEqual(row.frame, originalFrame)
        XCTAssertTrue(readMore.exists)
    }

    func testHomeHidesRepliesAfterTheFirstByDefaultAndCanShowThem() {
        app.terminate()
        app.launchArguments.append("--ui-testing-reply-collapse")
        app.launch()

        let firstReplyRow = timelineRow(containing: "最初の返信")
        let laterReplyRow = timelineRow(containing: "2件目の返信")
        XCTAssertTrue(firstReplyRow.waitForExistence(timeout: 5))
        XCTAssertTrue(laterReplyRow.waitForNonExistence(timeout: 2), "2件目以降の返信はデフォルトで隠す")

        openSearchPage()
        let replyVisibilityButton = app.buttons["homeReplyVisibilityButton"]
        XCTAssertTrue(replyVisibilityButton.exists)
        replyVisibilityButton.tap()
        XCTAssertTrue(firstReplyRow.exists, "最初の返信は表示する")
        XCTAssertTrue(laterReplyRow.waitForExistence(timeout: 2), "押すとすべての返信を表示する")

        replyVisibilityButton.tap()
        XCTAssertTrue(laterReplyRow.waitForNonExistence(timeout: 2), "再度押すと2件目以降の返信を隠す")
    }

    func testTimelineOpensLocalAnalyticsAndShowsSummary() {
        let composer = openComposer()
        XCTAssertTrue(composer.waitForExistence(timeout: 5))
        composer.tap()
        composer.typeText("分析対象の投稿")
        app.buttons["postButton"].tap()

        openLegacyInsights()
        let analyticsButton = app.buttons["insightsAnalyticsButton"]
        XCTAssertTrue(analyticsButton.waitForExistence(timeout: 2))
        analyticsButton.tap()

        XCTAssertTrue(app.navigationBars["ローカル分析"].waitForExistence(timeout: 2))
        let elements = app.descendants(matching: .any)
        XCTAssertEqual(elements["analyticsTodayCount"].label, "今日、1件")
        XCTAssertEqual(elements["analyticsSevenDayCount"].label, "過去7日、1件")
        XCTAssertEqual(elements["analyticsThirtyDayCount"].label, "過去30日、1件")
        XCTAssertEqual(elements["analyticsActiveDayCount"].label, "過去30日の活動日、1日")
        XCTAssertEqual(elements["analyticsAveragePerActiveDay"].label, "1活動日あたり平均、1.0件")
        XCTAssertTrue(elements["analyticsDailyCellToday"].exists)
        XCTAssertTrue(elements["analyticsDailyCellToday"].label.hasSuffix("、1件"))
    }

    #if compiler(>=6.4)
    func testVoiceOverReadsTheHomeFilterSummary() throws {
        guard #available(iOS 27.0, *) else { throw XCTSkip("VoiceOverの音声出力APIはiOS 27以降です。") }
        let voiceOver = XCUIDevice.shared.voiceOverService
        openSearchPage()
        app.buttons["homeReplyVisibilityButton"].tap()
        let wasEnabled = voiceOver.isEnabled
        if !wasEnabled { try voiceOver.enable() }
        defer { if !wasEnabled { try? voiceOver.disable() } }

        for _ in 0..<30 {
            let utterance = try voiceOver.moveForward().utterance
            if utterance.contains("投稿者"), utterance.contains("返信") {
                return
            }
        }
        XCTFail("ホームの投稿者・返信の表示条件をVoiceOverで続けて読めませんでした。")
    }
    #endif

    func testHomeFilterSummaryRemainsReadableAtLargestDynamicType() throws {
        func summary() -> XCUIElement {
            app.descendants(matching: .any).matching(identifier: "homeTimelineFilterStatus").firstMatch
        }
        openSearchPage()
        app.buttons["homeReplyVisibilityButton"].tap()
        XCTAssertTrue(summary().waitForExistence(timeout: 5))
        let normalHeight = summary().frame.height

        app.terminate()
        app.launchArguments.append("--ui-testing-accessibility-text")
        app.launch()

        openSearchPage()
        app.buttons["homeReplyVisibilityButton"].tap()
        let expanded = summary()
        XCTAssertTrue(expanded.waitForExistence(timeout: 5))
        XCTAssertTrue(expanded.label.contains("投稿者"))
        XCTAssertTrue(expanded.label.contains("返信"))
        XCTAssertGreaterThan(expanded.frame.height, normalHeight)
        if #available(iOS 17.0, *) {
            try app.performAccessibilityAudit(for: [.dynamicType, .textClipped]) { issue in
                issue.element?.identifier != "homeTimelineFilterStatus"
            }
        }
    }

    func testFourImagesOpenSelectedImageFullscreenAndClose() {
        app.terminate()
        app.launchArguments.append("--ui-testing-gallery")
        app.launch()
        let prefix = "thoughtImage_A1111111-1111-1111-1111-111111111111_"
        for index in 0..<4 { XCTAssertTrue(app.buttons[prefix + String(index)].waitForExistence(timeout: 10)) }
        let grid = XCTAttachment(screenshot: app.screenshot()); grid.name = "4枚の画像グリッド"; grid.lifetime = .keepAlways; add(grid)
        app.buttons[prefix + "3"].tap()
        XCTAssertTrue(app.staticTexts["4 / 4"].waitForExistence(timeout: 5))
        let viewer = XCTAttachment(screenshot: app.screenshot()); viewer.name = "選択した画像の全画面表示"; viewer.lifetime = .keepAlways; add(viewer)
        let close = app.buttons["closeThoughtGalleryButton"]
        XCTAssertTrue(close.isHittable)
        XCTAssertGreaterThanOrEqual(close.frame.width, 44)
        XCTAssertGreaterThanOrEqual(close.frame.height, 44)
        // アイコンの中心から外れた、44pt操作領域の端でも閉じられる。
        close.coordinate(withNormalizedOffset: CGVector(dx: 0.1, dy: 0.5)).tap()
        XCTAssertTrue(app.buttons[prefix + "0"].waitForExistence(timeout: 5))
        XCTAssertFalse(close.exists)

        app.buttons[prefix + "0"].tap()
        XCTAssertTrue(app.staticTexts["1 / 4"].waitForExistence(timeout: 5))
        app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).doubleTap()
        XCTAssertTrue(close.isHittable, "画像の拡大後も閉じるボタンを操作できる")
        close.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)).tap()
        XCTAssertTrue(app.buttons[prefix + "0"].waitForExistence(timeout: 5))
        XCTAssertFalse(close.exists)
    }

    func testPhotoTimelineScrollsAcrossPagesAndKeepsTextCopy() {
        app.terminate()
        app.launchArguments.append("--ui-testing-scroll")
        app.launch()
        XCTAssertTrue(app.buttons["openComposerButton"].waitForExistence(timeout: 5))
        let scroll = app.scrollViews.firstMatch
        let options = XCTMeasureOptions()
        options.iterationCount = 1
        options.invocationOptions = [.manuallyStart, .manuallyStop]
        measure(metrics: [
            XCTOSSignpostMetric.scrollingAndDecelerationMetric,
            XCTCPUMetric(application: app),
            XCTMemoryMetric(application: app)
        ], options: options) {
            app.terminate()
            app.launch()
            XCTAssertTrue(app.buttons["openComposerButton"].waitForExistence(timeout: 5))
            startMeasuring()
            for _ in 0..<12 { app.scrollViews.firstMatch.swipeUp(velocity: .fast) }
            stopMeasuring()
        }
        XCTAssertTrue(app.buttons["openComposerButton"].exists)
        let older = app.buttons.matching(NSPredicate(
            format: "identifier BEGINSWITH %@ AND label MATCHES %@",
            "timelineThought_", ".*スクロール確認 ([0-5]?[0-9]|6[0-9]) .*"
        )).firstMatch
        for _ in 0..<18 where !older.exists {
            app.scrollViews.firstMatch.swipeUp(velocity: .fast)
        }
        XCTAssertTrue(older.waitForExistence(timeout: 5), "初回30件より古い投稿へ進める")
        add(XCTAttachment(screenshot: app.screenshot()).named("写真付き一覧のスクロール後"))
        scroll.swipeDown(velocity: .fast)
        XCTAssertTrue(app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH %@", "timelineThought_")).firstMatch.exists)
    }

    func testSearchOpensResultAndNavigatesToThoughtDetail() {
        for body in ["検索対象のThought", "別のメモ"] {
            let composer = openComposer()
            composer.tap()
            composer.typeText(body)
            app.buttons["postButton"].tap()
        }

        XCTAssertTrue(app.navigationBars["SecondBrain"].waitForExistence(timeout: 2))

        let filterStatus = app.descendants(matching: .any).matching(identifier: "homeTimelineFilterStatus").firstMatch
        XCTAssertFalse(filterStatus.exists)

        openSearchPage()
        let searchField = app.searchFields.firstMatch
        XCTAssertTrue(searchField.waitForExistence(timeout: 2))
        searchField.tap()
        searchField.typeText("検索対象")
        XCTAssertTrue(filterStatus.label.contains("投稿者"))

        let results = app.buttons.matching(
            NSPredicate(format: "identifier BEGINSWITH %@", "timelineThought_")
        )
        XCTAssertTrue(results.firstMatch.waitForExistence(timeout: 5))
        XCTAssertEqual(results.count, 1)
        XCTAssertTrue(thoughtBody(matching: "検索対象のThought").exists)
        XCTAssertFalse(thoughtBody(matching: "別のメモ").exists)
        results.element(boundBy: 0).tap()

        XCTAssertTrue(app.navigationBars["投稿の詳細"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.buttons["writeContinuationButton"].waitForExistence(timeout: 2))
    }

    func testThreeTabsAndMentionsHistoryNavigation() {
        let tabBar = app.tabBars.firstMatch
        XCTAssertTrue(tabBar.waitForExistence(timeout: 5))
        for title in ["ホーム", "設定", "プロフィール"] {
            XCTAssertTrue(tabBar.buttons[title].exists, "\(title)タブを表示する")
        }
        XCTAssertFalse(tabBar.buttons["メンション"].exists)

        tabBar.buttons["設定"].tap()
        XCTAssertTrue(app.navigationBars["設定"].waitForExistence(timeout: 2))
        app.buttons["aiConfigurationButton"].tap()
        XCTAssertTrue(app.buttons["aiPersonasButton"].exists)
        XCTAssertTrue(app.buttons["aiUsageAnalyticsButton"].exists)
        XCTAssertTrue(app.buttons["externalBrainSettingsButton"].exists)
        app.buttons["aiProviderSettingsButton"].tap()
        XCTAssertTrue(app.navigationBars["AIサービスの接続"].waitForExistence(timeout: 2))
        XCTAssertTrue(app.buttons["geminiProviderSettingsButton"].exists)
        XCTAssertTrue(app.buttons["openAIProviderSettingsButton"].exists)
        XCTAssertTrue(app.buttons["claudeProviderSettingsButton"].exists)
        app.navigationBars["AIサービスの接続"].buttons.firstMatch.tap()
        tabBar.buttons["ホーム"].tap()

        let composer = openComposer()
        composer.tap()
        composer.typeText("@myself メンション確認")
        app.buttons["postButton"].tap()

        timelineRow(containing: "@myself メンション確認").tap()
        XCTAssertTrue(app.navigationBars["投稿の詳細"].waitForExistence(timeout: 2))
        app.buttons["writeReplyButton"].tap()
        let replyComposer = app.textViews["humanReplyComposer"]
        XCTAssertTrue(replyComposer.waitForExistence(timeout: 2))
        replyComposer.typeText("リプライ確認")
        app.buttons["postHumanReplyButton"].tap()

        tabBar.buttons["プロフィール"].tap()
        app.buttons["mentionsHistoryButton"].tap()
        XCTAssertTrue(app.navigationBars["メンション・返信履歴"].waitForExistence(timeout: 2))
        XCTAssertTrue(app.segmentedControls["mentionsKindPicker"].waitForExistence(timeout: 2))
        XCTAssertTrue(app.segmentedControls["mentionsKindPicker"].buttons["メンション"].isSelected)
        XCTAssertTrue(thoughtBody(matching: "@myself メンション確認").waitForExistence(timeout: 2))
        XCTAssertFalse(thoughtBody(matching: "リプライ確認").exists)
        app.segmentedControls["mentionsKindPicker"].buttons["返信"].tap()
        XCTAssertTrue(thoughtBody(matching: "リプライ確認").waitForExistence(timeout: 2))
        app.navigationBars["メンション・返信履歴"].buttons.firstMatch.tap()

        tabBar.buttons["ホーム"].tap()
        openLegacyInsights()
        XCTAssertTrue(app.navigationBars["振り返り"].waitForExistence(timeout: 2))
        XCTAssertTrue(app.buttons["insightsSummaryLibraryButton"].exists)
        XCTAssertTrue(app.buttons["insightsJournalButton"].exists)
        XCTAssertTrue(app.buttons["insightsDailySummaryButton"].exists)
        XCTAssertTrue(app.buttons["insightsAnalyticsButton"].exists)
        app.buttons["insightsSummaryLibraryButton"].tap()
        XCTAssertTrue(app.navigationBars["サマリー"].waitForExistence(timeout: 2))
        XCTAssertTrue(app.staticTexts["まだサマリーはありません"].exists)
        app.navigationBars["サマリー"].buttons.element(boundBy: 0).tap()

        tabBar.buttons["プロフィール"].tap()
        XCTAssertTrue(app.navigationBars["プロフィール"].waitForExistence(timeout: 2))
        XCTAssertTrue(app.staticTexts["表示名"].exists)
        XCTAssertTrue(app.staticTexts["@myself"].exists)
        XCTAssertFalse(app.staticTexts["Posts / 過去の発言"].exists)
        app.tabBars.buttons["設定"].tap()
        XCTAssertTrue(app.navigationBars["設定"].waitForExistence(timeout: 2))
    }

    func testHomeDraftSurvivesTabSwitch() {
        let composer = openComposer()
        XCTAssertTrue(composer.waitForExistence(timeout: 5))
        composer.tap()
        composer.typeText("タブを移動しても残るDraft")
        app.buttons["キャンセル"].tap()

        app.tabBars.buttons["プロフィール"].tap()
        XCTAssertTrue(app.navigationBars["プロフィール"].waitForExistence(timeout: 2))
        app.tabBars.buttons["ホーム"].tap()

        app.buttons["openComposerButton"].tap()
        XCTAssertTrue(composer.waitForExistence(timeout: 2))
        XCTAssertEqual(composer.value as? String, "タブを移動しても残るDraft")
    }

    func testOpenAIKeySettingsThroughAIServiceConnections() {
        let tabBar = app.tabBars.firstMatch
        XCTAssertTrue(tabBar.waitForExistence(timeout: 5))
        XCTAssertFalse(tabBar.buttons["ツール"].exists)
        tabBar.buttons["設定"].tap()
        XCTAssertFalse(app.buttons["aiProviderSettingsButton"].exists)
        app.buttons["aiConfigurationButton"].tap()
        XCTAssertTrue(app.navigationBars["AI設定"].waitForExistence(timeout: 5))
        let connections = app.buttons["aiProviderSettingsButton"]
        XCTAssertTrue(connections.waitForExistence(timeout: 3))
        XCTAssertFalse(app.buttons["openAIAPIKeySettingsButton"].exists)
        XCTAssertFalse(app.buttons["secondBrainAppsButton"].exists)
        connections.tap()
        app.buttons["openAIProviderSettingsButton"].tap()

        XCTAssertTrue(app.navigationBars["OpenAI"].waitForExistence(timeout: 3))
        XCTAssertTrue(app.secureTextFields["openAIAPIKeyField"].exists)
        XCTAssertTrue(app.buttons["saveOpenAIAPIKeyButton"].exists)
    }

    func testFourThemesAcrossThreeTabsAndPersistence() {
        app.terminate()
        app.launchArguments.append("--ui-testing-theme-persistence")
        app.launch()
        let tabBar = app.tabBars.firstMatch
        XCTAssertTrue(tabBar.waitForExistence(timeout: 5))

        for theme in ["default", "dynamicAurora", "pulseNeon", "blueCosmos"] {
            tabBar.buttons["プロフィール"].tap()
            XCTAssertTrue(tabBar.buttons["設定"].waitForExistence(timeout: 2))
            app.tabBars.buttons["設定"].tap()
            app.buttons["appearanceThemeButton"].tap()

            let option = app.buttons["themeOption_\(theme)"]
            XCTAssertTrue(option.waitForExistence(timeout: 2))
            option.tap()
            XCTAssertEqual(option.value as? String, "選択中")
            add(XCTAttachment(screenshot: app.screenshot(), quality: .medium).named("Theme-\(theme)-Appearance"))

            app.navigationBars["外観とテーマ"].buttons.element(boundBy: 0).tap()

            for tab in ["ホーム", "設定", "プロフィール"] {
                tabBar.buttons[tab].tap()
                XCTAssertTrue(tabBar.buttons[tab].isSelected)
                add(XCTAttachment(screenshot: app.screenshot(), quality: .medium).named("Theme-\(theme)-\(tab)"))
            }
        }

        app.terminate()
        app.launch()
        app.tabBars.buttons["プロフィール"].tap()
        app.tabBars.buttons["設定"].tap()
        app.buttons["appearanceThemeButton"].tap()
        XCTAssertEqual(app.buttons["themeOption_blueCosmos"].value as? String, "選択中")
    }

    func testAddsTagShowsItOnTimelineAndOpensTaggedThoughtDetail() {
        let body = "タグUIフロー"
        let tagName = "知識・学び/確認用話題"
        let composer = openComposer()
        XCTAssertTrue(composer.waitForExistence(timeout: 5))
        composer.tap()
        composer.typeText(body)
        app.buttons["postButton"].tap()

        timelineRow(containing: body).tap()
        app.buttons["投稿のその他の操作"].tap()
        let editTags = app.buttons["タグを編集"]
        XCTAssertTrue(editTags.waitForExistence(timeout: 2))
        editTags.tap()
        let tagField = app.textFields["newThoughtTagField"]
        XCTAssertTrue(tagField.waitForExistence(timeout: 2))
        tagField.tap()
        tagField.typeText("確認用話題")
        app.buttons["addThoughtTagButton"].tap()
        XCTAssertTrue(app.buttons["closeThoughtTagEditor"].waitForExistence(timeout: 5))
        let savedTag = app.staticTexts[tagName]
        if !savedTag.exists { app.swipeDown() }
        XCTAssertTrue(savedTag.waitForExistence(timeout: 5))
        app.buttons["closeThoughtTagEditor"].tap()

        app.navigationBars["投稿の詳細"].buttons.element(boundBy: 0).tap()
        let tagButton = app.buttons.matching(NSPredicate(format: "label == %@", "タグ \(tagName)")).firstMatch
        XCTAssertTrue(tagButton.waitForExistence(timeout: 2), "Timelineにタグが表示される")
        tagButton.tap()

        XCTAssertTrue(app.navigationBars[tagName].waitForExistence(timeout: 2))
        let taggedThought = app.buttons.matching(
            NSPredicate(format: "identifier BEGINSWITH %@", "taggedThought_")
        ).firstMatch
        XCTAssertTrue(taggedThought.waitForExistence(timeout: 2))
        taggedThought.tap()
        XCTAssertTrue(app.navigationBars["投稿の詳細"].waitForExistence(timeout: 2))
        XCTAssertTrue(thoughtBody(matching: body).exists)
    }

    private func openThoughtMenuAndChooseDelete() {
        let menu = app.buttons.matching(identifier: "thoughtMenu").firstMatch
        XCTAssertTrue(menu.waitForExistence(timeout: 2))
        menu.tap()
        let delete = app.buttons["削除"]
        XCTAssertTrue(delete.waitForExistence(timeout: 2))
        delete.tap()
    }

    private func openComposer() -> XCUIElement {
        let button = app.buttons["openComposerButton"]
        XCTAssertTrue(button.waitForExistence(timeout: 5))
        let ready = XCTNSPredicateExpectation(predicate: NSPredicate(format: "isHittable == true"), object: button)
        XCTAssertEqual(XCTWaiter.wait(for: [ready], timeout: 5), .completed)
        button.tap()
        let composer = app.textViews["thoughtComposer"]
        XCTAssertTrue(composer.waitForExistence(timeout: 2))
        return composer
    }

    private func thoughtBody(matching body: String) -> XCUIElement {
        app.descendants(matching: .any).matching(
            NSPredicate(format: "identifier BEGINSWITH %@ AND label == %@", "thoughtBody_", body)
        ).firstMatch
    }

    private func timelineRow(containing body: String) -> XCUIElement {
        app.buttons.matching(
            NSPredicate(format: "identifier BEGINSWITH %@ AND label CONTAINS %@", "timelineThought_", body)
        ).firstMatch
    }
}

private extension XCTAttachment {
    func named(_ name: String) -> XCTAttachment {
        self.name = name
        lifetime = .keepAlways
        return self
    }
}

/// 通常のUIテスト実行では常にskip。明示的に許可した実機検証専用。
final class PhysicalReplyNotificationVerificationTests: XCTestCase {
    private var replyID: String { ProcessInfo.processInfo.environment["SB_VERIFY_REPLY_ID"] ?? "" }
    private var targetIDs: [String] { (ProcessInfo.processInfo.environment["SB_VERIFY_POST_IDS"] ?? "").components(separatedBy: ",").filter { !$0.isEmpty } }
    override func setUpWithError() throws {
        continueAfterFailure = false
        guard ProcessInfo.processInfo.environment["SB_PHYSICAL_NOTIFICATION_TEST"] == "1" else { throw XCTSkip("明示的な実機検証のみ") }
        XCTAssertNotNil(UUID(uuidString: replyID))
        XCTAssertEqual(targetIDs.count, 2)
        XCTAssertTrue(targetIDs.allSatisfy { UUID(uuidString: $0) != nil })
    }
    func testA_TapActualNotificationAndContinueConversation() {
        let app = XCUIApplication()
        app.launchArguments = ["--verify-reply-notification"]
        app.launchEnvironment["SB_VERIFY_REPLY"] = replyID
        app.launch()
        XCUIDevice.shared.press(.home)
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let top = springboard.coordinate(withNormalizedOffset: CGVector(dx: 0.25, dy: 0.01))
        let bottom = springboard.coordinate(withNormalizedOffset: CGVector(dx: 0.25, dy: 0.8))
        top.press(forDuration: 0.1, thenDragTo: bottom)
        let notices = springboard.buttons.matching(NSPredicate(format: "identifier == %@ AND label CONTAINS[c] %@", "ListCell", "SecondBrain"))
        XCTAssertTrue(notices.firstMatch.waitForExistence(timeout: 20), "実機OSにSecondBrainの通知が届く")
        let screen = XCTAttachment(screenshot: springboard.screenshot())
        screen.name = "実機のSecondBrain通知"
        screen.lifetime = .keepAlways
        add(screen)
        notices.firstMatch.tap()
        XCTAssertTrue(app.navigationBars["投稿の詳細"].waitForExistence(timeout: 12))
        XCTAssertTrue(app.descendants(matching: .any)["thoughtBody_" + replyID].exists, "実際の通知が指定するAI返信を開く")
        XCTAssertTrue(app.buttons["historyThought_" + targetIDs[1]].exists, "元の本人質問が展開される")
        app.buttons["writeReplyButton"].tap()
        let composer = app.textViews["humanReplyComposer"]
        XCTAssertTrue(composer.waitForExistence(timeout: 5))
        XCTAssertTrue((composer.value as? String ?? "").contains("@odd_popo"))
        let capture = XCTAttachment(screenshot: app.screenshot())
        capture.name = "実機通知からAI返信を開き質問を継続"
        capture.lifetime = .keepAlways
        add(capture)
    }
    func testB_DeleteOnlyTwoAuthorizedVerificationPosts() {
        let app = XCUIApplication()
        app.launchArguments = ["--verify-reply-notification-cleanup"]
        app.launchEnvironment = ["SB_VERIFY_REPLY": replyID]
        app.terminate(); app.launch()
        XCTAssertTrue(app.buttons["openComposerButton"].waitForExistence(timeout: 10))
        app.buttons["homeSearchButton"].tap()
        let search = app.searchFields.firstMatch
        search.tap(); search.typeText("notification test")
        for id in targetIDs {
            let body = app.descendants(matching: .any)["thoughtBody_" + id]
            XCTAssertTrue(body.waitForExistence(timeout: 10), "削除対象のIDを照合する")
            XCTAssertTrue(body.label.localizedCaseInsensitiveContains("notification test"))
            let avatar = app.buttons["actorIcon_" + id]
            XCTAssertTrue(avatar.exists)
            let menus = app.buttons.matching(identifier: "thoughtMenu").allElementsBoundByIndex
            guard let menu = menus.min(by: { abs($0.frame.midY - avatar.frame.midY) < abs($1.frame.midY - avatar.frame.midY) }) else { XCTFail("対象の投稿メニューがない"); return }
            XCTAssertLessThan(abs(menu.frame.midY - avatar.frame.midY), 30)
            menu.tap()
            let delete = app.buttons["削除"]
            XCTAssertTrue(delete.waitForExistence(timeout: 3)); delete.tap()
            let confirm = app.buttons.matching(identifier: "confirmDeleteButton").firstMatch
            XCTAssertTrue(confirm.waitForExistence(timeout: 3)); confirm.tap()
            XCTAssertTrue(body.waitForNonExistence(timeout: 5))
        }
        app.launchArguments = []; app.launchEnvironment = [:]
        app.terminate(); app.launch()
        XCTAssertTrue(app.buttons["openComposerButton"].waitForExistence(timeout: 10))
    }
}
