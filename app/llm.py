
import os
from openai import AzureOpenAI
from dotenv import load_dotenv
load_dotenv()

def get_client():
    return AzureOpenAI(
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2025-01-01-preview"),
    )

def chat(messages: list, temp=0) -> str:
    
    client = get_client()
    resp = client.chat.completions.create(
        model=os.getenv("MODEL_NAME", "gpt-4o"),
        messages=messages,
        temperature=temp,
    )
    return resp.choices[0].message.content

def get_llm(temp=0):
    
    from langchain_openai import AzureChatOpenAI
    return AzureChatOpenAI(
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2025-01-01-preview"),
        azure_deployment=os.getenv("MODEL_NAME", "gpt-4o"),
        temperature=0,
    )
