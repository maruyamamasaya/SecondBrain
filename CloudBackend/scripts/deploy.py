"""AWS Console不要のデプロイ。profileとaccountを毎回照合し、plan/applyを明示する。"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from build import ROOT, build
from static_assets import asset_cache_control, prepare_static_assets
sys.path.insert(0, str(ROOT / "web-learning"))
from config import learning_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--region", default="ap-northeast-1")
    parser.add_argument("--stack", default="secondbrain-personal")
    parser.add_argument("--models", required=True, help="利用可能なモデルIDをカンマ区切りで指定")
    parser.add_argument("--notes-trusted-role", required=True, help="資料同期の認証元となる既存IAM role ARN")
    parser.add_argument("--api-only", action="store_true", help="既存Workerの配布キーを保持しAPIだけ更新する")
    parser.add_argument("--apply", action="store_true", help="指定しなければChange Set作成のみ")
    parser.add_argument("--learning-config", type=Path, help="学習の公開接続設定JSON。省略時は直前の設定を保持")
    args = parser.parse_args()
    config_path = args.learning_config or ROOT / ".local" / "learning-config.json"
    learning = learning_config(json.loads(config_path.read_text())) if config_path.exists() else None
    if args.learning_config and not config_path.exists():
        parser.error("学習設定ファイルが見つかりません")
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,23}", args.stack):
        parser.error("stackは3〜24文字の英小文字・数字・ハイフン")
    if not re.fullmatch(r"[a-zA-Z0-9._-]+(,[a-zA-Z0-9._-]+)*", args.models):
        parser.error("modelsの形式が不正")

    def aws(*command, data=None, capture=True):
        result = subprocess.run(["aws", "--profile", args.profile, "--region", args.region, *command],
                                input=json.dumps(data) if data is not None else None, text=True, check=True,
                                stdout=subprocess.PIPE if capture else None)
        return result.stdout

    identity = json.loads(aws("sts", "get-caller-identity", "--output", "json"))
    if identity["Account"] != args.account:
        raise SystemExit("指定accountと実際の接続先が異なるため停止しました")
    directory, archive, digest = build()
    # 配布物bucketも別の小さなCloudFormation stackで管理する。
    bucket = f"{args.stack}-artifacts-{args.account}-{args.region}"
    bootstrap = {"AWSTemplateFormatVersion": "2010-09-09", "Resources": {"Artifacts": {
        "Type": "AWS::S3::Bucket", "DeletionPolicy": "Retain", "UpdateReplacePolicy": "Retain", "Properties": {
            "BucketName": bucket, "PublicAccessBlockConfiguration": dict(BlockPublicAcls=True, BlockPublicPolicy=True, IgnorePublicAcls=True, RestrictPublicBuckets=True),
            "BucketEncryption": {"ServerSideEncryptionConfiguration": [{"ServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]},
            "VersioningConfiguration": {"Status": "Enabled"}, "LifecycleConfiguration": {"Rules": [{"Id": "noncurrent", "Status": "Enabled", "NoncurrentVersionExpiration": {"NoncurrentDays": 30}}]}}}},
        "Outputs": {"Bucket": {"Value": {"Ref": "Artifacts"}}}}
    bootstrap_path = directory / "bootstrap.json"
    bootstrap_path.write_text(json.dumps(bootstrap, indent=2) + "\n")
    print("接続先を照合しました。CloudFormationテンプレートを検証します。", flush=True)
    aws("cloudformation", "validate-template", "--template-body", "file://" + str(directory / "template.json"))
    command = ["cloudformation", "deploy", "--stack-name", args.stack + "-artifacts", "--template-file", str(bootstrap_path), "--no-fail-on-empty-changeset"]
    if not args.apply:
        command.append("--no-execute-changeset")
    aws(*command, capture=False)
    if not args.apply:
        # 初回はbucketがまだないためuploadできない。次のapplyで本体へ進む。
        exists = subprocess.run(["aws", "--profile", args.profile, "--region", args.region, "s3api", "head-bucket", "--bucket", bucket], capture_output=True).returncode == 0
        if not exists:
            print("初回の配布bucket Change Setを作成しました。--applyでbucketと本体を構築します。")
            return
    key = f"lambda/{digest}.zip"
    aws("s3", "cp", str(archive), f"s3://{bucket}/{key}", "--only-show-errors", capture=False)
    worker_key = key
    if args.api_only:
        current = json.loads(aws("cloudformation", "describe-stacks", "--stack-name", args.stack, "--output", "json"))["Stacks"][0]
        worker_key = next(p["ParameterValue"] for p in current["Parameters"] if p["ParameterKey"] == "CodeKey")
    command = ["cloudformation", "deploy", "--stack-name", args.stack, "--template-file", str(directory / "template.json"),
               "--capabilities", "CAPABILITY_IAM", "--parameter-overrides", f"ArtifactBucket={bucket}", f"CodeKey={worker_key}", f"ApiCodeKey={key}", f"AllowedModels={args.models}", f"NotesTrustedRoleArn={args.notes_trusted_role}", "--no-fail-on-empty-changeset"]
    if learning is not None:
        at = command.index("--no-fail-on-empty-changeset")
        command[at:at] = ["LearningScopesReady=" + str(learning["enabled"]).lower(), "LearningContentOrigin=" + learning["contentOrigins"][0]]
    if not args.apply:
        command.append("--no-execute-changeset")
    aws(*command, capture=False)
    if not args.apply:
        print("本体のChange Setを作成しました。実行はしていません。")
        return
    stack = json.loads(aws("cloudformation", "describe-stacks", "--stack-name", args.stack, "--output", "json"))["Stacks"][0]
    outputs = {item["OutputKey"]: item["OutputValue"] for item in stack["Outputs"]}
    local = ROOT / ".local"
    local.mkdir(exist_ok=True)
    (local / "outputs.json").write_text(json.dumps(outputs, indent=2) + "\n")
    if learning is not None:
        (local / "learning-config.json").write_text(json.dumps(learning, indent=2) + "\n")
    # 端末へ埋め込む公開設定。秘密情報は含めない。
    app_config = {key: outputs[key] for key in ("ApiUrl", "LoginDomain", "AppClientId")}
    (ROOT.parent / "AiTextApp" / "CloudConfiguration.json").write_text(json.dumps(app_config, indent=2) + "\n")
    web_assets = directory / "web-assets"
    # 前回候補の残りを配布せず、画像を先に配置しHTMLを最後に切り替える。
    if web_assets.exists():
        import shutil
        shutil.rmtree(web_assets)
    prepare_static_assets(ROOT / "admin", web_assets)
    paths = sorted((p for p in web_assets.rglob("*") if p.is_file()),
                   key=lambda p: (2 if p.suffix == '.html' else 0 if p.suffix.lower() in {'.svg', '.png', '.jpg', '.jpeg', '.webp', '.gif', '.ico', '.avif'} else 1, p.as_posix()))
    for path in paths:
        if path.name == "config.js":
            config = {"apiUrl": outputs["ApiUrl"], "clientId": outputs["ClientId"], "loginDomain": outputs["LoginDomain"], "redirectUri": outputs["AdminUrl"]}
            if learning is not None:
                config["learning"] = learning
            target = directory / "config.js"
            target.write_text("window.SECONDBRAIN_CONFIG = " + json.dumps(config) + ";\n")
        else:
            target = path
        aws("s3", "cp", str(target), f"s3://{outputs['AssetBucket']}/{path.relative_to(web_assets).as_posix()}", "--cache-control", asset_cache_control(path), "--only-show-errors", capture=False)
    aws("cloudfront", "create-invalidation", "--distribution-id", outputs["DistributionId"], "--paths", "/*")
    print("構築と管理ページ配置が完了しました。自動投稿の設定は管理ページで確認してください。\n" + outputs["AdminUrl"])
    print("所有者の初期登録は bootstrap_owner.py を実行してください。")


if __name__ == "__main__":
    main()
