# Amaç: ham metinden URL çıkarmak, normalize etmek ve takip parametrelerini atmak.
# Çıktı: yinelenmeyen, geçerli http(s) URL listesi.

# RE_HTTP   : http(s) ile başlayan normal URL'ler.
# RE_ESC    : \"https:\/\/...\" gibi kaçışlı URL'ler.
# RE_SCHEME : şemasız //example.com/... biçimleri.

# AD_PARAMS: izleme/reklam parametreleri (utm_*, gclid, fbclid...) — kaldırılır.

# normalize_url:
# - scheme/host küçük harf
# - path’te fazla / temizliği, trailing slash standardizasyonu
# - query: izleme param’larını at (drop_params=True ise)
# - fragment (#...) kaldırır

# Domain filtreleri: önce allow (varsa), sonra block.
# Basit eTLD+1 tahmini için root_domain() kullanılır.

# Dedupe: sıralı benzersizleştirme için OrderedDict ile "ilk görüleni korur".


import re, html
from collections import OrderedDict
from typing import Iterable, List, Optional, Set
from urllib.parse import urlparse, urlunparse, urlsplit, urlunsplit, parse_qsl, urlencode

# URL sonlarını doğru yerde kes (')', ']' vb. dâhil)
RE_HTTP   = re.compile(r'https?://[^\s<>"\'\)\]\}]+')
RE_ESC    = re.compile(r'https?:\\/+[^\s<>"\'\)\]\}]+')      # https:\/\/... gibi
RE_SCHEME = re.compile(r'(?<!:)(?<![A-Za-z])//[^\s<>"\'\)\]\}]+')

AD_PARAMS: Set[str] = {
    "utm_source","utm_medium","utm_campaign","utm_term","utm_content","utm_id",
    "gclid","fbclid","msclkid","yclid","mc_eid","irclickid","_branch_match_id",
    "spm","cmpid","cid","s_kwcid"
}

def _clean_tail(u: str) -> str:
    # Kapanmamış tırnak, parantez, kaçış artıkları için hafif temizlik
    return u.rstrip("\\").rstrip(')"\'`].,;:!?').rstrip()

def _drop_tracking_query(query: str) -> str:
    if not query:
        return ""
    pairs = [(k, v) for k, v in parse_qsl(query, keep_blank_values=False)
             if (k not in AD_PARAMS and not k.lower().startswith("utm_"))]
    return urlencode(sorted(pairs))

def normalize_url(url: str, *, drop_params: bool = True) -> str:
    """
    Verilen URL'yi normalize eder:
    - Şema (http/https) ve host küçük harfe çevrilir
    - Path içindeki fazla '//' temizlenir, trailing slash standardize edilir
    - İzleme parametreleri (utm_*, gclid, fbclid, vb.) istenirse atılır
    - Fragment (#...) kısmı her zaman kaldırılır
    """
    p = urlsplit(url.strip())
    # Şemayı küçük harfe çevir; yoksa varsayılan olarak 'https'
    scheme = (p.scheme or "https").lower()
    # Host adını küçük harfe çevir
    netloc = (p.netloc or "").lower()
    # Path içindeki çift / temizler ve sondaki / normalize eder
    path = re.sub(r"//+", "/", p.path or "")
    path = re.sub(r"/+$", "/", path) if path else path
    # Query parametrelerini isteğe bağlı temizler (drop_params=True)
    # Örn. ?utm_source=.. veya ?gclid=.. gibi takip parametreleri atılır
    query = _drop_tracking_query(p.query) if drop_params else p.query
    # Fragment (#...) kaldırılır
    return urlunsplit((scheme, netloc, path, query, ""))

def _valid(url: str) -> bool:
    p = urlparse(url)
    if p.scheme not in ("http", "https"): return False
    if not p.netloc or "." not in p.netloc: return False
    return True

def root_domain(host_or_url: str) -> str:
    """Basit eTLD+1 tahmini (co.uk gibi bazı istisnalar sadeleştirilmiştir)."""
    host = urlparse(host_or_url).netloc or host_or_url
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host

def extract_urls(
    text: str,
    *,
    normalize_scheme_less: bool = True,
    include_escaped: bool = True,
    drop_params: bool = True,
    dedupe: bool = True,
    allow_domains: Optional[Iterable[str]] = None,
    block_domains: Optional[Iterable[str]] = None,
) -> List[str]:
    """
    Ham metinden URL çıkarır (Markdown/Buttons & Links çıktıları dâhil),
    normalize eder, izleme paramlarını atar, opsiyonel domain filtresi uygular.
    """
    # 0) Unescape
    text = html.unescape(text).replace("\\u0026", "&")

    found: List[str] = []

    # 1) Normal http(s)
    for m in RE_HTTP.finditer(text):
        found.append(_clean_tail(m.group(0)))

    # 2) Kaçışlı http(s)
    if include_escaped:
        for m in RE_ESC.finditer(text):
            u = m.group(0).replace("\\/", "/").replace("\\\\", "\\")
            found.append(_clean_tail(u))

    # 3) Şemasız //...
    for m in RE_SCHEME.finditer(text):
        u = m.group(0)
        if normalize_scheme_less:
            u = "https:" + u
        found.append(_clean_tail(u))

    # 4) Normalize + filtre + dedupe (sıra korunarak)
    allow_set = {d.lower() for d in allow_domains} if allow_domains else None
    block_set = {d.lower() for d in block_domains} if block_domains else None

    seen = OrderedDict()
    out: List[str] = []
    for u in found:
        nu = normalize_url(u, drop_params=drop_params)
        if not _valid(nu):
            continue
        if allow_set and root_domain(nu) not in allow_set:
            continue
        if block_set and root_domain(nu) in block_set:
            continue
        if dedupe:
            if nu in seen:
                continue
            seen[nu] = None
        out.append(nu)

    return list(seen.keys()) if dedupe else out
