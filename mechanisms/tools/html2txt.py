#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: html2txt.py ORIGINAL.html EXTRACTION.txt. Read locally preserved HTML without network requests. Write UTF-8 text without scripts/styles; refuse an existing file. Limits: no OCR, JavaScript, pagination or table reconstruction. Compare start/end, bibliography and decisive passages with the original. Preserve URL/version and original/extraction SHA256 separately. For PDF, use only installed, authorised pdftotext; otherwise supply an excerpt and declare the limit.'
import sys, argparse, html.parser, pathlib, re
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
class Text(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out=[]
        self.skip=[]
    def handle_starttag(self, tag, attrs):
        if tag in ('script','style'): self.skip.append(tag)
        if not self.skip and tag in ('p','div','h1','h2','h3','h4','li','tr','br','section'): self.out.append('\n')
    def handle_endtag(self, tag):
        if self.skip and self.skip[-1] == tag: self.skip.pop()
        if not self.skip and tag in ('p','div','li','tr','section'): self.out.append('\n')
    def handle_data(self, data):
        if not self.skip: self.out.append(data)
p=Parser(description=__doc__)
p.add_argument('source',type=pathlib.Path)
p.add_argument('output',type=pathlib.Path)
a=p.parse_args()
t=Text()
t.feed(a.source.read_text(encoding='utf-8',errors='strict'))
t.close()
with a.output.open('x',encoding='utf-8') as f: f.write(re.sub('\\n[ \\t\\n]*\\n','\n\n',''.join(t.out)).strip()+'\n')
