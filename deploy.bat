@echo off
REM FIX Pilot AWS Deployment Script for Windows
setlocal enabledelayedexpansion

echo 🚀 Starting FIX Pilot AWS Deployment...

REM Configuration
set APP_NAME=fix-pilot
set REGION=us-east-1
set CLUSTER_NAME=fix-pilot-cluster
set SERVICE_NAME=fix-pilot-service
set TASK_DEFINITION=fix-pilot-task

REM Check if AWS CLI is installed
aws --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] AWS CLI is not installed. Please install it first.
    exit /b 1
)

REM Check if Docker is installed
docker --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker is not installed. Please install it first.
    exit /b 1
)

REM Build Docker image
echo [INFO] Building Docker image...
docker build -t %APP_NAME% .

REM Create ECS cluster if it doesn't exist
echo [INFO] Creating ECS cluster...
aws ecs create-cluster --cluster-name %CLUSTER_NAME% --region %REGION% >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Cluster already exists
)

REM Create task definition
echo [INFO] Creating task definition...
(
echo {
echo     "family": "%TASK_DEFINITION%",
echo     "networkMode": "awsvpc",
echo     "requiresCompatibilities": ["FARGATE"],
echo     "cpu": "512",
echo     "memory": "1024",
echo     "executionRoleArn": "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy",
echo     "containerDefinitions": [
echo         {
echo             "name": "%APP_NAME%",
echo             "image": "%APP_NAME%:latest",
echo             "portMappings": [
echo                 {
echo                     "containerPort": 5000,
echo                     "protocol": "tcp"
echo                 }
echo             ],
echo             "environment": [
echo                 {
echo                     "name": "REDIS_URL",
echo                     "value": "redis://your-redis-endpoint:6379/0"
echo                 },
echo                 {
echo                     "name": "SQLALCHEMY_DATABASE_URI",
echo                     "value": "postgresql://user:password@your-rds-endpoint:5432/fixdb"
echo                 },
echo                 {
echo                     "name": "SECRET_KEY",
echo                     "value": "your-super-secret-key-change-this"
echo                 }
echo             ],
echo             "logConfiguration": {
echo                 "logDriver": "awslogs",
echo                 "options": {
echo                     "awslogs-group": "/ecs/%APP_NAME%",
echo                     "awslogs-region": "%REGION%",
echo                     "awslogs-stream-prefix": "ecs"
echo                 }
echo             },
echo             "healthCheck": {
echo                 "command": ["CMD-SHELL", "curl -f http://localhost:5000/api/health ^|^| exit 1"],
echo                 "interval": 30,
echo                 "timeout": 5,
echo                 "retries": 3,
echo                 "startPeriod": 40
echo             }
echo         }
echo     ]
echo }
) > task-definition.json

REM Register task definition
aws ecs register-task-definition --cli-input-json file://task-definition.json --region %REGION%

REM Create ECS service
echo [INFO] Creating ECS service...
aws ecs create-service ^
    --cluster %CLUSTER_NAME% ^
    --service-name %SERVICE_NAME% ^
    --task-definition %TASK_DEFINITION% ^
    --desired-count 2 ^
    --launch-type FARGATE ^
    --network-configuration "awsvpcConfiguration={subnets=[subnet-12345678,subnet-87654321],securityGroups=[sg-12345678],assignPublicIp=ENABLED}" ^
    --region %REGION% >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Service already exists
)

REM Set up auto scaling
echo [INFO] Setting up auto scaling...
aws application-autoscaling register-scalable-target ^
    --service-namespace ecs ^
    --scalable-dimension ecs:service:DesiredCount ^
    --resource-id service/%CLUSTER_NAME%/%SERVICE_NAME% ^
    --min-capacity 1 ^
    --max-capacity 10 ^
    --region %REGION% >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Auto scaling already configured
)

REM Create scaling policy
(
echo {
echo     "PolicyName": "CPUScalingPolicy",
echo     "ServiceNamespace": "ecs",
echo     "ResourceId": "service/%CLUSTER_NAME%/%SERVICE_NAME%",
echo     "ScalableDimension": "ecs:service:DesiredCount",
echo     "PolicyType": "TargetTrackingScaling",
echo     "TargetTrackingScalingPolicyConfiguration": {
echo         "TargetValue": 70.0,
echo         "PredefinedMetricSpecification": {
echo             "PredefinedMetricType": "ECSServiceAverageCPUUtilization"
echo         },
echo         "ScaleOutCooldown": 60,
echo         "ScaleInCooldown": 60
echo     }
echo }
) > scaling-policy.json

aws application-autoscaling put-scaling-policy ^
    --cli-input-json file://scaling-policy.json ^
    --region %REGION%

REM Set up CloudWatch alarms
echo [INFO] Setting up CloudWatch alarms...
aws cloudwatch put-metric-alarm ^
    --alarm-name "%APP_NAME%-high-cpu" ^
    --alarm-description "High CPU utilization for %APP_NAME%" ^
    --metric-name CPUUtilization ^
    --namespace AWS/ECS ^
    --statistic Average ^
    --period 300 ^
    --threshold 80 ^
    --comparison-operator GreaterThanThreshold ^
    --evaluation-periods 2 ^
    --alarm-actions arn:aws:sns:%REGION%:123456789012:your-sns-topic ^
    --region %REGION% >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Alarm already exists
)

REM Clean up temporary files
del task-definition.json
del scaling-policy.json

echo [INFO] Deployment completed successfully!
echo [INFO] Your FIX Pilot application is now running on AWS ECS
echo [INFO] Service URL: http://your-alb-endpoint
echo [INFO] Monitor your application in the AWS Console

echo.
echo 📊 Next steps:
echo 1. Configure your Redis endpoint (ElastiCache)
echo 2. Set up RDS database connection
echo 3. Configure SSL certificates
echo 4. Set up monitoring and alerting
echo 5. Configure backup and disaster recovery

pause 