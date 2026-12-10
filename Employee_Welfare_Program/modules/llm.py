"""
This module setup the llm based on the llm provider
"""
import os
import ollama
from dotenv import load_dotenv
from pathlib import Path 
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_ollama import ChatOllama, OllamaEmbeddings
from modules.utils import load_config

load_dotenv(Path.cwd()/"config"/".env")
config = load_config()

def get_llm():
    """
    Get llm client by provider
    """
    provider = config["provider"]
    api_key = os.getenv("API_KEY")
    base_url = os.getenv("BASE_URL")
    
    if provider == "openai":
        if not api_key:
            raise ValueError("API_KEY not found in .env")
        # print("Loading llm model...")
        client = ChatOpenAI(api_key=api_key, base_url=base_url,model=config[provider]["llm_model"])
        #client = OpenAI(api_key=api_key, base_url=base_url)
        return client
    
    elif provider == "ollama":
        # print("Loading llm model...")
        client = ChatOllama(model=config[provider]["llm_model"])
        return client
        #return config["ollama"]["llm_model"]
    else:
        raise ValueError(f"Unsupported llm provider: {provider}")

    
def get_embedding_model(provider: str):
    """
    Get embadding model by provider
    """
    provider = provider.lower()

    if provider == "openai":
        api_key = os.getenv("API_KEY")
        base_url = os.getenv("BASE_URL")
        if not api_key:
            raise ValueError("API_KEY not found in .env")
        print("Loading OpenAI embedding model...")
        return OpenAIEmbeddings(model=config["openai"]["embed_model"], api_key=api_key, base_url=base_url)
     
    elif provider == "ollama":
        print("Loading Ollama embedding model...")
        return OllamaEmbeddings(model=config["ollama"]["embed_model"])
    else:
        raise ValueError(f"Unsupported embedding provider: {provider}")
