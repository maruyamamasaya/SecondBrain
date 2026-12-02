"""管理者が初回だけ適用する、SecondBrain専用デプロイロールのIaC。"""
import json
from pathlib import Path


def template():
    account = "${AWS::AccountId}"
    partition = "${AWS::Partition}"
    region = "${AWS::Region}"
    def sub(value):
        return {"Fn::Sub": value}
    statements = [
        {"Sid": "ProjectStacks", "Effect": "Allow", "Action": ["cloudformation:CreateChangeSet", "cloudformation:DescribeChangeSet", "cloudformation:ExecuteChangeSet", "cloudformation:DeleteChangeSet", "cloudformation:DescribeStacks", "cloudformation:DescribeStackEvents", "cloudformation:GetTemplate", "cloudformation:GetTemplateSummary", "cloudformation:DescribeStackResources", "cloudformation:ListStackResources"],
         "Resource": sub(f"arn:{partition}:cloudformation:{region}:{account}:stack/secondbrain-personal*/*")},
        {"Sid": "TemplateValidation", "Effect": "Allow", "Action": ["cloudformation:ValidateTemplate"], "Resource": "*"},
        {"Sid": "ProjectBuckets", "Effect": "Allow", "Action": ["s3:CreateBucket", "s3:DeleteBucket", "s3:GetBucket*", "s3:ListBucket*", "s3:PutBucket*", "s3:DeleteBucketPolicy", "s3:GetEncryptionConfiguration", "s3:PutEncryptionConfiguration", "s3:GetLifecycleConfiguration", "s3:PutLifecycleConfiguration", "s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
         "Resource": [sub(f"arn:{partition}:s3:::secondbrain-personal-*"), sub(f"arn:{partition}:s3:::secondbrain-personal-*/*")]},
        {"Sid": "ProjectTable", "Effect": "Allow", "Action": ["dynamodb:CreateTable", "dynamodb:DescribeTable", "dynamodb:UpdateTable", "dynamodb:DeleteTable", "dynamodb:DescribeContinuousBackups", "dynamodb:UpdateContinuousBackups", "dynamodb:DescribeTimeToLive", "dynamodb:UpdateTimeToLive", "dynamodb:ListTagsOfResource", "dynamodb:TagResource", "dynamodb:UntagResource", "dynamodb:GetItem", "dynamodb:PutItem"],
         "Resource": sub(f"arn:{partition}:dynamodb:{region}:{account}:table/secondbrain-personal-*")},
        {"Sid": "ProjectFunctions", "Effect": "Allow", "Action": ["lambda:CreateFunction", "lambda:GetFunction", "lambda:GetFunctionConfiguration", "lambda:UpdateFunctionCode", "lambda:UpdateFunctionConfiguration", "lambda:DeleteFunction", "lambda:AddPermission", "lambda:RemovePermission", "lambda:GetPolicy", "lambda:PutFunctionConcurrency", "lambda:GetFunctionConcurrency", "lambda:DeleteFunctionConcurrency", "lambda:PutFunctionEventInvokeConfig", "lambda:GetFunctionEventInvokeConfig", "lambda:DeleteFunctionEventInvokeConfig", "lambda:ListTags", "lambda:TagResource", "lambda:UntagResource"],
         "Resource": sub(f"arn:{partition}:lambda:{region}:{account}:function:secondbrain-personal-*")},
        {"Sid": "ProjectLogs", "Effect": "Allow", "Action": ["logs:CreateLogGroup", "logs:DeleteLogGroup", "logs:PutRetentionPolicy", "logs:DeleteRetentionPolicy", "logs:ListTagsForResource", "logs:TagResource", "logs:UntagResource"],
         "Resource": sub(f"arn:{partition}:logs:{region}:{account}:log-group:/aws/lambda/secondbrain-personal-*")},
        {"Sid": "DescribeLogs", "Effect": "Allow", "Action": "logs:DescribeLogGroups", "Resource": "*"},
        {"Sid": "ProjectSecrets", "Effect": "Allow", "Action": ["secretsmanager:CreateSecret", "secretsmanager:DescribeSecret", "secretsmanager:UpdateSecret", "secretsmanager:DeleteSecret", "secretsmanager:TagResource", "secretsmanager:UntagResource"],
         "Resource": sub(f"arn:{partition}:secretsmanager:{region}:{account}:secret:secondbrain-personal-*")},
        {"Sid": "RuntimeRoles", "Effect": "Allow", "Action": ["iam:CreateRole", "iam:GetRole", "iam:DeleteRole", "iam:UpdateAssumeRolePolicy", "iam:PutRolePolicy", "iam:GetRolePolicy", "iam:DeleteRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:TagRole", "iam:UntagRole"],
         "Resource": sub(f"arn:{partition}:iam::{account}:role/secondbrain-personal-*")},
        {"Sid": "PassRuntimeRoles", "Effect": "Allow", "Action": "iam:PassRole", "Resource": sub(f"arn:{partition}:iam::{account}:role/secondbrain-personal-*"), "Condition": {"StringEquals": {"iam:PassedToService": ["lambda.amazonaws.com", "scheduler.amazonaws.com"]}}},
        {"Sid": "ProjectSchedules", "Effect": "Allow", "Action": ["scheduler:CreateSchedule", "scheduler:GetSchedule", "scheduler:UpdateSchedule", "scheduler:DeleteSchedule"],
         "Resource": sub(f"arn:{partition}:scheduler:{region}:{account}:schedule/default/secondbrain-personal-*")},
        # サービス生成IDは初回に未確定。アカウント/リージョン境界で制限し、レビュー時に明示する。
        # HTTP API Stageのタグ付き作成はHTTPメソッド列挙では実AWSで拒否された。
        # AWS標準のAction指定を使い、Resourceを東京のHTTP APIとタグ付けARNに限定する。
        {"Sid": "ApiGateway", "Effect": "Allow", "Action": ["apigateway:*"],
         "Resource": [sub(f"arn:{partition}:apigateway:{region}::/apis"), sub(f"arn:{partition}:apigateway:{region}::/apis/*"), sub(f"arn:{partition}:apigateway:{region}::/tags/*")]},
        {"Sid": "CognitoPools", "Effect": "Allow", "Action": ["cognito-idp:CreateUserPool", "cognito-idp:DescribeUserPool", "cognito-idp:UpdateUserPool", "cognito-idp:GetUserPoolMfaConfig", "cognito-idp:SetUserPoolMfaConfig", "cognito-idp:DeleteUserPool", "cognito-idp:CreateUserPoolClient", "cognito-idp:DescribeUserPoolClient", "cognito-idp:UpdateUserPoolClient", "cognito-idp:DeleteUserPoolClient", "cognito-idp:CreateUserPoolDomain", "cognito-idp:UpdateUserPoolDomain", "cognito-idp:DeleteUserPoolDomain", "cognito-idp:CreateResourceServer", "cognito-idp:DescribeResourceServer", "cognito-idp:UpdateResourceServer", "cognito-idp:DeleteResourceServer", "cognito-idp:TagResource", "cognito-idp:UntagResource", "cognito-idp:ListTagsForResource", "cognito-idp:AdminCreateUser", "cognito-idp:AdminGetUser"],
         "Resource": sub(f"arn:{partition}:cognito-idp:{region}:{account}:userpool/*")},
        {"Sid": "CognitoDomainDescribe", "Effect": "Allow", "Action": "cognito-idp:DescribeUserPoolDomain", "Resource": "*"},
        {"Sid": "CreateCloudFront", "Effect": "Allow", "Action": ["cloudfront:CreateDistribution", "cloudfront:CreateOriginAccessControl", "cloudfront:CreateCachePolicy", "cloudfront:CreateResponseHeadersPolicy"], "Resource": "*"},
        {"Sid": "ManageCloudFront", "Effect": "Allow", "Action": ["cloudfront:GetDistribution", "cloudfront:GetDistributionConfig", "cloudfront:UpdateDistribution", "cloudfront:DeleteDistribution", "cloudfront:GetOriginAccessControl", "cloudfront:UpdateOriginAccessControl", "cloudfront:DeleteOriginAccessControl", "cloudfront:GetCachePolicy", "cloudfront:GetCachePolicyConfig", "cloudfront:UpdateCachePolicy", "cloudfront:DeleteCachePolicy", "cloudfront:GetResponseHeadersPolicy", "cloudfront:GetResponseHeadersPolicyConfig", "cloudfront:UpdateResponseHeadersPolicy", "cloudfront:DeleteResponseHeadersPolicy", "cloudfront:CreateInvalidation", "cloudfront:GetInvalidation", "cloudfront:ListTagsForResource", "cloudfront:TagResource", "cloudfront:UntagResource"],
         "Resource": [sub(f"arn:{partition}:cloudfront::{account}:distribution/*"), sub(f"arn:{partition}:cloudfront::{account}:origin-access-control/*"), sub(f"arn:{partition}:cloudfront::{account}:cache-policy/*"), sub(f"arn:{partition}:cloudfront::{account}:response-headers-policy/*")]},
    ]
    # ロールのinline policy上限10,240文字以内。スタック名はsecondbrain-personalに固定して境界を明確にする。
    return {"AWSTemplateFormatVersion": "2010-09-09", "Description": "Bootstrap SecondBrain deployment access; apply once with existing administrator credentials",
        "Parameters": {"TrustedRoleArn": {"Type": "String", "Description": "Existing IAM role allowed to assume this deployer role"}},
        "Resources": {"Deployer": {"Type": "AWS::IAM::Role", "Properties": {"RoleName": "secondbrain-deployer", "MaxSessionDuration": 3600,
            "AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"AWS": {"Ref": "TrustedRoleArn"}}, "Action": "sts:AssumeRole"}]},
            "Policies": [{"PolicyName": "SecondBrainDeployment", "PolicyDocument": {"Version": "2012-10-17", "Statement": statements}}]}}},
        "Outputs": {"RoleArn": {"Value": {"Fn::GetAtt": ["Deployer", "Arn"]}}}}


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / ".build/deployer-bootstrap.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(template(), indent=2) + "\n")
    print(path)
