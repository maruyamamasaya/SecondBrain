"""デプロイ後に、秘密情報なしでHTTPS・未認証拒否・CORS・S3非公開を確認する。"""
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


def request(url, method="GET", headers=None):
    try:
        with urlopen(Request(url, method=method, headers=headers or {}), timeout=30) as result:
            return result.status, result.headers, result.read()
    except HTTPError as exc:
        return exc.code, exc.headers, exc.read()


def main():
    root = Path(__file__).resolve().parents[1]
    outputs = json.loads((root / ".local/outputs.json").read_text())
    origin = "https://" + urlparse(outputs["AdminUrl"]).netloc
    code, headers, html = request(outputs["AdminUrl"])
    assert code == 200 and "SecondBrain" in html.decode(), ("管理ページ", code)
    assert "frame-ancestors 'none'" in headers.get("Content-Security-Policy", ""), "CSPがありません"
    assert headers.get("Strict-Transport-Security"), "HSTSがありません"
    assert headers.get("X-Content-Type-Options") == "nosniff", "nosniffがありません"
    code, _, content = request(origin + "/config.js")
    assert code == 200 and outputs["ApiUrl"] in content.decode(), "接続設定が反映されていません"
    for path in ("/v1/status", "/v1/posts"):
        code, _, _ = request(outputs["ApiUrl"] + path)
        assert code == 401, ("未認証API", path, code)
    code, headers, _ = request(outputs["ApiUrl"] + "/v1/settings", "OPTIONS", {
        "Origin": origin, "Access-Control-Request-Method": "PUT", "Access-Control-Request-Headers": "authorization,content-type"})
    assert code in (200, 204) and headers.get("Access-Control-Allow-Origin") == origin, ("CORS", code, dict(headers))
    _, headers, _ = request(outputs["ApiUrl"] + "/v1/settings", "OPTIONS", {
        "Origin": "https://untrusted.invalid", "Access-Control-Request-Method": "PUT"})
    assert not headers.get("Access-Control-Allow-Origin"), "未許可Originが許可されています"
    code, _, _ = request("https://" + outputs["AssetBucket"] + ".s3.ap-northeast-1.amazonaws.com/index.html")
    assert code == 403, ("S3直接アクセス", code)
    print("管理ページ・CSP/HSTS・未認証拒否・CORS・S3非公開の確認に成功しました。")


if __name__ == "__main__":
    main()
