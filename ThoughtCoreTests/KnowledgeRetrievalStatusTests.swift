import Foundation
import Testing
@testable import ThoughtCore

@Suite("参照資料検索の状態")
struct KnowledgeRetrievalStatusTests {
    @Test(arguments: [ExternalBrainSearchReadiness.folderNotSelected, .refreshing, .indexNotReady])
    func unpreparedSearchDoesNotAccessIndex(readiness: ExternalBrainSearchReadiness) {
        var searched = false
        let result = ExternalBrainRetrievalResult.search(readiness: readiness, allowedDocumentPaths: ["allowed.md"]) {
            searched = true
            return []
        }
        #expect(!searched)
        #expect(result.chunks.isEmpty)
        let expected: ExternalBrainRetrievalStatus
        switch readiness {
        case .folderNotSelected: expected = .folderNotSelected
        case .refreshing: expected = .refreshing
        case .indexNotReady: expected = .indexNotReady
        case .ready: expected = .noMatches
        }
        #expect(result.status == expected)
    }

    @Test func emptyPermissionNeverRunsSearch() {
        var searched = false
        let result = ExternalBrainRetrievalResult.search(readiness: .ready, allowedDocumentPaths: []) {
            searched = true
            return []
        }
        #expect(!searched)
        #expect(result.status == .noAllowedDocuments)
    }

    @Test func retrievedDocumentsAreCheckedAgainstPermissionAgain() {
        func source(_ path: String) -> ExternalBrainRetrievedChunk {
            .init(documentPath: path, title: "資料", heading: "", excerpt: "根拠", routeRank: 0,
                  project: "", status: "", priority: "", updated: "", relevance: 0)
        }
        let result = ExternalBrainRetrievalResult.search(readiness: .ready, allowedDocumentPaths: ["allowed.md"]) {
            [source("private.md"), source("allowed.md")]
        }
        #expect(result.status == .matched(1))
        #expect(result.chunks.map(\.documentPath) == ["allowed.md"])
    }

    @Test func noMatchAndFailureAreDifferentAndNeverClaimToHaveEvidence() {
        let empty = ExternalBrainRetrievalResult.search(readiness: .ready, allowedDocumentPaths: ["allowed.md"]) { [] }
        let failed = ExternalBrainRetrievalResult.search(readiness: .ready, allowedDocumentPaths: ["allowed.md"]) {
            throw CocoaError(.fileReadUnknown)
        }
        #expect(empty.status == .noMatches)
        #expect(failed.status == .failed)
        let context = ExternalBrainContext(agentPath: "資料", role: "", routes: [], rules: [], chunks: failed.chunks, retrievalStatus: failed.status)
        #expect(context.promptSection.contains("検索に失敗"))
        #expect(!context.promptSection.contains("検索語に一致する参考資料はありません"))
        #expect(!context.promptSection.contains("今回のpromptに提供済み"))
    }

    @Test func matchedSourcesRemainUnchangedAndUsageReflectsActualEvidence() throws {
        let chunk = ExternalBrainRetrievedChunk(documentPath: "allowed.md", title: "資料", heading: "見出し", excerpt: "確認できた根拠", routeRank: 0, project: "", status: "", priority: "", updated: "", relevance: 0)
        let result = ExternalBrainRetrievalResult.search(readiness: .ready, allowedDocumentPaths: ["allowed.md"]) { [chunk] }
        #expect(result.status == .matched(1))
        #expect(result.chunks == [chunk])
        let actor = Persona(displayName: "案内", kind: .ai)
        let config = AIPersonaConfiguration(personaID: actor.id, role: "説明", instructions: "短く")
        let failedContext = ExternalBrainContext(agentPath: "資料", role: "", routes: [], rules: [], chunks: [], retrievalStatus: .failed)
        let preview = try AIPostPrompt.prepare(persona: actor, configuration: config, userRequest: "説明して", externalBrain: failedContext)
        #expect(preview.request.usageContext?.externalBrainUsed == false)
        #expect(preview.request.usageContext?.retrievedChunkCount == 0)
        let context = ExternalBrainContext(agentPath: "資料", role: "", routes: [], rules: [], chunks: result.chunks, retrievalStatus: result.status)
        let ready = try AIPostPrompt.prepare(persona: actor, configuration: config, userRequest: "説明して", externalBrain: context)
        #expect(ready.request.usageContext?.externalBrainUsed == true)
        #expect(ready.externalBrain?.chunks == [chunk])
    }
}
