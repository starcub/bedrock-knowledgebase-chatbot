# RAG Chatbot for Amazon Bedrock Knowledge Bases (PoC)

A minimal Streamlit chatbot that connects to an Amazon Bedrock Knowledge Base and lets you evaluate different Bedrock foundation models via retrieve-and-generate.

## Prerequisites
- Python 3.9+
- AWS account with Amazon Bedrock access in your chosen region
- A configured Bedrock Knowledge Base (index built)
- AWS credentials configured (via `~/.aws/credentials`, environment, or instance role)

## Setup
1. Create and activate a virtual environment.
2. Install dependencies:
```bash
pip install -r requirements.txt
```
3. Copy `.env.example` to `.env` and set values:
```bash
# Windows PowerShell
copy .env.example .env
```
Set:
- `AWS_REGION` (e.g., `us-east-1`)
- `BEDROCK_KB_ID` (your Knowledge Base ID)

Optionally set default model and generation params.

## Run
```bash
streamlit run streamlit_app.py
```

## Features
- Discover and select Bedrock foundation models (text/chat modalities)
- Retrieve-and-generate using your Bedrock Knowledge Base
- Simple chat history UI with source citations

## Notes
- Model ARNs are constructed from selected `modelId` and `AWS_REGION`.
- Access and model availability vary by region/account.
