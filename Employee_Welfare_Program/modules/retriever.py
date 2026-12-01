
def get_retriever(vectorstore, config):
    """
    Retrieve the context from vectorstore
    """

    retriever_type = config.get("retriever").get("type")

    if retriever_type == "base":
        print("Using base retriever(simple similarity search)")
        return vectorstore.as_retriever(search_kwargs = {"k": config["retriever"]["top_k"]})
    else:
        raise ValueError(f"Unsupported retriever_type: {retriever_type}")