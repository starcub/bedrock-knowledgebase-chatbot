@echo off
REM Build script for RAG Chatbot Docker image

set IMAGE_NAME=008955168640.dkr.ecr.us-east-1.amazonaws.com/i2i-logic-rag-chatbot
set TAG=latest
set AWS_REGION=us-east-1

echo Building RAG Chatbot Docker image...

REM Build the Docker image
echo Building Docker image: %IMAGE_NAME%:%TAG%
docker build -t %IMAGE_NAME%:%TAG% .

if %ERRORLEVEL% NEQ 0 (
    echo Error building Docker image
    exit /b 1
)

echo Docker image built successfully!

REM Test the image locally (optional)
if "%1"=="--test" (
    echo Testing the image locally...
    echo Make sure to set your environment variables:
    echo   AWS_REGION=your-region
    echo   BEDROCK_KB_ID=your-kb-id
    echo.
    echo To test locally, run:
    echo docker run -p 8080:8080 -e AWS_REGION=us-east-1 -e BEDROCK_KB_ID=your-kb-id %IMAGE_NAME%:%TAG%
)

echo Build completed successfully!
echo Next steps:
echo 1. Push your image to a container registry (ECR, Docker Hub, etc.)
echo 2. Deploy to AWS App Runner using the deployment guide
echo 3. Set the required environment variables in App Runner
