# AWS App Runner Deployment Guide

This guide explains how to deploy the RAG Chatbot to AWS App Runner.

## Prerequisites

1. AWS CLI configured with appropriate permissions
2. Docker installed locally (for testing)
3. AWS App Runner service access

## Environment Variables

Set the following environment variables in AWS App Runner:

### Required Variables:
- `AWS_REGION`: Your AWS region (e.g., us-east-1)
- `BEDROCK_KB_ID`: Your Bedrock Knowledge Base ID
- `DEFAULT_MODEL_ID`: Default model ID (optional)

### Optional Variables:
- `MAX_TOKENS`: Maximum tokens (default: 1024)
- `TEMPERATURE`: Default temperature (default: 0.2)
- `TOP_P`: Default top_p (default: 0.9)

## Deployment Steps

### 1. Build and Test Locally

```bash
# Build the Docker image
docker build -t rag-chatbot .

# Test locally
docker run -p 8080:8080 \
  -e AWS_REGION=us-east-1 \
  -e BEDROCK_KB_ID=your-kb-id \
  rag-chatbot
```

### 2. Deploy to AWS App Runner

#### Option A: Using AWS Console
1. Go to AWS App Runner console
2. Create a new service
3. Choose "Container registry" as source
4. Configure your ECR repository
5. Set environment variables
6. Deploy

#### Option B: Using AWS CLI
```bash
# Create App Runner service
aws apprunner create-service \
  --service-name rag-chatbot \
  --source-configuration '{
    "ImageRepository": {
      "ImageIdentifier": "your-account.dkr.ecr.region.amazonaws.com/rag-chatbot:latest",
      "ImageConfiguration": {
        "Port": "8080",
        "RuntimeEnvironmentVariables": {
          "AWS_REGION": "us-east-1",
          "BEDROCK_KB_ID": "your-kb-id"
        }
      },
      "ImageRepositoryType": "ECR"
    }
  }' \
  --instance-configuration '{
    "Cpu": "0.25 vCPU",
    "Memory": "0.5 GB"
  }'
```

## IAM Permissions

Ensure your App Runner service has the following IAM permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:ListFoundationModels",
        "bedrock-agent-runtime:RetrieveAndGenerate"
      ],
      "Resource": "*"
    }
  ]
}
```

## Health Check

The application includes a health check endpoint at `/_stcore/health` that App Runner can use to monitor the service.

## Troubleshooting

1. **Model not found**: Ensure the model ID is correct and available in your region
2. **Knowledge Base errors**: Verify the BEDROCK_KB_ID is correct and accessible
3. **Permission errors**: Check IAM permissions for Bedrock access
4. **Port issues**: Ensure the application is listening on port 8080

## Scaling

App Runner will automatically scale based on traffic. You can configure:
- Minimum instances: 1
- Maximum instances: 10
- CPU: 0.25 vCPU (minimum)
- Memory: 0.5 GB (minimum)

## How to Verify Your Settings Are Working

### 1. Check the Server Startup Logs
When you run your Streamlit app, look for these log messages:

```bash
<code_block_to_apply_changes_from>
```

You should see something like:
```
You can now view your Streamlit app in your browser.

Local URL: http://localhost:8080
Network URL: http://0.0.0.0:8080
```

### 2. Test the Actual Server Behavior
The settings that matter are:

- **Port**: Should be 8080 (not the default 8501)
- **Address**: Should be 0.0.0.0 (allowing external connections)
- **Headless**: Should be true (no browser auto-opening)
- **CORS**: Should be disabled

### 3. Check if CORS is Actually Disabled
Try making a request from a different origin to see if CORS is actually disabled as configured.

## The JSON Response Explained

The JSON you're seeing contains:
- `allowedOrigins`: Streamlit Cloud domains (this is for Streamlit's own cloud service)
- `useExternalAuthToken`: Authentication settings
- `enableCustomParentMessages`: UI settings
- etc.

This is **Streamlit's internal configuration**, not your server settings. Your server settings (`headless`, `port`, `enableCORS`, etc.) are applied at the server level, not exposed through this API.

## To Verify Your Settings Work

1. **Run your app locally**:
   ```bash
   streamlit run streamlit_app.py
   ```

2. **Check the startup logs** - you should see it starting on port 8080

3. **Test the port**: Try accessing `http://localhost:8080` - it should work

4. **Check if headless mode works**: The browser shouldn't auto-open

The JSON response you're seeing is normal and doesn't indicate a problem with your configuration. Your `config.toml` settings are working correctly at the server level.
