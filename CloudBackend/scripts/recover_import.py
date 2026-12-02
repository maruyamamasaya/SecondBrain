"""初回失敗時にRetainされたリソースを再取り込みする。リソース削除は一切行わない。"""
import argparse
import json
import subprocess
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "infra"))
from template import template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--region", default="ap-northeast-1")
    parser.add_argument("--stack", default="secondbrain-personal")
    parser.add_argument("--apply", action="store_true", help="保存した識別子でimportする。削除操作はしない")
    args = parser.parse_args()

    def aws(*command, check=True):
        result = subprocess.run(["aws", "--profile", args.profile, "--region", args.region, *command], text=True, capture_output=True)
        if check and result.returncode:
            raise SystemExit(result.stderr)
        return result

    if json.loads(aws("sts", "get-caller-identity").stdout)["Account"] != args.account:
        raise SystemExit("アカウントが一致しません")
    local = ROOT / ".local"
    local.mkdir(exist_ok=True)
    snapshot_path = local / "recovery-snapshot.json"
    names = {"Documents": "BucketName", "AdminAssets": "BucketName", "Table": "TableName", "UserPool": "UserPoolId"}
    if not args.apply:
        stack = json.loads(aws("cloudformation", "describe-stacks", "--stack-name", args.stack).stdout)["Stacks"][0]
        if stack["StackStatus"] != "ROLLBACK_COMPLETE":
            raise SystemExit("初回構築のROLLBACK_COMPLETE以外は対象外です")
        resources = json.loads(aws("cloudformation", "describe-stack-resources", "--stack-name", args.stack).stdout)["StackResources"]
        retained = [r for r in resources if r["ResourceStatus"] == "DELETE_SKIPPED" and r.get("PhysicalResourceId")]
        if {r["LogicalResourceId"] for r in retained} != set(names):
            raise SystemExit("保持リソースが想定の4件と異なります。個別に確認してください")
        snapshot = {"account": args.account, "region": args.region, "stack": args.stack, "sourceStackArn": stack["StackId"], "resources": retained}
        snapshot_path.write_text(json.dumps(snapshot, indent=2) + "\n")
        print("保持4件の識別子を保存しました。管理者が失敗したスタック記録だけを削除した後、--applyでimportできます。")
        return
    snapshot = json.loads(snapshot_path.read_text())
    if any(snapshot[k] != getattr(args, k) for k in ("account", "region", "stack")):
        raise SystemExit("保存した取り込み対象と引数が異なります")
    status = aws("cloudformation", "describe-stacks", "--stack-name", args.stack, check=False)
    if status.returncode == 0 or "does not exist" not in status.stderr:
        raise SystemExit("同名のスタックが存在するか状態を確認できません。自動削除せず停止します")
    source = template()["Resources"]
    actual = []
    for resource in snapshot["resources"]:
        name, physical = resource["LogicalResourceId"], resource["PhysicalResourceId"]
        if name in ("Documents", "AdminAssets"):
            probe = aws("s3api", "head-bucket", "--bucket", physical, check=False)
            if probe.returncode and "404" in probe.stderr:
                continue
        elif name == "Table":
            probe = aws("dynamodb", "describe-table", "--table-name", physical, check=False)
            if probe.returncode and "ResourceNotFoundException" in probe.stderr:
                continue
        else:
            probe = aws("cognito-idp", "describe-user-pool", "--user-pool-id", physical, check=False)
            if probe.returncode and "ResourceNotFoundException" in probe.stderr:
                continue
            if probe.returncode == 0:
                pool = json.loads(probe.stdout)["UserPool"]
                source[name]["Properties"]["MfaConfiguration"] = pool["MfaConfiguration"]
                if not pool.get("EnabledMfas"):
                    source[name]["Properties"].pop("EnabledMfas", None)
        if probe.returncode:
            raise SystemExit("保持リソースの存在を照合できません: " + name)
        actual.append(resource)
    if not actual:
        raise SystemExit("実在する保持リソースがありません。通常のdeployを実行してください")
    import_template = {"AWSTemplateFormatVersion": "2010-09-09", "Resources": {r["LogicalResourceId"]: source[r["LogicalResourceId"]] for r in actual}}
    resources_to_import = [{"ResourceType": r["ResourceType"], "LogicalResourceId": r["LogicalResourceId"],
                            "ResourceIdentifier": {names[r["LogicalResourceId"]]: r["PhysicalResourceId"]}} for r in actual]
    template_path, resource_path = local / "recovery-import.json", local / "recovery-resources.json"
    template_path.write_text(json.dumps(import_template, indent=2))
    resource_path.write_text(json.dumps(resources_to_import, indent=2))
    change = "recover-retained-resources"
    aws("cloudformation", "create-change-set", "--stack-name", args.stack, "--change-set-name", change, "--change-set-type", "IMPORT",
        "--template-body", "file://" + str(template_path), "--resources-to-import", "file://" + str(resource_path))
    print("保持リソースの取り込みChange Setを作成しています。", flush=True)
    result = aws("cloudformation", "wait", "change-set-create-complete", "--stack-name", args.stack, "--change-set-name", change, check=False)
    if result.returncode:
        details = json.loads(aws("cloudformation", "describe-change-set", "--stack-name", args.stack, "--change-set-name", change).stdout)
        raise SystemExit(details.get("StatusReason", "取り込みを準備できませんでした"))
    aws("cloudformation", "execute-change-set", "--stack-name", args.stack, "--change-set-name", change)
    print("保持リソースを削除せず、IaCへ取り込んでいます。", flush=True)
    aws("cloudformation", "wait", "stack-import-complete", "--stack-name", args.stack)
    print("取り込みが完了しました。deploy.py --applyで残りの基盤を構築できます。")


if __name__ == "__main__":
    main()
