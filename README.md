# 🤖 Digital Twin

An AI-powered conversational chatbot that acts as a **digital twin** of a real person. Visitors interact with the twin on a website, and it responds faithfully based on personal data: LinkedIn profile, professional summary, communication style, and biographical facts.

> *"Hola! I'm your Digital Twin -- ask me anything about my career!"*

### ✨ Key Features

- 🧠 **OpenAI Agents SDK** -- uses the `openai-agents` library with the `Agent` + `Runner` pattern to access LLM models (OpenAI and Grok/xAI) through a unified, provider-agnostic interface
- 💾 **Conversation Memory** -- the chatbot remembers previous messages within a session, persisting conversation history as JSON files (locally or on S3), so context is never lost across interactions
- ⚡ **Real-Time Streaming** -- responses stream token-by-token to the browser via Server-Sent Events (SSE), providing immediate visual feedback instead of waiting for the full response

Built with **Next.js 16** (frontend), **FastAPI** (backend), and deployed to **AWS** using **Terraform** Infrastructure as Code.

---

## Table of Contents

- [🏗️ Architecture Overview](#-architecture-overview)
- [📁 Project Structure](#-project-structure)
- [📋 Prerequisites](#-prerequisites)
- [🚀 Local Development Setup](#-local-development-setup)
  - [1. Clone the Repository](#1-clone-the-repository)
  - [2. Configure Personal Data](#2-configure-personal-data)
  - [3. Configure Environment Variables](#3-configure-environment-variables)
  - [4. Start the Backend](#4-start-the-backend-)
  - [5. Start the Frontend](#5-start-the-frontend-️)
  - [6. Verify Local Setup](#6-verify-local-setup-)
- [☁️ AWS Deployment with Terraform](#️-aws-deployment-with-terraform)
  - [AWS Prerequisites](#aws-prerequisites)
  - [Terraform Configuration](#terraform-configuration)
  - [Step-by-Step Deployment](#step-by-step-deployment)
  - [Deployment Script (Automated)](#deployment-script-automated-)
  - [Post-Deployment Verification](#post-deployment-verification)
  - [Managing Environments](#managing-environments)
  - [Custom Domain (Optional)](#custom-domain-optional)
  - [Tearing Down Infrastructure](#tearing-down-infrastructure-)
- [🔌 API Endpoints](#-api-endpoints)
- [⚡ Streaming Architecture](#-streaming-architecture)
- [🧠 LLM Provider Configuration](#-llm-provider-configuration)
- [💾 Memory System](#-memory-system)
- [🔧 Troubleshooting](#-troubleshooting)
- [💰 Cost Estimates](#-cost-estimates)
- [📝 Environment Variables Reference](#-environment-variables-reference)
- [🙏 Acknowledgements](#-acknowledgements)
- [📄 License](#-license)

---

## 🏗️ Architecture Overview

### Local Development

```
Browser (localhost:3000)
    |
Next.js Dev Server
    | fetch to localhost:8000
    v
FastAPI Server (uvicorn)
    |
    +---> OpenAI / Grok API (LLM responses)
    +---> memory/ directory (JSON files)
```

### AWS Production

```
Browser
    | HTTPS
    v
CloudFront (CDN, single domain)
    |
    +---> S3 Bucket (static frontend files)          [default behavior]
    |
    +---> Lambda Function URL (/chat/stream)          [streaming SSE]
    |         |
    |         v
    |     Lambda Function (Python 3.12)
    |         +-- AWS Lambda Web Adapter Layer
    |         +-- FastAPI + uvicorn
    |         +-- OpenAI / Grok API
    |         +-- S3 Memory Bucket (conversation persistence)
    |
    +---> API Gateway HTTP API (/chat, /health, /)    [buffered responses]
              |
              v
          Lambda Function (same function)
```

**Why dual routing?** API Gateway HTTP API v2 buffers all Lambda responses, making Server-Sent Events (SSE) streaming impossible. Lambda Function URLs with `RESPONSE_STREAM` invoke mode bypass this limitation. CloudFront unifies both under a single domain, routing `/chat/stream` to the Function URL and everything else through API Gateway.

---

## 📁 Project Structure

```
digital-twin/
|
+-- backend/                    # Python FastAPI application
|   +-- server.py               # Main FastAPI app (buffered + streaming endpoints)
|   +-- context.py              # System prompt builder from personal data
|   +-- resources.py            # Data loader (LinkedIn PDF, facts, summary, style)
|   +-- lambda_handler.py       # AWS Lambda entry point (Mangum adapter)
|   +-- deploy.py               # Lambda deployment package builder (uses Docker)
|   +-- run.sh                  # Startup script for AWS Lambda Web Adapter
|   +-- requirements.txt        # Python dependencies
|   +-- data/                   # Personal data files
|   |   +-- facts.json          # Biographical facts (name, role, skills, education)
|   |   +-- summary.txt         # Professional summary paragraphs
|   |   +-- style.txt           # Communication style guidelines
|   |   +-- linkedin.pdf        # LinkedIn profile export (parsed with pypdf)
|   |   +-- me.txt              # Initial personality definition
|   +-- .env                    # Backend environment variables (not committed)
|
+-- frontend/                   # Next.js 16 application (App Router)
|   +-- app/
|   |   +-- page.tsx            # Home page (imports Twin component)
|   |   +-- layout.tsx          # Root layout
|   |   +-- globals.css         # Global styles (Tailwind v4)
|   +-- components/
|   |   +-- twin.tsx            # Chat interface with SSE streaming support
|   +-- next.config.ts          # Static export configuration
|   +-- package.json            # npm dependencies (Next.js 16, React 19, Tailwind v4)
|   +-- public/                 # Static assets (avatar.png, logos)
|
+-- terraform/                  # Infrastructure as Code
|   +-- main.tf                 # All AWS resource definitions
|   +-- variables.tf            # Input variable declarations with validation
|   +-- outputs.tf              # Output values (URLs, bucket names)
|   +-- versions.tf             # Provider requirements (AWS ~> 6.0)
|   +-- terraform.tfvars        # Non-sensitive variable values
|   +-- secrets.tfvars          # Sensitive values (API keys, not committed)
|
+-- scripts/
|   +-- deploy.sh               # One-command deployment script
|
+-- memory/                     # Local conversation storage (JSON files)
+-- .env                        # Root environment variables
+-- .env.example                # Template for .env
```

---

## 📋 Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| **Python** | 3.12 | Backend runtime |
| **uv** | >= 0.8 | Python package manager |
| **Node.js** | >= 18 | Frontend runtime |
| **npm** | >= 9 | Frontend package manager |
| **Docker** | Latest | Building Lambda deployment package |
| **Terraform** | >= 1.0 | Infrastructure as Code (AWS deployment only) |
| **AWS CLI** | v2 | AWS operations (AWS deployment only) |

### Install uv (Python package manager)

**Mac/Linux:**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows (PowerShell):**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Verify installation:

```bash
uv --version
```

### Install Terraform (AWS deployment only)

**Mac (Homebrew):**

```bash
brew tap hashicorp/tap
brew install hashicorp/tap/terraform
```

**Mac/Linux (manual):**

```bash
# Download from https://developer.hashicorp.com/terraform/install
# Extract and move to PATH:
sudo mv terraform /usr/local/bin/
```

**Windows:**

1. Download from [developer.hashicorp.com/terraform/install](https://developer.hashicorp.com/terraform/install)
2. Extract the `.exe` file
3. Add the directory containing `terraform.exe` to your system PATH

Verify installation:

```bash
terraform --version
```

---

## 🚀 Local Development Setup

Get your twin running on your machine in minutes. No cloud account needed!

### 1. Clone the Repository

```bash
git clone <repository-url>
cd digital-twin
```

### 2. Configure Personal Data

All personal data files live in `backend/data/`. This is what gives your twin its personality -- make it yours! 🎭

#### `backend/data/facts.json`

Biographical facts about the person the twin represents:

```json
{
  "full_name": "Your Full Name",
  "name": "Your Nickname",
  "current_role": "Your Current Job Title",
  "location": "City, Country",
  "email": "your.email@example.com",
  "linkedin": "linkedin.com/in/yourprofile",
  "specialties": [
    "Specialty 1",
    "Specialty 2",
    "Specialty 3"
  ],
  "years_experience": 10,
  "education": [
    {
      "degree": "Your Degree",
      "institution": "Your University",
      "year": "2020"
    }
  ]
}
```

#### `backend/data/summary.txt`

A 2-3 paragraph professional summary:

```
I am a [profession] with [X years] of experience in [field].
My expertise includes [key areas].

Currently, I'm focused on [current interests/projects].
```

#### `backend/data/style.txt`

Communication style guidelines for the twin:

```
Communication style:
- Professional but approachable
- Focus on practical solutions
- Use clear, concise language
- Share relevant examples when helpful
```

#### `backend/data/linkedin.pdf`

Export your LinkedIn profile as a PDF:

1. Go to your LinkedIn profile
2. Click **More** > **Save to PDF**
3. Save as `backend/data/linkedin.pdf`

If LinkedIn PDF export is unavailable (some account types no longer support it), you can use **any PDF resume or CV** instead. Simply rename your file to `linkedin.pdf` and place it in `backend/data/`. The system extracts all text from the PDF using `pypdf`, so the filename is just a convention -- the content is what matters.

If no PDF is available at all, the system gracefully falls back with a "LinkedIn profile not available" message and the twin will rely on the other data files.

### 3. Configure Environment Variables

#### Backend `.env` file

Create `backend/.env`:

```bash
# LLM Provider (choose one)
OPENAI_API_KEY=sk-your-openai-api-key-here
XAI_API_KEY=xai-your-grok-api-key-here

# Provider toggle: "true" uses Grok (xAI), "false" uses OpenAI
GROK_ENABLED=true

# Model selection
GROK_MODEL=grok-4-1-fast-reasoning
OPENAI_MODEL=gpt-4o-mini

# CORS (local development)
CORS_ORIGINS=http://localhost:3000

# Memory storage: "false" for local files, "true" for S3
USE_S3=false
```

**At minimum**, you need either `OPENAI_API_KEY` or `XAI_API_KEY` set, depending on which provider you use.

#### Root `.env` file (for AWS deployment)

Copy the example and fill in your values:

```bash
cp .env.example .env
```

Edit `.env`:

```bash
AWS_ACCOUNT_ID=your_12_digit_account_id
DEFAULT_AWS_REGION=us-east-1
PROJECT_NAME=digital-twin
```

### 4. Start the Backend 🐍

Open a terminal and run:

```bash
cd backend
uv init --bare
uv python pin 3.12
uv add -r requirements.txt
uv run uvicorn server:app --reload
```

The backend starts on `http://localhost:8000`.

**Verify the backend is running:**

```bash
curl http://localhost:8000/health
```

Expected response:

```json
{"status": "healthy", "use_s3": false}
```

### 5. Start the Frontend ⚛️

Open a second terminal and run:

```bash
cd frontend
npm install
npm run dev
```

The frontend starts on `http://localhost:3000`.

### 6. Verify Local Setup ✅

1. Open `http://localhost:3000` in your browser
2. You should see the Digital Twin chat interface
3. Send a message like *"Hello, tell me about yourself"*
4. The twin should respond based on the personal data you configured
5. Responses stream in real-time via Server-Sent Events -- watch the words appear one by one! 🎉

**Test streaming directly with curl:**

```bash
curl -X POST http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello, tell me about yourself in 2 sentences"}' \
  --no-buffer
```

You should see incremental SSE events:

```
event: session
data: {"session_id": "uuid-here"}

event: delta
data: {"content": "I"}

event: delta
data: {"content": " am"}

...

event: done
data: {"message": "complete"}
```

**Check conversation memory:**

After chatting, conversation files appear in the `memory/` directory:

```bash
ls memory/
# Output: abc123-def456-....json
```

---

## ☁️ AWS Deployment with Terraform

Ready to take your twin to the cloud? Let's go! This section walks you through deploying the full production stack on AWS using Terraform.

### AWS Prerequisites

#### 1. AWS Account and IAM User

You need an AWS account with an IAM user that has the following policies attached (via an IAM User Group):

| Policy | Purpose |
|--------|---------|
| `AWSLambda_FullAccess` | Lambda function management |
| `AmazonS3FullAccess` | S3 bucket operations |
| `AmazonAPIGatewayAdministrator` | API Gateway management |
| `CloudFrontFullAccess` | CloudFront distribution |
| `IAMReadOnlyAccess` | View IAM roles |
| `AmazonDynamoDBFullAccess_v2` | DynamoDB operations |
| `AmazonBedrockFullAccess` | Bedrock AI services (if using Bedrock) |
| `CloudWatchFullAccess` | Monitoring and dashboards |

#### 2. AWS CLI Configuration

Configure the AWS CLI with your IAM user credentials:

```bash
aws configure
```

Provide:
- **Access Key ID**: Your IAM user access key
- **Secret Access Key**: Your IAM user secret key
- **Default region**: e.g., `eu-central-1` or `us-east-1`
- **Default output format**: `json`

#### 3. Docker Running

Docker must be running for building the Lambda deployment package. The build process uses the official `public.ecr.aws/lambda/python:3.12` image to ensure binary compatibility with the Lambda runtime.

### Terraform Configuration

All Terraform files are in the `terraform/` directory.

#### `terraform.tfvars` -- non-sensitive values

```hcl
project_name             = "digital-twin"
environment              = "dev"
lambda_timeout           = 300
api_throttle_burst_limit = 10
api_throttle_rate_limit  = 5
use_custom_domain        = false
root_domain              = ""
grok_enabled             = true
grok_model               = "grok-4-1-fast-reasoning"
openai_model             = "gpt-4o-mini"
```

#### `secrets.tfvars` -- sensitive values (do NOT commit)

Create `terraform/secrets.tfvars`:

```hcl
openai_api_key = "sk-your-openai-api-key"
xai_api_key    = "xai-your-grok-api-key"
```

#### Resources Created by Terraform

| Resource | Name Pattern | Purpose |
|----------|-------------|---------|
| S3 Bucket (frontend) | `{project}-{env}-frontend-{account_id}` | Static website hosting |
| S3 Bucket (memory) | `{project}-{env}-memory-{account_id}` | Conversation persistence |
| Lambda Function | `{project}-{env}-api` | FastAPI backend |
| Lambda Function URL | (auto-generated) | Streaming SSE responses |
| Lambda Web Adapter Layer | (region-specific ARN) | uvicorn support in Lambda |
| API Gateway HTTP API | `{project}-{env}-api-gateway` | Buffered REST endpoints |
| CloudFront Distribution | (auto-generated) | CDN, HTTPS, unified routing |
| IAM Role | `{project}-{env}-lambda-role` | Lambda execution permissions |

### Step-by-Step Deployment

> 💡 **Tip:** If you want to skip the manual steps, jump to [Deployment Script (Automated)](#deployment-script-automated) for a one-command deploy!

#### Step 1: Build the Lambda Deployment Package 📦

Docker must be running.

```bash
cd backend
uv run deploy.py
```

This:
1. Spins up a Docker container using the official AWS Lambda Python 3.12 image
2. Installs all Python dependencies for `linux/amd64` architecture
3. Copies application files (`server.py`, `context.py`, `resources.py`, `run.sh`, `lambda_handler.py`, `data/`)
4. Creates `lambda-deployment.zip`

Output:

```
Creating Lambda deployment package...
Installing dependencies for Lambda runtime...
Copying application files...
Creating zip file...
Created lambda-deployment.zip (XX.XX MB)
```

#### Step 2: Initialize Terraform

```bash
cd terraform
terraform init
```

This downloads the AWS provider plugin and initializes the backend. You should see:

```
Terraform has been successfully initialized!
```

#### Step 3: Create a Workspace

Terraform workspaces isolate state per environment (dev, test, prod):

```bash
terraform workspace new dev
```

Or select an existing workspace:

```bash
terraform workspace select dev
```

#### Step 4: Review the Execution Plan

```bash
terraform plan \
  -var-file=terraform.tfvars \
  -var-file=secrets.tfvars
```

This shows all resources that will be created. Review carefully. You should see approximately 18-20 resources to be created.

#### Step 5: Apply the Configuration

```bash
terraform apply \
  -var-file=terraform.tfvars \
  -var-file=secrets.tfvars
```

Type `yes` when prompted. Terraform creates all AWS resources. Grab a coffee ☕ -- this takes 3-5 minutes, primarily due to CloudFront distribution propagation.

#### Step 6: Note the Outputs

After successful apply, Terraform displays:

```
Outputs:

api_gateway_url      = "https://xxxxxxxxxx.execute-api.eu-central-1.amazonaws.com"
cloudfront_url       = "https://dxxxxxxxxxx.cloudfront.net"
function_url         = "https://xxxxxxxxxxxxxxxxxx.lambda-url.eu-central-1.on.aws/"
lambda_function_name = "digital-twin-dev-api"
s3_frontend_bucket   = "digital-twin-dev-frontend-898182087640"
s3_memory_bucket     = "digital-twin-dev-memory-898182087640"
stream_url           = "https://dxxxxxxxxxx.cloudfront.net"
```

Retrieve outputs at any time with:

```bash
terraform output
```

#### Step 7: Build and Deploy the Frontend

```bash
cd ../frontend

# Create production environment file pointing to CloudFront
cat > .env.production <<EOF
NEXT_PUBLIC_API_URL=$(cd ../terraform && terraform output -raw cloudfront_url)
NEXT_PUBLIC_STREAM_URL=$(cd ../terraform && terraform output -raw stream_url)
EOF

# Install dependencies and build
npm install
npm run build

# Upload to S3
aws s3 sync ./out "s3://$(cd ../terraform && terraform output -raw s3_frontend_bucket)/" --delete
```

#### Step 8: Wait for CloudFront

CloudFront distributions take 5-15 minutes to deploy globally. Check the status:

```bash
aws cloudfront list-distributions \
  --query "DistributionList.Items[*].[Id,Status,DomainName]" \
  --output table
```

Wait until `Status` shows `Deployed`.

### Deployment Script (Automated) 🎯

The `scripts/deploy.sh` script automates the entire process (Steps 1-7) in a single command:

```bash
# Deploy to dev environment
./scripts/deploy.sh dev digital-twin

# Deploy to production
./scripts/deploy.sh prod digital-twin
```

The script:
1. Builds the Lambda package via Docker
2. Initializes Terraform and selects/creates the workspace
3. Applies Terraform configuration (uses `secrets.tfvars` if present)
4. Reads output values (API URL, frontend bucket, stream URL)
5. Creates `frontend/.env.production` with the correct URLs
6. Builds the Next.js static export
7. Uploads the static files to S3
8. Prints all endpoint URLs

### Post-Deployment Verification

Time to make sure everything is working! 🔍

#### 1. Test the Health Endpoint

```bash
curl $(cd terraform && terraform output -raw cloudfront_url)/health
```

Expected:

```json
{"status": "healthy", "use_s3": true}
```

#### 2. Test Streaming

```bash
curl -X POST $(cd terraform && terraform output -raw cloudfront_url)/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello"}' \
  --no-buffer
```

You should see incremental SSE events arriving one by one (not all at once).

#### 3. Open the Frontend

Navigate to the CloudFront URL in a browser:

```bash
echo $(cd terraform && terraform output -raw cloudfront_url)
```

The chat interface should load, and messages should stream in real-time.

#### 4. Verify Memory Persistence

After chatting, check the memory S3 bucket:

```bash
aws s3 ls s3://$(cd terraform && terraform output -raw s3_memory_bucket)/
```

You should see `.json` files corresponding to conversation sessions.

### Managing Environments

Terraform workspaces enable separate dev, test, and prod environments, each with isolated state and independently named resources.

```bash
# List workspaces
terraform workspace list

# Create and switch to a new environment
terraform workspace new test

# Switch between environments
terraform workspace select dev

# Apply to the selected environment
terraform apply \
  -var-file=terraform.tfvars \
  -var-file=secrets.tfvars \
  -var="environment=test"
```

Each workspace produces resources with the environment name embedded (e.g., `digital-twin-test-api`, `digital-twin-prod-frontend-*`).

### Custom Domain (Optional)

To attach a custom domain (e.g., `yourdomain.com`):

1. Register or transfer a domain to **AWS Route 53**
2. Update `terraform.tfvars`:

```hcl
use_custom_domain = true
root_domain       = "yourdomain.com"
```

3. Apply Terraform:

```bash
terraform apply -var-file=terraform.tfvars -var-file=secrets.tfvars
```

Terraform creates:
- ACM certificate with DNS validation (in `us-east-1`, required by CloudFront)
- Route 53 DNS records (A + AAAA for both root and `www`)
- CloudFront aliases for `yourdomain.com` and `www.yourdomain.com`

Certificate validation is automatic via Route 53 but may take up to 30 minutes.

### Tearing Down Infrastructure 💣

> ⚠️ **This is destructive!** Make sure you really want to delete everything before proceeding.

To destroy all AWS resources for the current workspace:

```bash
cd terraform
terraform workspace select dev
terraform destroy -var-file=terraform.tfvars -var-file=secrets.tfvars
```

Type `yes` to confirm. This removes **all** resources including S3 buckets.

S3 buckets with objects may fail to delete. Empty them first:

```bash
aws s3 rm s3://$(terraform output -raw s3_frontend_bucket) --recursive
aws s3 rm s3://$(terraform output -raw s3_memory_bucket) --recursive
terraform destroy -var-file=terraform.tfvars -var-file=secrets.tfvars
```

---

## 🔌 API Endpoints

| Method | Path | Description | Routing |
|--------|------|-------------|---------|
| `GET` | `/` | API info (provider, storage mode) | API Gateway |
| `GET` | `/health` | Health check | API Gateway |
| `POST` | `/chat` | Buffered chat response | API Gateway |
| `POST` | `/chat/stream` | Streaming SSE chat response | Lambda Function URL |
| `GET` | `/conversation/{session_id}` | Retrieve conversation history | API Gateway |

### Request Format (`/chat` and `/chat/stream`)

```json
{
  "message": "Your message here",
  "session_id": "optional-uuid"
}
```

If `session_id` is omitted, a new UUID is generated and returned.

### Response Format (`/chat`)

```json
{
  "response": "The twin's response text",
  "session_id": "uuid-of-the-session"
}
```

### SSE Event Format (`/chat/stream`)

```
event: session
data: {"session_id": "uuid"}

event: delta
data: {"content": "partial text"}

event: delta
data: {"content": " more text"}

event: done
data: {"message": "complete"}
```

On error:

```
event: error
data: {"error": "error description"}
```

---

## ⚡ Streaming Architecture

The application uses the **OpenAI Agents SDK** (`openai-agents`) with `Runner.run_streamed()` to produce incremental text deltas. These deltas are forwarded as SSE events to the browser.

### Local

FastAPI's `StreamingResponse` sends SSE events directly over HTTP. No special configuration needed.

### AWS

API Gateway HTTP API v2 **buffers all Lambda responses** regardless of configuration. To achieve true streaming on AWS, the architecture uses:

1. **Lambda Function URL** with `RESPONSE_STREAM` invoke mode -- bypasses API Gateway entirely
2. **AWS Lambda Web Adapter (LWA)** -- an official AWS Lambda Layer that runs `uvicorn` inside Lambda, enabling `StreamingResponse` to work natively
3. **CloudFront behavior** -- routes `/chat/stream` requests to the Lambda Function URL origin, while all other requests go to the S3 frontend or API Gateway

The LWA layer is configured via three environment variables on the Lambda function:

| Variable | Value | Purpose |
|----------|-------|---------|
| `AWS_LAMBDA_EXEC_WRAPPER` | `/opt/bootstrap` | Activates the LWA layer |
| `AWS_LWA_INVOKE_MODE` | `response_stream` | Enables streaming mode |
| `PORT` | `8000` | Port uvicorn listens on |

The Lambda handler is set to `run.sh`, which starts uvicorn:

```bash
#!/bin/bash
PATH=$PATH:$LAMBDA_TASK_ROOT/bin \
    PYTHONPATH=$PYTHONPATH:/opt/python:$LAMBDA_RUNTIME_DIR \
    exec python -m uvicorn --port=$PORT server:app
```

---

## 🧠 LLM Provider Configuration

The application supports two LLM providers, toggled by the `GROK_ENABLED` environment variable:

| Provider | Toggle | Model Variable | Default Model |
|----------|--------|---------------|---------------|
| **Grok (xAI)** | `GROK_ENABLED=true` | `GROK_MODEL` | `grok-4-1-fast-reasoning` |
| **OpenAI** | `GROK_ENABLED=false` | `OPENAI_MODEL` | `gpt-4o-mini` |

Both providers use the OpenAI-compatible API format. Grok is accessed through `https://api.x.ai/v1` using the `AsyncOpenAI` client with a custom `base_url`.

The `openai-agents` library provides a unified `Agent` + `Runner` abstraction for both providers, including streaming support via `Runner.run_streamed()`.

---

## 💾 Memory System

Your twin never forgets a conversation! Conversations persist across sessions. Each session is identified by a UUID and stored as a JSON file.

### Local Mode (`USE_S3=false`)

Conversations are stored in the `memory/` directory at the project root as `{session_id}.json`.

### S3 Mode (`USE_S3=true`)

Conversations are stored in the S3 memory bucket as `{session_id}.json` objects. The bucket name is set via the `S3_BUCKET` environment variable (automatically configured by Terraform).

### Memory Format

Each file contains an array of message objects:

```json
[
  {"role": "user", "content": "Hello"},
  {"role": "assistant", "content": "Hi! I'm the digital twin of..."}
]
```

---

## 🔧 Troubleshooting

Something not working? Don't worry -- here are the most common issues and how to fix them.

### Local Development

| Problem | Solution |
|---------|----------|
| `Connection refused` on port 8000 | Ensure the backend is running: `uv run uvicorn server:app --reload` |
| `Connection refused` on port 3000 | Ensure the frontend is running: `npm run dev` |
| OpenAI/Grok API errors | Verify your API key in `backend/.env`. Check you have credits/quota. |
| No streaming (response arrives all at once) | Ensure you are hitting `/chat/stream`, not `/chat`. Check browser DevTools Network tab. |
| Memory not persisting | Ensure the `memory/` directory exists at the project root. Check file permissions. |
| `ModuleNotFoundError` | Run `uv add -r requirements.txt` in the `backend/` directory. |

### AWS Deployment

| Problem | Solution |
|---------|----------|
| `terraform init` fails | Check internet connectivity. Ensure Terraform >= 1.0 is installed. |
| Lambda deployment package build fails | Ensure Docker is running. Check Docker can pull from `public.ecr.aws`. |
| CORS errors in browser | Verify `CORS_ORIGINS` on Lambda includes your CloudFront URL. Must start with `https://`, no trailing `/`. |
| Streaming still buffered on AWS | Verify Lambda Function URL invoke mode is `RESPONSE_STREAM` (not `BUFFERED`). Check CloudFront `/chat/stream` behavior uses `CachingDisabled` policy. |
| `403 Forbidden` on Function URL | Lambda Function URL auth type must be `NONE`. |
| `500 Internal Server Error` | Check CloudWatch Logs at `/aws/lambda/{function-name}`. Verify all environment variables are set. |
| Frontend not updating after deploy | Create a CloudFront invalidation: `aws cloudfront create-invalidation --distribution-id ID --paths "/*"` |
| Terraform state conflicts | Ensure only one person/process runs `terraform apply` at a time. Use remote state for team environments. |

### CloudWatch Log Inspection

```bash
# View recent Lambda logs (live tail)
aws logs tail /aws/lambda/digital-twin-dev-api --follow

# Query average response times
aws logs start-query \
  --log-group-name /aws/lambda/digital-twin-dev-api \
  --start-time $(date -d '1 hour ago' +%s) \
  --end-time $(date +%s) \
  --query-string 'fields @timestamp, @duration
    | filter @type = "REPORT"
    | stats avg(@duration) as avg_ms, max(@duration) as max_ms'
```

---

## 💰 Cost Estimates

Good news -- this is very cheap to run! All AWS services used fall within the AWS Free Tier for low to moderate usage.

| Service | Free Tier | After Free Tier |
|---------|-----------|-----------------|
| Lambda | 1M requests/month | $0.20 per 1M requests |
| API Gateway | 1M requests/month | $1.00 per 1M requests |
| Lambda Function URLs | 1M requests/month | $0.20 per 1M requests |
| S3 | 5 GB storage | $0.023 per GB/month |
| CloudFront | 1 TB transfer/month | ~$0.085 per GB |
| Lambda Web Adapter | Free (open-source layer) | Free |

**Estimated monthly cost for moderate usage (~10,000 conversations):** ~$0.20-$5.00/month, excluding LLM provider API costs.

---

## 📝 Environment Variables Reference

### Backend (`backend/.env`)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `OPENAI_API_KEY` | If using OpenAI | -- | OpenAI API key |
| `XAI_API_KEY` | If using Grok | -- | xAI (Grok) API key |
| `GROK_ENABLED` | No | `false` | `true` to use Grok, `false` for OpenAI |
| `GROK_MODEL` | No | `grok-4-1-fast-reasoning` | Grok model identifier |
| `OPENAI_MODEL` | No | `gpt-4o-mini` | OpenAI model identifier |
| `CORS_ORIGINS` | No | `http://localhost:3000` | Comma-separated allowed origins |
| `USE_S3` | No | `false` | `true` for S3 memory, `false` for local files |
| `S3_BUCKET` | If `USE_S3=true` | -- | S3 bucket name for conversations |
| `MEMORY_DIR` | No | `../memory` | Local memory directory path |

### Lambda-Specific (set by Terraform)

| Variable | Value | Description |
|----------|-------|-------------|
| `AWS_LAMBDA_EXEC_WRAPPER` | `/opt/bootstrap` | Activates Lambda Web Adapter |
| `AWS_LWA_INVOKE_MODE` | `response_stream` | Enables streaming mode |
| `PORT` | `8000` | uvicorn listen port |

### Frontend

| Variable | Description |
|----------|-------------|
| `NEXT_PUBLIC_API_URL` | Base URL for API requests (CloudFront URL in production) |
| `NEXT_PUBLIC_STREAM_URL` | Base URL for streaming requests (same as API URL when using CloudFront) |

### Root (`.env`)

| Variable | Description |
|----------|-------------|
| `AWS_ACCOUNT_ID` | 12-digit AWS account ID |
| `DEFAULT_AWS_REGION` | AWS region (e.g., `eu-central-1`) |
| `PROJECT_NAME` | Resource naming prefix |

---

## 🙏 Acknowledgements

This project is inspired by and based on the course **[Generative and Agentic AI in Production](https://www.udemy.com/course/generative-and-agentic-ai-in-production/)** by **Ed Donner** on Udemy. The course covers building and deploying AI applications with production-grade AWS infrastructure, from local development through Terraform-managed cloud deployments. Highly recommended if you want to go deeper! 🚀

---

## 📄 License

This project is open source under the [MIT License](https://opensource.org/licenses/MIT). Feel free to use, modify, and distribute it.

---

*Built with ❤️ from Berlin by Juan Ma -- entrepreneur, software engineer, and Gen AI enthusiast.*
