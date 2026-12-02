import SwiftUI

/// 確認画面の全文と同じ入力を検査し、超過を送信前に示す。
struct AIInputBudgetNotice: View {
    let request: ReviewSummaryRequest
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            LabeledContent("送信文の使用量", value: "\(request.prompt.count.formatted()) / \(request.inputBudget.maximumCharacters.formatted())文字")
            if (try? request.validateInputBudget()) == nil {
                Text(ReviewSummaryServiceError.inputTooLarge.localizedDescription)
                    .font(.footnote).foregroundStyle(.red)
            }
        }
    }
}

