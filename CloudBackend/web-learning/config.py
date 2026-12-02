"""学習用の公開設定を検証する。キー・owner・fixture指定は受け付けない。"""
from urllib.parse import urlsplit


def learning_config(value):
    if set(value) != {'enabled', 'stateWrite', 'apiUrl', 'contentOrigins'}:
        raise ValueError('学習設定の項目が不正です')
    if type(value['enabled']) is not bool or type(value['stateWrite']) is not bool:
        raise ValueError('学習フラグはbooleanです')
    def https(url, origin=False):
        p = urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username or p.password or p.query or p.fragment or (origin and p.path):
            raise ValueError('HTTPSの接続先・正確なoriginを指定してください')
    https(value['apiUrl'])
    if not isinstance(value['contentOrigins'], list) or len(value['contentOrigins']) != 1:
        raise ValueError('初期配信元originを1件指定してください')
    for origin in value['contentOrigins']:
        https(origin, True)
    return value
