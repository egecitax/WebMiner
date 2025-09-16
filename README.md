# WebMiner 🕸️

WebMiner, web sitelerinden **ürün sayfalarını (PDP - Product Detail Page)** tespit edip toplamak için geliştirilmiş akıllı bir web scraping ve gezinme aracıdır.  
Klasik scraping yöntemlerinden farklı olarak, **LLM (Large Language Model)** entegrasyonu sayesinde linkler sınıflandırılır ve yalnızca ilgili sayfalar derinlemesine işlenir.

---

## 🚀 Özellikler

- **Jina Reader** kullanarak HTML → JSON/Markdown dönüşümü
- Sayfalardan otomatik link çıkarımı
- LLM ile link sınıflandırma:
  - **Direct Product (PDP)**: ürün sayfaları
  - **Candidate Links**: aday olarak tekrar işlenecek sayfalar
- **Visited listesi** ile tekrar eden linklerin önlenmesi
- **Derinlik kısıtlaması (MAX_DEPTH=3)** ile sınırlı gezinme
- Ürün içeriklerinin temiz formatta toplanması

---

## 🛠️ Kurulum

### Gereksinimler
- Python 3.9+
- `transformers`
- `torch`
- `requests`
- `jina` (Jina Reader için)

### Adımlar
```bash
# Repoyu klonla
git clone https://github.com/egecitax/WebMiner
cd WebMiner

# Sanal ortam oluştur ve bağımlılıkları yükle
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
