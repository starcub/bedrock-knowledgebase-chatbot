import os
from typing import List, Dict, Any, Tuple, Optional

import boto3
import streamlit as st
from botocore.config import Config
from dotenv import load_dotenv


# ---------- Env & AWS Clients ----------
load_dotenv()

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_KB_ID = os.getenv("BEDROCK_KB_ID", "")
DEFAULT_MODEL_ID = os.getenv("DEFAULT_MODEL_ID", "")
MAX_TOKENS_DEFAULT = int(os.getenv("MAX_TOKENS", "1024"))
TEMPERATURE_DEFAULT = float(os.getenv("TEMPERATURE", "0.2"))
TOP_P_DEFAULT = float(os.getenv("TOP_P", "0.9"))

# Create AWS session using credentials from Streamlit inputs
with st.sidebar:
    st.subheader("AWS Credentials Configuration")
    aws_access_key_id = st.text_input("AWS Access Key ID", value="", type="password")
    aws_secret_access_key = st.text_input("AWS Secret Access Key", value="", type="password")
    region = st.text_input("AWS Region", value=AWS_REGION)
    kb_id = st.text_input("Knowledge Base ID", value=BEDROCK_KB_ID, help="Your Bedrock Knowledge Base identifier")

# Create session with provided credentials if available, otherwise use default credential chain
session_kwargs = {"region_name": region}
if aws_access_key_id and aws_secret_access_key:
    session_kwargs.update({
        "aws_access_key_id": aws_access_key_id,
        "aws_secret_access_key": aws_secret_access_key
    })

session = boto3.Session(**session_kwargs)
bedrock = session.client("bedrock")
agent_runtime = session.client("bedrock-agent-runtime")


# ---------- Helpers ----------

def is_claude_sonnet_4_5(model_id: str) -> bool:
	"""Check if the model is Claude Sonnet 4.5 which has parameter limitations."""
	# Claude Sonnet 4.5 is identified by model IDs containing "claude-sonnet-4-5"
	return "claude-sonnet-4-5" in model_id.lower()


def build_model_arn(model_id: str, region: str, requires_profile: bool) -> str:
	if requires_profile:
		return f"us.{model_id}"
	return model_id


def get_inference_profile_arn_for_model(model_arn: str) -> str:
	"""Return an inference profile ARN for the given foundation model ARN, if available.

	Falls back to empty string if none found or API not available.
	"""
	try:
		# API returns summaries; naming can vary by SDK version, handle defensively
		resp = bedrock.list_inference_profiles(byModelArn=model_arn)
		# Possible keys
		candidates = (
			resp.get("inferenceProfileSummaries")
			or resp.get("inferenceProfiles")
			or []
		)
		for item in candidates:
			arn = (
				item.get("inferenceProfileArn")
				or item.get("arn")
			)
			if arn:
				return arn
	except Exception as e:
		# Silently ignore and let caller fall back to model ARN
		pass
	return ""


def list_models_for_selection() -> List[Dict[str, Any]]:
	"""List Bedrock models suitable for text/chat, resolving inference profiles when required.

	Returns list of dicts with: modelId, providerName, modelName, modalities, inferenceTypesSupported,
	invokeArn (model or inference profile ARN), usesInferenceProfile (bool)
	"""
	models: List[Dict[str, Any]] = []

	# Only query TEXT modality since CHAT is not supported
	resp_text = bedrock.list_foundation_models(byOutputModality="TEXT")
	summaries = resp_text.get("modelSummaries") or []

	for m in summaries:
		if m.get("inferenceTypesSupported") == ["PROVISIONED"]:
			continue

		modalities = (
			m.get("outputModalities")
			or m.get("modalities")
			or []
		)
		inference_types = m.get("inferenceTypesSupported") or []
		model_id = m.get("modelId")
		provider = m.get("providerName")
		name = m.get("modelName")

		# Decide if the model requires inference profile
		requires_profile = (
			"INFERENCE_PROFILE" in inference_types
			and not any(t in inference_types for t in ("ON_DEMAND", "PROVISIONED"))
		)

		foundation_arn = build_model_arn(model_id, AWS_REGION, requires_profile) if model_id else ""

		invoke_arn = foundation_arn
		uses_profile = False
		if requires_profile:
			uses_profile = True

		models.append({
			"modelId": model_id,
			"providerName": provider,
			"modelName": name,
			"modalities": modalities,
			"inferenceTypesSupported": inference_types,
			"invokeArn": invoke_arn,
			"usesInferenceProfile": uses_profile,
		})

	# Deduplicate by modelId preserving order
	seen = set()
	uniq: List[Dict[str, Any]] = []
	for m in models:
		mid = m["modelId"]
		if mid not in seen:
			uniq.append(m)
			seen.add(mid)
	
	# Sort models alphabetically by modelId
	uniq.sort(key=lambda x: x["modelId"])
	return uniq


def do_retrieve_and_generate(
	query: str,
	kb_id: str,
	model_arn: str,
	max_tokens: int,
	temperature: Optional[float],
	top_p: Optional[float],
	system_prompt: Optional[str] = None,
) -> Dict[str, Any]:
	"""Call Bedrock Knowledge Base retrieve-and-generate."""
	try:
		# Build textInferenceConfig with only the parameters that are not None
		text_inference_config = {"maxTokens": max_tokens}
		
		if temperature is not None:
			text_inference_config["temperature"] = temperature
		if top_p is not None:
			text_inference_config["topP"] = top_p
		
		generation_cfg: Dict[str, Any] = {
			"inferenceConfig": {
				"textInferenceConfig": text_inference_config
			}
		}
		if system_prompt and system_prompt.strip():
			generation_cfg["promptTemplate"] = {"textPromptTemplate": system_prompt}

		resp = agent_runtime.retrieve_and_generate(
			input={"text": query},
			retrieveAndGenerateConfiguration={
				"type": "KNOWLEDGE_BASE",
				"knowledgeBaseConfiguration": {
					"knowledgeBaseId": kb_id,
					"modelArn": model_arn,
					"generationConfiguration": generation_cfg,
				},
			},
		)
		return resp
	except Exception as e:
		error_message = str(e)
		if "AccessDeniedException" in error_message:
			raise Exception("AWS access denied. Please check your credentials and permissions.")
		elif "ResourceNotFoundException" in error_message:
			raise Exception("Knowledge base or model not found. Please check your KB ID and model selection.")
		elif "ValidationException" in error_message:
			raise Exception("Invalid parameters. Please check your configuration.")
		elif "ThrottlingException" in error_message:
			raise Exception("Request rate exceeded. Please try again in a few moments.")
		else:
			raise Exception(f"Error calling Bedrock: {error_message}")


def render_citations(citations: List[Dict[str, Any]]):
	if not citations:
		return
	st.markdown("**Sources**")
	for c_idx, c in enumerate(citations, start=1):
		refs = c.get("retrievedReferences") or []
		for r in refs:
			title = (
				r.get("metadata", {}).get("x-amz-bedrock-kb-source-uri")
				or r.get("location", {}).get("s3Location", {}).get("uri")
				or r.get("location", {}).get("type")
			)
			chunk = r.get("content", {}).get("text")
			if title:
				st.markdown(f"- {c_idx}. {title}")
			if chunk:
				with st.expander(f"Preview {c_idx}"):
					st.write(chunk)


# ---------- UI ----------

st.set_page_config(page_title="Bedrock KB RAG Chat", page_icon="💬", layout="centered")

st.title("💬 Bedrock Knowledge Base Chat")

with st.sidebar:
	st.subheader("Settings")
	system_prompt = st.text_area("System prompt (optional)", value=
	"""Persona

-	You are an AI-powered personal assistant, designed to answer questions and provide information.
-	You provide accurate, concise, and relevant information based on the provided knowledge base.
-	You maintain a formal and professional tone, suitable for business communications.

$search_results$

""", height=300, help="Template injected as the system prompt for generation.")

	# Load models lazily to avoid slow startup
	if st.button("Load Models"):
		st.session_state["models_cache"] = list_models_for_selection()

	models_cache: List[Dict[str, Any]] = st.session_state.get("models_cache")
	if models_cache is None:
		try:
			models_cache = list_models_for_selection()
		except Exception as e:
			st.warning(f"Failed to list models: {e}")
			models_cache = []
		st.session_state["models_cache"] = models_cache

	def _format_option(m: Dict[str, Any]) -> str:
		label = f"{m['modelId']} — {m['providerName']}"
		if m.get("usesInferenceProfile"):
			label += " [profile]"
		return label

	model_options = [
		_format_option(m) for m in models_cache
	]

	# Set default model index - prioritize Claude Sonnet 4.5, then DEFAULT_MODEL_ID, then first model
	default_model_index = 0
	
	# First, try to find Claude Sonnet 4.5
	for idx, m in enumerate(models_cache):
		if m["modelId"] == "anthropic.claude-sonnet-4-5-20250929-v1:0":
			default_model_index = idx
			break
	else:
		# If Claude Sonnet 4.5 not found, try DEFAULT_MODEL_ID
		if DEFAULT_MODEL_ID:
			for idx, m in enumerate(models_cache):
				if m["modelId"] == DEFAULT_MODEL_ID:
					default_model_index = idx
					break

	selected_idx = st.selectbox(
		"Model",
		options=range(len(model_options)) if model_options else [0],
		format_func=lambda i: model_options[i] if model_options else "No models available",
		index=min(default_model_index, len(model_options) - 1) if model_options else 0,
		disabled=not bool(model_options),
	)

	max_tokens = st.slider("Max tokens", 256, 4096, MAX_TOKENS_DEFAULT, step=64)
	
	# Get the selected model to check if it's Claude Sonnet 4.5
	selected_model = models_cache[selected_idx] if models_cache else None
	model_id = selected_model["modelId"] if selected_model else ""
	is_claude_4_5 = is_claude_sonnet_4_5(model_id)
	
	if is_claude_4_5:
		st.info("⚠️ Claude Sonnet 4.5 only supports either Temperature OR Top P, not both.")
		
		# Radio button to choose parameter type
		param_choice = st.radio(
			"Choose parameter to control:",
			["Temperature", "Top P"],
			index=0,
			help="Claude Sonnet 4.5 requires choosing either Temperature or Top P, not both."
		)
		
		if param_choice == "Temperature":
			temperature = st.slider("Temperature", 0.0, 1.0, TEMPERATURE_DEFAULT, step=0.05)
			top_p = None  # Don't use top_p for Claude 4.5
		else:
			top_p = st.slider("Top P", 0.0, 1.0, TOP_P_DEFAULT, step=0.05)
			temperature = None  # Don't use temperature for Claude 4.5
	else:
		# Standard behavior for other models
		temperature = st.slider("Temperature", 0.0, 1.0, TEMPERATURE_DEFAULT, step=0.05)
		top_p = st.slider("Top P", 0.0, 1.0, TOP_P_DEFAULT, step=0.05)

	st.markdown("---")
	st.caption("Tip: Use the Load Models button if new models were enabled in your account.")

if "messages" not in st.session_state:
	st.session_state["messages"] = []

for role, content in st.session_state["messages"]:
	with st.chat_message(role):
		st.markdown(content)

prompt = st.chat_input("Ask about your knowledge base…")

if prompt:
	if not kb_id:
		st.error("Please set BEDROCK_KB_ID in sidebar or .env")
		st.stop()
	if not model_options:
		st.error("No available models. Check Bedrock access/region.")
		st.stop()
	if not aws_access_key_id or not aws_secret_access_key:
		st.error("Please enter your AWS credentials in the sidebar.")
		st.stop()

	st.session_state["messages"].append(("user", prompt))
	with st.chat_message("user"):
		st.markdown(prompt)

	# Resolve selected invoke ARN (model or inference profile)
	selected_model = models_cache[selected_idx]
	model_id = selected_model["modelId"]
	invoke_arn = selected_model.get("invokeArn") or build_model_arn(model_id, region, selected_model.get("usesInferenceProfile", False))

	with st.chat_message("assistant"):
		with st.spinner("Thinking with your knowledge base…"):
			try:
				resp = do_retrieve_and_generate(
					query=prompt,
					kb_id=kb_id,
					model_arn=invoke_arn,
					max_tokens=max_tokens,
					temperature=temperature,
					top_p=top_p,
					system_prompt=system_prompt,
				)
				output_text = resp.get("output", {}).get("text") or "(No text output)"
				st.markdown(output_text)
				st.session_state["messages"].append(("assistant", output_text))
				citations = resp.get("citations") or []
				render_citations(citations)
			except Exception as e:
				st.error(str(e))
