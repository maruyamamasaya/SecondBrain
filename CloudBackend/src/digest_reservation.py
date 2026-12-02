"""隔離環境用SQLite台帳。実送信なし。再予約・期限切れの自動再送なし。"""
import sqlite3
import uuid
from daily_persona_digest import delivery_plan


def initialize(connection):
    connection.execute('CREATE TABLE IF NOT EXISTS digest_delivery (period_key TEXT PRIMARY KEY, token TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN (\'reserved\',\'sent\')))')
    connection.commit()


def reserve(connection, day, owner_scope, space_scope):
    plan = delivery_plan(day, owner_scope, space_scope, {})
    if plan['status'] != 'ready': return plan
    token = uuid.uuid4().hex
    with connection:
        cursor = connection.execute('INSERT OR IGNORE INTO digest_delivery VALUES (?, ?, ?)',(plan['key'],token,'reserved'))
    if cursor.rowcount != 1:
        return {'status':'hold','key':plan['key']}
    return {'status':'reserved','key':plan['key'],'token':token}


def mark_sent(connection, key, token):
    with connection:
        cursor = connection.execute("UPDATE digest_delivery SET state='sent' WHERE period_key=? AND token=? AND state='reserved'", (key,token))
    return cursor.rowcount == 1
