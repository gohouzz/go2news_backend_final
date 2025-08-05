# AWS EC2 Deployment Guide for Go2News Backend

## Prerequisites

1. **AWS Account** with EC2 access
2. **EC2 Instance** (Ubuntu 20.04 LTS recommended)
3. **Security Group** configured for your application
4. **Domain Name** (optional, for production)
5. **SSL Certificate** (optional, for HTTPS)

## Step 1: Launch EC2 Instance

### 1.1 Create EC2 Instance
```bash
# Recommended specifications:
# - Instance Type: t3.medium or t3.large
# - OS: Ubuntu 20.04 LTS
# - Storage: 20GB GP2
# - Security Group: Configure ports 22 (SSH), 80 (HTTP), 443 (HTTPS)
```

### 1.2 Configure Security Group
- **SSH (Port 22)**: Your IP only
- **HTTP (Port 80)**: 0.0.0.0/0
- **HTTPS (Port 443)**: 0.0.0.0/0
- **Custom TCP (Port 5000)**: 0.0.0.0/0 (for Flask development)

## Step 2: Connect to EC2 Instance

```bash
# Download your key pair and connect
chmod 400 your-key-pair.pem
ssh -i your-key-pair.pem ubuntu@your-ec2-public-ip
```

## Step 3: Install Dependencies

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python and pip
sudo apt install python3 python3-pip python3-venv -y

# Install PostgreSQL (if using local database)
sudo apt install postgresql postgresql-contrib -y

# Install Nginx (for reverse proxy)
sudo apt install nginx -y

# Install Git
sudo apt install git -y

# Install additional dependencies
sudo apt install build-essential python3-dev libpq-dev -y
```

## Step 4: Clone and Setup Application

```bash
# Clone your repository
git clone https://github.com/gohouzz/go2news_backend_auto_api_to_data.git
cd go2news_backend_auto_api_to_data

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt
```

## Step 5: Environment Configuration

### 5.1 Create Environment File
```bash
# Create .env file
nano .env
```

Add the following configuration:
```env
# Flask Configuration
FLASK_APP=app.py
FLASK_ENV=production
SECRET_KEY=your-secret-key-here

# Database Configuration (if using local PostgreSQL)
DATABASE_URL=postgresql://username:password@localhost:5432/go2news

# External API Keys
NEWSDATA_API_KEY=your-newsdata-api-key

# SSH Tunnel Configuration (if using remote database)
SSH_HOST=your-ssh-host
SSH_USERNAME=ubuntu
SSH_PKEY_PATH=/path/to/your/key.pem
DB_HOST=your-database-host
DB_PORT=5432
DB_NAME=go2news
DB_USER=postgres
DB_PASSWORD=your-database-password
```

### 5.2 Update secure_db.py for Production
```python
# Update the SSH configuration in secure_db.py
self.ssh_config = {
    'ssh_host': 'your-ec2-instance-ip',
    'ssh_username': 'ubuntu',
    'ssh_pkey': '/path/to/your/key.pem',
    'remote_bind_host': 'your-rds-endpoint',
    'remote_bind_port': 5432,
    'local_bind_host': '127.0.0.1',
    'local_bind_port': 5433
}
```

## Step 6: Database Setup

### Option A: Local PostgreSQL
```bash
# Start PostgreSQL service
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Create database and user
sudo -u postgres psql
CREATE DATABASE go2news;
CREATE USER go2news_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE go2news TO go2news_user;
\q

# Run migrations
python migrate.py
```

### Option B: AWS RDS (Recommended for Production)
1. Create RDS PostgreSQL instance
2. Update database configuration in `.env`
3. Run migrations: `python migrate.py`

## Step 7: Configure Nginx

### 7.1 Create Nginx Configuration
```bash
sudo nano /etc/nginx/sites-available/go2news
```

Add the following configuration:
```nginx
server {
    listen 80;
    server_name your-domain.com www.your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static {
        alias /path/to/your/static/files;
    }
}
```

### 7.2 Enable Site
```bash
sudo ln -s /etc/nginx/sites-available/go2news /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

## Step 8: Setup Systemd Service

### 8.1 Create Service File
```bash
sudo nano /etc/systemd/system/go2news.service
```

Add the following configuration:
```ini
[Unit]
Description=Go2News Flask Application
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/go2news_backend_auto_api_to_data
Environment="PATH=/home/ubuntu/go2news_backend_auto_api_to_data/venv/bin"
ExecStart=/home/ubuntu/go2news_backend_auto_api_to_data/venv/bin/gunicorn --workers 3 --bind 127.0.0.1:8000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```

### 8.2 Enable and Start Service
```bash
sudo systemctl daemon-reload
sudo systemctl enable go2news
sudo systemctl start go2news
sudo systemctl status go2news
```

## Step 9: SSL Certificate (Optional but Recommended)

### 9.1 Install Certbot
```bash
sudo apt install certbot python3-certbot-nginx -y
```

### 9.2 Obtain SSL Certificate
```bash
sudo certbot --nginx -d your-domain.com -d www.your-domain.com
```

## Step 10: Monitoring and Logs

### 10.1 View Application Logs
```bash
# View service logs
sudo journalctl -u go2news -f

# View Nginx logs
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

### 10.2 Monitor Application
```bash
# Check if application is running
curl http://localhost:8000/health

# Check Nginx status
sudo systemctl status nginx
```

## Step 11: Deployment Script

Create a deployment script for easy updates:

```bash
#!/bin/bash
# deploy.sh

echo "Starting deployment..."

# Pull latest changes
git pull origin main

# Activate virtual environment
source venv/bin/activate

# Install/update dependencies
pip install -r requirements.txt

# Run database migrations
python migrate.py

# Restart service
sudo systemctl restart go2news

echo "Deployment completed!"
```

Make it executable:
```bash
chmod +x deploy.sh
```

## Step 12: Environment-Specific Configurations

### Development vs Production
- **Development**: Use `FLASK_ENV=development`
- **Production**: Use `FLASK_ENV=production`

### Database Configuration
- **Local**: Use local PostgreSQL
- **Production**: Use AWS RDS with proper security groups

### Security Considerations
1. Use strong passwords
2. Configure firewall rules
3. Enable AWS CloudWatch monitoring
4. Set up automated backups
5. Use AWS Secrets Manager for sensitive data

## Troubleshooting

### Common Issues:

1. **Port already in use**:
   ```bash
   sudo netstat -tulpn | grep :8000
   sudo kill -9 <PID>
   ```

2. **Permission denied**:
   ```bash
   sudo chown -R ubuntu:ubuntu /home/ubuntu/go2news_backend_auto_api_to_data
   ```

3. **Database connection issues**:
   - Check security groups
   - Verify database credentials
   - Test SSH tunnel connectivity

4. **Nginx configuration errors**:
   ```bash
   sudo nginx -t
   sudo systemctl restart nginx
   ```

## Performance Optimization

1. **Gunicorn Workers**: Adjust based on CPU cores
2. **Database Connection Pooling**: Configure in SQLAlchemy
3. **Caching**: Implement Redis for caching
4. **CDN**: Use CloudFront for static assets
5. **Load Balancing**: Use Application Load Balancer for high traffic

## Backup Strategy

1. **Database Backups**: Enable automated RDS snapshots
2. **Application Backups**: Use Git for version control
3. **Configuration Backups**: Backup configuration files
4. **Monitoring**: Set up CloudWatch alarms

## Security Checklist

- [ ] Configure security groups properly
- [ ] Use strong passwords and keys
- [ ] Enable AWS CloudTrail
- [ ] Set up VPC with private subnets
- [ ] Use IAM roles instead of access keys
- [ ] Enable encryption at rest and in transit
- [ ] Regular security updates
- [ ] Monitor access logs

## Cost Optimization

1. **EC2**: Use reserved instances for predictable workloads
2. **RDS**: Use reserved instances for databases
3. **Storage**: Use appropriate storage classes
4. **Monitoring**: Set up billing alerts
5. **Auto Scaling**: Implement for variable traffic

This deployment guide provides a comprehensive approach to deploying your Flask application on AWS EC2 with proper security, monitoring, and scalability considerations. 