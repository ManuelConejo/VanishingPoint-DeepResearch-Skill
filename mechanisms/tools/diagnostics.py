# SPDX-License-Identifier: Apache-2.0
'Located diagnostics; never copy an entire evidence item.'
import sys, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
def diagnostics(file, line, word, problem, action):
    return f'{file}: line {line} ; word « {word} » : {problem} ; to do: {action}'
def check_words(file, maximum):
    p=Path(file)
    text=p.read_text(encoding='utf-8')
    words=list(re.finditer('\\S+',text))
    if maximum<1:raise ValueError(diagnostics(p,1,str(maximum),'invalid cap','set a positive cap'))
    if len(words)>maximum:
        m=words[maximum]
        line=text.count('\n',0,m.start())+1
        raise ValueError(diagnostics(p,line,m[0],f'{len(words)} words, cap {maximum}','shorten the entire brief before starting'))
    return len(words)
if __name__=='__main__':
    import argparse
    Parser(description=__doc__).parse_args()
