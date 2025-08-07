@echo off
REM FIX Pilot AWS Deployment Script - Fixed Version
setlocal enabledelayedexpansion

echo 🚀 Starting FIX Pilot AWS Deployment (Fixed Version)...

REM Configuration
set APP_NAME=fix-pilot
set REGION=ap-south-1
set CLUSTER_NAME=fix-pilot-cluster
set SERVICE_NAME=fix-pilot-service
set TASK_DEFINITION=fix-pilot-task
set ECR_REPO=fix-pilot

REM Get AWS Account ID
for /f "tokens=*" %%i in ('aws sts get-caller-identity --query Account --output text') do set AWS_ACCOUNT_ID=%%i
set ECR_URI=%AWS_ACCOUNT_ID%.dkr.ecr.%REGION%.amazonaws.com

echo [INFO] AWS Account ID: %AWS_ACCOUNT_ID%
echo [INFO] ECR URI: %ECR_URI%

REM Check prerequisites
echo [INFO] Checking prerequisites...

aws --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] AWS CLI is not installed. Please install it first.
    exit /b 1
)

docker --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker is not installed. Please install it first.
    exit /b 1
)

REM Test Docker
docker ps >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker is not running. Please start Docker Desktop.
    exit /b 1
)

echo [INFO] All prerequisites met!

REM Step 1: Create ECR Repository
echo [INFO] Creating ECR repository...
aws ecr create-repository --repository-name %ECR_REPO% --region %REGION% >nul 2>&1
if errorlevel 1 (
    echo [WARNING] ECR repository already exists
)

REM Step 2: Login to ECR
echo [INFO] Logging into ECR...
aws ecr get-login-password --region %REGION% | docker login --username AWS --password-stdin %ECR_URI%
if errorlevel 1 (
    echo [ERROR] Failed to login to ECR
    exit /b 1
)

REM Step 3: Build Docker image
echo [INFO] Building Docker image...
docker build -t %APP_NAME% .
if errorlevel 1 (
    echo [ERROR] Docker build failed
    exit /b 1
)

REM Step 4: Tag and push to ECR
echo [INFO] Tagging image for ECR...
docker tag %APP_NAME%:latest %ECR_URI%/%ECR_REPO%:latest

echo [INFO] Pushing image to ECR...
docker push %ECR_URI%/%ECR_REPO%:latest
if errorlevel 1 (
    echo [ERROR] Failed to push image to ECR
    exit /b 1
)

REM Step 5: Create ECS Cluster
echo [INFO] Creating ECS cluster...
aws ecs create-cluster --cluster-name %CLUSTER_NAME% --region %REGION% >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Cluster already exists
)

REM Step 6: Create Task Definition
echo [INFO] Creating task definition...
(
echo {
echo     "family": "%TASK_DEFINITION%",
echo     "networkMode": "awsvpc",
echo     "requiresCompatibilities": ["FARGATE"],
echo     "cpu": "512",
echo     "memory": "1024",
echo     "executionRoleArn": "arn:aws:iam::%AWS_ACCOUNT_ID%:role/ecsTaskExecutionRole",
echo     "containerDefinitions": [
echo         {
echo             "name": "%APP_NAME%",
echo             "image": "%ECR_URI%/%ECR_REPO%:latest",
echo             "portMappings": [
echo                 {
echo                     "containerPort": 5000,
echo                     "protocol": "tcp"
echo                 }
echo             ],
echo             "environment": [
echo                 {
echo                     "name": "FLASK_ENV",
echo                     "value": "production"
echo                 },
echo                 {
echo                     "name": "SECRET_KEY",
echo                     "value": "your-super-secret-key-change-this-in-production"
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
echo                 "command": ["CMD-SHELL", "curl -f http://localhost:5000/api/health || exit 1"],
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
if errorlevel 1 (
    echo [ERROR] Failed to register task definition
    echo [INFO] You may need to create the ECS task execution role first
    echo [INFO] Run: aws iam create-role --role-name ecsTaskExecutionRole --assume-role-policy-document file://trust-policy.json
    exit /b 1
)

REM Step 7: Create ECS Service
echo [INFO] Creating ECS service...
aws ecs create-service ^
    --cluster %CLUSTER_NAME% ^
    --service-name %SERVICE_NAME% ^
    --task-definition %TASK_DEFINITION% ^
    --desired-count 1 ^
    --launch-type FARGATE ^
    --network-configuration "awsvpcConfiguration={subnets=[subnet-xxxxxxxxx],securityGroups=[sg-xxxxxxxxx],assignPublicIp=ENABLED}" ^
    --region %REGION% >nul 2>&1

if errorlevel 1 (
    echo [WARNING] Service already exists or failed to create
    echo [INFO] You may need to create VPC, subnets, and security groups first
)

echo.
echo 🎉 Deployment completed!
echo.
echo 📋 Next steps:
echo 1. Create VPC, subnets, and security groups
echo 2. Set up Application Load Balancer
echo 3. Configure ElastiCache Redis
echo 4. Set up RDS PostgreSQL
echo 5. Update environment variables with actual endpoints
echo.
echo 🔗 Monitor your deployment:
echo - ECS Console: https://console.aws.amazon.com/ecs/home?region=%REGION%
echo - ECR Console: https://console.aws.amazon.com/ecr/home?region=%REGION%
echo.
echo Press any key to continue...
pause >nul 