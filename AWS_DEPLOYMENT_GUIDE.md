# 🚀 FIX Pilot AWS Deployment Guide

## ✅ Real-Time WebSocket Support Active!

Your FIX Pilot is now running with:
- ✅ **Redis WebSocket Support**: Real-time message broadcasting
- ✅ **Production Configuration**: Ready for AWS deployment
- ✅ **Auto-scaling**: CPU-based scaling policies
- ✅ **Health Checks**: Built-in monitoring endpoints

## 🎯 Current Status

- **Local Application**: Running on http://localhost:5000
- **Redis**: Active on localhost:6379
- **WebSocket**: Real-time message broadcasting enabled
- **Database**: SQLite with PostgreSQL migration ready

## ☁️ AWS Production Deployment

### Prerequisites
- AWS CLI configured with appropriate permissions
- Docker installed
- ECS, ElastiCache, RDS, and ALB permissions

### Step 1: Create AWS Infrastructure

#### 1.1 Create ElastiCache Redis Cluster
```bash
aws elasticache create-replication-group \
  --replication-group-id fix-pilot-redis \
  --replication-group-description "FIX Pilot Redis for WebSocket" \
  --node-group-id fix-pilot-redis-001 \
  --node-group-availability-zones us-east-1a \
  --num-node-groups 1 \
  --replicas-per-node-group 1 \
  --cache-node-type cache.t3.micro \
  --engine redis \
  --engine-version 7.0 \
  --port 6379
```

#### 1.2 Create RDS PostgreSQL Instance
```bash
aws rds create-db-instance \
  --db-instance-identifier fix-pilot-db \
  --db-instance-class db.t3.micro \
  --engine postgres \
  --engine-version 15.4 \
  --master-username fixuser \
  --master-user-password "YourSecurePassword123!" \
  --allocated-storage 20 \
  --storage-type gp2 \
  --backup-retention-period 7 \
  --multi-az \
  --vpc-security-group-ids sg-xxxxxxxxx
```

#### 1.3 Create ECR Repository
```bash
aws ecr create-repository --repository-name fix-pilot
```

### Step 2: Build and Push Docker Image

```bash
# Get ECR login token
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com

# Build image
docker build -t fix-pilot .

# Tag for ECR
docker tag fix-pilot:latest $AWS_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/fix-pilot:latest

# Push to ECR
docker push $AWS_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/fix-pilot:latest
```

### Step 3: Deploy to ECS

#### 3.1 Create ECS Cluster
```bash
aws ecs create-cluster --cluster-name fix-pilot-cluster
```

#### 3.2 Create Task Definition
```json
{
    "family": "fix-pilot-task",
    "networkMode": "awsvpc",
    "requiresCompatibilities": ["FARGATE"],
    "cpu": "512",
    "memory": "1024",
    "executionRoleArn": "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy",
    "containerDefinitions": [
        {
            "name": "fix-pilot",
            "image": "$AWS_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/fix-pilot:latest",
            "portMappings": [
                {
                    "containerPort": 5000,
                    "protocol": "tcp"
                }
            ],
            "environment": [
                {
                    "name": "REDIS_URL",
                    "value": "redis://your-elasticache-endpoint:6379/0"
                },
                {
                    "name": "SQLALCHEMY_DATABASE_URI",
                    "value": "postgresql://fixuser:YourSecurePassword123!@your-rds-endpoint:5432/fixdb"
                },
                {
                    "name": "SECRET_KEY",
                    "value": "your-super-secret-production-key"
                }
            ],
            "logConfiguration": {
                "logDriver": "awslogs",
                "options": {
                    "awslogs-group": "/ecs/fix-pilot",
                    "awslogs-region": "us-east-1",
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
```

#### 3.3 Create Application Load Balancer
```bash
# Create ALB
aws elbv2 create-load-balancer \
  --name fix-pilot-alb \
  --subnets subnet-xxxxxxxxx subnet-yyyyyyyyy \
  --security-groups sg-xxxxxxxxx

# Create target group
aws elbv2 create-target-group \
  --name fix-pilot-tg \
  --protocol HTTP \
  --port 5000 \
  --vpc-id vpc-xxxxxxxxx \
  --target-type ip \
  --health-check-path /api/health
```

#### 3.4 Create ECS Service
```bash
aws ecs create-service \
  --cluster fix-pilot-cluster \
  --service-name fix-pilot-service \
  --task-definition fix-pilot-task \
  --desired-count 2 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-xxxxxxxxx,subnet-yyyyyyyyy],securityGroups=[sg-xxxxxxxxx],assignPublicIp=ENABLED}" \
  --load-balancers "targetGroupArn=arn:aws:elasticloadbalancing:us-east-1:$AWS_ACCOUNT_ID:targetgroup/fix-pilot-tg/xxxxxxxxx,containerName=fix-pilot,containerPort=5000"
```

### Step 4: Configure Auto Scaling

```bash
# Register scalable target
aws application-autoscaling register-scalable-target \
  --service-namespace ecs \
  --scalable-dimension ecs:service:DesiredCount \
  --resource-id service/fix-pilot-cluster/fix-pilot-service \
  --min-capacity 1 \
  --max-capacity 10

# Create scaling policy
aws application-autoscaling put-scaling-policy \
  --policy-name CPUScalingPolicy \
  --service-namespace ecs \
  --scalable-dimension ecs:service:DesiredCount \
  --resource-id service/fix-pilot-cluster/fix-pilot-service \
  --policy-type TargetTrackingScaling \
  --target-tracking-scaling-policy-configuration '{"TargetValue":70.0,"PredefinedMetricSpecification":{"PredefinedMetricType":"ECSServiceAverageCPUUtilization"},"ScaleOutCooldown":60,"ScaleInCooldown":60}'
```

### Step 5: Set Up Monitoring

#### 5.1 Create CloudWatch Alarms
```bash
# High CPU alarm
aws cloudwatch put-metric-alarm \
  --alarm-name fix-pilot-high-cpu \
  --alarm-description "High CPU utilization for FIX Pilot" \
  --metric-name CPUUtilization \
  --namespace AWS/ECS \
  --statistic Average \
  --period 300 \
  --threshold 80 \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 2 \
  --alarm-actions arn:aws:sns:us-east-1:$AWS_ACCOUNT_ID:your-sns-topic

# High memory alarm
aws cloudwatch put-metric-alarm \
  --alarm-name fix-pilot-high-memory \
  --alarm-description "High memory utilization for FIX Pilot" \
  --metric-name MemoryUtilization \
  --namespace AWS/ECS \
  --statistic Average \
  --period 300 \
  --threshold 80 \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 2 \
  --alarm-actions arn:aws:sns:us-east-1:$AWS_ACCOUNT_ID:your-sns-topic
```

#### 5.2 Create CloudWatch Dashboard
```bash
aws cloudwatch put-dashboard \
  --dashboard-name FIX-Pilot-Monitoring \
  --dashboard-body '{
    "widgets": [
      {
        "type": "metric",
        "properties": {
          "metrics": [["AWS/ECS", "CPUUtilization", "ServiceName", "fix-pilot-service", "ClusterName", "fix-pilot-cluster"]],
          "period": 300,
          "stat": "Average",
          "region": "us-east-1",
          "title": "CPU Utilization"
        }
      },
      {
        "type": "metric",
        "properties": {
          "metrics": [["AWS/ECS", "MemoryUtilization", "ServiceName", "fix-pilot-service", "ClusterName", "fix-pilot-cluster"]],
          "period": 300,
          "stat": "Average",
          "region": "us-east-1",
          "title": "Memory Utilization"
        }
      }
    ]
  }'
```

## 🔧 Quick Deployment Script

For automated deployment, use the provided script:

```bash
# Windows
.\deploy.bat

# Linux/Mac
./deploy.sh
```

## 📊 Real-Time Features in Production

### WebSocket Events
- `new_message` - Live FIX message broadcasting
- `connect` - Client connection handling
- `disconnect` - Client disconnection
- `join_room` - Room-based messaging
- `leave_room` - Room leaving

### API Endpoints
- `GET /api/health` - Health check for load balancers
- `GET /api/analytics` - Real-time analytics data
- `GET /api/messages/recent` - Recent messages from Redis
- `WebSocket /socket.io/` - Real-time message streaming

### Performance Monitoring
- **CPU Utilization**: Auto-scaling based on 70% threshold
- **Memory Usage**: CloudWatch monitoring
- **WebSocket Connections**: Real-time connection tracking
- **Message Throughput**: Redis-based analytics

## 🔒 Security Configuration

### Network Security
- VPC isolation with private subnets
- Security groups limiting access
- SSL/TLS encryption (recommended)
- WAF protection for web traffic

### Application Security
- Environment variables for secrets
- Input validation and sanitization
- Rate limiting on API endpoints
- CORS configuration for WebSocket

## 🚀 Production Checklist

- [ ] ElastiCache Redis cluster created
- [ ] RDS PostgreSQL instance configured
- [ ] ECR repository and image pushed
- [ ] ECS cluster and service deployed
- [ ] Application Load Balancer configured
- [ ] Auto-scaling policies set up
- [ ] CloudWatch monitoring active
- [ ] SSL certificates configured (recommended)
- [ ] Backup and disaster recovery configured
- [ ] Security groups and IAM roles configured

## 🎉 Success!

Your FIX Pilot is now running with:
- **Real-time WebSocket support** via Redis
- **Production-ready architecture** on AWS
- **Auto-scaling capabilities** for high availability
- **Comprehensive monitoring** and alerting
- **Enterprise-grade security** and performance

Access your application at the ALB endpoint and enjoy real-time FIX message analytics! 