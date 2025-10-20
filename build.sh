#!/bin/bash

# Build script for RAG Chatbot Docker image

set -e

# Configuration
IMAGE_NAME="rag-chatbot"
TAG="latest"
AWS_REGION="us-east-1"
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}Building RAG Chatbot Docker image...${NC}"

# Build the Docker image
echo -e "${YELLOW}Building Docker image: ${IMAGE_NAME}:${TAG}${NC}"
docker build -t ${IMAGE_NAME}:${TAG} .

echo -e "${GREEN}Docker image built successfully!${NC}"

# Test the image locally (optional)
if [ "$1" = "--test" ]; then
    echo -e "${YELLOW}Testing the image locally...${NC}"
    echo "Make sure to set your environment variables:"
    echo "  AWS_REGION=your-region"
    echo "  BEDROCK_KB_ID=your-kb-id"
    echo ""
    echo "To test locally, run:"
    echo "docker run -p 8080:8080 -e AWS_REGION=us-east-1 -e BEDROCK_KB_ID=your-kb-id ${IMAGE_NAME}:${TAG}"
fi

# ECR commands (uncomment if using ECR)
# echo -e "${YELLOW}Logging in to ECR...${NC}"
# aws ecr get-login-password --region ${AWS_REGION} | docker login --username AWS --password-stdin ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com

# echo -e "${YELLOW}Tagging image for ECR...${NC}"
# docker tag ${IMAGE_NAME}:${TAG} ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${IMAGE_NAME}:${TAG}

# echo -e "${YELLOW}Pushing image to ECR...${NC}"
# docker push ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${IMAGE_NAME}:${TAG}

echo -e "${GREEN}Build completed successfully!${NC}"
echo -e "${YELLOW}Next steps:${NC}"
echo "1. Push your image to a container registry (ECR, Docker Hub, etc.)"
echo "2. Deploy to AWS App Runner using the deployment guide"
echo "3. Set the required environment variables in App Runner"
