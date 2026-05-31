from langchain_core.documents import Document as LCDocument
from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from langchain.chains.combine_documents import create_stuff_documents_chain

from app.config import settings


def _get_llm(model_string: str) -> BaseChatModel:
    provider, model = model_string.split("/", 1)

    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(api_key=settings.groq_api_key, model=model)
    elif provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(google_api_key=settings.gemini_api_key, model=model)
    elif provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(api_key=settings.openai_api_key, model=model)
    elif provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(api_key=settings.anthropic_api_key, model=model)
    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")


async def get_answer(question: str, chunks: list[dict], model: str | None = None) -> dict:
    model_string = model or settings.default_llm_model
    llm = _get_llm(model_string)

    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            (
                "You are a document assistant. Answer questions based ONLY on the provided context. "
                "If the context doesn't contain the answer, say "
                "'I don't have enough information to answer this question.'"
            ),
        ),
        ("human", "Context:\n{context}\n\nQuestion: {input}"),
    ])

    chain = create_stuff_documents_chain(llm, prompt)

    lc_docs = [
        LCDocument(
            page_content=chunk["content"],
            metadata={
                "chunk_id": str(chunk["id"]),
                "document_id": str(chunk["document_id"]),
            },
        )
        for chunk in chunks
    ]

    answer = await chain.ainvoke({"input": question, "context": lc_docs})

    citations = [
        {
            "chunk_id": str(chunk["id"]),
            "document_id": str(chunk["document_id"]),
            "relevance_score": chunk["relevance_score"],
            "content_preview": chunk["content"][:200],
        }
        for chunk in chunks
    ]

    return {
        "answer": answer,
        "citations": citations,
        "model": model_string,
        "tokens_used": 0,
    }
