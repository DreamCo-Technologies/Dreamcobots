"""QLoRA CUDA runtime checks and model-loading configuration."""
from __future__ import annotations

def qlora_loading_kwargs(recipe, torch):
    arch=recipe.get("architecture",{})
    if arch.get("adapter")!="qlora": return {}
    if not torch.cuda.is_available():
        raise RuntimeError("QLoRA requires a CUDA GPU; refusing CPU fallback")
    try:
        from transformers import BitsAndBytesConfig
    except ImportError as exc:
        raise RuntimeError("QLoRA requires Transformers BitsAndBytesConfig") from exc
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    return {"quantization_config":BitsAndBytesConfig(load_in_4bit=True,
             bnb_4bit_quant_type=str(arch.get("quant_type","nf4")),
             bnb_4bit_use_double_quant=bool(arch.get("double_quant",True)),
             bnb_4bit_compute_dtype=dtype),
            "device_map":"auto","torch_dtype":dtype}

def prepare_qlora_model(model, recipe):
    if recipe.get("architecture",{}).get("adapter")!="qlora": return model
    try:
        from peft import prepare_model_for_kbit_training
    except ImportError as exc:
        raise RuntimeError("QLoRA requires PEFT prepare_model_for_kbit_training") from exc
    return prepare_model_for_kbit_training(
        model,
        use_gradient_checkpointing=bool(recipe.get("runtime",{}).get("gradient_checkpointing",True)),
    )
