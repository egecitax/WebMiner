# WebSailor: Tek bir URL'yi {DIRECT_PRODUCT, RELATED, NOT_RELATED} sınıflar.
# Üretim politikası: Sadece ETİKET; ek metin gelirse regex ile ayıklarız.

# create_system_prompt: Modeli tek kelimelik (etiket) çıkışa zorlar,
# örneklerle karar sınırlarını netleştirir (PDP vs kategori vs statik).

# Üretimi kısa tut (ör. 1–3 token): "gereksiz metin" riskini azaltır,
# sınıflandırma gecikmesini düşürür.

# QwenSummarizer: PDP içeriğinden 4–6 maddelik kısa ürün özeti beklenir.
# Odak: model adı, kategori, teknoloji (ZoomX/Flyknit/React/Air), kullanım (running/…),
# yastıklama/denge/tutunma, üst malzeme, belirgin özellikler, (varsa) fiyat/cinsiyet.
# Pazarlama abartısı yok, kısa cümleler.

# PDP guard: İçerik PDP değilse/çok zayıfsa özet üretmeyebilir — yanlış pozitifleri azaltır.

import re
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

# yalnızca etiketi yakalaması için
LABEL_RE = re.compile(r'\b(DIRECT_PRODUCT|RELATED|NOT_RELATED)\b')

class WebSailor:
    def __init__(self,model_path="Alibaba-NLP/WebSailor-3B"):
        print("🚀 Loading WebSailor model...")
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            device_map="auto"
        )
        if self.tokenizer.pad_token_id is None:
            self.tokenizer.pad_token_id = self.tokenizer.eos_token_id

    def create_system_prompt(self):
        # Örneklerde açıklama olan kısımları koruyabilirsin; önemli olan kısa üretimi zorlamamız.
        return """Goal
Classify a single URL into exactly one of: DIRECT_PRODUCT, RELATED, NOT_RELATED.
Output exactly one label in UPPERCASE, nothing else.

Examples
https://www.nike.com/t/air-max-90-shoes-CT1030-100 → DIRECT_PRODUCT
https://www.nike.com/w/mens-shoes-nik1zy7ok → RELATED
https://static.nike.com/a/images/.../product.jpg → NOT_RELATED
https://www.nike.com/ → RELATED
"""

    def _classify_one(self, url: str) -> str:
        prompt = (
            self.create_system_prompt()
            + f"\nURL: {url}\nLABEL:"
        )

        inputs = self.tokenizer(
            prompt,
            return_tensors='pt',
            truncation=True,
            max_length=1024
        ).to(self.model.device)

        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=3,          # kısa üretir
                do_sample=False,            # greedy
                temperature=0.0,            # deterministik
                top_p=1.0,
                num_beams=1,
                pad_token_id=self.tokenizer.pad_token_id,
                eos_token_id=self.tokenizer.eos_token_id
            )

        new_tokens = outputs[0][inputs['input_ids'].shape[1]:]
        raw = self.tokenizer.decode(new_tokens, skip_special_tokens=True)

        m = LABEL_RE.search(raw)
        label = m.group(1) if m else "RELATED"  # alışveriş bağlamında güvenli varsayılan
        return label

    def run(self, url):

        label = self._classify_one(url)
        print(f"{url} → {label}")
        return label

    #----------------------------------------SUMMARIZING-------------------------------------------------------

class QwenSummarizer:

     def __init__(self, model_path="Qwen/Qwen3-1.7B"):
        """
        model_path: Qwen 3'ün HF id'si. Örn:
            - Qwen/Qwen3-1.8B-Instruct
            - Qwen/Qwen3-3B-Instruct
            - Qwen/Qwen3-7B-Instruct
        """
        print(f"🧠 Loading summarizer: {model_path}")
        self.tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            device_map="auto",
            trust_remote_code=True,

        )
        if self.tokenizer.pad_token_id is None:
            self.tokenizer.pad_token_id = self.tokenizer.eos_token_id

     def summarize(self, url: str, html: str, max_new_tokens: int = 2048) -> str:

        sys = (
                "You are a concise product copywriter for Nike PDP pages. "
                "Write a short English summary with 4–6 bullets. "
                "Prioritize model name, category (shoe/clothing), key tech (ZoomX, Flyknit, React, Air), "
                "intended sport/use (running, training, lifestyle), cushioning/stability/traction notes, "
                "upper/material details, notable features, and colorway. "
                "If price/gender is clearly present in the content, include it. "
                "No marketing fluff; keep each bullet short."
                "/no_think"
            )

        prompt = (
                f"{sys}\n\nURL: {url}\n\n"
                f"Page Content:\n{html}\n\n"
                "Bulleted summary:"
            )

        inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                max_length=2048
            ).to(self.model.device)

        with torch.no_grad():
            out = self.model.generate(
                    **inputs,
                    max_new_tokens=max_new_tokens,
                    do_sample=False,
                    num_beams=1,
                    pad_token_id=self.tokenizer.pad_token_id,
                    eos_token_id=self.tokenizer.eos_token_id
                )

        new_tokens = out[0][inputs["input_ids"].shape[1]:]
        text = self.tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
        return text or "No summary generated."

