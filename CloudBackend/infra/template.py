"""標準ライブラリだけで生成するCloudFormation。秘密情報やアカウントIDを埋め込まない。"""
import json
from pathlib import Path


def ref(name):
    return {"Ref": name}


def att(name, attribute):
    return {"Fn::GetAtt": [name, attribute]}


def sub(value):
    return {"Fn::Sub": value}


def template():
    resources = {}

    def add(name, kind, properties, retain=False, **extra):
        resources[name] = {"Type": kind, "Properties": properties, **extra}
        if retain:
            resources[name].update(DeletionPolicy="Retain", UpdateReplacePolicy="Retain")

    def bucket(name):
        add(name, "AWS::S3::Bucket", {
            "PublicAccessBlockConfiguration": dict(BlockPublicAcls=True, BlockPublicPolicy=True, IgnorePublicAcls=True, RestrictPublicBuckets=True),
            "BucketEncryption": {"ServerSideEncryptionConfiguration": [{"ServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]},
            "VersioningConfiguration": {"Status": "Enabled"},
            "LifecycleConfiguration": {"Rules": [{"Id": "OldVersions", "Status": "Enabled", "NoncurrentVersionExpiration": {"NoncurrentDays": 30}, "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 1}}]},
            "OwnershipControls": {"Rules": [{"ObjectOwnership": "BucketOwnerEnforced"}]},
        }, retain=True)

    bucket("Documents")
    bucket("AdminAssets")
    add("Table", "AWS::DynamoDB::Table", {
        "BillingMode": "PAY_PER_REQUEST", "AttributeDefinitions": [{"AttributeName": k, "AttributeType": "S"} for k in ("pk", "sk")],
        "KeySchema": [{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
        "SSESpecification": {"SSEEnabled": True}, "PointInTimeRecoverySpecification": {"PointInTimeRecoveryEnabled": True},
        "TimeToLiveSpecification": {"AttributeName": "expiresAt", "Enabled": True}, "DeletionProtectionEnabled": True,
    }, retain=True)
    add("OpenAISecret", "AWS::SecretsManager::Secret", {"Name": sub("${AWS::StackName}-openai"), "Description": "SecondBrain OpenAI key; value is set only through authenticated admin API"}, retain=True)
    add("UserPool", "AWS::Cognito::UserPool", {
        "AdminCreateUserConfig": {"AllowAdminCreateUserOnly": True}, "UsernameAttributes": ["email"],
        "AutoVerifiedAttributes": ["email"], "MfaConfiguration": "ON", "EnabledMfas": ["SOFTWARE_TOKEN_MFA"],
        "Policies": {"PasswordPolicy": {"MinimumLength": 16, "RequireLowercase": True, "RequireUppercase": True, "RequireNumbers": True, "RequireSymbols": True}},
        "AccountRecoverySetting": {"RecoveryMechanisms": [{"Name": "verified_email", "Priority": 1}]},
        "DeletionProtection": "ACTIVE",
    }, retain=True)
    add("LoginDomain", "AWS::Cognito::UserPoolDomain", {"Domain": sub("sb-${AWS::AccountId}-${AWS::Region}-${AWS::StackName}"), "UserPoolId": ref("UserPool")})
    add("Scope", "AWS::Cognito::UserPoolResourceServer", {"Identifier": "secondbrain", "Name": "SecondBrain API", "UserPoolId": ref("UserPool"), "Scopes": [{"ScopeName": "admin", "ScopeDescription": "Single owner administration"}, {"ScopeName": "app", "ScopeDescription": "Persona and post synchronization"}, {"ScopeName": "notes", "ScopeDescription": "Read and update managed development notes only"}]})
    add("OAC", "AWS::CloudFront::OriginAccessControl", {"OriginAccessControlConfig": {"Name": sub("${AWS::StackName}-admin"), "OriginAccessControlOriginType": "s3", "SigningBehavior": "always", "SigningProtocol": "sigv4"}})
    add("SecurityHeaders", "AWS::CloudFront::ResponseHeadersPolicy", {"ResponseHeadersPolicyConfig": {
        "Name": sub("${AWS::StackName}-admin-security"), "SecurityHeadersConfig": {
            "ContentSecurityPolicy": {"Override": True, "ContentSecurityPolicy": sub("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: https:; connect-src 'self' https://*.execute-api.${AWS::Region}.amazonaws.com https://*.auth.${AWS::Region}.amazoncognito.com ${LearningContentOrigin}; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; object-src 'none'")},
            "ContentTypeOptions": {"Override": True}, "FrameOptions": {"FrameOption": "DENY", "Override": True},
            "ReferrerPolicy": {"ReferrerPolicy": "no-referrer", "Override": True},
            "StrictTransportSecurity": {"AccessControlMaxAgeSec": 31536000, "IncludeSubdomains": True, "Override": True}}}})
    add("AdminCache", "AWS::CloudFront::CachePolicy", {"CachePolicyConfig": {"Name": sub("${AWS::StackName}-admin-no-cache"), "MinTTL": 0, "DefaultTTL": 0, "MaxTTL": 0,
        "ParametersInCacheKeyAndForwardedToOrigin": {"EnableAcceptEncodingGzip": False, "CookiesConfig": {"CookieBehavior": "none"}, "HeadersConfig": {"HeaderBehavior": "none"}, "QueryStringsConfig": {"QueryStringBehavior": "none"}}}})
    add("Distribution", "AWS::CloudFront::Distribution", {"DistributionConfig": {
        "Enabled": True, "DefaultRootObject": "index.html", "HttpVersion": "http2", "IPV6Enabled": True, "PriceClass": "PriceClass_100",
        "Origins": [{"Id": "assets", "DomainName": att("AdminAssets", "RegionalDomainName"), "S3OriginConfig": {"OriginAccessIdentity": ""}, "OriginAccessControlId": ref("OAC")}],
        "DefaultCacheBehavior": {"TargetOriginId": "assets", "ViewerProtocolPolicy": "redirect-to-https", "Compress": True,
            "AllowedMethods": ["GET", "HEAD", "OPTIONS"], "CachedMethods": ["GET", "HEAD"],
            "CachePolicyId": ref("AdminCache"), "ResponseHeadersPolicyId": ref("SecurityHeaders")},
        "ViewerCertificate": {"CloudFrontDefaultCertificate": True}}})
    for name in ("Documents", "AdminAssets"):
        statements = [{"Sid": "TLSOnly", "Effect": "Deny", "Principal": "*", "Action": "s3:*", "Resource": [att(name, "Arn"), sub("${" + name + ".Arn}/*")], "Condition": {"Bool": {"aws:SecureTransport": "false"}}}]
        if name == "AdminAssets":
            statements.append({"Effect": "Allow", "Principal": {"Service": "cloudfront.amazonaws.com"}, "Action": "s3:GetObject", "Resource": sub("${AdminAssets.Arn}/*"), "Condition": {"StringEquals": {"AWS:SourceArn": sub("arn:${AWS::Partition}:cloudfront::${AWS::AccountId}:distribution/${Distribution}")}}})
        add(name + "Policy", "AWS::S3::BucketPolicy", {"Bucket": ref(name), "PolicyDocument": {"Version": "2012-10-17", "Statement": statements}})
    add("Client", "AWS::Cognito::UserPoolClient", {
        "UserPoolId": ref("UserPool"), "GenerateSecret": False, "PreventUserExistenceErrors": "ENABLED", "EnableTokenRevocation": True,
        "AllowedOAuthFlowsUserPoolClient": True, "AllowedOAuthFlows": ["code"], "AllowedOAuthScopes": {"Fn::If": ["EnableLearningScopes", ["openid", "email", "secondbrain/admin", "learnleaf/article-read", "learnleaf/state-read", "learnleaf/state-write"], ["openid", "email", "secondbrain/admin"]]},
        "SupportedIdentityProviders": ["COGNITO"], "CallbackURLs": [sub("https://${Distribution.DomainName}/index.html")],
        "LogoutURLs": [sub("https://${Distribution.DomainName}/index.html")], "AccessTokenValidity": 15, "IdTokenValidity": 15,
        "RefreshTokenValidity": 30, "TokenValidityUnits": {"AccessToken": "minutes", "IdToken": "minutes", "RefreshToken": "days"},
    }, DependsOn="Scope")
    add("AppClient", "AWS::Cognito::UserPoolClient", {
        "UserPoolId": ref("UserPool"), "GenerateSecret": False, "PreventUserExistenceErrors": "ENABLED", "EnableTokenRevocation": True,
        "AllowedOAuthFlowsUserPoolClient": True, "AllowedOAuthFlows": ["code"], "AllowedOAuthScopes": ["openid", "secondbrain/app"],
        "SupportedIdentityProviders": ["COGNITO"], "CallbackURLs": ["port-secondbrain://oauth/callback"],
        "LogoutURLs": ["port-secondbrain://oauth/logout"], "AccessTokenValidity": 15, "IdTokenValidity": 15,
        "RefreshTokenValidity": 365, "TokenValidityUnits": {"AccessToken": "minutes", "IdToken": "minutes", "RefreshToken": "days"},
    }, DependsOn="Scope")
    add("NotesClient", "AWS::Cognito::UserPoolClient", {
        "UserPoolId": ref("UserPool"), "GenerateSecret": False, "PreventUserExistenceErrors": "ENABLED", "EnableTokenRevocation": True,
        "AllowedOAuthFlowsUserPoolClient": True, "AllowedOAuthFlows": ["code"], "AllowedOAuthScopes": ["openid", "secondbrain/notes"],
        "SupportedIdentityProviders": ["COGNITO"], "CallbackURLs": ["http://localhost:8765/callback"],
        "AccessTokenValidity": 15, "IdTokenValidity": 15, "RefreshTokenValidity": 365,
        "TokenValidityUnits": {"AccessToken": "minutes", "IdToken": "minutes", "RefreshToken": "days"},
    }, DependsOn="Scope")
    add("Api", "AWS::ApiGatewayV2::Api", {"Name": sub("${AWS::StackName}-api"), "ProtocolType": "HTTP", "CorsConfiguration": {
        "AllowOrigins": [sub("https://${Distribution.DomainName}")], "AllowMethods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"], "AllowHeaders": ["authorization", "content-type"], "MaxAge": 300}})
    add("Authorizer", "AWS::ApiGatewayV2::Authorizer", {"ApiId": ref("Api"), "Name": "owner-jwt", "AuthorizerType": "JWT", "IdentitySource": ["$request.header.Authorization"],
        "JwtConfiguration": {"Audience": [ref("Client"), ref("AppClient"), ref("NotesClient")], "Issuer": sub("https://cognito-idp.${AWS::Region}.amazonaws.com/${UserPool}")}})
    add("Stage", "AWS::ApiGatewayV2::Stage", {"ApiId": ref("Api"), "StageName": "$default", "AutoDeploy": True, "DefaultRouteSettings": {"ThrottlingBurstLimit": 20, "ThrottlingRateLimit": 5}})
    for function, handler, timeout, memory in [("ApiFunction", "service.api", 25, 256), ("Worker", "service.worker", 240, 256)]:
        add(function + "Logs", "AWS::Logs::LogGroup", {"LogGroupName": sub("/aws/lambda/${AWS::StackName}-" + function), "RetentionInDays": 14})
        statements = [
            {"Effect": "Allow", "Action": ["logs:CreateLogStream", "logs:PutLogEvents"], "Resource": sub("${" + function + "Logs.Arn}")},
            {"Effect": "Allow", "Action": ["dynamodb:GetItem", "dynamodb:Query", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:DeleteItem", "dynamodb:ConditionCheckItem"], "Resource": att("Table", "Arn")},
            {"Effect": "Allow", "Action": ["s3:GetObject"] if function == "Worker" else ["s3:PutObject", "s3:DeleteObject"], "Resource": sub("${Documents.Arn}/documents/*")},
            {"Effect": "Allow", "Action": ["secretsmanager:GetSecretValue"] if function == "Worker" else ["secretsmanager:PutSecretValue", "secretsmanager:DescribeSecret"], "Resource": ref("OpenAISecret")},
        ]
        statements.append({"Effect": "Allow", "Action": ["s3:PutObject", "s3:DeleteObject"] if function == "Worker" else ["s3:GetObject"], "Resource": sub("${Documents.Arn}/media/*")})
        if function == "ApiFunction":
            statements[1]["Action"].append("dynamodb:BatchGetItem")
            statements.append({"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"], "Resource": sub("${Documents.Arn}/persona-icons/*")})
            statements.append({"Effect": "Allow", "Action": ["lambda:InvokeFunction"], "Resource": sub("arn:${AWS::Partition}:lambda:${AWS::Region}:${AWS::AccountId}:function:${AWS::StackName}-Worker")})
            statements.append({"Effect": "Allow", "Action": ["ce:GetCostAndUsage"], "Resource": "*"})
        if function == "Worker":
            statements[1]["Action"].remove("dynamodb:DeleteItem")
            # 投稿・資料の削除は許可せず、処理済み管理レコードの解放だけを認める。
            statements.append({"Effect": "Allow", "Action": ["dynamodb:DeleteItem"], "Resource": att("Table", "Arn"),
                "Condition": {"ForAllValues:StringLike": {"dynamodb:LeadingKeys": [
                    "DOMAIN_REPORT_PENDING", "DOMAIN_ACTIVE#*", "DOMAIN_TOPIC_OWNER"]}}})
        add(function + "Role", "AWS::IAM::Role", {"AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"}, "Action": "sts:AssumeRole"}]}, "Policies": [{"PolicyName": "scoped-runtime", "PolicyDocument": {"Version": "2012-10-17", "Statement": statements}}]})
        add(function, "AWS::Lambda::Function", {"FunctionName": sub("${AWS::StackName}-" + function), "Runtime": "python3.12", "Handler": handler, "Architectures": ["arm64"],
            "Role": att(function + "Role", "Arn"), "Timeout": timeout, "MemorySize": memory,
            "Code": {"S3Bucket": ref("ArtifactBucket"), "S3Key": {"Fn::If": ["UseApiCodeKey", ref("ApiCodeKey"), ref("CodeKey")]} if function == "ApiFunction" else ref("CodeKey")},
            "Environment": {"Variables": {"WORKSPACE_WORKER_NAME": sub("${AWS::StackName}-Worker"), "COST_ACCOUNT_ID": ref("AWS::AccountId"), "TABLE_NAME": ref("Table"), "DOCUMENT_BUCKET": ref("Documents"), "SECRET_ARN": ref("OpenAISecret"), "ALLOWED_MODELS": ref("AllowedModels"), "NOTES_ROLE_ARN": att("NotesRole", "Arn")}}}, DependsOn=function + "Logs")
    add("WorkerAsync", "AWS::Lambda::EventInvokeConfig", {"FunctionName": ref("Worker"), "Qualifier": "$LATEST", "MaximumRetryAttempts": 0, "MaximumEventAgeInSeconds": 60})
    add("Integration", "AWS::ApiGatewayV2::Integration", {"ApiId": ref("Api"), "IntegrationType": "AWS_PROXY", "IntegrationUri": att("ApiFunction", "Arn"), "PayloadFormatVersion": "2.0", "TimeoutInMillis": 29000})
    add("Route", "AWS::ApiGatewayV2::Route", {"ApiId": ref("Api"), "RouteKey": "ANY /v1/{proxy+}", "Target": sub("integrations/${Integration}"), "AuthorizationType": "JWT", "AuthorizerId": ref("Authorizer"), "AuthorizationScopes": ["secondbrain/admin"]})
    for key, route_key in [("AppMioToolsGet", "GET /v1/app/mio/tools"), ("AppMioToolsPost", "POST /v1/app/mio/tools"), ("AppMioManagement", "GET /v1/app/mio/management"), ("AppMioCheck", "PUT /v1/app/mio/check"), ("AppLetterPut", "PUT /v1/app/letters/{id}"), ("AppProfilesGet", "GET /v1/app/profiles"), ("AppProfilesPost", "POST /v1/app/profiles"), ("AppProfileGet", "GET /v1/app/profiles/{handle}"), ("AppProfilePut", "PUT /v1/app/profiles/{handle}"), ("AppWorkspacePosts", "GET /v1/app/workspace/posts"), ("AppPersonaFollowGet", "GET /v1/app/personas/{id}/follow"), ("AppPersonaFollowPut", "PUT /v1/app/personas/{id}/follow"), ("AppArticles", "GET /v1/app/articles"), ("AppPostImage", "GET /v1/app/post-images/{id}/{index}"), ("AppPersonaImages", "PUT /v1/app/personas/{id}/images"), ("AppCostRefresh", "PUT /v1/app/costs/refresh"), ("AppPostViews", "GET /v1/app/post-views"), ("AppDocuments", "GET /v1/app/documents"), ("AppPersonaSources", "PUT /v1/app/personas/{id}/sources"), ("AppSummary", "GET /v1/app/summary"), ("AppPersonas", "GET /v1/app/personas"), ("AppPersonaPut", "PUT /v1/app/personas/{id}"), ("AppPersonaGet", "GET /v1/app/personas/{id}"), ("AppPosts", "GET /v1/app/posts")]:
        add(key, "AWS::ApiGatewayV2::Route", {"ApiId": ref("Api"), "RouteKey": route_key, "Target": sub("integrations/${Integration}"), "AuthorizationType": "JWT", "AuthorizerId": ref("Authorizer"), "AuthorizationScopes": ["secondbrain/app"]})
    for key, route_key in [("NotesOAuthList", "GET /v1/notes/documents"), ("NotesOAuthPut", "PUT /v1/notes/documents/{id}"), ("NotesOAuthDelete", "DELETE /v1/notes/documents/{id}")]:
        add(key, "AWS::ApiGatewayV2::Route", {"ApiId": ref("Api"), "RouteKey": route_key, "AuthorizationType": "JWT", "AuthorizerId": ref("Authorizer"), "AuthorizationScopes": ["secondbrain/notes"], "Target": sub("integrations/${Integration}")})
    add("NotesRole", "AWS::IAM::Role", {"AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"AWS": ref("NotesTrustedRoleArn")}, "Action": "sts:AssumeRole"}]},
        "Policies": [{"PolicyName": "notes-only", "PolicyDocument": {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "execute-api:Invoke", "Resource": sub("arn:${AWS::Partition}:execute-api:${AWS::Region}:${AWS::AccountId}:${Api}/$default/*/v1/machine/documents*")}]}}]})
    for key, route_key in [("NotesList", "GET /v1/machine/documents"), ("NotesPut", "PUT /v1/machine/documents/{id}"), ("NotesDelete", "DELETE /v1/machine/documents/{id}")]:
        add(key, "AWS::ApiGatewayV2::Route", {"ApiId": ref("Api"), "RouteKey": route_key, "AuthorizationType": "AWS_IAM", "Target": sub("integrations/${Integration}")})
    # ANYの認証より具体的なOPTIONSルートで、ブラウザのpreflightだけを認証対象から外す。
    add("Preflight", "AWS::ApiGatewayV2::Route", {"ApiId": ref("Api"), "RouteKey": "OPTIONS /v1/{proxy+}", "AuthorizationType": "NONE", "Target": sub("integrations/${Integration}")})
    add("ApiPermission", "AWS::Lambda::Permission", {"Action": "lambda:InvokeFunction", "FunctionName": ref("ApiFunction"), "Principal": "apigateway.amazonaws.com", "SourceArn": sub("arn:${AWS::Partition}:execute-api:${AWS::Region}:${AWS::AccountId}:${Api}/*/*/v1/*")})
    add("ScheduleRole", "AWS::IAM::Role", {"AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Service": "scheduler.amazonaws.com"}, "Action": "sts:AssumeRole", "Condition": {"StringEquals": {"aws:SourceAccount": ref("AWS::AccountId")}, "ArnEquals": {"aws:SourceArn": sub("arn:${AWS::Partition}:scheduler:${AWS::Region}:${AWS::AccountId}:schedule-group/default")}}}]},
        "Policies": [{"PolicyName": "invoke-worker", "PolicyDocument": {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "lambda:InvokeFunction", "Resource": att("Worker", "Arn")} ]}}]})
    add("Schedule", "AWS::Scheduler::Schedule", {"Name": sub("${AWS::StackName}-autopost"), "ScheduleExpression": "rate(5 minutes)", "FlexibleTimeWindow": {"Mode": "OFF"}, "State": "ENABLED",
        "Target": {"Arn": att("Worker", "Arn"), "RoleArn": att("ScheduleRole", "Arn"), "Input": '{"scheduledAt":"<aws.scheduler.scheduled-time>"}', "RetryPolicy": {"MaximumRetryAttempts": 0, "MaximumEventAgeInSeconds": 60}}})
    add("BlogSchedule", "AWS::Scheduler::Schedule", {"Name": sub("${AWS::StackName}-daily-blog"), "ScheduleExpression": "cron(0 9-23 * * ? *)", "ScheduleExpressionTimezone": "Asia/Tokyo", "FlexibleTimeWindow": {"Mode": "OFF"}, "State": "ENABLED",
        "Target": {"Arn": att("Worker", "Arn"), "RoleArn": att("ScheduleRole", "Arn"), "Input": '{"kind":"daily-blog","scheduledAt":"<aws.scheduler.scheduled-time>"}', "RetryPolicy": {"MaximumRetryAttempts": 0, "MaximumEventAgeInSeconds": 60}}})
    add("WeeklyNewsSchedule", "AWS::Scheduler::Schedule", {"Name": sub("${AWS::StackName}-weekly-news"), "ScheduleExpression": "cron(0 20 ? * SUN *)", "ScheduleExpressionTimezone": "Asia/Tokyo", "FlexibleTimeWindow": {"Mode": "OFF"}, "State": "ENABLED",
        "Target": {"Arn": att("Worker", "Arn"), "RoleArn": att("ScheduleRole", "Arn"), "Input": '{"kind":"weekly-news","scheduledAt":"<aws.scheduler.scheduled-time>"}', "RetryPolicy": {"MaximumRetryAttempts": 0, "MaximumEventAgeInSeconds": 60}}})
    add("PublicFeedSchedule", "AWS::Scheduler::Schedule", {"Name": sub("${AWS::StackName}-public-feeds"), "ScheduleExpression": "rate(15 minutes)", "FlexibleTimeWindow": {"Mode": "OFF"}, "State": "ENABLED",
        "Target": {"Arn": att("Worker", "Arn"), "RoleArn": att("ScheduleRole", "Arn"), "Input": '{"kind":"public-feeds","scheduledAt":"<aws.scheduler.scheduled-time>"}', "RetryPolicy": {"MaximumRetryAttempts": 0, "MaximumEventAgeInSeconds": 60}}})
    add("NewsSchedule", "AWS::Scheduler::Schedule", {"Name": sub("${AWS::StackName}-news"), "ScheduleExpression": "rate(6 hours)", "FlexibleTimeWindow": {"Mode": "OFF"}, "State": "ENABLED",
        "Target": {"Arn": att("Worker", "Arn"), "RoleArn": att("ScheduleRole", "Arn"), "Input": '{"kind":"news","scheduledAt":"<aws.scheduler.scheduled-time>"}', "RetryPolicy": {"MaximumRetryAttempts": 0, "MaximumEventAgeInSeconds": 60}}})
    return {"AWSTemplateFormatVersion": "2010-09-09", "Description": "SecondBrain single owner backend and administration",
            "Parameters": {"LearningScopesReady": {"Type": "String", "Default": "false", "AllowedValues": ["false", "true"], "Description": "Enable only after Learnleaf resource server scopes are deployed"}, "LearningContentOrigin": {"Type": "String", "Default": "", "AllowedPattern": "(^$|https://[A-Za-z0-9.-]+)"}, "NotesTrustedRoleArn": {"Type": "String", "AllowedPattern": "arn:aws:iam::[0-9]{12}:role/.+"}, "ArtifactBucket": {"Type": "String"}, "CodeKey": {"Type": "String"}, "ApiCodeKey": {"Type": "String", "Default": ""}, "AllowedModels": {"Type": "String", "MinLength": 1, "AllowedPattern": "[a-zA-Z0-9._,-]+"}},
            "Conditions": {"EnableLearningScopes": {"Fn::Equals": [ref("LearningScopesReady"), "true"]}, "UseApiCodeKey": {"Fn::Not": [{"Fn::Equals": [ref("ApiCodeKey"), ""]}]}},
            "Resources": resources, "Outputs": {
                "AdminUrl": {"Value": sub("https://${Distribution.DomainName}/index.html")}, "ApiUrl": {"Value": att("Api", "ApiEndpoint")},
                "NotesClientId": {"Value": ref("NotesClient")}, "AppClientId": {"Value": ref("AppClient")}, "NotesSyncRoleArn": {"Value": att("NotesRole", "Arn")}, "ClientId": {"Value": ref("Client")}, "UserPoolId": {"Value": ref("UserPool")},
                "LoginDomain": {"Value": sub("https://${LoginDomain}.auth.${AWS::Region}.amazoncognito.com")},
                "AssetBucket": {"Value": ref("AdminAssets")}, "DocumentBucket": {"Value": ref("Documents")},
                "TableName": {"Value": ref("Table")}, "DistributionId": {"Value": ref("Distribution")}}}


if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1] / ".build/template.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(template(), indent=2) + "\n")
    print(destination)
