"""初回所有者登録。招待は明示指定し、パスワードはCognitoだけが生成・送信する。"""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--region", default="ap-northeast-1")
    parser.add_argument("--email", required=True)
    parser.add_argument("--invite", action="store_true", help="明示許可を得た宛先へ初回招待メールを送る")
    args = parser.parse_args()
    outputs = json.loads((Path(__file__).resolve().parents[1] / ".local/outputs.json").read_text())

    def aws(*command, data=None):
        arguments = ["aws", "--profile", args.profile, "--region", args.region, *command]
        if data is not None:
            # payloadは所有者ID・メール等の管理メタデータだけ。秘密値は渡さない。
            if "TemporaryPassword" in data or "SecretString" in data:
                raise ValueError("秘密情報をCLI引数へ渡せません")
            arguments.extend(["--cli-input-json", json.dumps(data)])
        return subprocess.run(arguments, text=True, capture_output=True)

    identity = aws("sts", "get-caller-identity")
    if identity.returncode or json.loads(identity.stdout)["Account"] != args.account:
        raise SystemExit("接続先を照合できないため停止しました")
    existing_owner = aws("dynamodb", "get-item", "--table-name", outputs["TableName"], "--key", '{"pk":{"S":"SYSTEM"},"sk":{"S":"OWNER"}}', "--consistent-read")
    if existing_owner.returncode:
        raise SystemExit("所有者の登録状態を確認できません")
    if json.loads(existing_owner.stdout or "{}").get("Item"):
        print("所有者は登録済みです。変更していません。")
        return
    existing_user = aws("cognito-idp", "admin-get-user", "--user-pool-id", outputs["UserPoolId"], "--username", args.email)
    if existing_user.returncode:
        if "UserNotFoundException" not in existing_user.stderr:
            raise SystemExit("ユーザーの状態を確認できません")
        payload = {"UserPoolId": outputs["UserPoolId"], "Username": args.email,
                   "UserAttributes": [{"Name": "email", "Value": args.email}, {"Name": "email_verified", "Value": "true"}]}
        if not args.invite:
            raise SystemExit("新規作成には、本人の明示承認を得て--inviteを指定してください")
        payload["DesiredDeliveryMediums"] = ["EMAIL"]
        result = aws("cognito-idp", "admin-create-user", data=payload)
        payload = None
        if result.returncode:
            if args.invite:
                # 招待方式ではパスワードを入力しておらず、CLIのエラーにも秘密値は含まれない。
                print(result.stderr.strip(), file=sys.stderr)
            raise SystemExit("ユーザー作成に失敗しました。権限・入力条件を確認してください")
        user = json.loads(result.stdout)["User"]
        attributes = user["Attributes"]
    else:
        attributes = json.loads(existing_user.stdout)["UserAttributes"]
    subject = next(item["Value"] for item in attributes if item["Name"] == "sub")
    result = aws("dynamodb", "put-item", data={"TableName": outputs["TableName"],
                 "Item": {"pk": {"S": "SYSTEM"}, "sk": {"S": "OWNER"}, "subject": {"S": subject}}, "ConditionExpression": "attribute_not_exists(pk)"})
    if result.returncode:
        raise SystemExit("所有者登録に失敗しました。競合または権限を確認してください")
    print("所有者を登録しました。管理ページで初回パスワード変更とMFA登録を行ってください。")
    print("招待メールを送信しました。" if args.invite else "招待メールは送信していません。")
    print(outputs["AdminUrl"])


if __name__ == "__main__":
    main()
