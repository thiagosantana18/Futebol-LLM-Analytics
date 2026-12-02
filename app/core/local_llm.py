"""Carregamento e inferência exclusivamente local com Transformers."""
from functools import lru_cache
from typing import Any

from app.core.config import get_settings


@lru_cache(maxsize=1)
def get_text_generation_pipeline() -> Any:
    """Carrega o modelo Hugging Face uma vez por processo.

    O primeiro uso pode baixar os pesos do Hugging Face Hub. Depois disso, os
    arquivos ficam no cache local do Hugging Face. Nenhuma API de inferência é
    chamada: o texto é gerado no dispositivo configurado em LLM_DEVICE.
    """
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
    except ImportError as exc:
        raise RuntimeError(
            "Dependências do LLM ausentes. Instale requirements.txt e uma versão "
            "compatível do PyTorch."
        ) from exc

    settings = get_settings()
    try:
        device = int(settings.LLM_DEVICE)
    except ValueError as exc:
        raise RuntimeError("LLM_DEVICE deve ser -1 (CPU) ou o índice inteiro de uma GPU.") from exc

    if device < -1:
        raise RuntimeError("LLM_DEVICE deve ser -1 (CPU) ou um índice de GPU CUDA a partir de 0.")
    if device >= 0:
        if not torch.cuda.is_available():
            raise RuntimeError("Foi solicitada uma GPU, mas CUDA não está disponível neste ambiente.")
        if device >= torch.cuda.device_count():
            raise RuntimeError(f"GPU {device} não encontrada. GPUs CUDA disponíveis: {torch.cuda.device_count()}.")
        dtype = torch.float16
    else:
        dtype = torch.float32
    tokenizer = AutoTokenizer.from_pretrained(
        settings.MODEL_ID,
        local_files_only=settings.HF_LOCAL_FILES_ONLY,
    )
    model = AutoModelForCausalLM.from_pretrained(
        settings.MODEL_ID,
        torch_dtype=dtype,
        local_files_only=settings.HF_LOCAL_FILES_ONLY,
    )
    if tokenizer.pad_token_id is None and tokenizer.eos_token_id is not None:
        tokenizer.pad_token = tokenizer.eos_token

    return pipeline(
        task="text-generation",
        model=model,
        tokenizer=tokenizer,
        device=device,
    )


def generate_text(
    prompt: str,
    system_prompt: str = "Você é um analista de futebol. Responda em português do Brasil.",
    max_new_tokens: int | None = None,
    temperature: float | None = None,
) -> str:
    """Gera texto com o modelo local Qwen (ou MODEL_ID configurado)."""
    settings = get_settings()
    generator = get_text_generation_pipeline()
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]
    selected_temperature = (
        temperature if temperature is not None else settings.LLM_TEMPERATURE
    )
    generation_args = {
        "max_new_tokens": max_new_tokens if max_new_tokens is not None else settings.LLM_MAX_NEW_TOKENS,
        "do_sample": selected_temperature > 0,
        "return_full_text": False,
    }
    if selected_temperature > 0:
        generation_args.update({"temperature": selected_temperature, "top_p": 0.9})
    generated = generator(messages, **generation_args)
    if not generated:
        return "Não foi possível gerar uma resposta com os dados disponíveis."

    text = generated[0].get("generated_text", "")
    if isinstance(text, list):
        assistant_messages = [item for item in text if item.get("role") == "assistant"]
        text = assistant_messages[-1].get("content", "") if assistant_messages else ""
    return str(text).strip()


def get_langchain_llm() -> Any:
    """Adapta o mesmo pipeline local para uso pelo agente LangChain."""
    try:
        from langchain_huggingface import HuggingFacePipeline
    except ImportError as exc:
        raise RuntimeError(
            "Instale langchain-huggingface para habilitar o agente ReAct."
        ) from exc
    return HuggingFacePipeline(
        pipeline=get_text_generation_pipeline(),
        pipeline_kwargs={
            "max_new_tokens": 180,
            "do_sample": False,
            "return_full_text": False,
        },
    )
