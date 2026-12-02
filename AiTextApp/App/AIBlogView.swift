import SwiftUI
import UIKit
import WebKit
import CryptoKit

struct AIBlogView: View {
    @ObservedObject var connection: CloudConnection
    @State private var articles: [CloudArticlePage.Article] = []
    @State private var headerImages: [String: Data] = [:]
    @State private var imageFailures: Set<String> = []
    @State private var cursor = ""
    @State private var hasMore = false
    @State private var loading = false
    @State private var errorMessage: String?
    @State private var sessionVersion = UUID()
    @State private var listReadID = UUID()

    var body: some View {
        NavigationStack {
            List {
                if !connection.signedIn {
                    Text("AI設定のAWSクラウドからログインすると記事を読めます。")
                } else {
                    if articles.isEmpty && !loading && errorMessage == nil {
                        WorkspaceEmptyState(title: "記事はまだありません", detail: "記事が届くと、ここに並びます。", symbol: "book.closed")
                    }
                    ForEach(articles) { article in
                        NavigationLink {
                            BlogHTMLView(html: articleHTML(article))
                                .navigationTitle(article.title)
                                .navigationBarTitleDisplayMode(.inline)
                        } label: {
                            VStack(alignment: .leading, spacing: 12) {
                                if let data = headerImages[article.id], let image = UIImage(data: data) {
                                    Image(uiImage: image).resizable().scaledToFill()
                                        .frame(height: 180).frame(maxWidth: .infinity).clipped()
                                        .clipShape(RoundedRectangle(cornerRadius: 12))
                                        .accessibilityLabel(article.title + "のサムネイル")
                                } else if article.headerImage != nil {
                                    if imageFailures.contains(article.id) {
                                        Button("画像を再読み込み") { Task { await loadHeader(article) } }
                                    } else { ProgressView("画像を読み込み中") }
                                }
                                Text(article.title).font(.title3.weight(.semibold))
                                    .lineSpacing(3)
                                Text(article.personaName + " · " + String(article.createdAt.prefix(10)))
                                    .font(.footnote).foregroundStyle(.secondary)
                                Text("もとになった投稿：\(article.sourcePostIds.count)件").font(.caption)
                            }.padding(.vertical, 16)
                        }.task(id: article.id + ":" + (article.headerImage?.sha256 ?? "")) { await loadHeader(article) }
                    }
                    if hasMore { Button("さらに読み込む") { Task { await load(more: true) } }.disabled(loading) }
                    if let errorMessage { Text(errorMessage).foregroundStyle(.red) }
                    if loading { ProgressView() }
                }
            }
            .listStyle(.plain)
            .themedScrollableBackground()
            .themedScreen(.calm)
            .navigationTitle("AIブログ")
            .toolbar { Button { Task { await load() } } label: { Image(systemName: "arrow.clockwise") }.accessibilityLabel("記事を更新").disabled(loading || !connection.signedIn) }
            .task { if articles.isEmpty { await load() } }
            .refreshable { await load() }
            .onChange(of: connection.signedIn) { signedIn in
                sessionVersion = UUID(); listReadID = UUID(); loading = false; errorMessage = nil
                articles = []; headerImages = [:]; imageFailures = []; cursor = ""; hasMore = false
                if signedIn { Task { await load() } }
            }
        }
        .id(sessionVersion)
    }

    private func articleHTML(_ article: CloudArticlePage.Article) -> String {
        let readingStyle = """
        <style>
        :root{color-scheme:light dark}
        body{font:-apple-system-body;font-size:17px;line-height:1.95;padding:24px 20px 48px;overflow-wrap:anywhere}
        article{max-width:38em;margin:auto}
        h1{font-size:1.55em;line-height:1.5;margin:24px 0 12px;font-weight:700}
        h2{font-size:1.25em;line-height:1.6;margin:40px 0 16px;padding-top:16px;border-top:1px solid #8885}
        h3{font-size:1.1em;line-height:1.6;margin:28px 0 12px}
        h2,h3,.blog-section-anchor{scroll-margin-top:20px}
        p{margin:0 0 22px}
        article>h1+p{font-size:.85em;line-height:1.6;margin-bottom:28px;color:#666}
        ul,ol{padding-left:1.5em;margin:0 0 22px}
        li{margin-bottom:10px}
        blockquote{margin:24px 0;padding:4px 0 4px 16px;border-left:3px solid #888}
        a{color:#175fba;text-underline-offset:3px}
        .blog-toc{margin:28px 0 36px;padding:16px;border:1px solid #8885;border-radius:12px}
        .blog-toc summary{font-weight:600;min-height:44px;align-content:center;cursor:pointer}
        .blog-toc ol{margin:8px 0 0;padding-left:1.6em}
        .blog-toc li{margin:0}
        .blog-toc a{display:block;padding:10px 0;line-height:1.6}
        .blog-toc .subsection{margin-left:1em;font-size:.95em}
        .blog-back-to-toc{display:inline-block;padding:10px 0;margin-top:24px;min-height:24px;font-size:.9em}
        @media(prefers-color-scheme:dark){a{color:#99c7ff}article>h1+p{color:#bbb}}
        @media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
        </style>
        """
        let html = articleWithTableOfContents(article.html).replacingOccurrences(of: "</head>", with: readingStyle + "</head>")
        guard let data = headerImages[article.id] else { return html }
        let header = "<img alt=\"記事のヘッダー画像\" style=\"width:100%;height:auto;border-radius:12px\" src=\"data:image/jpeg;base64," + data.base64EncodedString() + "\">"
        return html.replacingOccurrences(of: "default-src 'none';", with: "default-src 'none'; img-src data:;")
            .replacingOccurrences(of: "<article>", with: "<article>" + header)
    }

    // 保存済みHTMLは変更せず、閲覧時だけ見出しと同一ページ内の目次を結び付ける。
    private func articleWithTableOfContents(_ html: String) -> String {
        guard let headingPattern = try? NSRegularExpression(
            pattern: "<h([23])(?:\\s[^>]*)?>(.*?)</h\\1\\s*>",
            options: [.caseInsensitive, .dotMatchesLineSeparators]
        ) else { return html }
        let source = html as NSString
        let headings = headingPattern.matches(in: html, range: NSRange(location: 0, length: source.length))
        guard !headings.isEmpty else { return html }

        var entries: [String] = []
        for (index, heading) in headings.enumerated() {
            let label = source.substring(with: heading.range(at: 2))
                .replacingOccurrences(of: "<[^>]*>", with: "", options: .regularExpression)
            let level = source.substring(with: heading.range(at: 1))
            let itemClass = level == "3" ? " class=\"subsection\"" : ""
            entries.append("<li\(itemClass)><a href=\"#blog-section-\(index)\">\(label)</a></li>")
        }
        let contents = "<nav id=\"blog-toc\" class=\"blog-toc\" aria-label=\"記事の目次\"><details open><summary>目次</summary><ol>"
            + entries.joined() + "</ol></details></nav>"
        let result = NSMutableString(string: html)
        // 元のUTF-16位置がずれないよう、末尾の見出しから挿入する。
        for (index, heading) in headings.enumerated().reversed() {
            result.insert("<span id=\"blog-section-\(index)\" class=\"blog-section-anchor\" aria-hidden=\"true\"></span>", at: heading.range.location)
        }
        result.insert(contents, at: headings[0].range.location)
        let rendered = result as String
        return rendered.replacingOccurrences(of: "</article>", with:
            "<a class=\"blog-back-to-toc\" href=\"#blog-toc\">目次に戻る</a></article>")
    }

    @MainActor private func loadHeader(_ article: CloudArticlePage.Article) async {
        guard let expected = article.headerImage?.sha256, headerImages[article.id] == nil, connection.signedIn else { return }
        let session = sessionVersion
        imageFailures.remove(article.id)
        do {
            let payload: CloudPostImagePayload = try await connection.request("/v1/app/post-images/" + article.id + "/0")
            guard let data = Data(base64Encoded: payload.jpeg), data.count <= 2 * 1024 * 1024,
                  payload.sha256 == expected,
                  SHA256.hash(data: data).map({ String(format: "%02x", $0) }).joined() == expected,
                  UIImage(data: data) != nil else { throw CloudConnectionError.invalid }
            guard connection.signedIn, sessionVersion == session, !Task.isCancelled,
                  articles.contains(where: { $0.id == article.id && $0.headerImage?.sha256 == expected }) else { return }
            headerImages[article.id] = data
        } catch {
            if connection.signedIn, sessionVersion == session, !Task.isCancelled,
               articles.contains(where: { $0.id == article.id && $0.headerImage?.sha256 == expected }) {
                imageFailures.insert(article.id)
            }
        }
    }

    @MainActor private func load(more: Bool = false) async {
        guard connection.signedIn, !loading else { return }
        let requestID = UUID(); listReadID = requestID
        let session = sessionVersion
        loading = true; errorMessage = nil
        defer { if listReadID == requestID { loading = false } }
        do {
            let after = more ? cursor.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? "" : ""
            let page: CloudArticlePage = try await connection.request("/v1/app/articles?after=" + after)
            guard connection.signedIn, sessionVersion == session, listReadID == requestID, !Task.isCancelled else { return }
            for item in page.items where articles.first(where: { $0.id == item.id })?.headerImage?.sha256 != item.headerImage?.sha256 {
                headerImages[item.id] = nil; imageFailures.remove(item.id)
            }
            articles = more ? articles + page.items.filter { item in !articles.contains(where: { $0.id == item.id }) } : page.items
            cursor = page.after; hasMore = page.hasMore
        } catch {
            guard connection.signedIn, sessionVersion == session, listReadID == requestID, !Task.isCancelled else { return }
            errorMessage = "記事を取得できませんでした。時間をおいて再読み込みしてください。"
        }
    }
}

private struct BlogHTMLView: UIViewRepresentable {
    let html: String
    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.defaultWebpagePreferences.allowsContentJavaScript = false
        configuration.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: .zero, configuration: configuration)
        view.loadHTMLString(html, baseURL: nil)
        return view
    }
    func updateUIView(_ uiView: WKWebView, context: Context) {}
}
