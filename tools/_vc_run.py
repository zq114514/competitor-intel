# -*- coding: utf-8 -*-
"""跑验证中心数据源 ETL：抱怨点已是原子条目，不走分句切分，直接复用 import_voice 的聚合与研判逻辑"""
import sys, os, re

BASE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(BASE, '_vc_input.csv')
MODEL = '奕派M8（验证中心数据源）'

sys.argv = ['import_voice.py', CSV, MODEL, 'dongchedi-vc']
sys.path.insert(0, BASE)
import import_voice as iv

_orig = iv.split_sections

def atomic(text):
    """每条抱怨点是一整条原子句，不再按逗号切分，避免一条抱怨被拆成多条计数"""
    out = []
    sec = '正文'
    body = text or ''
    m = re.match(r'^【([^】]{1,20})】(.*)$', body.strip(), re.S)
    if m:
        sec, body = m.group(1), m.group(2)
    body = body.strip()
    if body:
        out.append((sec, body, body))
    return out

iv.split_sections = atomic
iv.main()
