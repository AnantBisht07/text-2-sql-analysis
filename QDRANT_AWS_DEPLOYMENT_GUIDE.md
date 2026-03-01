# 🚀 Qdrant on AWS EC2 - Complete Deployment Guide

**Date:** February 4, 2026
**Objective:** Deploy Qdrant vector database on AWS EC2 for OpenAnalyst
**Estimated Time:** 2-3 hours
**Cost:** ~$30/month (t3.medium instance)

---

## 📋 Table of Contents

1. [Prerequisites](#prerequisites)
2. [Step 1: Choose EC2 Instance Size](#step-1-choose-ec2-instance-size)
3. [Step 2: Launch EC2 Instance](#step-2-launch-ec2-instance)
4. [Step 3: Connect to EC2](#step-3-connect-to-ec2)
5. [Step 4: Install Docker](#step-4-install-docker)
6. [Step 5: Deploy Qdrant](#step-5-deploy-qdrant)
7. [Step 6: Configure Security](#step-6-configure-security)
8. [Step 7: Test Connection](#step-7-test-connection)
9. [Step 8: Create Collections](#step-8-create-collections)
10. [Step 9: Setup Monitoring](#step-9-setup-monitoring)
11. [Step 10: Backup Strategy](#step-10-backup-strategy)
12. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### What You Need

- ✅ AWS Account (with billing enabled)
- ✅ Credit card on file (for EC2 costs)
- ✅ Basic AWS knowledge (can navigate console)
- ✅ SSH client (built into Windows 10+)

### Estimated Costs

| Component | Monthly Cost | Notes |
|-----------|-------------|-------|
| **EC2 t3.medium** | ~$30 | 2 vCPU, 4 GB RAM |
| **EBS Storage (50 GB)** | ~$5 | SSD storage for vectors |
| **Data Transfer** | ~$2-5 | Minimal (internal AWS) |
| **Total** | **~$35-40/month** | |

### Your Vector Estimate

Based on your codebase analysis:
- `sql_agent_knowledge`: ~100-500 vectors
- `gmail_integration_knowledge`: ~50-200 vectors
- `slack_integration_knowledge`: ~50-200 vectors
- `googledocs_integration_knowledge`: ~20-100 vectors
- `google_analytics_4_integration_knowledge`: ~50-200 vectors

**Total Estimated Vectors:** ~500-1,500 vectors
**Recommended Instance:** **t3.medium** (4 GB RAM)

---

## Step 1: Choose EC2 Instance Size

### Instance Sizing Guide

| Your Vector Count | EC2 Instance | vCPU | RAM | Storage | Monthly Cost |
|------------------|--------------|------|-----|---------|--------------|
| **< 100K vectors** | t3.medium | 2 | 4 GB | 30 GB | ~$30 |
| 100K - 500K | t3.large | 2 | 8 GB | 50 GB | ~$60 |
| 500K - 1M | t3.xlarge | 4 | 16 GB | 100 GB | ~$120 |
| 1M - 5M | r6i.large | 2 | 16 GB | 200 GB | ~$140 |

**For You:** Start with **t3.medium** (you have <10K vectors)

### Why t3.medium?

- ✅ 4 GB RAM (enough for 100K vectors with 1536 dimensions)
- ✅ 2 vCPUs (handles concurrent queries well)
- ✅ Burstable performance (cost-effective)
- ✅ Can upgrade later if needed

---

## Step 2: Launch EC2 Instance

### 2.1 Login to AWS Console

1. Go to https://console.aws.amazon.com
2. Login with your AWS account
3. Select region: **US East (N. Virginia)** `us-east-1` (or closest to you)

### 2.2 Navigate to EC2

1. Search for "EC2" in the top search bar
2. Click "EC2" (Virtual Servers in the Cloud)
3. Click **"Launch Instance"** (orange button)

### 2.3 Configure Instance

#### Name and Tags
```
Name: qdrant-openanalyst-prod
```

#### Application and OS Images (AMI)
- **Select:** Ubuntu Server 22.04 LTS (Free tier eligible)
- **Architecture:** 64-bit (x86)

![Ubuntu AMI Selection](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/images/ubuntu-ami.png)

#### Instance Type
- **Select:** `t3.medium`
  - 2 vCPU
  - 4 GiB Memory
  - Network Performance: Up to 5 Gigabit

#### Key Pair (Login)
- Click **"Create new key pair"**
- **Key pair name:** `qdrant-key`
- **Key pair type:** RSA
- **Private key format:** `.pem` (for SSH on Windows/Mac/Linux)
- Click **"Create key pair"**
- **IMPORTANT:** Save the `.pem` file to a safe location (e.g., `C:\Users\p\.ssh\qdrant-key.pem`)
- You'll need this file to connect via SSH!

#### Network Settings
- Click **"Edit"** next to Network settings

**VPC:** Default (or create new if you have custom VPC)

**Subnet:** No preference (let AWS choose)

**Auto-assign public IP:** **Enable** (important!)

**Firewall (Security Groups):**
- Select **"Create security group"**
- **Security group name:** `qdrant-sg`
- **Description:** Qdrant vector database security group

**Security Group Rules:**

| Type | Protocol | Port Range | Source | Description |
|------|----------|------------|--------|-------------|
| SSH | TCP | 22 | My IP | SSH access from your IP |
| Custom TCP | TCP | 6333 | Custom: 0.0.0.0/0 | Qdrant HTTP API |
| Custom TCP | TCP | 6334 | Custom: 0.0.0.0/0 | Qdrant gRPC (optional) |

**Important Security Note:**
- For **SSH (port 22)**: Select "My IP" - this restricts SSH to your current IP address (more secure)
- For **Qdrant (6333, 6334)**: Start with `0.0.0.0/0` for testing, then restrict to your application's IP later

#### Configure Storage
- **Size (GiB):** `50` (50 GB)
- **Volume Type:** `gp3` (General Purpose SSD - faster and cheaper)
- **IOPS:** 3000 (default)
- **Throughput:** 125 MB/s (default)
- **Delete on Termination:** ✅ Checked (yes)
- **Encrypted:** ✅ Checked (recommended for security)

#### Advanced Details (Optional but Recommended)

Expand **"Advanced details"**

**Monitoring:**
- ✅ Enable **"CloudWatch detailed monitoring"** (helps track performance)

**User data (Optional):**
You can paste this script to auto-install Docker on first boot:
```bash
#!/bin/bash
# Update system
apt-get update
apt-get upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Add ubuntu user to docker group
usermod -aG docker ubuntu

# Install Docker Compose
curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose

# Enable Docker to start on boot
systemctl enable docker
systemctl start docker

echo "Docker installation complete!"
```

### 2.4 Review and Launch

1. Review all settings in the **Summary** panel on the right
2. Check estimated cost (should show ~$0.0416/hour = ~$30/month)
3. Click **"Launch instance"** (orange button)

### 2.5 Wait for Instance to Start

1. Click **"View all instances"**
2. Wait for **Instance State** to change from "Pending" to **"Running"** (2-3 minutes)
3. Wait for **Status check** to show **"2/2 checks passed"** (3-5 minutes)

---

## Step 3: Connect to EC2

### 3.1 Get Instance Details

1. In EC2 Console, select your instance (`qdrant-openanalyst-prod`)
2. Note down these details:
   - **Public IPv4 address:** (e.g., `54.123.45.67`)
   - **Public IPv4 DNS:** (e.g., `ec2-54-123-45-67.compute-1.amazonaws.com`)

### 3.2 Set Permissions on Key File (Windows)

**Option A: Using PowerShell (Recommended)**

```powershell
# Navigate to where you saved the key
cd C:\Users\p\.ssh

# Set correct permissions (only you can read)
icacls qdrant-key.pem /inheritance:r
icacls qdrant-key.pem /grant:r "$($env:USERNAME):(R)"
```

**Option B: Using File Explorer**
1. Right-click `qdrant-key.pem` → Properties
2. Security tab → Advanced
3. Disable inheritance → Remove all inherited permissions
4. Add → Select your user → Grant Read permission only

### 3.3 Connect via SSH

**From PowerShell or Command Prompt:**

```bash
ssh -i C:\Users\p\.ssh\qdrant-key.pem ubuntu@54.123.45.67
```

Replace `54.123.45.67` with your actual **Public IPv4 address**

**First Connection:**
- You'll see: `The authenticity of host... can't be established`
- Type: `yes` and press Enter

**You should see:**
```
Welcome to Ubuntu 22.04.3 LTS
ubuntu@ip-172-31-xx-xx:~$
```

✅ You're now connected to your EC2 instance!

---

## Step 4: Install Docker

### 4.1 Update System

```bash
# Update package list
sudo apt-get update

# Upgrade existing packages
sudo apt-get upgrade -y
```

### 4.2 Install Docker

**If you used the User Data script (Step 2.3), Docker is already installed. Check:**
```bash
docker --version
```

**If not installed, run:**
```bash
# Download Docker installation script
curl -fsSL https://get.docker.com -o get-docker.sh

# Run installation
sudo sh get-docker.sh

# Add your user to docker group (so you don't need sudo)
sudo usermod -aG docker ubuntu

# Apply group changes (logout and login again)
exit
```

**Reconnect via SSH:**
```bash
ssh -i C:\Users\p\.ssh\qdrant-key.pem ubuntu@54.123.45.67
```

**Verify Docker works:**
```bash
docker run hello-world
```

You should see: `Hello from Docker!`

### 4.3 Install Docker Compose (Optional but Recommended)

```bash
# Download Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose

# Make it executable
sudo chmod +x /usr/local/bin/docker-compose

# Verify
docker-compose --version
```

---

## Step 5: Deploy Qdrant

### 5.1 Create Directory Structure

```bash
# Create directory for Qdrant data
mkdir -p ~/qdrant/storage
mkdir -p ~/qdrant/config

cd ~/qdrant
```

### 5.2 Create Qdrant Configuration File

Create a custom configuration for production:

```bash
cat > config/config.yaml << 'EOF'
# Qdrant Configuration for OpenAnalyst

storage:
  # Storage path for Qdrant data
  storage_path: /qdrant/storage

  # Performance settings
  performance:
    max_search_threads: 2
    optimizers:
      deleted_threshold: 0.2
      vacuum_min_vector_number: 1000
      default_segment_number: 2

service:
  # HTTP API port
  http_port: 6333

  # gRPC API port (optional)
  grpc_port: 6334

  # Enable CORS for web access (if needed)
  enable_cors: true

  # Maximum request size (10 MB)
  max_request_size_mb: 10

cluster:
  # Single-node mode (not clustered)
  enabled: false

telemetry:
  # Enable telemetry (helps Qdrant improve)
  disabled: false
EOF
```

### 5.3 Create Docker Compose File

```bash
cat > docker-compose.yml << 'EOF'
version: '3.8'

services:
  qdrant:
    image: qdrant/qdrant:latest
    container_name: qdrant-prod
    restart: always
    ports:
      - "6333:6333"  # HTTP API
      - "6334:6334"  # gRPC API (optional)
    volumes:
      - ./storage:/qdrant/storage:rw
      - ./config/config.yaml:/qdrant/config/config.yaml:ro
    environment:
      - QDRANT__SERVICE__GRPC_PORT=6334
    command: ["./qdrant", "--config-path", "/qdrant/config/config.yaml"]
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:6333/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
EOF
```

### 5.4 Start Qdrant

```bash
# Pull latest Qdrant image
docker-compose pull

# Start Qdrant in background
docker-compose up -d

# Check if container is running
docker ps
```

**You should see:**
```
CONTAINER ID   IMAGE                  STATUS         PORTS
abc123def456   qdrant/qdrant:latest   Up 10 seconds  0.0.0.0:6333->6333/tcp
```

### 5.5 Check Qdrant Logs

```bash
# View logs (real-time)
docker-compose logs -f qdrant

# You should see:
# "Qdrant gRPC listening on 0.0.0.0:6334"
# "Qdrant HTTP listening on 0.0.0.0:6333"
```

Press `Ctrl + C` to exit logs

### 5.6 Verify Qdrant is Running

```bash
# Test from inside EC2
curl http://localhost:6333/health

# Should return:
# {"title":"healthz","version":"1.8.0"}
```

✅ Qdrant is now running on your EC2 instance!

---

## Step 6: Configure Security

### 6.1 Enable API Key Authentication (Production Security)

**Why:** By default, Qdrant has NO authentication. Anyone with your EC2 IP can access it!

**Create API Key:**

```bash
# Generate a random API key
export QDRANT_API_KEY=$(openssl rand -base64 32)

# Save it (you'll need this in your application)
echo "QDRANT_API_KEY=$QDRANT_API_KEY" > ~/qdrant/.env

# Show the key (copy this!)
cat ~/qdrant/.env
```

**Example output:**
```
QDRANT_API_KEY=d9s8f7a6g5h4j3k2l1m0n9b8v7c6x5z4a3s2d1f0
```

**⚠️ IMPORTANT:** Copy this API key to a safe place! You'll need it in your application's `.env` file.

**Update docker-compose.yml to use API key:**

```bash
# Stop Qdrant
docker-compose down

# Update docker-compose.yml
cat > docker-compose.yml << 'EOF'
version: '3.8'

services:
  qdrant:
    image: qdrant/qdrant:latest
    container_name: qdrant-prod
    restart: always
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - ./storage:/qdrant/storage:rw
      - ./config/config.yaml:/qdrant/config/config.yaml:ro
    environment:
      - QDRANT__SERVICE__GRPC_PORT=6334
      - QDRANT__SERVICE__API_KEY=${QDRANT_API_KEY}
    env_file:
      - .env
    command: ["./qdrant", "--config-path", "/qdrant/config/config.yaml"]
    healthcheck:
      test: ["CMD", "curl", "-f", "-H", "api-key: ${QDRANT_API_KEY}", "http://localhost:6333/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
EOF

# Restart with API key
docker-compose up -d
```

**Test with API key:**

```bash
# Load API key
source ~/qdrant/.env

# Test (should work)
curl -H "api-key: $QDRANT_API_KEY" http://localhost:6333/health

# Test without API key (should fail)
curl http://localhost:6333/health
# Returns: {"status":{"error":"Unauthorized"}}
```

### 6.2 Restrict Security Group (Production)

1. Go to AWS EC2 Console → Security Groups
2. Select `qdrant-sg`
3. Edit Inbound Rules
4. For **Port 6333** (Qdrant HTTP):
   - Change Source from `0.0.0.0/0` to **your application server IP** (or keep open if accessed from multiple locations)
5. For **Port 22** (SSH):
   - Keep as "My IP" (already restricted)

---

## Step 7: Test Connection from Your Computer

### 7.1 Test from Windows PowerShell

**Get your EC2 public IP:**
```
54.123.45.67  (example - replace with yours)
```

**Test connection (from your Windows machine):**

```powershell
# Test health endpoint
curl http://54.123.45.67:6333/health

# If API key is enabled:
$headers = @{"api-key" = "your-api-key-here"}
Invoke-WebRequest -Uri "http://54.123.45.67:6333/health" -Headers $headers
```

**If you see `{"title":"healthz","version":"1.8.0"}` → ✅ Success!**

### 7.2 Test with Python (from your application)

Create a test script on your Windows machine:

**test_qdrant_connection.py:**
```python
from qdrant_client import QdrantClient

# Replace with your EC2 public IP and API key
QDRANT_HOST = "54.123.45.67"  # Your EC2 IP
QDRANT_PORT = 6333
QDRANT_API_KEY = "your-api-key-here"  # From Step 6.1

# Connect to Qdrant
client = QdrantClient(
    host=QDRANT_HOST,
    port=QDRANT_PORT,
    api_key=QDRANT_API_KEY
)

# Test connection
try:
    collections = client.get_collections()
    print("✅ Connected to Qdrant successfully!")
    print(f"Collections: {collections}")
except Exception as e:
    print(f"❌ Connection failed: {e}")
```

**Run:**
```bash
python test_qdrant_connection.py
```

**Expected output:**
```
✅ Connected to Qdrant successfully!
Collections: CollectionsResponse(collections=[])
```

---

## Step 8: Create Collections

### 8.1 Create Collections for Each Knowledge Base

**SSH into EC2:**
```bash
ssh -i C:\Users\p\.ssh\qdrant-key.pem ubuntu@54.123.45.67
```

**Create a Python script to initialize collections:**

```bash
# Install Python and pip
sudo apt-get install -y python3 python3-pip

# Install Qdrant client
pip3 install qdrant-client

# Create initialization script
cat > ~/qdrant/init_collections.py << 'EOF'
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
import os

# Connect to Qdrant
client = QdrantClient(
    host="localhost",
    port=6333,
    api_key=os.getenv("QDRANT_API_KEY")
)

# Collections to create (matching your knowledge bases)
collections = [
    {
        "name": "sql_agent_vectors",
        "description": "SQL Agent knowledge base vectors"
    },
    {
        "name": "gmail_vectors",
        "description": "Gmail integration knowledge vectors"
    },
    {
        "name": "slack_vectors",
        "description": "Slack integration knowledge vectors"
    },
    {
        "name": "googledocs_vectors",
        "description": "Google Docs integration knowledge vectors"
    },
    {
        "name": "google_analytics_4_vectors",
        "description": "Google Analytics 4 knowledge vectors"
    }
]

# Create each collection
for collection in collections:
    try:
        client.create_collection(
            collection_name=collection["name"],
            vectors_config=VectorParams(
                size=1536,  # OpenAI text-embedding-3-small dimension
                distance=Distance.COSINE
            )
        )
        print(f"✅ Created collection: {collection['name']}")
    except Exception as e:
        if "already exists" in str(e):
            print(f"⚠️  Collection {collection['name']} already exists")
        else:
            print(f"❌ Error creating {collection['name']}: {e}")

# Verify collections
collections_list = client.get_collections()
print(f"\nTotal collections: {len(collections_list.collections)}")
for col in collections_list.collections:
    print(f"  - {col.name}")

print("\n✅ Qdrant initialization complete!")
EOF
```

**Run the script:**

```bash
# Load API key
source ~/qdrant/.env

# Run initialization
python3 ~/qdrant/init_collections.py
```

**Expected output:**
```
✅ Created collection: sql_agent_vectors
✅ Created collection: gmail_vectors
✅ Created collection: slack_vectors
✅ Created collection: googledocs_vectors
✅ Created collection: google_analytics_4_vectors

Total collections: 5
  - sql_agent_vectors
  - gmail_vectors
  - slack_vectors
  - googledocs_vectors
  - google_analytics_4_vectors

✅ Qdrant initialization complete!
```

---

## Step 9: Setup Monitoring

### 9.1 Qdrant Dashboard (Built-in Web UI)

Qdrant comes with a built-in dashboard!

**Access it:**
1. Open browser: `http://54.123.45.67:6333/dashboard`
2. You should see the Qdrant web interface
3. You can:
   - View collections
   - Browse vectors
   - Run test queries
   - Monitor performance

### 9.2 CloudWatch Monitoring (AWS)

**Enable EC2 monitoring:**
1. Go to AWS EC2 Console
2. Select your instance
3. Actions → Monitor and troubleshoot → Manage CloudWatch alarms
4. Create alarm for:
   - **CPU Utilization** > 80% (send email alert)
   - **Disk Usage** > 80% (send email alert)
   - **Network In/Out** spikes (optional)

### 9.3 Docker Stats (Real-time)

**On EC2, monitor Qdrant container:**
```bash
# Real-time resource usage
docker stats qdrant-prod

# You'll see:
# CONTAINER ID   NAME          CPU %   MEM USAGE / LIMIT   NET I/O
# abc123def456   qdrant-prod   0.5%    150MB / 4GB         10KB / 5KB
```

---

## Step 10: Backup Strategy

### 10.1 Manual Snapshot

**Create snapshot of all data:**
```bash
# SSH to EC2
ssh -i C:\Users\p\.ssh\qdrant-key.pem ubuntu@54.123.45.67

# Load API key
source ~/qdrant/.env

# Create snapshots directory
mkdir -p ~/qdrant/snapshots

# Snapshot each collection
for collection in sql_agent_vectors gmail_vectors slack_vectors googledocs_vectors google_analytics_4_vectors; do
    curl -X POST "http://localhost:6333/collections/$collection/snapshots" \
         -H "api-key: $QDRANT_API_KEY"
done

# List snapshots
ls -lh ~/qdrant/storage/snapshots/
```

### 10.2 Automated Daily Backups

**Create backup script:**
```bash
cat > ~/qdrant/backup.sh << 'EOF'
#!/bin/bash

# Load API key
source ~/qdrant/.env

# Date for filename
DATE=$(date +%Y-%m-%d)

# Backup directory
BACKUP_DIR=~/qdrant/backups/$DATE
mkdir -p $BACKUP_DIR

# Snapshot each collection
for collection in sql_agent_vectors gmail_vectors slack_vectors googledocs_vectors google_analytics_4_vectors; do
    echo "Backing up $collection..."
    curl -X POST "http://localhost:6333/collections/$collection/snapshots" \
         -H "api-key: $QDRANT_API_KEY" \
         -o $BACKUP_DIR/${collection}.snapshot
done

# Compress backups
cd ~/qdrant/backups
tar -czf qdrant-backup-$DATE.tar.gz $DATE/

# Keep only last 7 days
find ~/qdrant/backups -name "qdrant-backup-*.tar.gz" -mtime +7 -delete

echo "✅ Backup complete: qdrant-backup-$DATE.tar.gz"
EOF

# Make executable
chmod +x ~/qdrant/backup.sh
```

**Schedule daily backups (3 AM):**
```bash
# Edit crontab
crontab -e

# Add this line (press 'i' to insert, then ESC + :wq to save):
0 3 * * * ~/qdrant/backup.sh >> ~/qdrant/backup.log 2>&1
```

### 10.3 Download Backups to Your Computer

**From your Windows machine:**
```powershell
# Download latest backup
scp -i C:\Users\p\.ssh\qdrant-key.pem ubuntu@54.123.45.67:~/qdrant/backups/qdrant-backup-*.tar.gz C:\backups\
```

---

## Troubleshooting

### Issue 1: Can't Connect to EC2

**Symptom:** `Connection timed out` when SSH-ing

**Fix:**
1. Check Security Group allows SSH (port 22) from your IP
2. Verify instance is running (AWS Console)
3. Check your IP hasn't changed: https://www.whatismyip.com/
4. Update Security Group if IP changed

### Issue 2: Qdrant Not Starting

**Symptom:** Container keeps restarting

**Debug:**
```bash
# Check logs
docker-compose logs qdrant

# Common issues:
# - Port already in use → Change port in docker-compose.yml
# - Permissions error → Check storage directory permissions:
sudo chown -R 1000:1000 ~/qdrant/storage
```

### Issue 3: API Key Not Working

**Symptom:** `Unauthorized` error

**Fix:**
```bash
# Verify API key is set
source ~/qdrant/.env
echo $QDRANT_API_KEY

# Restart Qdrant
docker-compose restart
```

### Issue 4: Out of Disk Space

**Symptom:** `No space left on device`

**Fix:**
```bash
# Check disk usage
df -h

# Clean up Docker
docker system prune -a

# Resize EBS volume in AWS Console if needed
```

### Issue 5: Slow Performance

**Symptom:** Queries taking >1 second

**Fix:**
1. Upgrade to t3.large (more RAM)
2. Enable indexing:
```python
client.create_payload_index(
    collection_name="sql_agent_vectors",
    field_name="metadata.action",
    field_schema="keyword"
)
```
3. Optimize collection:
```bash
curl -X POST "http://localhost:6333/collections/sql_agent_vectors/optimize" \
     -H "api-key: $QDRANT_API_KEY"
```

---

## Next Steps

After deploying Qdrant on AWS EC2:

1. ✅ **Update Application Config**
   - Add to `.env`:
     ```
     QDRANT_HOST=54.123.45.67
     QDRANT_PORT=6333
     QDRANT_API_KEY=your-api-key-here
     ```

2. ✅ **Migrate Vectors** (Next guide)
   - Export from PostgreSQL pgvector
   - Import to Qdrant
   - Verify data integrity

3. ✅ **Update Code** (Next guide)
   - Replace `PgVector` with `QdrantClient`
   - Update search logic
   - Test queries

4. ✅ **Migrate to Doltgres** (Already tested!)
   - Remove vector columns
   - Import to Doltgres
   - Enable version control

---

## Summary

You now have:
- ✅ Qdrant running on AWS EC2
- ✅ API key authentication enabled
- ✅ 5 collections created (sql_agent, gmail, slack, googledocs, ga4)
- ✅ Daily automated backups
- ✅ Monitoring configured
- ✅ Public IP endpoint for your application

**Your Qdrant Endpoint:**
```
http://54.123.45.67:6333
API Key: (from Step 6.1)
```

**Monthly Cost:** ~$35-40 (EC2 + storage + data transfer)

**Next:** Create vector migration guide to move from pgvector → Qdrant

---

**Document Version:** 1.0
**Last Updated:** February 4, 2026
**Deployment Status:** Production-ready
