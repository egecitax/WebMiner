# Akış Özeti:
# 1) SEED içerik çek → extract_urls → başlangıç frontier
# 2) Her depth:
#    2a) Sınıflandırma turu (pull YOK): DIRECT_PRODUCT / RELATED / NOT_RELATED
#    2b) Yalnızca RELATED olanları 1-hop genişlet (pull VAR) → next_frontier
# 3) DIRECT_PRODUCT URL'leri için özetleme (Qwen) + click path yazdırır

# Neden iki faz? Maliyet kontrolü:
# - 2a: LLM sınıflandırması hızlı; gereksiz çekiş (pull) yok.
# - 2b: Sadece RELATED kaynaklardan 1-hop çek → crawl genişliği kontrollü artar.

# visited: Aynı URL'yi tekrar sınıflandırmamak için.
# parent: child_url -> parent_url (click path kurmak için geri iz)
# click_path: ürün URL'sine giden tıklama zincirini cache’ler.

# MIN_PRODUCT_DEPTH: Çok yüzeysel (depth=0) ürün denk gelirse görmezden gelir.
# Genel davranış: Önce kategori → sonra PDP’lere iner.

# build_click_path: parent zincirini seed’e kadar izleyip listeye çevirir.
# Not: Beklenmeyen döngüler için parent’ta seed bulunmazsa seed’i başa ekliyoruz.

# Özetleme: HTML yerine markdown/sade içerik (pull_html) kullanıyoruz;
# modelin gürültüsüz, kısa madde madde çıktı vermesini kolaylaştırır.



import time
from jinapuller import pull,pull_html
from parsers import extract_urls
from WebSailor import WebSailor
from WebSailor import QwenSummarizer
def log(msg: str):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")

def build_click_path(url: str, parent: dict, seed: str):
    path = [url]
    cur = url
    while cur in parent:
        cur = parent[cur]
        path.append(cur)
        if cur == seed:
            break
    path.reverse()
    if path and path[0] != seed:
        path = [seed] + path
    return path

if __name__ == "__main__":
    parent = {}          # child_url -> parent_url
    click_path = {}      # pdp_url -> [seed, ..., pdp]
    SEED = "https://www.nike.com/"

    t0 = time.time()
    log(f"SEED pull start: {SEED}")
    response = pull(SEED,"your_token")
    seed_urls = extract_urls(response) or []
    log(f"SEED extracted {len(seed_urls)} URLs")

    WS = WebSailor()  # run(url) -> "DIRECT_PRODUCT" | "RELATED" | "NOT_RELATED"

    MAX_DEPTH = 3
    MAX_DIRECT = 30
    # (opsiyonel) her depth'te en fazla şu kadar RELATED genişletir
    MAX_EXPAND_PER_DEPTH = None  # örn. 50 yapmak istersen 50 yaz
    MIN_PRODUCT_DEPTH = 1
    visited = set()
    direct_products = []
    frontier = list(dict.fromkeys(seed_urls))
    cls_count = 0

    #derinlik katmanı
    for depth in range(MAX_DEPTH):
        if len(direct_products) >= MAX_DIRECT:
            log("Reached MAX_DIRECT before depth loop; stopping crawl.")
            break

        log(f"--- DEPTH {depth} start | frontier={len(frontier)} visited={len(visited)} direct={len(direct_products)} ---")

        next_frontier = []
        seen_next = set()
        #yalnız related genişler
        related_to_expand = []   # 1. fazda sadece RELATED'ları topla

        # İki fazlı BFS: (A) frontier'daki URL'leri sadece sınıflandırır (pull YOK),
        # (B) yalnız RELATED olanlardan 1-hop çekip next_frontier'ı kurar (pull VAR).
        # Invariants:
        # - frontier: bu derinlikte sınıflandırılacak URL'ler
        # - visited: sınıflandırması tamamlanan tüm URL'ler (aynı URL yeniden sınıflandırılmaz)
        # - parent[u] sadece ilk kez kuyruğa girerken atanır (click path geri izleme için)
        # Faz A (sınıflandırma): AĞ çağrısı YOK. Sadece model → etiket (DIRECT/RELATED/NOT_RELATED).
        # Amaç: gereksiz çekiş maliyetinden kaçınmak.
        # Faz B (genişletme): SADECE RELATED kaynaklardan 1-hop çek.
        # Not: MAX_EXPAND_PER_DEPTH uygulanırsa genişlik patlamasını sınırlarız.
        # parent[u] yalnızca u ilk kez kuyruğa girerken atanır → sabit click path.
        for idx, url in enumerate(list(frontier), 1):
            if len(direct_products) >= MAX_DIRECT:
                log("Reached MAX_DIRECT during iteration; breaking depth.")
                break

            if url in visited:
                continue
            visited.add(url)

            log(f"[D{depth}] ({idx}/{len(frontier)}) Classify: {url}")
            t_cls = time.time()
            label = WS.run(url)
            cls_count += 1
            log(f"[D{depth}] Label: {label} (classify {time.time()-t_cls:.2f}s)")

            if label == "DIRECT_PRODUCT":
                #İlk turda genelde ürün bulunmadığı için istediğimiz derinlikten başlatması adına MIN_PRODUCT_DEPTH
                 if depth>=MIN_PRODUCT_DEPTH:
                    direct_products.append(url)
                    #raporlama görünürlüğü
                    click_path[url] = build_click_path(url, parent, SEED)
                    log(f"[D{depth}] ✅ DIRECT_PRODUCT #{len(direct_products)}")
                    continue
                 else:
                     log(f"[D{depth}] DIRECT_PRODUCT IGNORED (min depth = {MIN_PRODUCT_DEPTH})")

            elif label == "RELATED":
                related_to_expand.append(url)

            elif label == "NOT_RELATED":
                pass
            else:
                log(f"[D{depth}] Unexpected label '{label}', skipping")

        # Genişleme kotası (Opsiyonel)
        expand_list = related_to_expand
        if MAX_EXPAND_PER_DEPTH is not None:
            expand_list = expand_list[:MAX_EXPAND_PER_DEPTH]

        log(f"[D{depth}] Expand RELATED: {len(expand_list)} sources")
        for ridx, rurl in enumerate(expand_list, 1):
            if len(direct_products) >= MAX_DIRECT:
                break
            log(f"[D{depth}] [{ridx}/{len(expand_list)}] Pull one-hop from RELATED: {rurl}")
            t_pull = time.time()
            try:
                resp = pull(rurl,"your_token")
                one_hops = extract_urls(resp) or []
            except Exception as e:
                one_hops = []
                log(f"[D{depth}] one-hop ERROR: {e}")
            log(f"[D{depth}] one-hop extracted: {len(one_hops)} (pull {time.time()-t_pull:.2f}s)")

            added = 0
            for u in one_hops:
                if u in visited or u in seen_next:
                    continue
                if u not in parent:
                    parent[u] = rurl
                seen_next.add(u)
                next_frontier.append(u)
                added += 1
            log(f"[D{depth}] one-hop queued: {added}")

        frontier = list(dict.fromkeys(next_frontier))
        log(f"--- DEPTH {depth} done | next_frontier={len(frontier)} ---")

        if len(direct_products) >= MAX_DIRECT:
            log("Reached MAX_DIRECT after depth; stopping crawl.")
            break

    # ----- ÖZETLEME AŞAMASI -----
    log(f"Summarization start for {len(direct_products)} DIRECT_PRODUCTS (limit={MAX_DIRECT})")
    summarizer = QwenSummarizer()
    for i, u in enumerate(direct_products, 1):
        log(f"[SUM {i}/{len(direct_products)}] Pull PDP: {u}")
        t_pdp = time.time()
        try:
            html = pull_html(u,"your_token")
        except Exception as e:
            log(f"[SUM {i}] pull ERROR: {e}")
            html = ""
        log(f"[SUM {i}] Pulled in {time.time()-t_pdp:.2f}s, summarizing...")

        t_sum = time.time()
        summary = summarizer.summarize(u, html, max_new_tokens=180)
        path = click_path.get(u) or build_click_path(u, parent, SEED)
        log(f"[SUM {i}] Done in {time.time()-t_sum:.2f}s")

        print(f"\n[{i}] {u}")
        print("Click path: " + " > ".join(path))
        print(summary)
        print("-" * 80)

    log(f"All done in {time.time()-t0:.2f}s | visited={len(visited)} | classified={cls_count} | direct={len(direct_products)}")
