"""空の一時HTTP APIとタグ付きStageを作り、検証後にそのAPIだけを削除する。"""
import argparse
import json
import subprocess
import uuid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--region", default="ap-northeast-1")
    args = parser.parse_args()
    def aws(*command):
        output = subprocess.check_output(["aws", "--profile", args.profile, "--region", args.region, *command], text=True)
        return json.loads(output) if output.strip() else {}
    if aws("sts", "get-caller-identity")["Account"] != args.account:
        raise SystemExit("アカウントが一致しません")
    api = aws("apigatewayv2", "create-api", "--name", "secondbrain-personal-permission-check-" + uuid.uuid4().hex[:8], "--protocol-type", "HTTP")
    identity = api["ApiId"]
    try:
        aws("apigatewayv2", "create-stage", "--api-id", identity, "--stage-name", "permission-check", "--auto-deploy", "--tags", "Project=SecondBrain")
        stage = aws("apigatewayv2", "get-stage", "--api-id", identity, "--stage-name", "permission-check")
        assert stage["Tags"]["Project"] == "SecondBrain"
        print("タグ付きHTTP API Stageの作成・読み取りに成功しました。")
    finally:
        aws("apigatewayv2", "delete-api", "--api-id", identity)
        print("今回の空の一時APIを削除しました。既存APIには触れていません。")


if __name__ == "__main__":
    main()
