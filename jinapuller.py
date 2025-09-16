# Jina Reader proxy üzerinden sayfa içeriği çeker.
# pull(): link keşfi için JSON/ham içerik
# pull_html(): özetleme için sadeleştirilmiş (markdown) içerik
# X-Gather-Links: sayfadaki linkleri toplayabilmek için etkin.
# X-Target-Selector: yalnızca <a href> hedefli — link çıkarmayı kolaylaştırır.
# X-Return-Format=markdown: özetleyici için sade metin elde ederiz.
# X-Remove-Selector=a[href]: markdown çıktıda çıplak linkleri ayıklar.




import requests

def pull(url: str,token:str):

    url_1 = f"https://r.jina.ai/{url}"
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "X-Gather-Links": "all",  # veya true
        "X-Target-Selector": "a[href]"  # sadece anchorları hedefle

    }

    response = requests.get(url_1,headers=headers)

    return response.text

def pull_html(url: str,token:str):

    url_1 = f"https://r.jina.ai/{url}"
    headers = {
        'Authorization': f'Bearer {token}',
        'X-Return-Format': 'markdown',
        'X-Remove-Selector': 'a[href]',
        'X-Retain-Images': 'none'
    }

    response = requests.get(url_1, headers=headers)

    return response.text


