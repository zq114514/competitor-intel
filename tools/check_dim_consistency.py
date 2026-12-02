# -*- coding: utf-8 -*-
# 一致性核查：准则文档§1.5.1关键词列 vs import_voice.py DIMS 词典
import re, io
doc = io.open(r'c:\Users\chunsheng\Desktop\S59\AI场景\AI1\特性维度标注准则.md', encoding='utf-8').read()
py = io.open(r'c:\Users\chunsheng\Desktop\S59\AI场景\AI1\webapp\tools\import_voice.py', encoding='utf-8').read()
blk = re.search(r'DIMS = \[(.*?)\n\]', py, re.S).group(1)
py_dims = {}
for m in re.finditer(r"\('(\w+)',\s*'([^']*)'\)", blk):
    py_dims[m.group(1)] = set(m.group(2).split())
rows = re.findall(r'\| \d+ \| [^|]+ \| (\w+) \| [^|]+ \| [^|]+ \| ([^|]+) \|', doc)
print('doc rows:', len(rows), 'py dims:', len(py_dims))
doc_dims = {}
for key, kws in rows:
    kws = kws.split('（')[0].strip()
    doc_dims[key] = set(kws.split())
print('keys match:', set(py_dims) == set(doc_dims), '| doc only:', set(doc_dims) - set(py_dims), '| py only:', set(py_dims) - set(doc_dims))
# 关键词差异（仅提示，文档是"示例"列允许子集）
for k in sorted(py_dims):
    if k in doc_dims:
        only_py = py_dims[k] - doc_dims[k]
        only_doc = doc_dims[k] - py_dims[k]
        if only_doc:
            print('DOC-ONLY', k, only_doc)
