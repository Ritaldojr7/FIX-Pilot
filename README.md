# FIX Pilot - Real-Time Trading Message Analytics

A production-ready, real-time FIX message monitoring and analytics dashboard with WebSocket support, designed for AWS deployment.

## 🚀 Real-Time Features

### WebSocket Real-Time Updates
- **Live Message Broadcasting**: New FIX messages appear instantly across all connected clients
- **Redis-backed Scalability**: Supports multiple server instances with Redis message queue
- **Room-based Messaging**: Organize users into different monitoring rooms
- **Connection Management**: Automatic reconnection and session handling

### Real-Time Analytics
- **Live Counters**: Message type counts, symbol activity, and order statistics
- **Real-time Charts**: Dynamic updates for volume, activity patterns, and trends
- **Performance Metrics**: Fill rates, order sizes, and execution statistics
- **Redis Caching**: Fast analytics with automatic data persistence

### Production-Ready Architecture
- **Horizontal Scaling**: Multiple instances supported via Redis
- **Load Balancer Compatible**: Works with AWS ALB/NLB
- **Health Checks**: Built-in monitoring endpoints
- **Auto-scaling**: CPU-based scaling policies
- **High Availability**: Multi-AZ deployment support

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Load Balancer │    │   Redis Cache   │    │   RDS Database  │
│   (ALB/NLB)     │    │   (ElastiCache) │    │   (PostgreSQL)  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                    ECS Cluster (Fargate)                       │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐            │
│  │   Instance  │  │   Instance  │  │   Instance  │            │
│  │     1       │  │     2       │  │     N       │            │
│  └─────────────┘  └─────────────┘  └─────────────┘            │
└─────────────────────────────────────────────────────────────────┘
```

## 🛠️ Technology Stack

- **Backend**: Flask + Flask-SocketIO + Eventlet
- **Real-time**: Socket.IO with Redis adapter
- **Database**: PostgreSQL (RDS) + Redis (ElastiCache)
- **Deployment**: Docker + ECS Fargate
- **Load Balancing**: Application Load Balancer
- **Monitoring**: CloudWatch + Health Checks

## 📦 Installation & Setup

### Local Development

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd FIX-Pilot
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up Redis** (using Docker)
   ```bash
   docker run -d -p 6379:6379 redis:7-alpine
   ```

4. **Run the application**
   ```bash
   python app.py
   ```

### Docker Deployment

1. **Build and run with Docker Compose**
   ```bash
   docker-compose up -d
   ```

2. **Access the application**
   - Web Interface: http://localhost
   - API Health Check: http://localhost/api/health

## ☁️ AWS Deployment

### Prerequisites
- AWS CLI configured
- Docker installed
- ECS permissions

### Quick Deployment

1. **Run the deployment script**
   ```bash
   chmod +x deploy.sh
   ./deploy.sh
   ```

2. **Configure environment variables**
   ```bash
   export REDIS_URL=redis://your-elasticache-endpoint:6379/0
   export SQLALCHEMY_DATABASE_URI=postgresql://user:pass@your-rds-endpoint:5432/fixdb
   export SECRET_KEY=your-super-secret-key
   ```

### Manual AWS Setup

1. **Create ElastiCache Redis Cluster**
   ```bash
   aws elasticache create-replication-group \
     --replication-group-id fix-pilot-redis \
     --replication-group-description "FIX Pilot Redis" \
     --node-group-id fix-pilot-redis-001 \
     --node-group-availability-zones us-east-1a \
     --num-node-groups 1 \
     --replicas-per-node-group 1 \
     --cache-node-type cache.t3.micro
   ```

2. **Create RDS PostgreSQL Instance**
   ```bash
   aws rds create-db-instance \
     --db-instance-identifier fix-pilot-db \
     --db-instance-class db.t3.micro \
     --engine postgres \
     --master-username fixuser \
     --master-user-password fixpassword \
     --allocated-storage 20
   ```

3. **Deploy to ECS**
   ```bash
   # Build and push Docker image
   docker build -t fix-pilot .
   aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com
   docker tag fix-pilot:latest $AWS_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/fix-pilot:latest
   docker push $AWS_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/fix-pilot:latest
   ```

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379/0` |
| `SQLALCHEMY_DATABASE_URI` | Database connection string | `sqlite:///fixdb.sqlite3` |
| `SECRET_KEY` | Flask secret key | `supersecretkey` |
| `MAIL_SERVER` | SMTP server | `smtp.gmail.com` |
| `MAIL_PORT` | SMTP port | `587` |
| `MAIL_USE_TLS` | Use TLS for email | `True` |
| `MAIL_USERNAME` | Email username | - |
| `MAIL_PASSWORD` | Email password | - |

### Redis Configuration

The application uses Redis for:
- **Message Queue**: Socket.IO message broadcasting across instances
- **Session Storage**: User session management
- **Analytics Cache**: Real-time counters and statistics
- **Recent Messages**: Last 1000 messages for new connections

### Scaling Configuration

- **Auto-scaling**: CPU-based scaling (70% threshold)
- **Min/Max Instances**: 1-10 instances
- **Health Checks**: 30-second intervals
- **Load Balancer**: Application Load Balancer with WebSocket support

## 📊 API Endpoints

### Real-Time Endpoints

- `GET /api/health` - Health check for load balancers
- `GET /api/analytics` - Real-time analytics data
- `GET /api/messages/recent` - Recent messages from Redis
- `WebSocket /socket.io/` - Real-time message streaming

### WebSocket Events

- `connect` - Client connection
- `disconnect` - Client disconnection
- `new_message` - New FIX message broadcast
- `join_room` - Join monitoring room
- `leave_room` - Leave monitoring room

## 🔍 Monitoring & Observability

### Health Checks
- Application health: `/api/health`
- Redis connectivity
- Database connectivity
- Socket.IO status

### CloudWatch Metrics
- CPU utilization
- Memory usage
- Request count
- Error rate
- WebSocket connections

### Logging
- Structured logging with Loguru
- JSON format for CloudWatch
- Rotation and retention policies
- Error tracking and alerting

## 🚀 Performance Optimization

### Real-Time Optimizations
- **Redis Caching**: Fast message storage and retrieval
- **WebSocket Compression**: Reduced bandwidth usage
- **Connection Pooling**: Efficient database connections
- **Background Processing**: Non-blocking message processing

### Scaling Strategies
- **Horizontal Scaling**: Multiple ECS instances
- **Load Balancing**: ALB with WebSocket support
- **Auto-scaling**: CPU and memory-based scaling
- **Database Scaling**: RDS read replicas

## 🔒 Security

### Network Security
- VPC isolation
- Security groups
- SSL/TLS encryption
- WAF protection

### Application Security
- Input validation
- SQL injection prevention
- XSS protection
- CSRF protection
- Rate limiting

## 📈 Real-Time Analytics Features

### Live Dashboards
- **Message Volume**: Real-time order flow visualization
- **Symbol Activity**: Top trading symbols
- **Order Status**: Fill rates and execution statistics
- **Performance Metrics**: Latency and throughput

### Data Persistence
- **Redis**: Hot data (7-day TTL)
- **PostgreSQL**: Historical data
- **Backup Strategy**: Automated backups
- **Data Retention**: Configurable policies

## 🛠️ Troubleshooting

### Common Issues

1. **WebSocket Connection Issues**
   - Check load balancer WebSocket support
   - Verify Redis connectivity
   - Check CORS configuration

2. **Performance Issues**
   - Monitor Redis memory usage
   - Check database connection pool
   - Review auto-scaling policies

3. **Deployment Issues**
   - Verify ECS task definition
   - Check security group rules
   - Validate environment variables

### Debug Commands

```bash
# Check Redis connectivity
redis-cli ping

# Check application health
curl http://localhost:5000/api/health

# Monitor WebSocket connections
docker logs fix-pilot-app

# Check ECS service status
aws ecs describe-services --cluster fix-pilot-cluster --services fix-pilot-service
```

## 📚 Additional Resources

- [Socket.IO Documentation](https://socket.io/docs/)
- [Flask-SocketIO Guide](https://flask-socketio.readthedocs.io/)
- [AWS ECS Documentation](https://docs.aws.amazon.com/ecs/)
- [Redis Documentation](https://redis.io/documentation)

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📄 License

   GNU GENERAL PUBLIC LICENSE (Version 3, 29 June 2007)

 Copyright (C) 2007 Free Software Foundation, Inc. <https://fsf.org/>
 Everyone is permitted to copy and distribute verbatim copies
 of this license document, but changing it is not allowed.
