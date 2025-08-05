#!/bin/bash

# Go2News Backend Deployment Script for AWS EC2
# This script automates the deployment process

set -e  # Exit on any error

echo "🚀 Starting Go2News Backend Deployment..."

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

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   print_error "This script should not be run as root"
   exit 1
fi

# Update system packages
print_status "Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install required packages
print_status "Installing required packages..."
sudo apt install -y python3 python3-pip python3-venv nginx git build-essential python3-dev libpq-dev

# Install PostgreSQL if not already installed
if ! command -v psql &> /dev/null; then
    print_status "Installing PostgreSQL..."
    sudo apt install -y postgresql postgresql-contrib
fi

# Create application directory if it doesn't exist
APP_DIR="/home/$(whoami)/go2news_backend_auto_api_to_data"
if [ ! -d "$APP_DIR" ]; then
    print_status "Cloning repository..."
    git clone https://github.com/gohouzz/go2news_backend_auto_api_to_data.git "$APP_DIR"
fi

cd "$APP_DIR"

# Pull latest changes
print_status "Pulling latest changes from repository..."
git pull origin main

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    print_status "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
print_status "Activating virtual environment..."
source venv/bin/activate

# Install Python dependencies
print_status "Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    print_warning "Creating .env file template..."
    cat > .env << EOF
# Flask Configuration
FLASK_APP=app.py
FLASK_ENV=production
SECRET_KEY=$(openssl rand -hex 32)

# Database Configuration
DATABASE_URL=postgresql://go2news_user:your_password@localhost:5432/go2news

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
EOF
    print_warning "Please update the .env file with your actual configuration values"
fi

# Setup database (if using local PostgreSQL)
if command -v psql &> /dev/null; then
    print_status "Setting up local PostgreSQL database..."
    
    # Start PostgreSQL service
    sudo systemctl start postgresql
    sudo systemctl enable postgresql
    
    # Create database and user (if they don't exist)
    sudo -u postgres psql -c "CREATE DATABASE go2news;" 2>/dev/null || print_warning "Database 'go2news' might already exist"
    sudo -u postgres psql -c "CREATE USER go2news_user WITH PASSWORD 'your_password';" 2>/dev/null || print_warning "User 'go2news_user' might already exist"
    sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE go2news TO go2news_user;"
fi

# Run database migrations
print_status "Running database migrations..."
python migrate.py

# Create systemd service file
print_status "Setting up systemd service..."
sudo tee /etc/systemd/system/go2news.service > /dev/null << EOF
[Unit]
Description=Go2News Flask Application
After=network.target

[Service]
User=$(whoami)
WorkingDirectory=$APP_DIR
Environment="PATH=$APP_DIR/venv/bin"
ExecStart=$APP_DIR/venv/bin/gunicorn --workers 3 --bind 127.0.0.1:8000 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Create Nginx configuration
print_status "Setting up Nginx configuration..."
sudo tee /etc/nginx/sites-available/go2news > /dev/null << EOF
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    location /health {
        proxy_pass http://127.0.0.1:8000/health;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF

# Enable Nginx site
sudo ln -sf /etc/nginx/sites-available/go2news /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# Test Nginx configuration
print_status "Testing Nginx configuration..."
sudo nginx -t

# Reload systemd and start services
print_status "Starting services..."
sudo systemctl daemon-reload
sudo systemctl enable go2news
sudo systemctl restart go2news
sudo systemctl restart nginx

# Wait a moment for services to start
sleep 5

# Check service status
print_status "Checking service status..."
if sudo systemctl is-active --quiet go2news; then
    print_status "✅ Go2News service is running"
else
    print_error "❌ Go2News service failed to start"
    sudo systemctl status go2news
    exit 1
fi

if sudo systemctl is-active --quiet nginx; then
    print_status "✅ Nginx service is running"
else
    print_error "❌ Nginx service failed to start"
    sudo systemctl status nginx
    exit 1
fi

# Test application
print_status "Testing application..."
if curl -s http://localhost:8000/health > /dev/null; then
    print_status "✅ Application is responding"
else
    print_warning "⚠️  Application health check failed"
fi

# Get public IP
PUBLIC_IP=$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4 2>/dev/null || echo "unknown")

print_status "🎉 Deployment completed successfully!"
echo ""
echo "📋 Deployment Summary:"
echo "   - Application: Go2News Backend"
echo "   - Location: $APP_DIR"
echo "   - Service: go2news.service"
echo "   - Nginx: Configured and running"
echo "   - Health Check: http://localhost:8000/health"
echo ""
echo "🌐 Access your application:"
echo "   - Local: http://localhost"
echo "   - Public: http://$PUBLIC_IP"
echo ""
echo "📝 Useful commands:"
echo "   - View logs: sudo journalctl -u go2news -f"
echo "   - Restart service: sudo systemctl restart go2news"
echo "   - Check status: sudo systemctl status go2news"
echo "   - Update application: ./deploy.sh"
echo ""
print_warning "⚠️  Don't forget to:"
echo "   1. Update the .env file with your actual configuration"
echo "   2. Configure your domain name in Nginx"
echo "   3. Set up SSL certificate with Certbot"
echo "   4. Configure security groups for your EC2 instance"
echo "   5. Set up monitoring and backups" 