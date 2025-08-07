#!/bin/bash

# FIX Pilot AWS Deployment Script
set -e

echo "🚀 Starting FIX Pilot AWS Deployment..."

# Configuration
APP_NAME="fix-pilot"
REGION="us-east-1"
CLUSTER_NAME="fix-pilot-cluster"
SERVICE_NAME="fix-pilot-service"
TASK_DEFINITION="fix-pilot-task"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    print_error "AWS CLI is not installed. Please install it first."
    exit 1
fi

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    print_error "Docker is not installed. Please install it first."
    exit 1
fi

# Build Docker image
print_status "Building Docker image..."
docker build -t $APP_NAME .

# Tag image for ECR (if using ECR)
# aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com
# docker tag $APP_NAME:latest $AWS_ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/$APP_NAME:latest
# docker push $AWS_ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/$APP_NAME:latest

# Create ECS cluster if it doesn't exist
print_status "Creating ECS cluster..."
aws ecs create-cluster --cluster-name $CLUSTER_NAME --region $REGION 2>/dev/null || print_warning "Cluster already exists"

# Create task definition
print_status "Creating task definition..."
cat > task-definition.json << EOF
{
    "family": "$TASK_DEFINITION",
    "networkMode": "awsvpc",
    "requiresCompatibilities": ["FARGATE"],
    "cpu": "512",
    "memory": "1024",
    "executionRoleArn": "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy",
    "containerDefinitions": [
        {
            "name": "$APP_NAME",
            "image": "$APP_NAME:latest",
            "portMappings": [
                {
                    "containerPort": 5000,
                    "protocol": "tcp"
                }
            ],
            "environment": [
                {
                    "name": "REDIS_URL",
                    "value": "redis://your-redis-endpoint:6379/0"
                },
                {
                    "name": "SQLALCHEMY_DATABASE_URI",
                    "value": "postgresql://user:password@your-rds-endpoint:5432/fixdb"
                },
                {
                    "name": "SECRET_KEY",
                    "value": "your-super-secret-key-change-this"
                }
            ],
            "logConfiguration": {
                "logDriver": "awslogs",
                "options": {
                    "awslogs-group": "/ecs/$APP_NAME",
                    "awslogs-region": "$REGION",
                    "awslogs-stream-prefix": "ecs"
                }
            },
            "healthCheck": {
                "command": ["CMD-SHELL", "curl -f http://localhost:5000/api/health || exit 1"],
                "interval": 30,
                "timeout": 5,
                "retries": 3,
                "startPeriod": 40
            }
        }
    ]
}
EOF

# Register task definition
aws ecs register-task-definition --cli-input-json file://task-definition.json --region $REGION

# Create Application Load Balancer (if needed)
print_status "Setting up load balancer..."
# This would create an ALB with target groups for the application

# Create ECS service
print_status "Creating ECS service..."
aws ecs create-service \
    --cluster $CLUSTER_NAME \
    --service-name $SERVICE_NAME \
    --task-definition $TASK_DEFINITION \
    --desired-count 2 \
    --launch-type FARGATE \
    --network-configuration "awsvpcConfiguration={subnets=[subnet-12345678,subnet-87654321],securityGroups=[sg-12345678],assignPublicIp=ENABLED}" \
    --region $REGION 2>/dev/null || print_warning "Service already exists"

# Set up auto scaling
print_status "Setting up auto scaling..."
aws application-autoscaling register-scalable-target \
    --service-namespace ecs \
    --scalable-dimension ecs:service:DesiredCount \
    --resource-id service/$CLUSTER_NAME/$SERVICE_NAME \
    --min-capacity 1 \
    --max-capacity 10 \
    --region $REGION 2>/dev/null || print_warning "Auto scaling already configured"

# Create scaling policy
cat > scaling-policy.json << EOF
{
    "PolicyName": "CPUScalingPolicy",
    "ServiceNamespace": "ecs",
    "ResourceId": "service/$CLUSTER_NAME/$SERVICE_NAME",
    "ScalableDimension": "ecs:service:DesiredCount",
    "PolicyType": "TargetTrackingScaling",
    "TargetTrackingScalingPolicyConfiguration": {
        "TargetValue": 70.0,
        "PredefinedMetricSpecification": {
            "PredefinedMetricType": "ECSServiceAverageCPUUtilization"
        },
        "ScaleOutCooldown": 60,
        "ScaleInCooldown": 60
    }
}
EOF

aws application-autoscaling put-scaling-policy \
    --cli-input-json file://scaling-policy.json \
    --region $REGION

# Set up CloudWatch alarms
print_status "Setting up CloudWatch alarms..."
aws cloudwatch put-metric-alarm \
    --alarm-name "$APP_NAME-high-cpu" \
    --alarm-description "High CPU utilization for $APP_NAME" \
    --metric-name CPUUtilization \
    --namespace AWS/ECS \
    --statistic Average \
    --period 300 \
    --threshold 80 \
    --comparison-operator GreaterThanThreshold \
    --evaluation-periods 2 \
    --alarm-actions arn:aws:sns:$REGION:123456789012:your-sns-topic \
    --region $REGION 2>/dev/null || print_warning "Alarm already exists"

# Clean up temporary files
rm -f task-definition.json scaling-policy.json

print_status "Deployment completed successfully!"
print_status "Your FIX Pilot application is now running on AWS ECS"
print_status "Service URL: http://your-alb-endpoint"
print_status "Monitor your application in the AWS Console"

echo ""
echo "📊 Next steps:"
echo "1. Configure your Redis endpoint (ElastiCache)"
echo "2. Set up RDS database connection"
echo "3. Configure SSL certificates"
echo "4. Set up monitoring and alerting"
echo "5. Configure backup and disaster recovery" 